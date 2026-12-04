"""Pruebas de la Etapa 4: ejecución real, validaciones, alertas, cierre y equivalencia con simulador."""

import pytest

from app.servicios_planeacion import ServicioPlaneacion
from datos.conexion import inicializar_bd
from ejecucion import GestorEjecucion, simular_ejecucion_determinista


@pytest.fixture
def entorno_ejecucion():
    conn = inicializar_bd(":memory:", cargar_semilla=True)
    srv = ServicioPlaneacion(conn)
    gestor = GestorEjecucion(conn)
    yield srv, gestor
    conn.close()


def test_flujo_estados_y_cancelacion_por_tolerancia(entorno_ejecucion):
    srv, gestor = entorno_ejecucion
    fecha = "2026-12-15"
    procs = srv.repo.listar_procedimientos()
    proc_facial = next(p for p in procs if p["usa_maquina"] == 0)

    # Cita 1: llega a tiempo y finaliza
    op1 = srv.consultar_opciones(fecha, proc_facial["id"])["opciones"][0]
    c1 = srv.confirmar_cita(fecha, "Cliente Puntual", proc_facial["id"], op1, True)

    res_lleg1 = gestor.registrar_llegada(c1, llegada_real=op1.inicio_programado - 5.0)
    assert res_lleg1["estado"] == "llego"

    # No puede iniciar antes de s_n aunque llegó 5 min antes
    with pytest.raises(ValueError, match="hora programada"):
        gestor.registrar_inicio(c1, inicio_real=op1.inicio_programado - 2.0)

    res_ini1 = gestor.registrar_inicio(c1, inicio_real=op1.inicio_programado)
    assert res_ini1["estado"] == "en_curso"

    # Fin anterior al inicio debe fallar
    with pytest.raises(ValueError, match="anterior al inicio"):
        gestor.registrar_fin(c1, fin_real=op1.inicio_programado - 1.0)

    res_fin1 = gestor.registrar_fin(c1, inicio_real := op1.inicio_programado + 45.0)
    assert res_fin1["estado"] == "finalizada"

    # Cita 2: llega con desfase > tau (tau provisional = 15 min) -> cancelada_tolerancia
    op2 = srv.consultar_opciones(fecha, proc_facial["id"])["opciones"][0]
    c2 = srv.confirmar_cita(fecha, "Cliente Muy Tarde", proc_facial["id"], op2, True)

    res_lleg2 = gestor.registrar_llegada(c2, llegada_real=op2.inicio_programado + 20.0)
    assert res_lleg2["estado"] == "cancelada_tolerancia"

    # Intentar iniciar una cita cancelada por tolerancia debe fallar
    with pytest.raises(ValueError):
        gestor.registrar_inicio(c2, inicio_real=op2.inicio_programado + 22.0)


def test_validaciones_conflictos_cabina_y_maquina_laser(entorno_ejecucion):
    srv, gestor = entorno_ejecucion
    fecha = "2026-12-16"
    procs = srv.repo.listar_procedimientos()
    proc_laser = next(p for p in procs if p["usa_maquina"] == 1)

    # Cita 1 láser en Cabina 1 (t = 0..23)
    c1 = srv.repo.crear_cita(fecha, "Paciente A", proc_laser["id"], 1, 0.0, 23.0)
    # Cita 2 láser en Cabina 2 (t = 25..48)
    c2 = srv.repo.crear_cita(fecha, "Paciente B", proc_laser["id"], 2, 25.0, 23.0)
    # Cita 3 sin láser en Cabina 1 (t = 30..80)
    proc_no_laser = next(p for p in procs if p["usa_maquina"] == 0)
    c3 = srv.repo.crear_cita(fecha, "Paciente C", proc_no_laser["id"], 1, 30.0, 50.0)

    # Intentar iniciar sin llegada debe fallar
    with pytest.raises(ValueError, match="sin llegada"):
        gestor.registrar_inicio(c1, inicio_real=0.0)

    gestor.registrar_llegada(c1, 0.0)
    gestor.registrar_llegada(c2, 25.0)
    gestor.registrar_llegada(c3, 30.0)

    gestor.registrar_inicio(c1, 0.0)

    # Mientras c1 está en curso con láser, c2 (en otra cabina pero con láser) NO puede iniciar
    with pytest.raises(ValueError, match="máquina depiladora láser"):
        gestor.registrar_inicio(c2, 25.0)

    # Mientras c1 está en curso en Cabina 1, c3 (misma cabina) NO puede iniciar
    with pytest.raises(ValueError, match="Cabina 1"):
        gestor.registrar_inicio(c3, 30.0)

    # Al finalizar c1, tanto c2 (máquina libre) como c3 (cabina 1 libre) pueden iniciar
    gestor.registrar_fin(c1, 30.0)
    assert gestor.registrar_inicio(c2, 30.0)["estado"] == "en_curso"
    assert gestor.registrar_inicio(c3, 30.0)["estado"] == "en_curso"


