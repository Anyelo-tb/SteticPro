"""Pruebas integrales de la Etapa 7: flujo E2E completo y verificación de Sección 11."""

import pytest

from app.servicios_planeacion import ServicioPlaneacion
from app.servicios_simulacion import ServicioSimulacion
from datos.conexion import inicializar_bd
from ejecucion import GestorEjecucion, simular_ejecucion_determinista
from nucleo import (
    CitaEjecutada,
    CitaProgramada,
    IntervaloBuffer,
    Parametros,
    Procedimiento,
    calcular_funcion_objetivo,
    recomendar_franjas,
)
from simulacion import (
    calcular_diferencias_pareadas,
    ejecutar_analisis_sensibilidad,
    ejecutar_experimento_simulacion,
)


def test_flujo_completo_extremo_a_extremo_jornada_real():
    """Recorre todo el ciclo operativo de un día real en SQLite:
    1. Configuración de parámetros y buffer de almuerzo.
    2. Agendamiento de 4 solicitudes (3 aceptando recomendación y 1 eligiendo alternativa).
    3. Ejecución del día: puntual, extensión de servicio con alerta en vivo,
       cancelación automática por tolerancia (d > tau) e inasistencia.
    4. Cierre oficial de jornada y verificación de persistencia en `cierres_jornada`.
    """
    conn = inicializar_bd(":memory:", cargar_semilla=True)
    srv_plan = ServicioPlaneacion(conn)
    gestor_ej = GestorEjecucion(conn)

    fecha = "2026-12-20"
    # Configurar buffer de almuerzo [240, 300]
    srv_plan.repo.agregar_buffer(fecha, 240.0, 300.0)

    procs = srv_plan.repo.listar_procedimientos()
    proc_laser_med = next(p for p in procs if p["usa_maquina"] == 1 and p["mu"] == 20.0)
    proc_facial = next(p for p in procs if p["usa_maquina"] == 0 and p["mu"] == 45.0)

    # Cita 1: Depilación mediana (recomienda Cabina 1, t=0)
    res1 = srv_plan.consultar_opciones(fecha, proc_laser_med["id"])
    assert res1["hay_disponibilidad"]
    op1 = res1["opciones"][0]
    c1 = srv_plan.confirmar_cita(fecha, "Laura Gómez", proc_laser_med["id"], op1, fue_recomendada=True)

    # Cita 2: Depilación mediana (máquina ocupada en [0, delta], recomienda cuando libera máquina)
    res2 = srv_plan.consultar_opciones(fecha, proc_laser_med["id"])
    op2 = res2["opciones"][0]
    assert op2.inicio_programado >= op1.fin_programado
    c2 = srv_plan.confirmar_cita(fecha, "Sofía Ruiz", proc_laser_med["id"], op2, fue_recomendada=True)

    # Cita 3: Limpieza facial (elige segunda alternativa -> registra desviación fue_recomendada=False)
    res3 = srv_plan.consultar_opciones(fecha, proc_facial["id"])
    op3_alt = res3["opciones"][1] if len(res3["opciones"]) > 1 else res3["opciones"][0]
    c3 = srv_plan.confirmar_cita(fecha, "Camila Toro", proc_facial["id"], op3_alt, fue_recomendada=False)

    # Cita 4: Limpieza facial (llegará fuera de tolerancia)
    res4 = srv_plan.consultar_opciones(fecha, proc_facial["id"])
    op4 = res4["opciones"][0]
    c4 = srv_plan.confirmar_cita(fecha, "Valentina Díaz", proc_facial["id"], op4, fue_recomendada=True)

    # Verificar que ninguna cita programada invade el buffer [240, 300]
    for cita in srv_plan.repo.listar_citas_por_fecha(fecha):
        fin_p = cita["inicio_programado"] + cita["delta_bloque"]
        assert not (cita["inicio_programado"] < 300.0 and fin_p > 240.0)

    # Ejecución del día:
    # C1 llega 3 min antes, inicia a s_n, pero se extiende hasta sobrepasar s_n de C2
    gestor_ej.registrar_llegada(c1, op1.inicio_programado - 3.0)
    gestor_ej.registrar_inicio(c1, op1.inicio_programado)

    # Alerta en vivo si C1 sigue en curso más allá del inicio programado de C2
    alertas = gestor_ej.obtener_alertas_en_vivo(fecha, tiempo_actual=op2.inicio_programado + 5.0)
    assert any(a.tipo == "maquina" and a.cita_afectada_id == c2 for a in alertas)

    fin_c1 = op2.inicio_programado + 6.0
    gestor_ej.registrar_fin(c1, fin_c1)

    # C2 llega puntual a su hora programada, pero espera 6 min por máquina láser
    gestor_ej.registrar_llegada(c2, op2.inicio_programado)
    gestor_ej.registrar_inicio(c2, fin_c1)
    gestor_ej.registrar_fin(c2, fin_c1 + 20.0)

    # C3 no asiste
    gestor_ej.marcar_no_asistio(c3)

    # C4 llega 25 min tarde (> tau=15) -> cancelada automáticamente por tolerancia
    res_lleg4 = gestor_ej.registrar_llegada(c4, op4.inicio_programado + 25.0)
    assert res_lleg4["estado"] == "cancelada_tolerancia"

    # Cierre oficial de jornada
    cierre = gestor_ej.cerrar_jornada(fecha)
    res_z = cierre["resultado_z"]
    assert res_z.citas_atendidas == 2
    assert res_z.citas_excluidas == 2
    assert res_z.z1 == pytest.approx(3.0)  # C1 esperó 0 min, C2 esperó 6 min -> promedio = 3.0 min

    guardado = srv_plan.repo.obtener_cierre_por_fecha(fecha)
    assert guardado is not None
    assert guardado["z"] == pytest.approx(res_z.z)
    conn.close()


