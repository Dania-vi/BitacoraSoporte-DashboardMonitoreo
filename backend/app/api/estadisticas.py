# Herramientas para generar documentos PDF.
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
# Importamos los estilos para controlar el formato de los textos del PDF.
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
# Herramientas para generar archivos CSV.
import csv
import io

# Permite obtener la fecha y hora actual.
from datetime import datetime

# Permite enviar archivos descargables desde FastAPI.
from fastapi.responses import StreamingResponse
# Importamos las herramientas necesarias para crear las rutas.
from fastapi import APIRouter, Depends

# Importamos SQLAlchemy para consultar y calcular estadísticas.
from sqlalchemy.orm import Session
from sqlalchemy import func

# Importamos la dependencia para conectarnos a PostgreSQL.
from app.database.dependencies import get_db

# Importamos los modelos necesarios.
from app.models.mantenimiento import Mantenimiento
from app.models.equipo import Equipo
from app.models.tecnico import Tecnico
from app.models.alerta import Alerta
from app.models.servidor import Servidor
from app.models.respaldo import Respaldo


# Creamos el router para las consultas estadísticas.
router = APIRouter(
    prefix="/api/estadisticas",
    tags=["Estadísticas"]
)


# ==========================================================
# 1. EQUIPOS CON MÁS FALLAS
# ==========================================================

@router.get("/equipos-con-mas-fallas")
def obtener_equipos_con_mas_fallas(db: Session = Depends(get_db)):

    # Contamos los mantenimientos correctivos realizados a cada equipo.
    resultados = (
        db.query(
            Equipo.id.label("equipo_id"),
            Equipo.nombre.label("nombre_equipo"),
            func.count(Mantenimiento.id).label("total_fallas")
        )
        .join(
            Mantenimiento,
            Mantenimiento.equipo_id == Equipo.id
        )
        .filter(
            Mantenimiento.tipo_mantenimiento == "Correctivo"
        )
        .group_by(
            Equipo.id,
            Equipo.nombre
        )
        .order_by(
            func.count(Mantenimiento.id).desc()
        )
        .all()
    )

    # Convertimos los resultados en una lista de objetos JSON.
    return [
        {
            "equipo_id": resultado.equipo_id,
            "nombre_equipo": resultado.nombre_equipo,
            "total_fallas": resultado.total_fallas
        }
        for resultado in resultados
    ]


# ==========================================================
# 2. TÉCNICOS CON MÁS SERVICIOS
# ==========================================================

@router.get("/tecnicos-con-mas-servicios")
def obtener_tecnicos_con_mas_servicios(db: Session = Depends(get_db)):

    # Contamos todos los mantenimientos registrados por técnico.
    resultados = (
        db.query(
            Tecnico.id.label("tecnico_id"),
            Tecnico.nombre.label("nombre_tecnico"),
            func.count(Mantenimiento.id).label("total_servicios")
        )
        .join(
            Mantenimiento,
            Mantenimiento.tecnico_id == Tecnico.id
        )
        .group_by(
            Tecnico.id,
            Tecnico.nombre
        )
        .order_by(
            func.count(Mantenimiento.id).desc()
        )
        .all()
    )

    # Convertimos los resultados en una lista de objetos JSON.
    return [
        {
            "tecnico_id": resultado.tecnico_id,
            "nombre_tecnico": resultado.nombre_tecnico,
            "total_servicios": resultado.total_servicios
        }
        for resultado in resultados
    ]


# ==========================================================
# 3. TIEMPO PROMEDIO DE REPARACIÓN
# ==========================================================

@router.get("/tiempo-promedio-reparacion")
def obtener_tiempo_promedio_reparacion(db: Session = Depends(get_db)):

    # Calculamos el promedio de minutos de los mantenimientos
    # correctivos que tengan un tiempo registrado.
    promedio = (
        db.query(func.avg(Mantenimiento.tiempo_empleado_min))
        .filter(
            Mantenimiento.tipo_mantenimiento == "Correctivo",
            Mantenimiento.tiempo_empleado_min.isnot(None)
        )
        .scalar()
    )

    # Contamos los registros correctivos que tienen tiempo registrado.
    total_registros = (
        db.query(func.count(Mantenimiento.id))
        .filter(
            Mantenimiento.tipo_mantenimiento == "Correctivo",
            Mantenimiento.tiempo_empleado_min.isnot(None)
        )
        .scalar()
    )

    # Devolvemos el promedio y la cantidad de registros utilizados.
    return {
        "tiempo_promedio_minutos": (
            round(float(promedio), 2)
            if promedio is not None else 0
        ),
        "total_registros_utilizados": total_registros
    }