def test_alertas_en_vivo_por_servicio_extendido(entorno_ejecucion):
    srv, gestor = entorno_ejecucion
    fecha = "2026-12-17"
    procs = srv.repo.listar_procedimientos()
    proc_laser = next(p for p in procs if p["usa_maquina"] == 1)

    c1 = srv.repo.crear_cita(fecha, "Paciente 1", proc_laser["id"], 1, 0.0, 25.0)
    c2 = srv.repo.crear_cita(fecha, "Paciente 2", proc_laser["id"], 2, 25.0, 25.0)

    gestor.registrar_llegada(c1, 0.0)
    gestor.registrar_inicio(c1, 0.0)
    gestor.registrar_llegada(c2, 24.0)

    # Si el reloj actual va en t=35 y c1 sigue en curso, alerta de conflicto en máquina láser para c2
    alertas = gestor.obtener_alertas_en_vivo(fecha, tiempo_actual=35.0)
    assert len(alertas) >= 1
    assert any(a.tipo == "maquina" and a.cita_afectada_id == c2 for a in alertas)


def test_cierre_jornada_y_equivalencia_exacta_con_simulador(entorno_ejecucion):
    """Prueba mínima Sección 11:
    El simulador y el módulo de ejecución dan el mismo Z con los mismos datos.
    """
    srv, gestor = entorno_ejecucion
    fecha = "2026-12-18"
    procs = srv.repo.listar_procedimientos()
    proc_laser = next(p for p in procs if p["usa_maquina"] == 1)
    proc_facial = next(p for p in procs if p["usa_maquina"] == 0)

    # Crear 3 citas en el día
    c1 = srv.repo.crear_cita(fecha, "C1", proc_laser["id"], 1, 0.0, 25.0)
    c2 = srv.repo.crear_cita(fecha, "C2", proc_laser["id"], 2, 25.0, 25.0)
    c3 = srv.repo.crear_cita(fecha, "C3", proc_facial["id"], 3, 60.0, 58.0)

    # Desfases y duraciones reales idénticos para ambos motores
    # C1: d = 0 (llega 0), dura 30 (se extiende 5 min -> retrasa a C2 hasta t=30)
    # C2: d = 2 (llega 27), inicia 30 por máquina láser, dura 20 (termina 50)
    # C3: d = 20 > tau=15 (llega 80) -> cancelada por tolerancia
    gestor.registrar_llegada(c1, 0.0)
    gestor.registrar_inicio(c1, 0.0)
    gestor.registrar_fin(c1, 30.0)

    gestor.registrar_llegada(c2, 27.0)
    gestor.registrar_inicio(c2, 30.0)
    gestor.registrar_fin(c2, 50.0)

    gestor.registrar_llegada(c3, 80.0)  # cancelada_tolerancia

    cierre = gestor.cerrar_jornada(fecha)
    res_real = cierre["resultado_z"]

    # No se puede cerrar dos veces la misma fecha
    with pytest.raises(ValueError, match="ya fue cerrada"):
        gestor.cerrar_jornada(fecha)

    # Ejecutar las mismas citas programadas con el motor de simulación determinista
    citas_prog = srv.obtener_citas_modelo(fecha)
    params = srv.obtener_parametros_modelo(fecha)
    _, res_sim = simular_ejecucion_determinista(
        citas_programadas=citas_prog,
        desfases_por_cita=[0.0, 2.0, 20.0],
        duraciones_reales_por_cita=[30.0, 20.0, 45.0],
        parametros=params,
    )

    assert res_real.z1 == pytest.approx(res_sim.z1)
    assert res_real.z2 == pytest.approx(res_sim.z2)
    assert res_real.z3 == pytest.approx(res_sim.z3)
    assert res_real.z == pytest.approx(res_sim.z)