def test_auditoria_seccion_11_pruebas_minimas_y_sensibilidad():
    """Verifica explícitamente los puntos de la Sección 11 más pareados y sensibilidad."""
    params = Parametros(rho=5.0, delta=3.0, k=1.0, tau=15.0, T=480.0, w1=1.0, w2=1.0, w3=1.0, paso_rejilla=5)
    p_laser = Procedimiento(1, "Depilación mediana", "Depilación", mu=20.0, sigma=4.0, usa_maquina=True)
    p_facial = Procedimiento(2, "Limpieza facial", "Facial", mu=45.0, sigma=5.0, usa_maquina=False)
    buffers = [IntervaloBuffer(240.0, 300.0)]

    # 1. Heurística con 4 solicitudes: máquina única, sin buffers invadidos, <= 3 cabinas en paralelo
    agenda = []
    for idx, proc in enumerate([p_laser, p_laser, p_facial, p_facial], start=1):
        ops = recomendar_franjas(proc, agenda, buffers, params, max_alternativas=1)
        assert ops, f"No se encontró franja para solicitud {idx}"
        mejor = ops[0]
        agenda.append(
            CitaProgramada(
                id=idx,
                cabina=mejor.cabina,
                inicio_programado=mejor.inicio_programado,
                delta_bloque=mejor.delta_bloque,
                usa_maquina=mejor.usa_maquina,
            )
        )

    # Verificar restricciones globales en toda la jornada [0, T]
    for c in agenda:
        assert c.inicio_programado >= 0.0
        assert c.fin_programado <= params.T
        assert not (c.inicio_programado < 300.0 and c.fin_programado > 240.0)

    # Verificar máximo 1 láser en paralelo y máximo 3 citas en paralelo en cada minuto
    for t in range(0, 480):
        mid = t + 0.5
        activas = [c for c in agenda if c.inicio_programado <= mid < c.fin_programado]
        assert len(activas) <= 3
        assert sum(1 for c in activas if c.usa_maquina) <= 1

    # 2. Equivalencia exacta entre ejecución y simulador
    _, z_sim = simular_ejecucion_determinista(
        citas_programadas=agenda,
        desfases_por_cita=[0.0, 2.0, -5.0, 20.0],
        duraciones_reales_por_cita=[20.0, 22.0, 45.0, 40.0],
        parametros=params,
    )
    ejecutadas_manual = [
        CitaEjecutada(agenda[0], agenda[0].inicio_programado, agenda[0].inicio_programado, agenda[0].inicio_programado + 20.0, "finalizada"),
        CitaEjecutada(agenda[1], agenda[1].inicio_programado + 2.0, agenda[1].inicio_programado + 2.0, agenda[1].inicio_programado + 24.0, "finalizada"),
        CitaEjecutada(agenda[2], agenda[2].inicio_programado - 5.0, agenda[2].inicio_programado, agenda[2].inicio_programado + 45.0, "finalizada"),
        CitaEjecutada(agenda[3], agenda[3].inicio_programado + 20.0, None, None, "cancelada_tolerancia"),
    ]
    z_real = calcular_funcion_objetivo(ejecutadas_manual, params)
    assert z_sim.z == pytest.approx(z_real.z)

    # 3. Diferencias pareadas y análisis de sensibilidad
    exp = ejecutar_experimento_simulacion(
        procedimientos=[p_laser, p_facial],
        buffers=buffers,
        parametros=params,
        escenario="normal",
        num_replicas=20,
        semilla=42,
        metodos=("M1", "M4"),
    )
    pares = calcular_diferencias_pareadas(exp, metodo_referencia="M1", metrica="z")
    assert len(pares) == 1
    assert pares[0]["ic95_inf"] <= pares[0]["diferencia_media"] <= pares[0]["ic95_sup"]

    sens_k = ejecutar_analisis_sensibilidad(
        procedimientos=[p_laser, p_facial],
        buffers=buffers,
        parametros_base=params,
        parametro_variado="k",
        valores=[0.0, 1.0, 2.0],
        escenario="normal",
        num_replicas=15,
        semilla=42,
    )
    assert len(sens_k) == 3
