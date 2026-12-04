"""Pruebas unitarias de la Etapa 2: núcleo de la heurística, restricciones y cálculo de Z.

Incluye las pruebas mínimas de la Sección 11 de la especificación:
- Casos pequeños resueltos a mano (3 a 5 citas) verificando cabina y hora exactas.
- Exclusividad de la máquina depiladora láser.
- Respeto a buffers y límites [0, T].
- Máximo 3 citas en paralelo.
- Cálculo de Z verificado manualmente.
- Independencia estricta de sqlite3 y streamlit dentro de nucleo/.
"""

import ast
from pathlib import Path
import pytest

from nucleo import (
    CitaEjecutada,
    CitaProgramada,
    IntervaloBuffer,
    Parametros,
    Procedimiento,
    calcular_delta,
    calcular_delta_desglosado,
    calcular_funcion_objetivo,
    recomendar_franjas,
    validar_agenda_factible,
)


@pytest.fixture
def params_base():
    # Jornada T = 180 min (3 horas) para ejercicios manuales claros
    return Parametros(
        rho=5.0,
        delta=5.0,
        k=1.0,
        tau=15.0,
        T=180.0,
        w1=1.0,
        w2=1.0,
        w3=1.0,
        paso_rejilla=5,
    )


@pytest.fixture
def procs_ejemplo():
    return {
        "laser_peq": Procedimiento(1, "Depilación zonas pequeñas", mu=10.0, sigma=3.0, usa_maquina=True),
        "laser_med": Procedimiento(2, "Depilación zonas medianas", mu=20.0, sigma=5.0, usa_maquina=True),
        "facial": Procedimiento(5, "Limpieza facial, Hydrafacial", mu=45.0, sigma=8.0, usa_maquina=False),
        "masaje_corp": Procedimiento(8, "Masaje relajante cuerpo entero", mu=60.0, sigma=8.0, usa_maquina=False),
    }


def test_nucleo_no_depende_de_sqlite_ni_streamlit():
    carpeta_nucleo = Path(__file__).resolve().parent.parent / "nucleo"
    prohibidos = {"sqlite3", "streamlit", "datos", "app", "ejecucion", "simulacion"}

    for archivo_py in carpeta_nucleo.glob("*.py"):
        arbol = ast.parse(archivo_py.read_text(encoding="utf-8"), filename=str(archivo_py))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                for alias in nodo.names:
                    raiz = alias.name.split(".")[0]
                    assert raiz not in prohibidos, f"{archivo_py.name} importa {raiz}"
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
                raiz = nodo.module.split(".")[0]
                assert raiz not in prohibidos, f"{archivo_py.name} importa {raiz}"


def test_calculo_delta_con_y_sin_maquina(params_base, procs_ejemplo):
    # Con máquina (m = 1): Delta = 5 + 10 + 1*3 + 1*5 = 23 min
    desglose_laser = calcular_delta_desglosado(procs_ejemplo["laser_peq"], params_base)
    assert desglose_laser == {
        "rho": 5.0,
        "mu": 10.0,
        "k_sigma": 3.0,
        "m_delta": 5.0,
        "total": 23.0,
    }
    assert calcular_delta(procs_ejemplo["laser_peq"], params_base) == 23.0

    # Sin máquina (m = 0): Delta = 5 + 45 + 1*8 + 0 = 58 min (término delta no aplica)
    desglose_facial = calcular_delta_desglosado(procs_ejemplo["facial"], params_base)
    assert desglose_facial["m_delta"] == 0.0
    assert desglose_facial["total"] == 58.0


