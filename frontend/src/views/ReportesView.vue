
<script setup lang="ts">
// Importamos las herramientas reactivas de Vue.
import { onMounted, ref } from 'vue'

// Importamos el componente que representa las estadísticas mediante gráficas.
import ReportesGraficas from '../components/dashboard/ReportesGraficas.vue'

// Importamos los tipos y funciones del servicio de reportería.
import {
  obtenerEquiposConMasFallas,
  obtenerTecnicosConMasServicios,
  obtenerTiempoPromedio,
  obtenerEstadisticasIncidencias,
  obtenerEstadisticasServidores,
  obtenerEstadisticasRespaldos,
  descargarReporte,
  type EquipoConMasFallas,
  type TecnicoConMasServicios,
  type TiempoPromedio,
  type EstadisticasIncidencias,
  type EstadisticasServidores,
  type EstadisticasRespaldos,
} from '../services/reportes'

// Guardamos las estadísticas recibidas del backend.
const equipos = ref<EquipoConMasFallas[]>([])
const tecnicos = ref<TecnicoConMasServicios[]>([])
const tiempoPromedio = ref<TiempoPromedio | null>(null)
const incidencias = ref<EstadisticasIncidencias | null>(null)
const servidores = ref<EstadisticasServidores | null>(null)
const respaldos = ref<EstadisticasRespaldos | null>(null)

// Controlamos el estado de carga y los posibles errores.
const cargando = ref(true)
const error = ref('')
const descargando = ref('')

// Consulta todas las estadísticas disponibles.
async function cargarReportes() {
  cargando.value = true
  error.value = ''

  try {
    // Ejecutamos las consultas en paralelo para reducir el tiempo de espera.
    const resultados = await Promise.all([
      obtenerEquiposConMasFallas(),
      obtenerTecnicosConMasServicios(),
      obtenerTiempoPromedio(),
      obtenerEstadisticasIncidencias(),
      obtenerEstadisticasServidores(),
      obtenerEstadisticasRespaldos(),
    ])

    // Guardamos cada respuesta en su variable correspondiente.
    equipos.value = resultados[0]
    tecnicos.value = resultados[1]
    tiempoPromedio.value = resultados[2]
    incidencias.value = resultados[3]
    servidores.value = resultados[4]
    respaldos.value = resultados[5]
  } catch (err) {
    // Mostramos un mensaje si alguna consulta falla.
    error.value =
      err instanceof Error
        ? err.message
        : 'No fue posible cargar las estadísticas.'
  } finally {
    cargando.value = false
  }
}

// Descarga el reporte de mantenimientos en el formato seleccionado.
async function descargar(formato: 'csv' | 'pdf') {
  descargando.value = formato
  error.value = ''

  try {
    await descargarReporte(formato)
  } catch (err) {
    error.value =
      err instanceof Error
        ? err.message
        : 'No fue posible descargar el reporte.'
  } finally {
    descargando.value = ''
  }
}

// Cargamos los datos cuando se abre la pantalla.
onMounted(cargarReportes)
</script>

