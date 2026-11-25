
<script setup lang="ts">
// Importamos los componentes de gráficas de Vue-Chartjs.
import { Bar, Doughnut } from 'vue-chartjs'

// Importamos los elementos necesarios de Chart.js.
import {
  Chart as ChartJS,
  Title,
  Tooltip,
  Legend,
  BarElement,
  CategoryScale,
  LinearScale,
  ArcElement,
} from 'chart.js'

// Importamos los tipos de datos que utiliza nuestro servicio.
import type {
  EquipoConMasFallas,
  TecnicoConMasServicios,
  EstadisticasIncidencias,
  EstadisticasServidores,
  EstadisticasRespaldos,
} from '../../services/reportes'

// Registramos los elementos de Chart.js para utilizarlos en las gráficas.
ChartJS.register(
  Title,
  Tooltip,
  Legend,
  BarElement,
  CategoryScale,
  LinearScale,
  ArcElement,
)

// Recibimos las estadísticas desde la vista principal de reportes.
const props = defineProps<{
  equipos: EquipoConMasFallas[]
  tecnicos: TecnicoConMasServicios[]
  incidencias: EstadisticasIncidencias | null
  servidores: EstadisticasServidores | null
  respaldos: EstadisticasRespaldos | null
}>()

// Configuración general para las gráficas de barras.
const opcionesBarras = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      display: false,
    },
  },
  scales: {
    y: {
      beginAtZero: true,
      ticks: {
        precision: 0,
      },
    },
  },
}

// Configuración general para las gráficas circulares.
const opcionesCirculares = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      position: 'bottom' as const,
  },
  },
}

// Preparamos los datos de equipos con más fallas.
function datosEquipos() {
  return {
    labels: props.equipos.map((equipo) => equipo.nombre_equipo),
    datasets: [
      {
        label: 'Número de fallas',
        data: props.equipos.map((equipo) => equipo.total_fallas),
        backgroundColor: '#3978df',
        borderRadius: 6,
      },
    ],
  }
}

// Preparamos los datos de técnicos con más servicios.
function datosTecnicos() {
  return {
    labels: props.tecnicos.map((tecnico) => tecnico.nombre_tecnico),
    datasets: [
      {
        label: 'Servicios realizados',
        data: props.tecnicos.map((tecnico) => tecnico.total_servicios),
        backgroundColor: '#259b82',
        borderRadius: 6,
      },
    ],
  }
}

// Preparamos los datos de incidencias agrupados por nivel.
function datosIncidencias() {
  return {
    labels: props.incidencias?.por_nivel.map((item) => item.nivel) ?? [],
    datasets: [
      {
        label: 'Incidencias',
        data: props.incidencias?.por_nivel.map((item) => item.total) ?? [],
        backgroundColor: ['#dc6262', '#e7a23b', '#3978df'],
        borderWidth: 0,
      },
    ],
  }
}

// Preparamos los datos de servidores agrupados por estado.
function datosServidores() {
  return {
    labels: props.servidores?.por_estado.map((item) => item.estado) ?? [],
    datasets: [
      {
        label: 'Servidores',
        data: props.servidores?.por_estado.map((item) => item.total) ?? [],
        backgroundColor: ['#259b82', '#dc6262', '#e7a23b'],
        borderWidth: 0,
      },
    ],
  }
}

// Preparamos los datos de respaldos exitosos y fallidos.
function datosRespaldos() {
  return {
    labels: props.respaldos?.por_resultado.map((item) => item.resultado) ?? [],
    datasets: [
      {
        label: 'Respaldos',
        data: props.respaldos?.por_resultado.map((item) => item.total) ?? [],
        backgroundColor: ['#dc6262', '#259b82'],
        borderWidth: 0,
      },
    ],
  }
}
</script>

<template>
  <section class="graficas">
    <header class="titulo-seccion">
      <h2>Análisis visual del sistema</h2>
      <p>Representación gráfica de las estadísticas registradas.</p>
    </header>

    <!-- Gráficas de equipos y técnicos. -->
    <div class="rejilla-graficas">
      <article class="grafica-panel">
        <h3>Equipos con más fallas</h3>

        <div v-if="equipos.length" class="grafica-contenedor">
          <Bar :data="datosEquipos()" :options="opcionesBarras" />
        </div>

        <p v-else class="sin-datos">No hay datos disponibles.</p>
      </article>

      <article class="grafica-panel">
        <h3>Técnicos con más servicios</h3>

        <div v-if="tecnicos.length" class="grafica-contenedor">
          <Bar :data="datosTecnicos()" :options="opcionesBarras" />
        </div>

        <p v-else class="sin-datos">No hay datos disponibles.</p>
      </article>

      <!-- Gráficas circulares de incidencias y servidores. -->
      <article class="grafica-panel">
        <h3>Incidencias por nivel</h3>

        <div v-if="incidencias?.por_nivel.length" class="grafica-circular">
          <Doughnut
            :data="datosIncidencias()"
            :options="opcionesCirculares"
          />
        </div>

        <p v-else class="sin-datos">No hay datos disponibles.</p>
      </article>

      <article class="grafica-panel">
        <h3>Estado de los servidores</h3>

        <div v-if="servidores?.por_estado.length" class="grafica-circular">
          <Doughnut
            :data="datosServidores()"
            :options="opcionesCirculares"
          />
        </div>

        <p v-else class="sin-datos">No hay datos disponibles.</p>
      </article>

      <!-- Gráfica de resultados de respaldos. -->
      <article class="grafica-panel grafica-respaldos">
        <h3>Respaldos exitosos y fallidos</h3>

        <div v-if="respaldos?.por_resultado.length" class="grafica-circular">
          <Doughnut
            :data="datosRespaldos()"
            :options="opcionesCirculares"
          />
        </div>

        <p v-else class="sin-datos">No hay datos disponibles.</p>
      </article>
    </div>
  </section>
</template>

<style scoped>
/* Contenedor principal de las gráficas. */
.graficas {
  margin: 28px 0;
}

/* Encabezado de la sección. */
.titulo-seccion {
  margin-bottom: 20px;
}

.titulo-seccion h2 {
  margin: 0 0 7px;
  color: #172033;
  font-size: 20px;
}

.titulo-seccion p {
  margin: 0;
  color: #64748b;
  font-size: 13px;
}

/* Distribución de las gráficas en dos columnas. */
.rejilla-graficas {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
}

/* Panel individual de cada gráfica. */
.grafica-panel {
  min-width: 0;
  padding: 22px;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  box-shadow: 0 2px 8px rgb(15 23 42 / 4%);
}

.grafica-panel h3 {
  margin: 0 0 20px;
  color: #334155;
  font-size: 15px;
}

/* Espacio para las gráficas de barras. */
.grafica-contenedor {
  position: relative;
  height: 280px;
}

/* Espacio para las gráficas circulares. */
.grafica-circular {
  position: relative;
  height: 280px;
  max-width: 350px;
  margin: 0 auto;
}

/* Mensaje cuando no hay información para graficar. */
.sin-datos {
  padding: 45px 10px;
  color: #94a3b8;
  text-align: center;
  font-size: 13px;
}

/* La gráfica de respaldos ocupa el ancho completo. */
.grafica-respaldos {
  grid-column: 1 / -1;
}

.grafica-respaldos .grafica-circular {
  max-width: 420px;
}

/* Adaptación para pantallas pequeñas. */
@media (max-width: 850px) {
  .rejilla-graficas {
    grid-template-columns: 1fr;
  }

  .grafica-respaldos {
    grid-column: auto;
  }
}
</style>
