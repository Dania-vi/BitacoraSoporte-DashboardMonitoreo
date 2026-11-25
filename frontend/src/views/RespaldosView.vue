<script setup lang="ts">

// Importamos las herramientas reactivas y los ciclos de vida de Vue.
import { ref, computed, onMounted, onUnmounted } from 'vue'

// Importamos las funciones para consultar, registrar y ejecutar operaciones en el backend.
import {
  obtenerDatos,
  enviarDatos,
  enviarDatosConParametros,
} from '../services/api'


// ============================================================
// INTERFACES: ESTRUCTURAS DE DATOS DEL MÓDULO
// ============================================================

// Estructura de un respaldo recibido desde el backend.
interface Respaldo {
  id: number
  equipo_id: number
  servidor_id: number | null
  fecha_hora: string
  tipo_respaldo: string | null
  tamanio_mb: number | null
  resultado: string | null
  dispositivo_externo: string | null
  ruta_destino: string | null
  detalles_error: string | null
}

// Estructura básica de los equipos registrados.
interface Equipo {
  id: number
  nombre?: string
  nombre_equipo?: string
}

// Estructura básica de los servidores registrados.
interface Servidor {
  id: number
  nombre?: string
  nombre_host?: string
}

// Información necesaria para registrar un respaldo externo.
interface RespaldoFormulario {
  equipo_id: string
  servidor_id: string
  tipo_respaldo: string
  tamanio_mb: string
  resultado: string
  dispositivo_externo: string
  ruta_destino: string
  detalles_error: string
}

// Información del ciclo automático consultado desde FastAPI.
interface CicloAutomatico {
  id: number
  fecha_ciclo: string
  intentos_realizados: number
  estado: string
  fecha_inicio: string | null
  fecha_fin: string | null
  proxima_ejecucion: string | null
  respaldo_id: number | null
  ultimo_error: string | null
  actualizado_en: string | null
}

// Respuesta del endpoint GET /api/respaldos/estado.
interface EstadoProgramador {
  programador_activo: boolean
  hora_programada: string
  intentos_maximos: number
  intervalo_reintento_minutos: number
  consultado_en: string
  ultimo_ciclo: CicloAutomatico | null
}

// Datos de cada archivo generado al ejecutar el respaldo completo.
interface ResultadoArchivo {
  id?: number
  resultado?: string
  tipo_respaldo?: string
  tamanio_mb?: number | null
  ruta_destino?: string | null
  detalles_error?: string | null
}

// Respuesta del endpoint POST /api/respaldos/ejecutar.
// Se conservan propiedades opcionales para tolerar respuestas
// que no incluyan algún dato adicional del servicio.
interface ResultadoEjecucion {
  mensaje?: string
  exitoso_completo: boolean
  id?: number
  resultado?: string
  tipo_respaldo?: string
  tamanio_mb?: number | null
  ruta_destino?: string | null
  detalles_error?: string | null
  respaldo_archivos?: ResultadoArchivo
}


// ============================================================
// ESTADO REACTIVO DEL MÓDULO
// ============================================================

// Listas principales.
const respaldos = ref<Respaldo[]>([])
const equipos = ref<Equipo[]>([])
const servidores = ref<Servidor[]>([])

// Estado del programador y sus ciclos automáticos.
const estadoProgramador = ref<EstadoProgramador | null>(null)

// Estados de carga y ejecución.
const cargando = ref(false)
const guardando = ref(false)
const ejecutando = ref(false)
const mostrandoFormulario = ref(false)

// Mensajes visibles para el usuario.
const mensajeExito = ref('')
const mensajeError = ref('')
const resultadoEjecucion = ref<ResultadoEjecucion | null>(null)

// Texto de búsqueda y filtro por resultado.
const busqueda = ref('')
const filtroResultado = ref('Todos')

// Identificadores seleccionados para ejecutar un respaldo completo.
const equipoEjecucion = ref('')
const servidorEjecucion = ref('')

// Datos iniciales del formulario para respaldos externos.
const formulario = ref<RespaldoFormulario>({
  equipo_id: '',
  servidor_id: '',
  tipo_respaldo: 'Externo',
  tamanio_mb: '',
  resultado: 'Exitoso',
  dispositivo_externo: '',
  ruta_destino: '',
  detalles_error: '',
})

// Identificador del temporizador que actualiza el estado automático.
let temporizadorEstado: ReturnType<typeof setInterval> | null = null


// ============================================================
// CARGA DE INFORMACIÓN
// ============================================================

