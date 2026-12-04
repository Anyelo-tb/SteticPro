"""Módulo núcleo: heurística, restricciones y cálculo de Z.

Regla clave: sin dependencias de interfaz (Streamlit) ni de base de datos (SQLite).
"""

from .modelos import (
    CABINAS_SEDE,
    ESTADOS_CANCELADOS,
    CitaEjecutada,
    CitaProgramada,
    IntervaloBuffer,
    OpcionCandidata,
    Parametros,
    Procedimiento,
    ResultadoZ,
)
from .restricciones import (
    calcular_delta,
    calcular_delta_desglosado,
    es_franja_factible,
    intervalos_se_solapan,
    validar_agenda_factible,
)
from .heuristica import (
    calcular_carga_cabina,
    obtener_huecos_cabina,
    recomendar_franjas,
)
from .metricas import calcular_funcion_objetivo
