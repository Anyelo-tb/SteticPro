"""Carga inicial (seed) de procedimientos y parámetros provisionales.

ADVERTENCIA IMPORTANTE:
Los valores de sigma, parametros operativos y buffers de ejemplo marcados como
PROVISIONALES deben reemplazarse por los datos calibrados con la sede Manizales
antes de operar en producción (ver Sección 10 de la especificación).
"""

from datetime import date
import sqlite3
from typing import Dict, List, Tuple

# Tabla 1 del informe.
# mu y usa_maquina vienen de la especificación; sigma es PROVISIONAL.
# Nota: usa_maquina=1 en "Depilación zona mini" es supuesto provisional por confirmar.
PROCEDIMIENTOS_INICIALES: List[Dict] = [
    {
        "nombre": "Depilación zona mini",
        "categoria": "Depilación láser",
        "mu": 5.0,
        "sigma": 2.0,  # PROVISIONAL
        "usa_maquina": 1,  # PROVISIONAL (supuesto por confirmar)
    },
    {
        "nombre": "Depilación zonas pequeñas",
        "categoria": "Depilación láser",
        "mu": 10.0,
        "sigma": 3.0,  # PROVISIONAL
        "usa_maquina": 1,
    },
    {
        "nombre": "Depilación zonas medianas",
        "categoria": "Depilación láser",
        "mu": 20.0,
        "sigma": 5.0,  # PROVISIONAL
        "usa_maquina": 1,
    },
    {
        "nombre": "Depilación zonas grandes",
        "categoria": "Depilación láser",
        "mu": 60.0,
        "sigma": 10.0,  # PROVISIONAL
        "usa_maquina": 1,
    },
    {
        "nombre": "Limpieza facial, Hydrafacial",
        "categoria": "Facial",
        "mu": 45.0,
        "sigma": 8.0,  # PROVISIONAL
        "usa_maquina": 0,
    },
    {
        "nombre": "Plasma, Tensaglow",
        "categoria": "Facial",
        "mu": 60.0,
        "sigma": 10.0,  # PROVISIONAL
        "usa_maquina": 0,
    },
    {
        "nombre": "Masaje relajante localizado y espalda completa",
        "categoria": "Corporal / Masajes",
        "mu": 40.0,
        "sigma": 5.0,  # PROVISIONAL
        "usa_maquina": 0,
    },
    {
        "nombre": "Masaje relajante cuerpo entero",
        "categoria": "Corporal / Masajes",
        "mu": 60.0,
        "sigma": 8.0,  # PROVISIONAL
        "usa_maquina": 0,
    },
    {
        "nombre": "Tensalipo, Curvylipo, Celuglow, Tensamax",
        "categoria": "Corporal / Aparatología",
        "mu": 60.0,
        "sigma": 10.0,  # PROVISIONAL
        "usa_maquina": 0,
    },
]

# Parámetros operativos PROVISIONALES (todos editables luego desde la app).
# Pesos iguales iniciales siguiendo a Lin et al. (2017) según la especificación.
PARAMETROS_PROVISIONALES: Dict = {
    "rho": 5.0,           # min - alistamiento y bioseguridad por procedimiento (PROVISIONAL)
    "delta": 5.0,         # min - higienización y alistamiento de máquina láser (PROVISIONAL)
    "k": 1.0,             # factor de seguridad (PROVISIONAL)
    "tau": 15.0,          # min - tolerancia de retraso del cliente (PROVISIONAL)
    "T": 600.0,           # min - jornada de 10 h, ej. 08:00 a 18:00 (PROVISIONAL)
    "w1": 1.0,            # peso espera promedio Z1 (PROVISIONAL)
    "w2": 1.0,            # peso tiempo extra promedio Z2 (PROVISIONAL)
    "w3": 1.0,            # peso tiempo inactivo promedio Z3 (PROVISIONAL)
    "paso_rejilla": 5,    # min - rejilla de horas candidatas (definido en Sección 5)
    "hora_apertura": "08:00",  # referencia visual para t = 0 (PROVISIONAL)
}

# Ejemplo de bloque buffer (p. ej. almuerzo de 12:00 a 13:00 si t=0 es 08:00).
# No se inserta automáticamente en fechas futuras salvo que se solicite explícitamente.
BUFFERS_PROVISIONALES_EJEMPLO: List[Tuple[float, float]] = [
    (240.0, 300.0),
]


def cargar_datos_iniciales(
    conn: sqlite3.Connection,
    fecha_vigencia: str | None = None,
) -> Dict[str, int]:
    """Inserta procedimientos y parámetros iniciales de forma idempotente.

    No duplica registros si ya existen.
    """
    fecha_vig = fecha_vigencia or date.today().isoformat()
    insertados_proc = 0
    insertados_param = 0

    with conn:
        for proc in PROCEDIMIENTOS_INICIALES:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO procedimientos (nombre, categoria, mu, sigma, usa_maquina)
                VALUES (:nombre, :categoria, :mu, :sigma, :usa_maquina)
                """,
                proc,
            )
            insertados_proc += cursor.rowcount

        total_params = conn.execute("SELECT COUNT(*) FROM parametros").fetchone()[0]
        if total_params == 0:
            datos_param = dict(PARAMETROS_PROVISIONALES)
            datos_param["fecha_vigencia"] = fecha_vig
            conn.execute(
                """
                INSERT INTO parametros (
                    rho, delta, k, tau, T, w1, w2, w3,
                    paso_rejilla, hora_apertura, fecha_vigencia
                )
                VALUES (
                    :rho, :delta, :k, :tau, :T, :w1, :w2, :w3,
                    :paso_rejilla, :hora_apertura, :fecha_vigencia
                )
                """,
                datos_param,
            )
            insertados_param = 1

    return {
        "procedimientos_insertados": insertados_proc,
        "parametros_insertados": insertados_param,
    }
