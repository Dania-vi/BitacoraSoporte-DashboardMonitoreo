from pydantic import BaseModel, Field

# Esquema para recibir una medición de un servidor.
class MetricaServidorCreate(BaseModel):

    # El ID debe ser positivo; PostgreSQL comprobará que el servidor exista.
    servidor_id: int = Field(gt=0)

    # Los porcentajes de uso deben estar entre 0 y 100.
    # Son obligatorios porque representan métricas esenciales.
    cpu_uso_porcentaje: float = Field(
        ge=0, le=100, allow_inf_nan=False
    )

    ram_uso_porcentaje: float = Field(
        ge=0, le=100, allow_inf_nan=False
    )

    disco_uso_porcentaje: float = Field(
        ge=0, le=100, allow_inf_nan=False
    )

    # Las cantidades de memoria y disco no pueden ser negativas
    # ni infinitas. También son obligatorias.
    ram_usada_mb: float = Field(
        ge=0, allow_inf_nan=False
    )

    disco_libre_gb: float = Field(
        ge=0, allow_inf_nan=False
    )

    # Indica si existe conexión a Internet.
    # Puede ser nulo cuando no se consiga determinar su estado.
    internet_activo: bool | None = None

    # La latencia se mide en milisegundos y no puede ser negativa.
    # Permite valores nulos si no fue posible medirla.
    latencia_ms: int | None = Field(default=None, ge=0)


# Esquema para los datos de cada medición dentro de un lote.
# No incluye servidor_id porque se recibe una sola vez en el lote.
class MetricaServidorDatos(BaseModel):

    # Porcentajes de uso de los recursos del servidor.
    cpu_uso_porcentaje: float = Field(
        ge=0, le=100, allow_inf_nan=False
    )

    ram_uso_porcentaje: float = Field(
        ge=0, le=100, allow_inf_nan=False
    )

    disco_uso_porcentaje: float = Field(
        ge=0, le=100, allow_inf_nan=False
    )

    # Cantidades de memoria y almacenamiento.
    ram_usada_mb: float = Field(
        ge=0, allow_inf_nan=False
    )

    disco_libre_gb: float = Field(
        ge=0, allow_inf_nan=False
    )

    # Estado de la conexión a Internet.
    internet_activo: bool | None = None

    # Latencia expresada en milisegundos.
    latencia_ms: int | None = Field(default=None, ge=0)


# Esquema para recibir un conjunto de mediciones.
class MetricaServidorLoteCreate(BaseModel):

    # Identificador del servidor al que pertenecen las mediciones.
    servidor_id: int = Field(gt=0)

    # El lote debe contener al menos una medición
    # y se limita a 50 para controlar el tamaño de las solicitudes.
    metricas: list[MetricaServidorDatos] = Field(
        min_length=1,
        max_length=50
    )