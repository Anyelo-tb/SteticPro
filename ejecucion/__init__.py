"""Módulo de ejecución: registro de tiempos, estados, alertas y cierre de jornada."""

from .gestor_ejecucion import (
    ESTADOS_FINALES,
    AlertaEjecucion,
    GestorEjecucion,
    simular_ejecucion_determinista,
)
