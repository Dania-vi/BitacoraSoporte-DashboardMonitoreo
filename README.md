# Bitácora de Soporte y Dashboard de Monitoreo

Sistema de soporte técnico y monitoreo desarrollado para **Dulcería Atilano**, cuyo propósito es centralizar el registro de incidencias, mantenimientos, respaldos y métricas de los servidores, mediante una bitácora de soporte y un dashboard de monitoreo.

## Descripción del proyecto

El sistema integra un backend para la administración de la información, un portal web para su consulta y visualización, y un agente de monitoreo que recopila métricas de los servidores y las envía al backend.

Entre sus principales funcionalidades se encuentran:

- Registro y seguimiento de incidencias de soporte técnico.
- Administración de equipos, servidores, sucursales y técnicos.
- Registro de mantenimientos y respaldos.
- Consulta de métricas y estadísticas de monitoreo.
- Visualización de información mediante un dashboard.
- Detección de alertas mediante umbrales configurables.
- Registro local de errores.
- Persistencia temporal de métricas cuando no existe conexión con el backend y reintento de envío.
- Procesamiento de métricas por lotes.
- Generación de reportes.
- Automatización de respaldos en una unidad de almacenamiento externa.

## Tecnologías utilizadas

| Componente | Tecnología |
|---|---|
| Backend | Python, FastAPI |
| ORM | SQLAlchemy |
| Base de datos | PostgreSQL |
| Conector de PostgreSQL | Psycopg |
| Frontend | Vue 3, TypeScript |
| Herramienta de compilación frontend | Vite |
| Monitoreo | Python, psutil |
| Comunicación | API REST y WebSockets |
| Generación de ejecutables | PyInstaller |

## Estructura del repositorio

```text
BitacoraSoporte-DashboardMonitoreo/
│
├── backend/
│   └── app/
│       ├── api/
│       ├── database/
│       ├── models/
│       ├── schemas/
│       ├── services/
│       └── main.py
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── dist/
│
├── agente_monitoreo/
│   ├── config.py
│   ├── main.py
│   ├── metricas.py
│   ├── requirements.txt
│   └── .env.example
│
├── ejecutables/
│   ├── agente_monitoreo.exe
│   └── .env.example
│
├── iniciar_backend.bat
├── iniciar_agente.bat
├── iniciar_sistema.bat
├── agente_monitoreo.spec
├── requirements.txt
├── requirements-build.txt
├── .env.example
├── .gitignore
└── README.md
```

## Requisitos previos

Para instalar y ejecutar el sistema se requiere:

- Windows 10 o Windows 11.
- Python 3.12 o una versión compatible con las dependencias del proyecto.
- PostgreSQL instalado y en ejecución.
- Node.js y npm, únicamente si se desea modificar o reconstruir el frontend.
- Una base de datos PostgreSQL previamente configurada.

**Importante:** La base de datos y sus datos no están incluidos en este repositorio. Se debe contar con una instancia de PostgreSQL y configurar su conexión antes de iniciar el sistema.

## Instalación y configuración

### 1. Clonar el repositorio

```bash
git clone https://github.com/Dania-vi/BitacoraSoporte-DashboardMonitoreo.git
cd BitacoraSoporte-DashboardMonitoreo
```

### 2. Crear el entorno virtual

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Instalar las dependencias del backend

```bash
python -m pip install -r requirements.txt
```

### 4. Configurar las variables de entorno del backend

Crear una copia del archivo de ejemplo:

```bash
copy .env.example .env
```

Completar las variables de configuración de acuerdo con el entorno de instalación.

Las variables contemplan:

- Conexión a PostgreSQL.
- Umbrales de alertas.
- Configuración SMTP.
- Directorio y parámetros de respaldos.

No se deben compartir credenciales ni incluir archivos `.env` con información sensible en el repositorio.

### 5. Configurar el agente de monitoreo

Crear el archivo de configuración a partir de la plantilla ubicada junto al ejecutable:

```bash
copy ejecutables\.env.example ejecutables\.env
```

Configurar los siguientes parámetros:

- `URL_API`: dirección del backend.
- `SERVIDOR_ID`: identificador del servidor registrado.
- `INTERVALO_SEGUNDOS`: intervalo de recopilación de métricas.
- `TAMANO_LOTE`: cantidad de mediciones por lote.
- `TIEMPO_MAXIMO_LOTE`: tiempo máximo de espera para enviar un lote.

### 6. Iniciar el sistema

Una vez configurados PostgreSQL y los archivos de entorno, ejecutar:

```text
iniciar_sistema.bat
```

Este script coordina el inicio del backend y del agente de monitoreo, y comprueba la disponibilidad del backend antes de continuar.

El dashboard se encuentra disponible en:

http://127.0.0.1:8000

El endpoint de salud del backend es:

http://127.0.0.1:8000/api/health

## Compilación del frontend

El repositorio incluye la versión compilada del portal en `frontend/dist`.

Para modificar y reconstruir el frontend:

```bash
cd frontend
npm install
npm run build
```

La compilación generada se utiliza para servir el portal mediante FastAPI.

## Generación del ejecutable del agente

El repositorio incluye el ejecutable `ejecutables/agente_monitoreo.exe`.

Para reconstruirlo desde el código fuente, instalar las dependencias de compilación:

```bash
python -m pip install -r requirements-build.txt
```

Después, desde la raíz del repositorio:

```bash
python -m PyInstaller --clean agente_monitoreo.spec
```

El ejecutable generado se encontrará en la carpeta `dist`.

## Consideraciones de operación

- Mantener PostgreSQL en ejecución durante el funcionamiento del sistema.
- Verificar que las variables de entorno estén configuradas correctamente.
- Mantener disponible la unidad externa destinada a los respaldos.
- Configurar el identificador del servidor y la dirección del backend en el agente.
- Los registros locales permiten consultar errores durante la operación.
- La configuración de cada instalación debe mantenerse fuera del repositorio cuando contenga información sensible.

## Entregables del proyecto

El repositorio contiene los siguientes componentes:

1. Código fuente completo del sistema.
2. Ejecutable del agente de monitoreo.
3. Portal web compilado.
4. Scripts de inicio.
5. Archivos de ejemplo para la configuración.
6. Archivos y dependencias necesarios para reconstruir el ejecutable.

El manual de operación se entrega como documento complementario.

---

**Proyecto de estadía – Desarrollo de Software**

**Organización:** Dulcería Atilano
