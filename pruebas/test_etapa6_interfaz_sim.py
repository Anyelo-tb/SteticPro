"""Pruebas de la Etapa 6: estadísticos (media, desv, mediana, P5, P95), persistencia y CSV/JSON."""

import csv
import io
import json
import pytest

from app.servicios_simulacion import ServicioSimulacion
from datos.conexion import inicializar_bd
from nucleo import IntervaloBuffer
from simulacion import calcular_estadisticos_serie, calcular_percentil


def test_estadisticos_media_desv_mediana_p5_p95():
    datos = [10.0, 20.0, 30.0, 40.0, 50.0]
    est = calcular_estadisticos_serie(datos)

    assert est["media"] == pytest.approx(30.0)
    assert est["mediana"] == pytest.approx(30.0)
    assert est["p5"] == pytest.approx(12.0)   # 0.05 * 4 = 0.2 -> 10 + 0.2 * 10 = 12
    assert est["p95"] == pytest.approx(48.0)  # 0.95 * 4 = 3.8 -> 40 + 0.8 * 10 = 48
    assert est["desv_std"] == pytest.approx((1000.0 / 4.0) ** 0.5)
    assert calcular_percentil([7.5], 50.0) == pytest.approx(7.5)


def test_servicio_simulacion_guarda_sqlite_y_exporta_csv_json():
    conn = inicializar_bd(":memory:", cargar_semilla=True)
    srv_sim = ServicioSimulacion(conn)

    exp = srv_sim.correr_y_guardar(
        escenario="normal",
        num_replicas=10,
        semilla=77,
        metodos=("M1", "M2", "M3", "M4"),
        buffers=[IntervaloBuffer(240.0, 300.0)],
        guardar_en_bd=True,
    )

    # 1. Verificar persistencia en la tabla `simulaciones`
    assert set(exp["ids_guardados"].keys()) == {"M1", "M2", "M3", "M4"}
    historico = srv_sim.listar_historico_simulaciones()
    assert len(historico) == 4
    assert {h["metodo"] for h in historico} == {"M1", "M2", "M3", "M4"}
    assert all(h["num_replicas"] == 10 for h in historico)

    # 2. Verificar CSV de resumen
    filas_res = list(csv.DictReader(io.StringIO(exp["csv_resumen"])))
    assert len(filas_res) == 4
    for col in ("Z_media", "Z_desv_std", "Z_mediana", "Z_p5", "Z_p95", "prom_conflictos"):
        assert col in filas_res[0]

    # 3. Verificar CSV de réplicas (4 métodos * 10 réplicas = 40 filas)
    filas_rep = list(csv.DictReader(io.StringIO(exp["csv_replicas"])))
    assert len(filas_rep) == 40
    assert {f["metodo"] for f in filas_rep} == {"M1", "M2", "M3", "M4"}

    # 4. Verificar JSON completo
    data_json = json.loads(exp["json_experimento"])
    assert data_json["configuracion"]["semilla"] == 77
    assert data_json["configuracion"]["num_replicas"] == 10
    assert len(data_json["resumen"]) == 4
    assert len(data_json["resultados_por_metodo"]["M4"]) == 10

    conn.close()
