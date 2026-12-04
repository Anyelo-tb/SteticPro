"""Módulo de simulación: generador de jornadas, métodos M1-M4, motor y análisis."""

from .analisis import (
    calcular_diferencias_pareadas,
    calcular_estadisticos_serie,
    calcular_percentil,
    construir_tabla_resumen_plana,
    ejecutar_analisis_sensibilidad,
    exportar_experimento_json,
    exportar_replicas_csv,
    exportar_resumen_csv,
    resumir_experimento,
    resumir_resultados_metodo,
)
from .generador import (
    ESCENARIOS_DEMANDA,
    ConfiguracionGenerador,
    JornadaSimulada,
    SolicitudSimulada,
    generar_jornada_simulada,
    generar_lote_jornadas,
)
from .metodos import (
    DESCRIPCIONES_METODOS,
    contar_conflictos_agenda,
    planear_jornada_por_metodo,
)
from .motor import (
    ResultadoReplica,
    ejecutar_experimento_simulacion,
    simular_metodo_sobre_jornadas,
)