// Consulta los respaldos, equipos, servidores y estado automático.
async function cargarInformacion() {
  cargando.value = true
  mensajeError.value = ''

  try {
    const [
      datosRespaldos,
      datosEquipos,
      datosServidores,
      datosEstado,
    ] = await Promise.all([
      obtenerDatos<Respaldo[]>('/api/respaldos/'),
      obtenerDatos<Equipo[]>('/api/equipos/'),
      obtenerDatos<Servidor[]>('/api/servidores/'),
      obtenerDatos<EstadoProgramador>('/api/respaldos/estado'),
    ])

    respaldos.value = datosRespaldos
    equipos.value = datosEquipos
    servidores.value = datosServidores
    estadoProgramador.value = datosEstado

    // Seleccionamos el primer equipo disponible solo si todavía
    // no existe una selección válida para la ejecución manual.
    // Seleccionamos el primer equipo disponible, si existe.
const primerEquipo = equipos.value[0]

if (!equipoEjecucion.value && primerEquipo) {
  equipoEjecucion.value = String(primerEquipo.id)
}

    // El servidor es opcional; se deja sin selección inicialmente.
    // El usuario puede elegirlo cuando corresponda.
  } catch (error) {
    mensajeError.value =
      error instanceof Error
        ? error.message
        : 'No se pudo cargar la información de respaldos.'
  } finally {
    cargando.value = false
  }
}

// Actualiza únicamente el estado del programador.
// Esta consulta se ejecuta periódicamente y no recarga el historial.
async function cargarEstadoProgramador() {
  try {
    estadoProgramador.value = await obtenerDatos<EstadoProgramador>(
      '/api/respaldos/estado',
    )
  } catch (error) {
    // No sustituimos el estado anterior por datos inventados.
    // El error se conserva en la consola para facilitar el diagnóstico.
    console.error('No se pudo actualizar el estado del programador:', error)
  }
}


// ============================================================
// INDICADORES Y DATOS CALCULADOS
// ============================================================

// Total de respaldos registrados.
const totalRespaldos = computed(() => respaldos.value.length)

// Cantidad de respaldos exitosos.
const respaldosExitosos = computed(() =>
  respaldos.value.filter(
    (respaldo) => respaldo.resultado?.toLowerCase() === 'exitoso',
  ).length,
)

// Cantidad de respaldos fallidos.
const respaldosFallidos = computed(() =>
  respaldos.value.filter(
    (respaldo) => respaldo.resultado?.toLowerCase() === 'fallido',
  ).length,
)

// Respaldo más reciente, sin modificar el orden original de la lista.
const ultimoRespaldo = computed(() => {
  if (respaldos.value.length === 0) return null

  return [...respaldos.value].sort(
    (a, b) =>
      new Date(b.fecha_hora).getTime() -
      new Date(a.fecha_hora).getTime(),
  )[0]
})

// Filtramos el historial por equipo, servidor, tipo, destino y resultado.
const respaldosFiltrados = computed(() => {
  return respaldos.value
    .filter((respaldo) => {
      const equipo = obtenerNombreEquipo(respaldo.equipo_id)
      const servidor = obtenerNombreServidor(respaldo.servidor_id)
      const texto = busqueda.value.toLowerCase()

      const coincideBusqueda =
        equipo.toLowerCase().includes(texto) ||
        servidor.toLowerCase().includes(texto) ||
        (respaldo.tipo_respaldo ?? '').toLowerCase().includes(texto) ||
        (respaldo.dispositivo_externo ?? '').toLowerCase().includes(texto) ||
        (respaldo.ruta_destino ?? '').toLowerCase().includes(texto)

      const coincideResultado =
        filtroResultado.value === 'Todos' ||
        respaldo.resultado?.toLowerCase() === filtroResultado.value.toLowerCase()

      return coincideBusqueda && coincideResultado
    })
    .sort(
      (a, b) =>
        new Date(b.fecha_hora).getTime() -
        new Date(a.fecha_hora).getTime(),
    )
})

// Texto legible del estado del ciclo automático.
const textoEstadoCiclo = computed(() => {
  const estado = estadoProgramador.value?.ultimo_ciclo?.estado

  if (!estado) return 'Sin ciclos registrados'
  if (estado === 'En_proceso') return 'En proceso'
  if (estado === 'Pendiente') return 'Pendiente'
  if (estado === 'Exitoso') return 'Exitoso'
  if (estado === 'Agotado') return 'Intentos agotados'

  return estado
})

// Clase visual correspondiente al estado del ciclo.
const claseEstadoCiclo = computed(() => {
  const estado = estadoProgramador.value?.ultimo_ciclo?.estado

  if (estado === 'Exitoso') return 'status-success'
  if (estado === 'Agotado') return 'status-error'
  if (estado === 'En_proceso') return 'status-running'
  if (estado === 'Pendiente') return 'status-pending'

  return 'status-unknown'
})


// ============================================================
// FUNCIONES AUXILIARES
// ============================================================