# ==========================================================
# 4. ESTADÍSTICAS DE INCIDENCIAS
# ==========================================================

@router.get("/incidencias")
def obtener_estadisticas_incidencias(db: Session = Depends(get_db)):

    # Contamos todas las alertas registradas.
    total_alertas = db.query(func.count(Alerta.id)).scalar()

    # Agrupamos las alertas por nivel de gravedad.
    resultados_nivel = (
        db.query(
            Alerta.nivel_alerta,
            func.count(Alerta.id).label("total")
        )
        .group_by(Alerta.nivel_alerta)
        .all()
    )

    # Agrupamos las alertas por tipo.
    resultados_tipo = (
        db.query(
            Alerta.tipo_alerta,
            func.count(Alerta.id).label("total")
        )
        .group_by(Alerta.tipo_alerta)
        .all()
    )

    # Contamos las alertas cuyo correo fue enviado correctamente.
    correos_enviados = (
        db.query(func.count(Alerta.id))
        .filter(Alerta.correo_enviado.is_(True))
        .scalar()
    )

    # Contamos las alertas que todavía no tienen correo enviado.
    correos_pendientes = (
        db.query(func.count(Alerta.id))
        .filter(Alerta.correo_enviado.is_(False))
        .scalar()
    )

    # Devolvemos las estadísticas de incidencias.
    return {
        "total_alertas": total_alertas,

        "por_nivel": [
            {
                "nivel": nivel or "Sin nivel",
                "total": total
            }
            for nivel, total in resultados_nivel
        ],

        "por_tipo": [
            {
                "tipo": tipo,
                "total": total
            }
            for tipo, total in resultados_tipo
        ],

        "correos_enviados": correos_enviados,
        "correos_pendientes": correos_pendientes
    }


# ==========================================================
# 5. ESTADÍSTICAS DE SERVIDORES
# ==========================================================

@router.get("/servidores")
def obtener_estadisticas_servidores(db: Session = Depends(get_db)):

    # Contamos todos los servidores registrados.
    total_servidores = db.query(func.count(Servidor.id)).scalar()

    # Agrupamos los servidores según su estado actual.
    resultados_estado = (
        db.query(
            Servidor.estado_actual,
            func.count(Servidor.id).label("total")
        )
        .group_by(Servidor.estado_actual)
        .all()
    )

    # Consultamos la información de cada servidor.
    servidores = (
        db.query(Servidor)
        .order_by(Servidor.id.asc())
        .all()
    )

    # Devolvemos las estadísticas y el detalle de los servidores.
    return {
        "total_servidores": total_servidores,

        "por_estado": [
            {
                "estado": estado or "Sin estado",
                "total": total
            }
            for estado, total in resultados_estado
        ],

        "servidores": [
            {
                "id": servidor.id,
                "nombre_host": servidor.nombre_host,
                "direccion_ip": servidor.direccion_ip,
                "sistema_operativo": servidor.sistema_operativo,
                "estado_actual": servidor.estado_actual or "Sin estado",
                "ultima_conexion": servidor.ultima_conexion
            }
            for servidor in servidores
        ]
    }


# ==========================================================
# 6. ESTADÍSTICAS DE RESPALDOS
# ==========================================================

