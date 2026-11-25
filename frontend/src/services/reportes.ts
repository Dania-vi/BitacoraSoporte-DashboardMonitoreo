
// Importamos la función existente para consultar información del backend.
import { obtenerDatos } from './api'

// Define la estructura de la respuesta de equipos con más fallas.
export interface EquipoConMasFallas {
  equipo_id: number
  nombre_equipo: string
  total_fallas: number
}

// Define la estructura de la respuesta de técnicos con más servicios.
export interface TecnicoConMasServicios {
  tecnico_id: number
  nombre_tecnico: string
  total_servicios: number
}

// Define la respuesta del tiempo promedio de reparación.
export interface TiempoPromedio {
  tiempo_promedio_minutos: number
  total_registros_utilizados: number
}

// Define cada grupo de alertas por nivel.
export interface AlertaPorNivel {
  nivel: string
  total: number
}

// Define cada grupo de alertas por tipo.
export interface AlertaPorTipo {
  tipo: string
  total: number
}

// Define las estadísticas generales de incidencias.
export interface EstadisticasIncidencias {
  total_alertas: number
  por_nivel: AlertaPorNivel[]
  por_tipo: AlertaPorTipo[]
  correos_enviados: number
  correos_pendientes: number
}

// Define los datos individuales de cada servidor.
export interface ServidorReporte {
  id: number
  nombre_host: string
  direccion_ip: string
  sistema_operativo: string
  estado_actual: string
  ultima_conexion: string | null
}

// Define la cantidad de servidores agrupados por estado.
export interface ServidorPorEstado {
  estado: string
  total: number
}

// Define las estadísticas generales de servidores.
export interface EstadisticasServidores {
  total_servidores: number
  por_estado: ServidorPorEstado[]
  servidores: ServidorReporte[]
}

// Define los respaldos agrupados por resultado.
export interface RespaldoPorResultado {
  resultado: string
  total: number
}

// Define los respaldos agrupados por servidor.
export interface RespaldoPorServidor {
  servidor_id: number
  nombre_servidor: string
  total_respaldos: number
}

// Define las estadísticas generales de respaldos.
export interface EstadisticasRespaldos {
  total_respaldos: number
  respaldos_exitosos: number
  respaldos_fallidos: number
  porcentaje_exito: number
  tamanio_total_mb: number
  por_resultado: RespaldoPorResultado[]
  por_servidor: RespaldoPorServidor[]
}

// Consulta los equipos que presentan más fallas.
export function obtenerEquiposConMasFallas() {
  return obtenerDatos<EquipoConMasFallas[]>(
    '/api/estadisticas/equipos-con-mas-fallas',
  )
}

// Consulta los técnicos con más servicios realizados.
export function obtenerTecnicosConMasServicios() {
  return obtenerDatos<TecnicoConMasServicios[]>(
    '/api/estadisticas/tecnicos-con-mas-servicios',
  )
}

// Consulta el tiempo promedio de reparación.
export function obtenerTiempoPromedio() {
  return obtenerDatos<TiempoPromedio>(
    '/api/estadisticas/tiempo-promedio-reparacion',
  )
}

// Consulta las estadísticas de incidencias.
export function obtenerEstadisticasIncidencias() {
  return obtenerDatos<EstadisticasIncidencias>(
    '/api/estadisticas/incidencias',
  )
}

// Consulta las estadísticas y el estado de los servidores.
export function obtenerEstadisticasServidores() {
  return obtenerDatos<EstadisticasServidores>(
    '/api/estadisticas/servidores',
  )
}

// Consulta las estadísticas de respaldos.
export function obtenerEstadisticasRespaldos() {
  return obtenerDatos<EstadisticasRespaldos>(
    '/api/estadisticas/respaldos',
  )
}

// Descarga un reporte CSV o PDF generado por el backend.
export async function descargarReporte(
  formato: 'csv' | 'pdf',
): Promise<void> {
  // Construimos la dirección del endpoint según el formato solicitado.
  const endpoint = `/api/estadisticas/exportar/mantenimientos-${formato}`

  // Solicitamos el archivo al backend.
  // Solicitamos el archivo al backend utilizando el servidor actual.
  const respuesta = await fetch(endpoint)

  // Si ocurre un error, detenemos la descarga.
  if (!respuesta.ok) {
    throw new Error(`No se pudo descargar el reporte ${formato.toUpperCase()}.`)
  }

  // Convertimos la respuesta en un archivo descargable.
  const archivo = await respuesta.blob()

  // Creamos una dirección temporal para el archivo.
  const url = window.URL.createObjectURL(archivo)

  // Creamos un enlace temporal para iniciar la descarga.
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = `reporte_mantenimientos.${formato}`

  // Ejecutamos la descarga.
  document.body.appendChild(enlace)
  enlace.click()

  // Liberamos los recursos utilizados.
  enlace.remove()
  window.URL.revokeObjectURL(url)
}
