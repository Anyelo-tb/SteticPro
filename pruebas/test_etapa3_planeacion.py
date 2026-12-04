"""Pruebas de integración de la Etapa 3: servicios de planeación, desviaciones y utilidades."""

import pytest

from app.servicios_planeacion import ServicioPlaneacion
from app.utilidades_tiempo import (
    formatear_intervalo,
    hora_reloj_a_minutos,
    minutos_a_hora_reloj,
)
from datos.conexion import inicializar_bd


@pytest.fixture
def servicio_memoria():
    conn = inicializar_bd(":memory:", cargar_semilla=True)
    srv = ServicioPlaneacion(conn)
    yield srv
    conn.close()


def test_utilidades_conversion_horario():
    assert minutos_a_hora_reloj(0, "08:00") == "08:00"
    assert minutos_a_hora_reloj(90, "08:00") == "09:30"
    assert minutos_a_hora_reloj(600, "08:00") == "18:00"
    assert minutos_a_hora_reloj(-15, "08:00") == "-00:15"

    assert hora_reloj_a_minutos("08:00", "08:00") == 0.0
    assert hora_reloj_a_minutos("12:00", "08:00") == 240.0
    assert hora_reloj_a_minutos("13:00", "08:00") == 300.0

    assert formatear_intervalo(60, 120, "08:00") == "09:00 - 10:00 (t=60..120 min)"


def test_flujo_agendar_recomendada_y_registrar_desviacion(servicio_memoria):
    fecha = "2026-12-10"
    procs = servicio_memoria.repo.listar_procedimientos()
    proc_facial = next(p for p in procs if p["usa_maquina"] == 0)

    # 1. Consultar opciones y confirmar la #1 (recomendada)
    consulta1 = servicio_memoria.consultar_opciones(fecha, proc_facial["id"], max_alternativas=5)
    assert len(consulta1["opciones"]) >= 2
    mejor1 = consulta1["opciones"][0]

    cita1_id = servicio_memoria.confirmar_cita(
        fecha=fecha,
        cliente="Laura Gómez",
        procedimiento_id=proc_facial["id"],
        opcion_elegida=mejor1,
        es_mejor_recomendacion=True,
    )
    assert cita1_id > 0

    # 2. Consultar nuevamente y confirmar una alternativa (#2) -> desviación registrada
    consulta2 = servicio_memoria.consultar_opciones(fecha, proc_facial["id"], max_alternativas=5)
    alternativa = consulta2["opciones"][1]

    cita2_id = servicio_memoria.confirmar_cita(
        fecha=fecha,
        cliente="Carlos Ruiz",
        procedimiento_id=proc_facial["id"],
        opcion_elegida=alternativa,
        es_mejor_recomendacion=False,
    )
    assert cita2_id > 0

    citas_guardadas = servicio_memoria.repo.listar_citas_por_fecha(fecha)
    assert len(citas_guardadas) == 2
    por_id = {c["id"]: c for c in citas_guardadas}
    assert por_id[cita1_id]["fue_recomendada"] == 1
    assert por_id[cita2_id]["fue_recomendada"] == 0

    # 3. Intentar confirmar nuevamente exactamente la misma franja de cita1 debe fallar
    with pytest.raises(ValueError):
        servicio_memoria.confirmar_cita(
            fecha=fecha,
            cliente="Cliente Duplicado",
            procedimiento_id=proc_facial["id"],
            opcion_elegida=mejor1,
            es_mejor_recomendacion=True,
        )


def test_buffers_y_edicion_parametros_afectan_recomendacion(servicio_memoria):
    fecha = "2026-12-11"
    # Agregar buffer de 08:00 a 10:00 (t=0..120)
    servicio_memoria.repo.agregar_buffer(fecha, 0.0, 120.0)

    procs = servicio_memoria.repo.listar_procedimientos()
    proc_laser = next(p for p in procs if p["usa_maquina"] == 1)

    consulta = servicio_memoria.consultar_opciones(fecha, proc_laser["id"])
    mejor = consulta["opciones"][0]
    # No puede iniciar antes de t=120 por el buffer [0, 120]
    assert mejor.inicio_programado >= 120.0

    # Editar parámetros (aumentar k de 1.0 a 2.0) y verificar incremento en Delta
    delta_antes = mejor.delta_bloque
    params_act = servicio_memoria.repo.obtener_parametros_vigentes(fecha)
    nuevos = dict(params_act)
    nuevos["k"] = 2.0
    nuevos["fecha_vigencia"] = fecha
    servicio_memoria.repo.guardar_parametros(nuevos)

    consulta_despues = servicio_memoria.consultar_opciones(fecha, proc_laser["id"])
    delta_despues = consulta_despues["opciones"][0].delta_bloque
    assert delta_despues == pytest.approx(delta_antes + float(proc_laser["sigma"]))