<template>
  <main class="reportes">
    <header class="encabezado">
      <div>
        <h1>Reportes y estadísticas</h1>
        <p>Resumen del rendimiento y actividad del sistema de soporte.</p>
      </div>

      <div class="acciones">
        <button class="boton-secundario" @click="cargarReportes">
          Actualizar
        </button>

        <button
          class="boton-csv"
          :disabled="!!descargando"
          @click="descargar('csv')"
        >
          {{ descargando === 'csv' ? 'Descargando...' : 'Descargar CSV' }}
        </button>

        <button
          class="boton-pdf"
          :disabled="!!descargando"
          @click="descargar('pdf')"
        >
          {{ descargando === 'pdf' ? 'Descargando...' : 'Descargar PDF' }}
        </button>
      </div>
    </header>

    <p v-if="cargando" class="mensaje">
      Cargando estadísticas...
    </p>

    <div v-else-if="error" class="mensaje error">
      {{ error }}
    </div>

    <template v-else>
      <!-- Indicadores principales del sistema. -->
      <section class="tarjetas">
        <article class="tarjeta">
          <span>Total de incidencias</span>
          <strong>{{ incidencias?.total_alertas ?? 0 }}</strong>
          <small>Alertas registradas</small>
        </article>

        <article class="tarjeta">
          <span>Tiempo promedio</span>
          <strong>{{ tiempoPromedio?.tiempo_promedio_minutos ?? 0 }} min</strong>
          <small>
            {{ tiempoPromedio?.total_registros_utilizados ?? 0 }}
            registros utilizados
          </small>
        </article>

        <article class="tarjeta">
          <span>Servidores registrados</span>
          <strong>{{ servidores?.total_servidores ?? 0 }}</strong>
          <small>Equipos monitoreados</small>
        </article>

        <article class="tarjeta">
          <span>Respaldos exitosos</span>
          <strong>{{ respaldos?.porcentaje_exito ?? 0 }}%</strong>
          <small>
            {{ respaldos?.respaldos_exitosos ?? 0 }} exitosos de
            {{ respaldos?.total_respaldos ?? 0 }}
          </small>
        </article>
      </section>

      <!-- Estadísticas de equipos y técnicos. -->
      <section class="seccion-doble">
            <!-- Gráficas dinámicas alimentadas con información del backend. -->
      <ReportesGraficas
        :equipos="equipos"
        :tecnicos="tecnicos"
        :incidencias="incidencias"
        :servidores="servidores"
        :respaldos="respaldos"
      />
        <article class="panel">
          <h2>Equipos con más fallas</h2>

          <p v-if="equipos.length === 0" class="vacio">
            No hay registros disponibles.
          </p>

          <div v-for="equipo in equipos" :key="equipo.equipo_id" class="fila">
            <span>{{ equipo.nombre_equipo }}</span>
            <strong>{{ equipo.total_fallas }}</strong>
          </div>
        </article>

        <article class="panel">
          <h2>Técnicos con más servicios</h2>

          <p v-if="tecnicos.length === 0" class="vacio">
            No hay registros disponibles.
          </p>

          <div v-for="tecnico in tecnicos" :key="tecnico.tecnico_id" class="fila">
            <span>{{ tecnico.nombre_tecnico }}</span>
            <strong>{{ tecnico.total_servicios }}</strong>
          </div>
        </article>
      </section>

      <!-- Resumen de incidencias. -->
      <section class="panel">
        <h2>Estadísticas de incidencias</h2>

        <div class="resumen">
          <div>
            <span>Correos enviados</span>
            <strong>{{ incidencias?.correos_enviados ?? 0 }}</strong>
          </div>

          <div>
            <span>Correos pendientes</span>
            <strong>{{ incidencias?.correos_pendientes ?? 0 }}</strong>
          </div>
        </div>

        <h3>Por nivel</h3>
        <div v-for="nivel in incidencias?.por_nivel ?? []" :key="nivel.nivel" class="fila">
          <span>{{ nivel.nivel }}</span>
          <strong>{{ nivel.total }}</strong>
        </div>

        <h3>Por tipo</h3>
        <div v-for="tipo in incidencias?.por_tipo ?? []" :key="tipo.tipo" class="fila">
          <span>{{ tipo.tipo }}</span>
          <strong>{{ tipo.total }}</strong>
        </div>
      </section>

      <!-- Estado de los servidores registrados. -->
      <section class="panel">
        <h2>Estado de los servidores</h2>

        <div class="resumen">
          <div v-for="estado in servidores?.por_estado ?? []" :key="estado.estado">
            <span>{{ estado.estado }}</span>
            <strong>{{ estado.total }}</strong>
          </div>
        </div>

        <div class="tabla-contenedor">
          <table>
            <thead>
              <tr>
                <th>Servidor</th>
                <th>Dirección IP</th>
                <th>Sistema operativo</th>
                <th>Estado</th>
              </tr>
            </thead>

            <tbody>
              <tr
                v-for="servidor in servidores?.servidores ?? []"
                :key="servidor.id"
              >
                <td>{{ servidor.nombre_host }}</td>
                <td>{{ servidor.direccion_ip }}</td>
                <td>{{ servidor.sistema_operativo }}</td>
                <td>
                  <span
                    class="estado"
                    :class="servidor.estado_actual.toLowerCase() === 'activo' ? 'activo' : 'desconectado'"
                  >
                    {{ servidor.estado_actual }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- Resumen de respaldos. -->
      <section class="panel">
        <h2>Estadísticas de respaldos</h2>

        <div class="tarjetas-respaldo">
          <div>
            <span>Total de respaldos</span>
            <strong>{{ respaldos?.total_respaldos ?? 0 }}</strong>
          </div>

          <div>
            <span>Exitosos</span>
            <strong class="texto-verde">{{ respaldos?.respaldos_exitosos ?? 0 }}</strong>
          </div>

          <div>
            <span>Fallidos</span>
            <strong class="texto-rojo">{{ respaldos?.respaldos_fallidos ?? 0 }}</strong>
          </div>

          <div>
            <span>Tamaño acumulado</span>
            <strong>{{ respaldos?.tamanio_total_mb ?? 0 }} MB</strong>
          </div>
        </div>

        <h3>Respaldos por servidor</h3>

        <div
          v-for="servidor in respaldos?.por_servidor ?? []"
          :key="servidor.servidor_id"
          class="fila"
        >
          <span>{{ servidor.nombre_servidor }}</span>
          <strong>{{ servidor.total_respaldos }}</strong>
        </div>
      </section>
    </template>
  </main>
</template>

<style scoped>
/* Contenedor general de la pantalla de reportes. */
.reportes {
  padding: 28px;
  color: #172033;
}

/* Encabezado y botones de descarga. */
.encabezado {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 18px;
  margin-bottom: 28px;
}

.encabezado h1 {
  margin: 0 0 8px;
  font-size: 25px;
}

.encabezado p {
  margin: 0;
  color: #64748b;
  font-size: 14px;
}

.acciones {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

button {
  border: 0;
  border-radius: 7px;
  padding: 11px 15px;
  color: white;
  cursor: pointer;
  font-weight: 600;
}

button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.boton-secundario {
  background: #64748b;
}

.boton-csv {
  background: #15803d;
}

.boton-pdf {
  background: #2563eb;
}

/* Tarjetas con indicadores principales. */
.tarjetas {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 18px;
  margin-bottom: 22px;
}

.tarjeta,
.panel {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 2px 8px rgb(15 23 42 / 4%);
}

.tarjeta {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tarjeta span,
.tarjetas-respaldo span,
.resumen span {
  color: #64748b;
  font-size: 13px;
}

.tarjeta strong {
  font-size: 27px;
  color: #172033;
}

.tarjeta small {
  color: #94a3b8;
}

/* Organización de paneles en dos columnas. */
.seccion-doble {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-bottom: 22px;
}

.panel {
  margin-bottom: 20px;
}

.panel h2 {
  margin: 0 0 20px;
  font-size: 17px;
}

.panel h3 {
  margin: 22px 0 10px;
  font-size: 14px;
  color: #475569;
}

/* Filas de estadísticas. */
.fila {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 15px;
  padding: 13px 0;
  border-bottom: 1px solid #edf0f5;
  font-size: 13px;
}

.fila:last-child {
  border-bottom: 0;
}

.fila strong {
  color: #2563eb;
}

/* Indicadores de incidencias y respaldos. */
.resumen,
.tarjetas-respaldo {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 15px;
}

.resumen > div,
.tarjetas-respaldo > div {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px;
  border-radius: 8px;
  background: #f8fafc;
}

.resumen strong,
.tarjetas-respaldo strong {
  font-size: 21px;
}

.texto-verde {
  color: #15803d;
}

.texto-rojo {
  color: #dc2626;
}

/* Tabla de servidores. */
.tabla-contenedor {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  margin-top: 15px;
}

th,
td {
  text-align: left;
  padding: 13px 10px;
  border-bottom: 1px solid #e2e8f0;
}

th {
  color: #64748b;
  background: #f8fafc;
}

.estado {
  padding: 5px 9px;
  border-radius: 20px;
  font-size: 11px;
  font-weight: bold;
}

.estado.activo {
  color: #15803d;
  background: #dcfce7;
}

.estado.desconectado {
  color: #b91c1c;
  background: #fee2e2;
}

.mensaje {
  padding: 20px;
  color: #475569;
}

.error {
  color: #b91c1c;
  background: #fee2e2;
  border-radius: 8px;
}

.vacio {
  color: #94a3b8;
  font-size: 13px;
}

@media (max-width: 800px) {
  .seccion-doble {
    grid-template-columns: 1fr;
  }

  .reportes {
    padding: 18px;
  }
}
</style>