def test_caso_resuelto_a_mano_cuatro_citas_best_fit_y_least_loaded(params_base, procs_ejemplo):
    """Caso manual paso a paso (T = 180, buffer almuerzo [90, 120]):
    Huecos iniciales en cada cabina: [0, 90] (90 min) y [120, 180] (60 min).

    Solicitud 1: Facial (Delta = 58 min, m = 0).
      - Cabe en hueco [0, 90] (sobrante 32) y en [120, 180] (sobrante 2).
      - Best-Fit elige hueco [120, 180] (sobrante 2 < 32).
      - Empate de carga (0 en todas) -> gana Cabina 1, inicio = 120.

    Solicitud 2: Facial (Delta = 58 min, m = 0).
      - Mismo Best-Fit en hueco [120, 180] (sobrante 2).
      - Cabina 1 ya tiene 58 min; Cabinas 2 y 3 tienen 0 min -> Least-Loaded -> Cabina 2, inicio = 120.

    Solicitud 3: Depilación pequeña (Delta = 23 min, m = 1).
      - Huecos:
          Cabina 1: [0, 90] (sobrante 67)
          Cabina 2: [0, 90] (sobrante 67)
          Cabina 3: [0, 90] (sobrante 67) y [120, 180] (sobrante 37)
      - Best-Fit gana [120, 180] en Cabina 3 (sobrante 37 < 67).
      - Máquina libre en [120, 143] (las citas 1 y 2 no usan máquina).
      - Resultado esperado: Cabina 3, inicio = 120.

    Solicitud 4: Depilación mediana (Delta = 5 + 20 + 5 + 5 = 35 min, m = 1).
      - En Cabina 3 queda hueco [143, 180] (37 min -> sobrante 2 min!), pero en [143, 178] la máquina
        SÍ está libre (la cita 3 terminó en 143).
      - Resultado esperado: Cabina 3, inicio = 143 (sobrante 2 min).
    """
    buffers = [IntervaloBuffer(90.0, 120.0)]
    agenda: list[CitaProgramada] = []

    # Solicitud 1
    op1 = recomendar_franjas(procs_ejemplo["facial"], agenda, buffers, params_base)[0]
    assert op1.cabina == 1
    assert op1.inicio_programado == 120.0
    assert op1.sobrante_hueco == 2.0
    agenda.append(CitaProgramada(op1.cabina, op1.inicio_programado, op1.delta_bloque, op1.usa_maquina))

    # Solicitud 2
    op2 = recomendar_franjas(procs_ejemplo["facial"], agenda, buffers, params_base)[0]
    assert op2.cabina == 2
    assert op2.inicio_programado == 120.0
    assert op2.carga_cabina == 0.0
    agenda.append(CitaProgramada(op2.cabina, op2.inicio_programado, op2.delta_bloque, op2.usa_maquina))

    # Solicitud 3
    op3 = recomendar_franjas(procs_ejemplo["laser_peq"], agenda, buffers, params_base)[0]
    assert op3.cabina == 3
    assert op3.inicio_programado == 120.0
    assert op3.sobrante_hueco == 37.0
    agenda.append(CitaProgramada(op3.cabina, op3.inicio_programado, op3.delta_bloque, op3.usa_maquina))

    # Solicitud 4
    op4 = recomendar_franjas(procs_ejemplo["laser_med"], agenda, buffers, params_base)[0]
    assert op4.cabina == 3
    assert op4.inicio_programado == 143.0
    assert op4.sobrante_hueco == 2.0
    agenda.append(CitaProgramada(op4.cabina, op4.inicio_programado, op4.delta_bloque, op4.usa_maquina))

    es_valida, errores = validar_agenda_factible(agenda, buffers, params_base.T)
    assert es_valida, f"Agenda inválida: {errores}"


def test_maquina_ocupada_impide_solapamiento_entre_cabinas(params_base, procs_ejemplo):
    """Si Cabina 1 tiene depilación en [0, 35], una nueva depilación en Cabina 2 NO puede iniciar en 0."""
    buffers = []
    # Cita 1 en Cabina 1 usando máquina de 0 a 35
    cita1 = CitaProgramada(cabina=1, inicio_programado=0.0, delta_bloque=35.0, usa_maquina=True)
    # Llenamos Cabina 1 de 35 a 180 para obligar a ir a Cabina 2 o 3
    cita2 = CitaProgramada(cabina=1, inicio_programado=35.0, delta_bloque=145.0, usa_maquina=False)

    opciones = recomendar_franjas(
        procs_ejemplo["laser_peq"],  # Delta = 23 min, usa_maquina = True
        [cita1, cita2],
        buffers,
        params_base,
    )
    assert len(opciones) > 0
    mejor = opciones[0]
    assert mejor.cabina == 2
    # Como la máquina está ocupada en [0, 35], el primer inicio válido en rejilla de 5 min es t = 35
    assert mejor.inicio_programado == 35.0