// Buscamos el nombre del equipo a partir de su identificador.
function obtenerNombreEquipo(id: number): string {
  const equipo = equipos.value.find((item) => item.id === id)

  return equipo?.nombre ?? equipo?.nombre_equipo ?? `Equipo ${id}`
}

// Buscamos el nombre del servidor a partir de su identificador.
function obtenerNombreServidor(id: number | null): string {
  if (id === null) return 'No especificado'

  const servidor = servidores.value.find((item) => item.id === id)

  return servidor?.nombre ?? servidor?.nombre_host ?? `Servidor ${id}`
}

// Damos formato legible a una fecha.
function formatearFecha(fecha: string | null | undefined): string {
  if (!fecha) return 'No disponible'

  const valor = new Date(fecha)

  if (Number.isNaN(valor.getTime())) return fecha

  return valor.toLocaleString('es-MX', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

// Formatea tamaños de archivo para el historial y los resultados.
function formatearTamano(tamano: number | null | undefined): string {
  if (tamano === null || tamano === undefined) return 'No especificado'

  return `${Number(tamano).toFixed(2)} MB`
}


// ============================================================
// EJECUCIÓN MANUAL DEL RESPALDO COMPLETO
// ============================================================

// Ejecuta PostgreSQL y el ZIP mediante el endpoint del backend.
// El backend registra automáticamente los dos resultados.
async function ejecutarRespaldoCompleto() {
  mensajeError.value = ''
  mensajeExito.value = ''
  resultadoEjecucion.value = null

  if (!equipoEjecucion.value) {
    mensajeError.value = 'Debes seleccionar el equipo para realizar el respaldo.'
    return
  }

  ejecutando.value = true

  try {
    // El endpoint recibe los identificadores como parámetros de consulta,
    // por eso utilizamos enviarDatosConParametros y no enviarDatos.
    const resultado = await enviarDatosConParametros<ResultadoEjecucion>(
      '/api/respaldos/ejecutar',
      {
        equipo_id: Number(equipoEjecucion.value),
        servidor_id: servidorEjecucion.value
          ? Number(servidorEjecucion.value)
          : null,
      },
    )

    resultadoEjecucion.value = resultado

    if (resultado.exitoso_completo) {
      mensajeExito.value =
        'El respaldo completo terminó correctamente. PostgreSQL y los archivos ZIP fueron registrados.'
    } else {
      mensajeError.value =
        'El respaldo terminó parcialmente o presentó errores. Revisa los resultados individuales.'
    }

    // Actualizamos historial e indicadores después de la operación.
    await cargarInformacion()
  } catch (error) {
    mensajeError.value =
      error instanceof Error
        ? error.message
        : 'No se pudo ejecutar el respaldo completo.'
  } finally {
    ejecutando.value = false
  }
}


// ============================================================
// REGISTRO DE RESPALDOS EXTERNOS
// ============================================================

// Restablecemos el formulario antes de abrirlo.
function limpiarFormulario() {
  formulario.value = {
    equipo_id: '',
    servidor_id: '',
    tipo_respaldo: 'Externo',
    tamanio_mb: '',
    resultado: 'Exitoso',
    dispositivo_externo: '',
    ruta_destino: '',
    detalles_error: '',
  }
}

// Abrimos el formulario de registro externo.
function abrirFormulario() {
  limpiarFormulario()
  mensajeError.value = ''
  mensajeExito.value = ''
  resultadoEjecucion.value = null
  mostrandoFormulario.value = true
}

// Cerramos el formulario.
function cerrarFormulario() {
  mostrandoFormulario.value = false
  limpiarFormulario()
}

// Enviamos al backend los datos de un respaldo realizado fuera del sistema.
async function guardarRespaldoExterno() {
  mensajeError.value = ''
  mensajeExito.value = ''

  if (!formulario.value.equipo_id) {
    mensajeError.value = 'Debes seleccionar un equipo.'
    return
  }

  if (
    !formulario.value.dispositivo_externo.trim() &&
    !formulario.value.ruta_destino.trim()
  ) {
    mensajeError.value =
      'Indica el dispositivo externo o la ruta donde se guardó el respaldo.'
    return
  }

  if (
    formulario.value.resultado === 'Fallido' &&
    !formulario.value.detalles_error.trim()
  ) {
    mensajeError.value =
      'Debes indicar los detalles del error del respaldo.'
    return
  }

  // Convertimos los valores del formulario al formato esperado por FastAPI.
  const datos = {
    equipo_id: Number(formulario.value.equipo_id),
    servidor_id: formulario.value.servidor_id
      ? Number(formulario.value.servidor_id)
      : null,
    tipo_respaldo: 'Externo',
    tamanio_mb: String(formulario.value.tamanio_mb ?? '').trim() !== ''
      ? Number(formulario.value.tamanio_mb)
      : null,
    resultado: formulario.value.resultado,
    dispositivo_externo: formulario.value.dispositivo_externo.trim() || null,
    ruta_destino: formulario.value.ruta_destino.trim() || null,
    detalles_error: formulario.value.detalles_error.trim() || null,
  }

  // Validamos el tamaño antes de enviar los datos.
  if (
    datos.tamanio_mb !== null &&
    (!Number.isFinite(datos.tamanio_mb) || datos.tamanio_mb < 0)
  ) {
    mensajeError.value =
      'El tamaño debe ser un número válido igual o mayor a cero.'
    return
  }

  guardando.value = true

  try {
    await enviarDatos<typeof datos, Respaldo>(
      '/api/respaldos/',
      datos,
    )

    mensajeExito.value = 'El respaldo externo se registró correctamente.'

    // Actualizamos el historial para mostrar el nuevo registro.
    await cargarInformacion()
    cerrarFormulario()
  } catch (error) {
    mensajeError.value =
      error instanceof Error
        ? error.message
        : 'No se pudo registrar el respaldo externo.'
  } finally {
    guardando.value = false
  }
}


// ============================================================
// INICIO Y LIMPIEZA DE LA VISTA
// ============================================================

// Cargamos la información al entrar y actualizamos el estado automático
// cada 30 segundos mientras la vista permanezca abierta.
onMounted(() => {
  cargarInformacion()

  temporizadorEstado = setInterval(() => {
    cargarEstadoProgramador()
  }, 30000)
})

// Evitamos dejar un temporizador activo al salir de la vista.
onUnmounted(() => {
  if (temporizadorEstado !== null) {
    clearInterval(temporizadorEstado)
    temporizadorEstado = null
  }
})

</script>


<template>
  <div class="respaldos">

    <!-- Encabezado del módulo -->
    <div class="page-header">
      <div>
        <h1>Respaldos</h1>
        <p>Administración, ejecución y consulta de operaciones de respaldo.</p>
      </div>

      <div class="header-actions">
        <button
          class="btn-refresh"
          :disabled="cargando"
          @click="cargarInformacion"
        >
          ↻ {{ cargando ? 'Actualizando...' : 'Actualizar' }}
        </button>

        <button class="btn-secondary" @click="abrirFormulario">
          + Registrar respaldo externo
        </button>
      </div>
    </div>


    <!-- Estado de la programación automática -->
    <section class="scheduler-card">
      <div class="section-header">
        <div>
          <h2>Programación automática</h2>
          <p>Estado del servicio y del último ciclo almacenado en el sistema.</p>
        </div>

        <span
          class="status-badge"
          :class="estadoProgramador?.programador_activo ? 'status-success' : 'status-error'"
        >
          {{
            estadoProgramador?.programador_activo
              ? 'Programador activo'
              : 'Programador inactivo'
          }}
        </span>
      </div>

      <div class="scheduler-grid">
        <article class="scheduler-item">
          <span>Horario diario</span>
          <strong>{{ estadoProgramador?.hora_programada ?? 'No disponible' }}</strong>
        </article>

        <article class="scheduler-item">
          <span>Intentos máximos</span>
          <strong>{{ estadoProgramador?.intentos_maximos ?? '—' }}</strong>
        </article>

        <article class="scheduler-item">
          <span>Intervalo de reintento</span>
          <strong>
            {{
              estadoProgramador
                ? `${estadoProgramador.intervalo_reintento_minutos} minutos`
                : '—'
            }}
          </strong>
        </article>

        <article class="scheduler-item">
          <span>Estado del último ciclo</span>
          <strong>
            <span
              class="status-badge"
              :class="claseEstadoCiclo"
            >
              {{ textoEstadoCiclo }}
            </span>
          </strong>
        </article>
      </div>

      <div v-if="estadoProgramador?.ultimo_ciclo" class="cycle-details">
        <div>
          <span>Fecha del ciclo</span>
          <strong>{{ estadoProgramador.ultimo_ciclo.fecha_ciclo }}</strong>
        </div>

        <div>
          <span>Intentos realizados</span>
          <strong>
            {{ estadoProgramador.ultimo_ciclo.intentos_realizados }}
            / {{ estadoProgramador.intentos_maximos }}
          </strong>
        </div>

        <div>
          <span>Inicio del último intento</span>
          <strong>{{ formatearFecha(estadoProgramador.ultimo_ciclo.fecha_inicio) }}</strong>
        </div>

        <div>
          <span>Fin del último intento</span>
          <strong>{{ formatearFecha(estadoProgramador.ultimo_ciclo.fecha_fin) }}</strong>
        </div>

        <div>
          <span>Próxima ejecución o reintento</span>
          <strong>
            {{ formatearFecha(estadoProgramador.ultimo_ciclo.proxima_ejecucion) }}
          </strong>
        </div>

        <div>
          <span>Última actualización</span>
          <strong>
            {{ formatearFecha(estadoProgramador.ultimo_ciclo.actualizado_en) }}
          </strong>
        </div>

        <div
          v-if="estadoProgramador.ultimo_ciclo.ultimo_error"
          class="cycle-error"
        >
          <span>Último error</span>
          <strong>{{ estadoProgramador.ultimo_ciclo.ultimo_error }}</strong>
        </div>
      </div>

      <p v-else class="empty-cycle">
        Todavía no existe un ciclo automático registrado.
      </p>

      <p class="scheduler-note">
        El estado del programador se actualiza automáticamente cada 30 segundos.
      </p>
    </section>


    <!-- Panel para ejecutar un respaldo completo -->
    <section class="execution-card">
      <div class="section-header">
        <div>
          <h2>Ejecutar respaldo completo</h2>
          <p>Genera un respaldo de PostgreSQL y otro de los archivos de la aplicación.</p>
        </div>
      </div>

      <div class="execution-form">
        <div class="form-group">
          <label for="equipo-ejecucion">Equipo *</label>
          <select
            id="equipo-ejecucion"
            v-model="equipoEjecucion"
            :disabled="ejecutando"
            required
          >
            <option value="" disabled>Selecciona un equipo</option>
            <option
              v-for="equipo in equipos"
              :key="equipo.id"
              :value="String(equipo.id)"
            >
              {{ equipo.nombre ?? equipo.nombre_equipo ?? `Equipo ${equipo.id}` }}
            </option>
          </select>
        </div>

        <div class="form-group">
          <label for="servidor-ejecucion">Servidor (opcional)</label>
          <select
            id="servidor-ejecucion"
            v-model="servidorEjecucion"
            :disabled="ejecutando"
          >
            <option value="">No especificado</option>
            <option
              v-for="servidor in servidores"
              :key="servidor.id"
              :value="String(servidor.id)"
            >
              {{ servidor.nombre ?? servidor.nombre_host ?? `Servidor ${servidor.id}` }}
            </option>
          </select>
        </div>

        <button
          class="btn-execute"
          :disabled="ejecutando || cargando || equipos.length === 0"
          @click="ejecutarRespaldoCompleto"
        >
          {{ ejecutando ? 'Ejecutando respaldos...' : '▶ Ejecutar respaldo completo' }}
        </button>
      </div>

      <p class="execution-note">
        Esta operación puede tardar algunos minutos. No cierres la aplicación mientras se ejecuta.
        El sistema registrará automáticamente los resultados de PostgreSQL y del ZIP.
      </p>

      <!-- Resultado individual de la última ejecución manual -->
      <div v-if="resultadoEjecucion" class="execution-results">
        <h3>Resultado de la ejecución</h3>

        <div class="result-row">
          <div>
            <strong>PostgreSQL</strong>
            <span>
              {{
                resultadoEjecucion.resultado ??
                'Resultado no especificado'
              }}
            </span>
            <small v-if="resultadoEjecucion.ruta_destino">
              {{ resultadoEjecucion.ruta_destino }}
            </small>
            <small v-if="resultadoEjecucion.detalles_error" class="error-text">
              {{ resultadoEjecucion.detalles_error }}
            </small>
          </div>

          <span
            class="status-badge"
            :class="resultadoEjecucion.resultado?.toLowerCase() === 'exitoso' ? 'status-success' : 'status-error'"
          >
            {{ resultadoEjecucion.resultado ?? 'Sin resultado' }}
          </span>
        </div>

        <div class="result-row">
          <div>
            <strong>Archivos ZIP</strong>
            <span>
              {{
                resultadoEjecucion.respaldo_archivos?.resultado ??
                'Resultado no especificado'
              }}
            </span>
            <small v-if="resultadoEjecucion.respaldo_archivos?.ruta_destino">
              {{ resultadoEjecucion.respaldo_archivos.ruta_destino }}
            </small>
            <small
              v-if="resultadoEjecucion.respaldo_archivos?.detalles_error"
              class="error-text"
            >
              {{ resultadoEjecucion.respaldo_archivos.detalles_error }}
            </small>
          </div>

          <span
            class="status-badge"
            :class="resultadoEjecucion.respaldo_archivos?.resultado?.toLowerCase() === 'exitoso' ? 'status-success' : 'status-error'"
          >
            {{ resultadoEjecucion.respaldo_archivos?.resultado ?? 'Sin resultado' }}
          </span>
        </div>

        <p class="execution-summary">
          {{
            resultadoEjecucion.exitoso_completo
              ? 'Los dos respaldos finalizaron correctamente.'
              : 'La operación no se completó totalmente. Revisa los resultados y detalles anteriores.'
          }}
        </p>
      </div>
    </section>


    <!-- Formulario para registrar un respaldo externo -->
    <section v-if="mostrandoFormulario" class="form-card">
      <div class="section-header">
        <div>
          <h2>Registrar respaldo externo</h2>
          <p>Documenta un respaldo realizado fuera de la ejecución automática de esta aplicación.</p>
        </div>

        <button class="btn-close" @click="cerrarFormulario">
          ✕
        </button>
      </div>

      <form @submit.prevent="guardarRespaldoExterno">
        <div class="form-grid">

          <div class="form-group">
            <label for="equipo-externo">Equipo *</label>
            <select
              id="equipo-externo"
              v-model="formulario.equipo_id"
              required
            >
              <option value="" disabled>Selecciona un equipo</option>
              <option
                v-for="equipo in equipos"
                :key="equipo.id"
                :value="String(equipo.id)"
              >
                {{ equipo.nombre ?? equipo.nombre_equipo ?? `Equipo ${equipo.id}` }}
              </option>
            </select>
          </div>

          <div class="form-group">
            <label for="servidor-externo">Servidor</label>
            <select id="servidor-externo" v-model="formulario.servidor_id">
              <option value="">No especificado</option>
              <option
                v-for="servidor in servidores"
                :key="servidor.id"
                :value="String(servidor.id)"
              >
                {{ servidor.nombre ?? servidor.nombre_host ?? `Servidor ${servidor.id}` }}
              </option>
            </select>
          </div>

          <div class="form-group">
            <label for="resultado-externo">Resultado *</label>
            <select
              id="resultado-externo"
              v-model="formulario.resultado"
              required
            >
              <option value="Exitoso">Exitoso</option>
              <option value="Fallido">Fallido</option>
            </select>
          </div>

          <div class="form-group">
            <label for="tamano-externo">Tamaño (MB)</label>
            <input
              id="tamano-externo"
              v-model="formulario.tamanio_mb"
              type="number"
              min="0"
              step="0.01"
              placeholder="Ej. 250.50"
            />
          </div>

          <div class="form-group">
            <label for="dispositivo-externo">Dispositivo externo</label>
            <input
              id="dispositivo-externo"
              v-model="formulario.dispositivo_externo"
              type="text"
              maxlength="100"
              placeholder="Ej. Disco externo 1 TB"
            />
          </div>

          <div class="form-group">
            <label for="ruta-externa">Ruta de destino</label>
            <input
              id="ruta-externa"
              v-model="formulario.ruta_destino"
              type="text"
              maxlength="255"
              placeholder="Ej. E:\Respaldos\Servidor01"
            />
          </div>

          <div class="form-group full-width">
            <label for="detalles-externos">Detalles del error u observaciones</label>
            <textarea
              id="detalles-externos"
              v-model="formulario.detalles_error"
              rows="3"
              placeholder="Describe el error o agrega alguna observación..."
            ></textarea>
          </div>
        </div>

        <div v-if="mensajeError" class="message error">
          {{ mensajeError }}
        </div>

        <div class="form-actions">
          <button
            type="button"
            class="btn-secondary"
            @click="cerrarFormulario"
          >
            Cancelar
          </button>

          <button
            type="submit"
            class="btn-primary"
            :disabled="guardando"
          >
            {{ guardando ? 'Guardando...' : 'Guardar registro externo' }}
          </button>
        </div>
      </form>
    </section>


    <!-- Mensajes generales -->
    <div v-if="mensajeExito" class="message success">
      {{ mensajeExito }}
    </div>

    <div v-if="mensajeError && !mostrandoFormulario" class="message error">
      {{ mensajeError }}
    </div>


    <!-- Tarjetas de resumen -->
    <section class="summary-grid">
      <article class="summary-card">
        <span class="summary-icon blue">💾</span>
        <div>
          <p>Total de respaldos</p>
          <h2>{{ totalRespaldos }}</h2>
        </div>
      </article>

      <article class="summary-card">
        <span class="summary-icon green">✓</span>
        <div>
          <p>Respaldos exitosos</p>
          <h2>{{ respaldosExitosos }}</h2>
        </div>
      </article>

      <article class="summary-card">
        <span class="summary-icon red">✕</span>
        <div>
          <p>Respaldos fallidos</p>
          <h2>{{ respaldosFallidos }}</h2>
        </div>
      </article>

      <article class="summary-card">
        <span class="summary-icon purple">🕒</span>
        <div>
          <p>Último respaldo</p>
          <h2 class="last-backup">
            {{
              ultimoRespaldo
                ? formatearFecha(ultimoRespaldo.fecha_hora)
                : 'Sin registros'
            }}
          </h2>
        </div>
      </article>
    </section>


    <!-- Historial unificado de respaldos -->
    <section class="table-card">
      <div class="section-header">
        <div>
          <h2>Historial de respaldos</h2>
          <p>Consulta los respaldos automáticos, ejecutados manualmente y externos.</p>
        </div>
      </div>

      <!-- Buscador y filtros -->
      <div class="filters">
        <input
          v-model="busqueda"
          type="text"
          placeholder="Buscar por equipo, servidor, tipo o destino..."
          class="search-input"
        />

        <select v-model="filtroResultado" class="filter-select">
          <option value="Todos">Todos los resultados</option>
          <option value="Exitoso">Exitosos</option>
          <option value="Fallido">Fallidos</option>
        </select>
      </div>

      <div class="results-count">
        Mostrando {{ respaldosFiltrados.length }} de {{ totalRespaldos }} registros
      </div>

      <div class="table-container">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Equipo</th>
              <th>Servidor</th>
              <th>Fecha y hora</th>
              <th>Tipo</th>
              <th>Tamaño</th>
              <th>Resultado</th>
              <th>Destino</th>
            </tr>
          </thead>

          <tbody>
            <tr v-if="cargando">
              <td colspan="8" class="empty-state">
                Cargando respaldos...
              </td>
            </tr>

            <tr v-else-if="respaldosFiltrados.length === 0">
              <td colspan="8" class="empty-state">
                No se encontraron respaldos registrados.
              </td>
            </tr>

            <tr
              v-for="respaldo in respaldosFiltrados"
              :key="respaldo.id"
            >
              <td>#{{ respaldo.id }}</td>
              <td>{{ obtenerNombreEquipo(respaldo.equipo_id) }}</td>
              <td>{{ obtenerNombreServidor(respaldo.servidor_id) }}</td>
              <td>{{ formatearFecha(respaldo.fecha_hora) }}</td>
              <td>{{ respaldo.tipo_respaldo || 'No especificado' }}</td>
              <td>{{ formatearTamano(respaldo.tamanio_mb) }}</td>
              <td>
                <span
                  class="status-badge"
                  :class="respaldo.resultado?.toLowerCase() === 'exitoso'
                    ? 'status-success'
                    : respaldo.resultado?.toLowerCase() === 'fallido'
                      ? 'status-error'
                      : 'status-unknown'"
                >
                  {{ respaldo.resultado || 'Sin resultado' }}
                </span>
              </td>
              <td>
                {{ respaldo.dispositivo_externo || respaldo.ruta_destino || 'No especificado' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

  </div>
</template>


<style scoped>

/* Contenedor principal de la vista. */
.respaldos {
  padding: 24px;
  color: #1f2937;
}

/* Encabezado y botones principales. */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 25px;
}

.page-header h1 {
  margin: 0 0 6px;
  font-size: 25px;
}

.page-header p,
.section-header p {
  margin: 0;
  color: #64748b;
  font-size: 13px;
}

.header-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

/* Estilos generales de botones. */
button {
  border: none;
  border-radius: 7px;
  padding: 10px 15px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
}

button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-primary,
.btn-execute {
  background-color: #2563eb;
  color: white;
}

.btn-primary:hover,
.btn-execute:hover {
  background-color: #1d4ed8;
}

.btn-refresh,
.btn-secondary {
  background-color: #e2e8f0;
  color: #334155;
}

.btn-refresh:hover,
.btn-secondary:hover {
  background-color: #cbd5e1;
}

.btn-close {
  background: transparent;
  color: #64748b;
  font-size: 18px;
  padding: 5px 10px;
}

/* Paneles de programación y ejecución. */
.scheduler-card,
.execution-card,
.form-card,
.table-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 22px;
  margin-bottom: 24px;
  box-shadow: 0 2px 5px rgba(15, 23, 42, 0.04);
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.section-header h2 {
  margin: 0 0 6px;
  font-size: 17px;
}

/* Datos de la programación automática. */
.scheduler-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.scheduler-item,
.cycle-details > div {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding: 14px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
}

.scheduler-item > span,
.cycle-details > div > span {
  color: #64748b;
  font-size: 11px;
}

.scheduler-item strong,
.cycle-details strong {
  font-size: 13px;
  overflow-wrap: anywhere;
}

.cycle-details {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 14px;
}

.cycle-error {
  grid-column: 1 / -1;
  background: #fff1f2 !important;
  border-color: #fecdd3 !important;
}

.cycle-error strong,
.error-text {
  color: #b91c1c;
}

.empty-cycle,
.scheduler-note,
.execution-note {
  color: #64748b;
  font-size: 12px;
  line-height: 1.6;
}

.empty-cycle {
  margin: 15px 0 0;
}

.scheduler-note {
  margin: 15px 0 0;
}

/* Formulario para ejecutar los dos respaldos. */
.execution-form {
  display: grid;
  grid-template-columns: minmax(180px, 1fr) minmax(180px, 1fr) auto;
  align-items: end;
  gap: 14px;
}

.execution-note {
  margin: 14px 0 0;
}

.execution-results {
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px solid #e2e8f0;
}

.execution-results h3 {
  margin: 0 0 12px;
  font-size: 15px;
}

.result-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 15px;
  padding: 13px 0;
  border-bottom: 1px solid #e2e8f0;
}

.result-row > div {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.result-row strong {
  font-size: 13px;
}

.result-row span,
.result-row small {
  color: #64748b;
  font-size: 12px;
  overflow-wrap: anywhere;
}

.result-row .error-text {
  color: #b91c1c;
}

.execution-summary {
  margin: 14px 0 0;
  font-size: 13px;
  font-weight: 600;
}

/* Tarjetas de resumen. */
.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 24px;
}

.summary-card {
  display: flex;
  align-items: center;
  gap: 15px;
  background: white;
  padding: 20px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  box-shadow: 0 2px 5px rgba(15, 23, 42, 0.04);
  min-width: 0;
}

.summary-icon {
  width: 42px;
  height: 42px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  font-size: 20px;
  flex-shrink: 0;
}

.summary-icon.blue {
  background: #dbeafe;
  color: #2563eb;
}

.summary-icon.green {
  background: #dcfce7;
  color: #16a34a;
}

.summary-icon.red {
  background: #fee2e2;
  color: #dc2626;
}

.summary-icon.purple {
  background: #ede9fe;
  color: #7c3aed;
}

.summary-card p {
  margin: 0 0 7px;
  color: #64748b;
  font-size: 12px;
}

.summary-card h2 {
  margin: 0;
  font-size: 23px;
}

.summary-card .last-backup {
  font-size: 12px;
  line-height: 1.5;
}

/* Formulario y tabla. */
.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 17px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}

.form-group label {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
}

.form-group input,
.form-group select,
.form-group textarea,
.search-input,
.filter-select {
  width: 100%;
  box-sizing: border-box;
  padding: 10px 12px;
  border: 1px solid #cbd5e1;
  border-radius: 7px;
  background: white;
  color: #1f2937;
  font-family: inherit;
  font-size: 13px;
  outline: none;
}

.form-group input:focus,
.form-group select:focus,
.form-group textarea:focus,
.search-input:focus,
.filter-select:focus {
  border-color: #2563eb;
}

.form-group textarea {
  resize: vertical;
}

.full-width {
  grid-column: 1 / -1;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 20px;
}

/* Mensajes de confirmación y error. */
.message {
  padding: 12px 15px;
  border-radius: 7px;
  margin-bottom: 18px;
  font-size: 13px;
}

.success {
  background: #dcfce7;
  color: #166534;
}

.error {
  background: #fee2e2;
  color: #991b1b;
}

/* Buscador y filtros del historial. */
.filters {
  display: grid;
  grid-template-columns: 1fr 220px;
  gap: 12px;
  margin-bottom: 15px;
}

.results-count {
  color: #64748b;
  font-size: 12px;
  margin-bottom: 12px;
}

/* Tabla de respaldos. */
.table-container {
  width: 100%;
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  min-width: 950px;
}

th {
  background: #f8fafc;
  color: #475569;
  font-size: 11px;
  font-weight: 700;
  text-align: left;
  padding: 13px 12px;
  white-space: nowrap;
}

td {
  padding: 13px 12px;
  border-bottom: 1px solid #e2e8f0;
  font-size: 12px;
  color: #334155;
}

tbody tr:hover {
  background: #f8fafc;
}

.empty-state {
  text-align: center;
  color: #64748b;
  padding: 30px;
}

/* Indicadores de resultado y estado. */
.status-badge {
  display: inline-block;
  padding: 5px 9px;
  border-radius: 20px;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}

.status-success {
  background: #dcfce7;
  color: #166534;
}

.status-error {
  background: #fee2e2;
  color: #991b1b;
}

.status-running {
  background: #dbeafe;
  color: #1d4ed8;
}

.status-pending {
  background: #fef3c7;
  color: #92400e;
}

.status-unknown {
  background: #e2e8f0;
  color: #475569;
}

/* Adaptación a pantallas medianas. */
@media (max-width: 1000px) {
  .summary-grid,
  .scheduler-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .execution-form {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .btn-execute {
    grid-column: 1 / -1;
  }
}

/* Adaptación a celulares. */
@media (max-width: 700px) {
  .respaldos {
    padding: 15px;
  }

  .page-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .header-actions {
    width: 100%;
  }

  .header-actions button {
    flex: 1;
  }

  .summary-grid,
  .scheduler-grid,
  .cycle-details,
  .form-grid,
  .filters,
  .execution-form {
    grid-template-columns: 1fr;
  }

  .full-width,
  .btn-execute {
    grid-column: auto;
  }

  .result-row {
    flex-direction: column;
  }
}

</style>