@router.get("/respaldos")
def obtener_estadisticas_respaldos(db: Session = Depends(get_db)):

    # Contamos todos los respaldos registrados.
    total_respaldos = db.query(func.count(Respaldo.id)).scalar()

    # Contamos los respaldos exitosos.
    respaldos_exitosos = (
        db.query(func.count(Respaldo.id))
        .filter(Respaldo.resultado == "Exitoso")
        .scalar()
    )

    # Contamos los respaldos fallidos.
    respaldos_fallidos = (
        db.query(func.count(Respaldo.id))
        .filter(Respaldo.resultado == "Fallido")
        .scalar()
    )

    # Calculamos el total de respaldos con resultado conocido.
    total_procesados = respaldos_exitosos + respaldos_fallidos

    # Calculamos el porcentaje de éxito.
    porcentaje_exito = (
        round((respaldos_exitosos / total_procesados) * 100, 2)
        if total_procesados > 0 else 0
    )

    # Sumamos el tamaño de los archivos de respaldo.
    tamanio_total = (
        db.query(func.sum(Respaldo.tamanio_mb)).scalar()
    )

    # Agrupamos los respaldos por resultado.
    resultados = (
        db.query(
            Respaldo.resultado,
            func.count(Respaldo.id).label("total")
        )
        .group_by(Respaldo.resultado)
        .all()
    )

    # Agrupamos los respaldos por servidor.
    respaldos_por_servidor = (
        db.query(
            Respaldo.servidor_id,
            func.coalesce(
                Servidor.nombre_host,
                "Sin servidor asociado"
            ).label("nombre_servidor"),
            func.count(Respaldo.id).label("total_respaldos")
        )
        .outerjoin(
            Servidor,
            Respaldo.servidor_id == Servidor.id
        )
        .group_by(
            Respaldo.servidor_id,
            Servidor.nombre_host
        )
        .all()
    )

    # Devolvemos las estadísticas de respaldos.
    return {
        "total_respaldos": total_respaldos,
        "respaldos_exitosos": respaldos_exitosos,
        "respaldos_fallidos": respaldos_fallidos,
        "porcentaje_exito": porcentaje_exito,

        "tamanio_total_mb": (
            round(float(tamanio_total), 2)
            if tamanio_total is not None else 0
        ),

        "por_resultado": [
            {
                "resultado": resultado or "Sin resultado",
                "total": total
            }
            for resultado, total in resultados
        ],

        "por_servidor": [
            {
                "servidor_id": servidor_id,
                "nombre_servidor": nombre_servidor,
                "total_respaldos": total
            }
            for servidor_id, nombre_servidor, total
            in respaldos_por_servidor
        ]
    }

# ==========================================================
#  EXPORTAR REPORTE DE MANTENIMIENTOS EN CSV
# ==========================================================

@router.get("/exportar/mantenimientos-csv")
def exportar_mantenimientos_csv(db: Session = Depends(get_db)):

    # Consultamos los mantenimientos junto con sus equipos y técnicos.
    resultados = (
        db.query(
            Mantenimiento,
            Equipo.nombre.label("nombre_equipo"),
            Tecnico.nombre.label("nombre_tecnico")
        )
        .join(Equipo, Mantenimiento.equipo_id == Equipo.id)
        .join(Tecnico, Mantenimiento.tecnico_id == Tecnico.id)
        .order_by(Mantenimiento.fecha_mantenimiento.desc())
        .all()
    )

    # Creamos un archivo de texto en memoria con codificación UTF-8.
    archivo = io.StringIO(newline="")

    # Agregamos la marca BOM para facilitar la lectura de acentos en Excel.
    archivo.write("\ufeff")

    # Creamos el escritor que organizará los datos en columnas.
    escritor = csv.writer(archivo)

    # Escribimos los encabezados del reporte.
    escritor.writerow([
        "ID del mantenimiento",
        "Nombre del equipo",
        "Nombre del técnico",
        "Fecha del mantenimiento",
        "Tipo de mantenimiento",
        "Problema detectado",
        "Solución aplicada",
        "Tiempo empleado (minutos)",
        "Observaciones"
    ])

    # Agregamos cada mantenimiento como una fila del archivo.
    for mantenimiento, nombre_equipo, nombre_tecnico in resultados:

        escritor.writerow([
            mantenimiento.id,
            nombre_equipo,
            nombre_tecnico,
            mantenimiento.fecha_mantenimiento.strftime("%Y-%m-%d %H:%M:%S")
            if mantenimiento.fecha_mantenimiento else "",
            mantenimiento.tipo_mantenimiento or "",
            mantenimiento.problema_detectado or "",
            mantenimiento.solucion_aplicada or "",
            mantenimiento.tiempo_empleado_min
            if mantenimiento.tiempo_empleado_min is not None else "",
            mantenimiento.observaciones or ""
        ])

    # Regresamos al inicio del archivo para preparar la descarga.
    archivo.seek(0)

    # Enviamos el CSV como un archivo descargable.
    return StreamingResponse(
        iter([archivo.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                "attachment; filename=reporte_mantenimientos.csv"
            )
        }
    )


# ==========================================================
# 8. EXPORTAR REPORTE DE MANTENIMIENTOS EN PDF
# ==========================================================

