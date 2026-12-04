"""Definición del esquema SQLite de SteticPro (Sección 8 de la especificación).

Convención de tiempos:
- Las horas se almacenan como minutos desde la apertura (t = 0) junto con la fecha (YYYY-MM-DD).
"""

ESTADOS_CITA_VALIDOS = (
    "programada",
    "llego",
    "en_curso",
    "finalizada",
    "cancelada_tolerancia",
    "no_asistio",
)

SQL_CREAR_TABLAS = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS procedimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE,
    categoria TEXT NOT NULL,
    mu REAL NOT NULL CHECK (mu > 0),
    sigma REAL NOT NULL CHECK (sigma >= 0),
    usa_maquina INTEGER NOT NULL CHECK (usa_maquina IN (0, 1))
);

CREATE TABLE IF NOT EXISTS parametros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rho REAL NOT NULL CHECK (rho >= 0),
    delta REAL NOT NULL CHECK (delta >= 0),
    k REAL NOT NULL CHECK (k >= 0),
    tau REAL NOT NULL CHECK (tau >= 0),
    T REAL NOT NULL CHECK (T > 0),
    w1 REAL NOT NULL CHECK (w1 >= 0),
    w2 REAL NOT NULL CHECK (w2 >= 0),
    w3 REAL NOT NULL CHECK (w3 >= 0),
    paso_rejilla INTEGER NOT NULL DEFAULT 5 CHECK (paso_rejilla > 0),
    hora_apertura TEXT NOT NULL DEFAULT '08:00',
    fecha_vigencia TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS buffers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    inicio REAL NOT NULL CHECK (inicio >= 0),
    fin REAL NOT NULL CHECK (fin > inicio)
);

CREATE TABLE IF NOT EXISTS citas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    cliente TEXT NOT NULL,
    procedimiento_id INTEGER NOT NULL,
    cabina INTEGER NOT NULL CHECK (cabina IN (1, 2, 3)),
    inicio_programado REAL NOT NULL CHECK (inicio_programado >= 0),
    delta_bloque REAL NOT NULL CHECK (delta_bloque > 0),
    estado TEXT NOT NULL DEFAULT 'programada' CHECK (
        estado IN (
            'programada',
            'llego',
            'en_curso',
            'finalizada',
            'cancelada_tolerancia',
            'no_asistio'
        )
    ),
    fecha_solicitud TEXT NOT NULL,
    fue_recomendada INTEGER NOT NULL DEFAULT 1 CHECK (fue_recomendada IN (0, 1)),
    FOREIGN KEY (procedimiento_id) REFERENCES procedimientos(id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS ejecucion (
    id_cita INTEGER PRIMARY KEY,
    llegada_real REAL CHECK (llegada_real IS NULL OR llegada_real >= -180),
    inicio_real REAL CHECK (
        inicio_real IS NULL
        OR (llegada_real IS NOT NULL AND inicio_real >= llegada_real)
    ),
    fin_real REAL CHECK (
        fin_real IS NULL
        OR (inicio_real IS NOT NULL AND fin_real >= inicio_real)
    ),
    FOREIGN KEY (id_cita) REFERENCES citas(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS cierres_jornada (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL UNIQUE,
    z1 REAL NOT NULL CHECK (z1 >= 0),
    z2 REAL NOT NULL CHECK (z2 >= 0),
    z3 REAL NOT NULL CHECK (z3 >= 0),
    z REAL NOT NULL CHECK (z >= 0),
    parametros_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS simulaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_ejecucion TEXT NOT NULL,
    configuracion_json TEXT NOT NULL,
    metodo TEXT NOT NULL,
    escenario TEXT NOT NULL,
    resultados_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_buffers_fecha ON buffers(fecha);
CREATE INDEX IF NOT EXISTS idx_citas_fecha ON citas(fecha);
CREATE INDEX IF NOT EXISTS idx_citas_fecha_cabina ON citas(fecha, cabina);
CREATE INDEX IF NOT EXISTS idx_parametros_vigencia ON parametros(fecha_vigencia);
"""