def test_sin_franjas_factibles_retorna_lista_vacia(params_base, procs_ejemplo):
    # Ocupar las 3 cabinas toda la jornada T = 180
    agenda = [
        CitaProgramada(1, 0.0, 180.0, False),
        CitaProgramada(2, 0.0, 180.0, False),
        CitaProgramada(3, 0.0, 180.0, False),
    ]
    opciones = recomendar_franjas(procs_ejemplo["facial"], agenda, [], params_base)
    assert opciones == []


def test_calculo_z_verificado_manualmente(params_base):
    """Verificación manual de Z1, Z2, Z3 y Z (T = 180, w1=1, w2=2, w3=0.5):
    - Cita 1 (Cabina 1): s=0, llegada a=-5 (llegó antes -> max(a, s)=0), inicio I=5, fin=60.
        Espera = 5 - 0 = 5. Duración efectiva = 55. F_1 = 60.
    - Cita 2 (Cabina 1): s=60, llegada a=68 (tarde pero <= tau=15 -> max(a, s)=68), inicio I=70, fin=130.
        Espera = 70 - 68 = 2. Duración efectiva = 60. F_1 = 130.
    - Cita 3 (Cabina 2): s=100, llegada a=100, inicio I=100, fin=195 (se pasa 15 min de T=180).
        Espera = 0. Duración efectiva = 95. F_2 = 195.
    - Cita 4 (Cabina 3): cancelada por tolerancia -> excluida de Z1, F_3 = 0, U_3 = 0.

    Resultados esperados:
    - Citas atendidas = 3, excluidas = 1
    - Z1 = (5 + 2 + 0) / 3 = 7 / 3
    - Extras por cabina: Cab 1 = 0, Cab 2 = 15, Cab 3 = 0 -> Z2 = 15 / 3 = 5.0
    - U_c por cabina: U_1 = 115, U_2 = 95, U_3 = 0
      Inactivos (T - U_c): Cab 1 = 65, Cab 2 = 85, Cab 3 = 180 -> Z3 = (65 + 85 + 180) / 3 = 110.0
    - Z = 1.0*(7/3) + 2.0*(5.0) + 0.5*(110.0) = 2.333333... + 10 + 55 = 67.333333...
    """
    params = Parametros(
        rho=5.0, delta=5.0, k=1.0, tau=15.0, T=180.0,
        w1=1.0, w2=2.0, w3=0.5,
    )
    ejecutadas = [
        CitaEjecutada(
            cita=CitaProgramada(1, 0.0, 60.0, False),
            llegada_real=-5.0,
            inicio_real=5.0,
            fin_real=60.0,
            estado="finalizada",
        ),
        CitaEjecutada(
            cita=CitaProgramada(1, 60.0, 60.0, False),
            llegada_real=68.0,
            inicio_real=70.0,
            fin_real=130.0,
            estado="finalizada",
        ),
        CitaEjecutada(
            cita=CitaProgramada(2, 100.0, 80.0, False),
            llegada_real=100.0,
            inicio_real=100.0,
            fin_real=195.0,
            estado="finalizada",
        ),
        CitaEjecutada(
            cita=CitaProgramada(3, 30.0, 40.0, False, estado="cancelada_tolerancia"),
            llegada_real=50.0,
            inicio_real=None,
            fin_real=None,
            estado="cancelada_tolerancia",
        ),
    ]

    res = calcular_funcion_objetivo(ejecutadas, params)
    assert res.citas_atendidas == 3
    assert res.citas_excluidas == 1
    assert res.z1 == pytest.approx(7.0 / 3.0)
    assert res.z2 == pytest.approx(5.0)
    assert res.z3 == pytest.approx(110.0)
    assert res.z == pytest.approx((7.0 / 3.0) + 10.0 + 55.0)
