"""Cálculo único de la función objetivo Z (Secciones 4.4 y 6 de la especificación).

Fórmula:
    Z = w1 * Z1 + w2 * Z2 + w3 * Z3

- Z1 (espera promedio): promedio de [I_n - max(a_n, s_n)] sobre las citas atendidas.
  Las citas canceladas o no asistidas se excluyen de Z1.
- Z2 (tiempo extra promedio): promedio sobre las 3 cabinas de max(0, F_c - T),
  donde F_c es la hora en que termina el último servicio atendido de la cabina c.
- Z3 (tiempo inactivo promedio): promedio sobre las 3 cabinas de (T - U_c),
  donde U_c es el tiempo efectivo de atención de la cabina c.

Este mismo cálculo lo usan tanto el módulo de ejecución real como el simulador.
"""

from typing import Dict, Iterable

from .modelos import CABINAS_SEDE, CitaEjecutada, Parametros, ResultadoZ


def calcular_funcion_objetivo(
    citas_ejecutadas: Iterable[CitaEjecutada],
    parametros: Parametros,
) -> ResultadoZ:
    """Evalúa Z1, Z2, Z3 y Z sobre una jornada ejecutada (real o simulada)."""
    lista = list(citas_ejecutadas)

    esperas: list[float] = []
    citas_excluidas = 0

    fin_ultimo_por_cabina: Dict[int, float] = {c: 0.0 for c in CABINAS_SEDE}
    tiempo_efectivo_por_cabina: Dict[int, float] = {c: 0.0 for c in CABINAS_SEDE}

    for item in lista:
        if not item.fue_atendida:
            citas_excluidas += 1
            continue

        assert item.llegada_real is not None
        assert item.inicio_real is not None
        assert item.fin_real is not None

        if item.fin_real < item.inicio_real:
            raise ValueError(
                f"Cita con fin_real ({item.fin_real}) < inicio_real ({item.inicio_real})."
            )
        if item.inicio_real < item.llegada_real:
            raise ValueError(
                f"Cita con inicio_real ({item.inicio_real}) < llegada_real ({item.llegada_real})."
            )

        # Espera: I_n - max(a_n, s_n)
        inicio_habilitado = max(item.llegada_real, item.cita.inicio_programado)
        espera_n = max(0.0, item.inicio_real - inicio_habilitado)
        esperas.append(espera_n)

        cab = item.cita.cabina
        duracion_efectiva = item.fin_real - item.inicio_real
        tiempo_efectivo_por_cabina[cab] += duracion_efectiva
        if item.fin_real > fin_ultimo_por_cabina[cab]:
            fin_ultimo_por_cabina[cab] = item.fin_real

    z1 = (sum(esperas) / len(esperas)) if esperas else 0.0

    num_cabinas = float(len(CABINAS_SEDE))
    extras_cabinas = {
        c: max(0.0, fin_ultimo_por_cabina[c] - parametros.T)
        for c in CABINAS_SEDE
    }
    inactivos_cabinas = {
        c: parametros.T - tiempo_efectivo_por_cabina[c]
        for c in CABINAS_SEDE
    }

    z2 = sum(extras_cabinas.values()) / num_cabinas
    z3 = sum(inactivos_cabinas.values()) / num_cabinas
    z = parametros.w1 * z1 + parametros.w2 * z2 + parametros.w3 * z3

    detalle_cabinas = {
        c: {
            "F_c": fin_ultimo_por_cabina[c],
            "U_c": tiempo_efectivo_por_cabina[c],
            "tiempo_extra": extras_cabinas[c],
            "tiempo_inactivo": inactivos_cabinas[c],
        }
        for c in CABINAS_SEDE
    }

    return ResultadoZ(
        z1=z1,
        z2=z2,
        z3=z3,
        z=z,
        citas_atendidas=len(esperas),
        citas_excluidas=citas_excluidas,
        detalle_cabinas=detalle_cabinas,
    )