@router.get("/exportar/mantenimientos-pdf")
def exportar_mantenimientos_pdf(db: Session = Depends(get_db)):

    # Importamos una herramienta para proteger textos especiales.
    from xml.sax.saxutils import escape

    # Creamos un archivo temporal en memoria.
    archivo = io.BytesIO()

    # Configuramos el documento en orientación horizontal.
    documento = SimpleDocTemplate(
        archivo,
        pagesize=landscape(letter),
        rightMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm
    )

    # Obtenemos los estilos básicos.
    estilos = getSampleStyleSheet()

    # Creamos un estilo compacto para el contenido de las celdas.
    estilo_celda = ParagraphStyle(
        "EstiloCelda",
        parent=estilos["BodyText"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        spaceAfter=0,
        wordWrap="CJK"
    )

    # Creamos un estilo para los encabezados de la tabla.
    estilo_encabezado = ParagraphStyle(
        "EstiloEncabezado",
        parent=estilo_celda,
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=9,
        textColor=colors.white
    )

    # Creamos la lista de elementos del documento.
    elementos = []

    # Agregamos el título del reporte.
    elementos.append(
        Paragraph(
            "Reporte de Mantenimientos",
            estilos["Title"]
        )
    )

    # Obtenemos la fecha y hora de generación.
    fecha_generacion = datetime.now().strftime("%d/%m/%Y %H:%M")

    elementos.append(
        Paragraph(
            f"Fecha de generación: {fecha_generacion}",
            estilos["Normal"]
        )
    )

    elementos.append(Spacer(1, 0.5 * cm))

    # Consultamos los mantenimientos junto con sus equipos y técnicos.
    resultados = (
        db.query(
            Mantenimiento,
            Equipo.nombre.label("nombre_equipo"),
            Tecnico.nombre.label("nombre_tecnico")
        )
        .join(Equipo, Mantenimiento.equipo_id == Equipo.id)
        .join(Tecnico, Mantenimiento.tecnico_id == Tecnico.id)
        .order_by(Mantenimiento.fecha_mantenimiento.desc())
        .all()
    )

    # Definimos los encabezados de la tabla.
    encabezados = [
        "ID",
        "Equipo",
        "Técnico",
        "Fecha",
        "Tipo",
        "Problema",
        "Solución",
        "Tiempo (min)",
        "Observaciones"
    ]

    # Convertimos los encabezados en párrafos para ajustar el texto.
    datos = [
        [
            Paragraph(escape(titulo), estilo_encabezado)
            for titulo in encabezados
        ]
    ]

    # Agregamos los registros de mantenimiento a la tabla.
    for mantenimiento, nombre_equipo, nombre_tecnico in resultados:

        # Preparamos los valores de cada columna.
        valores = [
            mantenimiento.id,
            nombre_equipo or "",
            nombre_tecnico or "",
            mantenimiento.fecha_mantenimiento.strftime("%d/%m/%Y %H:%M")
            if mantenimiento.fecha_mantenimiento else "",
            mantenimiento.tipo_mantenimiento or "",
            mantenimiento.problema_detectado or "",
            mantenimiento.solucion_aplicada or "",
            mantenimiento.tiempo_empleado_min
            if mantenimiento.tiempo_empleado_min is not None else "",
            mantenimiento.observaciones or ""
        ]

        # Convertimos cada valor en un párrafo.
        # Esto permite que los textos largos ocupen varias líneas
        # sin encimarse con las columnas vecinas.
        fila = [
            Paragraph(escape(str(valor)), estilo_celda)
            for valor in valores
        ]

        datos.append(fila)

    # Definimos el ancho de las columnas.
    # La suma permite aprovechar el espacio de la hoja horizontal.
    anchos_columnas = [
        0.9 * cm,
        2.8 * cm,
        2.8 * cm,
        2.2 * cm,
        1.8 * cm,
        4.2 * cm,
        4.2 * cm,
        1.7 * cm,
        3.0 * cm
    ]

    # Creamos la tabla y repetimos el encabezado en cada página.
    tabla = Table(
        datos,
        colWidths=anchos_columnas,
        repeatRows=1,
        hAlign="CENTER"
    )

    # Aplicamos el diseño visual de la tabla.
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243B53")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            colors.HexColor("#F1F5F9")
        ]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6)
    ]))

    # Agregamos la tabla al documento.
    elementos.append(tabla)

    # Construimos el documento PDF.
    documento.build(elementos)

    # Regresamos al inicio del archivo para preparar la descarga.
    archivo.seek(0)

    # Enviamos el PDF como archivo descargable.
    return StreamingResponse(
        archivo,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                "attachment; filename=reporte_mantenimientos.pdf"
            )
        }
    )
