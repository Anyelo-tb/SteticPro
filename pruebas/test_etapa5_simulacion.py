"""Pruebas de la Etapa 5: generador, métodos M1-M4, reproducibilidad y conflictos."""

import pytest

from app.servicios_planeacion import ServicioPlaneacion
from datos.conexion import inicializar_bd
from nucleo import IntervaloBuffer
from simulacion import (
    ConfiguracionGenerador,
    ejecutar_experimento_simulacion,
    generar_lote_jornadas,
)


@pytest.fixture
def catalogo_y_params():
    conn = inicializar_bd(":memory:", cargar_semilla=True)
    srv = ServicioPlaneacion(conn)
    procs = [srv.obtener_procedimiento_modelo(p["id"]) for p in srv.repo.listar_procedimientos()]
    params = srv.obtener_parametros_modelo()
    conn.close()
    return procs, params


def test_misma_semilla_produce_resultados_identicos(catalogo_y_params):
    """Prueba mínima Sección 11: Misma semilla, mismos resultados."""
    procs, params = catalogo_y_params
    buffers = [IntervaloBuffer(240.0, 300.0)]

    res_a = ejecutar_experimento_simulacion(
        procedimientos=procs,
        buffers=buffers,
        parametros=params,
        escenario="normal",
        num_replicas=15,
        semilla=12345,
        metodos=("M1", "M4"),
    )
    res_b = ejecutar_experimento_simulacion(
        procedimientos=procs,
        buffers=buffers,
        parametros=params,
        escenario="normal",
        num_replicas=15,
        semilla=12345,
        metodos=("M1", "M4"),
    )

    for metodo in ("M1", "M4"):
        assert len(res_a[metodo]) == len(res_b[metodo]) == 15
        for ra, rb in zip(res_a[metodo], res_b[metodo]):
            assert ra == rb

    # Semilla distinta debe generar jornadas distintas
    res_c = ejecutar_experimento_simulacion(
        procedimientos=procs,
        buffers=buffers,
        parametros=params,
        escenario="normal",
        num_replicas=15,
        semilla=99999,
        metodos=("M4",),
    )
    assert [r.z for r in res_a["M4"]] != [r.z for r in res_c["M4"]]


def test_m2_m3_m4_cero_conflictos_y_m1_sobreagenda_en_saturado(catalogo_y_params):
    """M2, M3 y M4 producen agendas 100% factibles (0 conflictos);
    M1 (estilo EstetiCloud) sobreagenda y genera conflictos bajo demanda saturada.
    """
    procs, params = catalogo_y_params
    buffers = [IntervaloBuffer(240.0, 300.0)]

    resultados = ejecutar_experimento_simulacion(
        procedimientos=procs,
        buffers=buffers,
        parametros=params,
        escenario="saturado",
        num_replicas=10,
        semilla=42,
        metodos=("M1", "M2", "M3", "M4"),
    )

    for metodo_factible in ("M2", "M3", "M4"):
        for rep in resultados[metodo_factible]:
            assert rep.conflictos_total == 0, (
                f"{metodo_factible} tuvo conflictos en réplica {rep.indice_replica}: {rep.detalle_conflictos}"
            )

    # M1 agenda las 30 solicitudes pero incurre en conflictos operativos
    total_conflictos_m1 = sum(rep.conflictos_total for rep in resultados["M1"])
    assert total_conflictos_m1 > 0
    assert all(rep.citas_agendadas == 30 for rep in resultados["M1"])


def test_distribucion_lognormal_y_escenarios_demanda(catalogo_y_params):
    procs, params = catalogo_y_params
    cfg = ConfiguracionGenerador(distribucion_duracion="lognormal", proporcion_laser=0.5)

    jornadas_tranquilo = generar_lote_jornadas(procs, escenario="tranquilo", num_replicas=5, semilla=7, config=cfg)
    jornadas_normal = generar_lote_jornadas(procs, escenario="normal", num_replicas=5, semilla=7, config=cfg)
    jornadas_saturado = generar_lote_jornadas(procs, escenario="saturado", num_replicas=5, semilla=7, config=cfg)

    assert len(jornadas_tranquilo[0].solicitudes) == 12
    assert len(jornadas_normal[0].solicitudes) == 20
    assert len(jornadas_saturado[0].solicitudes) == 30
