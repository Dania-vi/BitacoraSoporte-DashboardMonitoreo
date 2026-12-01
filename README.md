# Bitácora de Soporte y Dashboard de Monitoreo

Sistema de soporte técnico y monitoreo desarrollado para **Dulcería Atilano**, cuyo propósito es centralizar el registro de incidencias, mantenimientos, respaldos y métricas de los servidores mediante una bitácora de soporte y un dashboard de monitoreo.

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
│   └── requirements.txt
│
├── ejecutables/
│   ├── backend.exe
│   ├── agente_monitoreo.exe
│   └── .env.example
│
├── backend_launcher.py
├── backend.spec
├── agente_monitoreo.spec
├── preparar_backend.py
├── build_backend.bat
├── iniciar_backend.bat
├── iniciar_agente.bat
├── iniciar_sistema.bat
├── INSTRUCCIONES.txt
├── requirements.txt
├── requirements-build.txt
├── .env.example
├── .gitignore
└── README.md
```

## Requisitos del sistema

### Para ejecutar el sistema

- Windows 10 o Windows 11.
- PostgreSQL instalado, configurado y en ejecución.
- Base de datos PostgreSQL previamente creada.
- Archivo `.env` configurado en la raíz del proyecto.
- Frontend compilado disponible en `frontend/dist`.
- Archivos de configuración necesarios para el agente de monitoreo.

**Importante:** No es necesario instalar Python ni crear un entorno virtual para ejecutar el sistema mediante los archivos `.exe`.

PostgreSQL, el archivo `.env` y los recursos del frontend no están incluidos dentro del ejecutable del backend.

### Para modificar o reconstruir el proyecto

- Python compatible con las dependencias del proyecto.
- Entorno virtual de desarrollo.
- Node.js y npm para modificar o reconstruir el frontend.
- Dependencias especificadas en los archivos `requirements.txt` y `requirements-build.txt`.

## Instalación y configuración

### 1. Obtener el proyecto

```bash
git clone -b empaquetado-backend https://github.com/Dania-vi/BitacoraSoporte-DashboardMonitoreo.git
cd BitacoraSoporte-DashboardMonitoreo
```

### 2. Configurar las variables de entorno

Crear el archivo de configuración a partir de la plantilla:

```bash
copy .env.example .env
```

Completar las variables correspondientes al entorno de instalación, incluyendo:

- Conexión a PostgreSQL.
- Umbrales de alertas.
- Configuración SMTP.
- Directorio y parámetros de respaldos.

Para el agente de monitoreo, configurar también las variables indicadas en su archivo de ejemplo, incluyendo la dirección del backend y el identificador del servidor.

No se deben compartir credenciales ni subir archivos `.env` con información sensible al repositorio.

### 3. Verificar PostgreSQL

Antes de iniciar el sistema, comprobar que PostgreSQL esté instalado, que el servicio se encuentre en ejecución y que la base de datos esté configurada correctamente.

### 4. Iniciar el sistema

Una vez configurados los requisitos anteriores, ejecutar desde la raíz del proyecto:

```text
iniciar_sistema.bat
```

Este script coordina el inicio del backend y del agente de monitoreo.

El dashboard estará disponible en:

http://127.0.0.1:8000

El endpoint de salud del backend estará disponible en:

http://127.0.0.1:8000/api/health

## Generación del ejecutable del backend

El repositorio incluye el ejecutable compilado `ejecutables/backend.exe`.

Para reconstruirlo después de realizar modificaciones en el código fuente se necesita Python y las dependencias de desarrollo.

Desde la raíz del proyecto, ejecutar:

```bash
build_backend.bat
```

El proceso utiliza PyInstaller y genera el archivo:

```text
ejecutables/backend.exe
```

El ejecutable incluye el intérprete de Python y las dependencias necesarias para ejecutar el backend, pero no incluye PostgreSQL, el archivo `.env` ni el frontend compilado.

El archivo `preparar_backend.py` verifica la configuración de rutas requerida para el empaquetado.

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

Para reconstruirlo desde el código fuente, instalar las dependencias correspondientes y ejecutar:

```bash
python -m PyInstaller --clean agente_monitoreo.spec
```

El proceso requiere Python y las dependencias de compilación del agente.

## Consideraciones de operación

- Mantener PostgreSQL en ejecución durante el funcionamiento del sistema.
- Verificar que las variables de entorno estén configuradas correctamente.
- Mantener disponible la unidad externa destinada a los respaldos.
- Configurar el identificador del servidor y la dirección del backend en el agente.
- Los registros locales permiten consultar errores durante la operación.
- Mantener disponibles los recursos compilados del frontend.
- La configuración de cada instalación debe mantenerse fuera del repositorio cuando contenga información sensible.

## Entregables del proyecto

El repositorio contiene:

1. Código fuente del backend.
2. Código fuente del frontend.
3. Ejecutable del backend.
4. Ejecutable del agente de monitoreo.
5. Portal web compilado.
6. Scripts de inicio y compilación.
7. Archivos de ejemplo para la configuración.
8. Dependencias necesarias para reconstruir los ejecutables.
9. Documentación técnica y de instalación.

El manual de operación se entrega como documento complementario.

---

**Proyecto de estadía – Desarrollo de Software**

**Organización:** Dulcería Atilano