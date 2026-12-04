"""Módulo de acceso a datos SQLite para SteticPro."""
from .conexion import obtener_conexion, inicializar_bd
from .semilla import (
    PROCEDIMIENTOS_INICIALES,
    PARAMETROS_PROVISIONALES,
    BUFFERS_PROVISIONALES_EJEMPLO,
    cargar_datos_iniciales,
)
from .repositorio import RepositorioSteticPro
