"""Gestión de conexiones e inicialización de la base de datos SQLite."""

from pathlib import Path
import sqlite3
from typing import Union

from .esquema import SQL_CREAR_TABLAS

RUTA_BD_POR_DEFECTO = Path("steticpro.db")


def obtener_conexion(ruta_bd: Union[str, Path] = RUTA_BD_POR_DEFECTO) -> sqlite3.Connection:
    """Abre una conexión SQLite con claves foráneas activadas y filas tipo diccionario.

    Usa check_same_thread=False para compatibilidad con el modelo multihilo de Streamlit.
    """
    conn = sqlite3.connect(str(ruta_bd), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def inicializar_bd(
    ruta_bd: Union[str, Path] = RUTA_BD_POR_DEFECTO,
    cargar_semilla: bool = True,
) -> sqlite3.Connection:
    """Crea el esquema de tablas y opcionalmente carga los datos iniciales."""
    conn = obtener_conexion(ruta_bd)
    conn.executescript(SQL_CREAR_TABLAS)
    conn.commit()
    if cargar_semilla:
        from .semilla import cargar_datos_iniciales
        cargar_datos_iniciales(conn)
    return conn
