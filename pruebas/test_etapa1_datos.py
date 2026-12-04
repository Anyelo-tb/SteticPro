"""Pruebas unitarias de la Etapa 1: esquema SQLite, semilla e integridad de datos."""

import sqlite3
import pytest

from datos import (
    PROCEDIMIENTOS_INICIALES,
    PARAMETROS_PROVISIONALES,
    RepositorioSteticPro,
    cargar_datos_iniciales,
    inicializar_bd,
)


@pytest.fixture
def conn_memoria():
    conn = inicializar_bd(":memory:", cargar_semilla=True)
    yield conn
    conn.close()


def test_esquema_crea_las_siete_tablas(conn_memoria):
    tablas_esperadas = {
        "procedimientos",
        "parametros",
        "buffers",
        "citas",
        "ejecucion",
        "cierres_jornada",
        "simulaciones",
    }
    filas = conn_memoria.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    tablas_creadas = {f["name"] for f in filas}
    assert tablas_esperadas.issubset(tablas_creadas)


def test_semilla_carga_nueve_procedimientos_y_es_idempotente(conn_memoria):
    repo = RepositorioSteticPro(conn_memoria)
    procs = repo.listar_procedimientos()
    assert len(procs) == 9
    assert len(procs) == len(PROCEDIMIENTOS_INICIALES)

    # Verificar que los 4 procedimientos de depilación usan máquina (m = 1)
    con_maquina = [p for p in procs if p["usa_maquina"] == 1]
    assert len(con_maquina) == 4

    # Verificar idempotencia al volver a ejecutar la semilla
    res = cargar_datos_iniciales(conn_memoria)
    assert res["procedimientos_insertados"] == 0
    assert res["parametros_insertados"] == 0
    assert len(repo.listar_procedimientos()) == 9


def test_parametros_provisionales_cargados_y_versionado_por_vigencia(conn_memoria):
    repo = RepositorioSteticPro(conn_memoria)
    vigentes = repo.obtener_parametros_vigentes()
    assert vigentes is not None
    assert vigentes["rho"] == PARAMETROS_PROVISIONALES["rho"]
    assert vigentes["delta"] == PARAMETROS_PROVISIONALES["delta"]
    assert vigentes["k"] == PARAMETROS_PROVISIONALES["k"]
    assert vigentes["tau"] == PARAMETROS_PROVISIONALES["tau"]
    assert vigentes["T"] == PARAMETROS_PROVISIONALES["T"]
    assert vigentes["paso_rejilla"] == 5

    # Insertar una versión futura con fecha de vigencia posterior
    nuevos = dict(PARAMETROS_PROVISIONALES)
    nuevos["k"] = 1.5
    nuevos["fecha_vigencia"] = "2099-01-01"
    repo.guardar_parametros(nuevos)

    param_pasado = repo.obtener_parametros_vigentes("2026-12-04")
    param_futuro = repo.obtener_parametros_vigentes("2099-06-01")
    assert param_pasado["k"] == PARAMETROS_PROVISIONALES["k"]
    assert param_futuro["k"] == 1.5


def test_restricciones_integridad_en_citas_buffers_y_ejecucion(conn_memoria):
    repo = RepositorioSteticPro(conn_memoria)
    proc_id = repo.listar_procedimientos()[0]["id"]

    # Cabina fuera de {1, 2, 3} debe fallar
    with pytest.raises(sqlite3.IntegrityError):
        repo.crear_cita("2026-12-05", "Cliente Prueba", proc_id, 4, 0, 20)

    # Estado inválido debe fallar
    with pytest.raises(sqlite3.IntegrityError):
        repo.crear_cita(
            "2026-12-05", "Cliente Prueba", proc_id, 1, 0, 20, estado="desconocido"
        )

    # Buffer con fin <= inicio debe fallar
    with pytest.raises(sqlite3.IntegrityError):
        repo.agregar_buffer("2026-12-05", 300, 240)

    # Cita válida + ejecución con fin < inicio debe fallar
    cita_id = repo.crear_cita("2026-12-05", "Ana Pérez", proc_id, 1, 60, 25)
    with pytest.raises(sqlite3.IntegrityError):
        repo.registrar_ejecucion(cita_id, llegada_real=60, inicio_real=65, fin_real=60)

    # Ejecución sin llegada pero con inicio debe fallar
    with pytest.raises(sqlite3.IntegrityError):
        repo.registrar_ejecucion(cita_id, llegada_real=None, inicio_real=65, fin_real=80)

    # Ejecución válida debe persistirse
    repo.registrar_ejecucion(cita_id, llegada_real=58, inicio_real=60, fin_real=82)
    ej = repo.obtener_ejecucion(cita_id)
    assert ej["llegada_real"] == 58
    assert ej["inicio_real"] == 60
    assert ej["fin_real"] == 82


def test_guardar_y_leer_cierre_jornada_y_simulacion(conn_memoria):
    repo = RepositorioSteticPro(conn_memoria)
    params = repo.obtener_parametros_vigentes()

    cierre_id = repo.guardar_cierre_jornada(
        fecha="2026-12-05",
        z1=4.5,
        z2=10.0,
        z3=120.0,
        z=134.5,
        parametros=params,
    )
    assert cierre_id > 0

    cierres = repo.listar_cierres_jornada()
    assert len(cierres) == 1
    assert cierres[0]["fecha"] == "2026-12-05"
    assert cierres[0]["parametros"]["T"] == params["T"]

    sim_id = repo.guardar_simulacion(
        configuracion={"semilla": 42, "replicas": 10},
        metodo="M4",
        escenario="normal",
        resultados=[{"replica": 1, "z": 150.2}],
    )
    assert sim_id > 0
    sims = repo.listar_simulaciones()
    assert len(sims) == 1
    assert sims[0]["metodo"] == "M4"
    assert sims[0]["resultados"][0]["z"] == 150.2
