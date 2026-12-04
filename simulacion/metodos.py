"""Métodos de agendamiento comparados en el simulador (Sección 7.2).

- M1, estilo EstetiCloud: primer hueco libre por orden de llegada, duración nominal mu,
  sin buffers ni alistamiento, sin validar capacidad (permite sobreagendar).
- M2, primer hueco con validación: primer hueco libre por orden de llegada,
  respetando cabinas, máquina láser, buffers B y tiempos base (k = 0).
- M3, heurística sin buffer (k = 0): Best-Fit + Least-Loaded sin margen de seguridad.
- M4, heurística completa: Best-Fit + Least-Loaded con todos los parámetros activos.
"""

from dataclasses import replace
from typing import Dict, Iterable, List, Sequence, Tuple

from nucleo import (
    CABINAS_SEDE,
    CitaProgramada,
    IntervaloBuffer,
    Parametros,
    Procedimiento,
    calcular_carga_cabina,
    calcular_delta,
    es_franja_factible,
    intervalos_se_solapan,
    recomendar_franjas,
)
from .generador import SolicitudSimulada

DESCRIPCIONES_METODOS: Dict[str, str] = {
    "M1": "M1 — Estilo EstetiCloud (primer hueco, duración μ, sin buffers/alistamiento, permite sobreagendar)",
    "M2": "M2 — Primer hueco con validación (respeta cabinas, máquina y buffers, k = 0)",
    "M3": "M3 — Heurística sin margen de seguridad (Best-Fit + Least-Loaded, k = 0)",
    "M4": "M4 — Heurística completa (Best-Fit + Least-Loaded con k·σ, ρ y δ)",
}


def contar_conflictos_agenda(
    citas: Iterable[CitaProgramada],
    buffers: Iterable[IntervaloBuffer],
    T: float,
) -> Dict[str, int]:
    """Cuenta detalladamente los conflictos operativos en una agenda planeada."""
    activas = [c for c in citas if c.esta_activa_en_agenda]
    buffers_lista = list(buffers)

    solapamientos_cabina = 0
    colisiones_maquina = 0
    invasiones_buffer = 0
    excesos_cierre = 0

    for c in activas:
        if c.fin_programado > T + 1e-9:
            excesos_cierre += 1
        for buf in buffers_lista:
            if intervalos_se_solapan(c.inicio_programado, c.fin_programado, buf.inicio, buf.fin):
                invasiones_buffer += 1

    for i in range(len(activas)):
        for j in range(i + 1, len(activas)):
            c1, c2 = activas[i], activas[j]
            if intervalos_se_solapan(
                c1.inicio_programado,
                c1.fin_programado,
                c2.inicio_programado,
                c2.fin_programado,
            ):
                if c1.cabina == c2.cabina:
                    solapamientos_cabina += 1
                if c1.usa_maquina and c2.usa_maquina:
                    colisiones_maquina += 1

    # Instantes con más de 3 citas en paralelo
    exceso_paralelo = 0
    puntos = sorted({c.inicio_programado for c in activas} | {c.fin_programado for c in activas})
    for idx in range(len(puntos) - 1):
        mid = 0.5 * (puntos[idx] + puntos[idx + 1])
        en_paralelo = sum(1 for c in activas if c.inicio_programado <= mid < c.fin_programado)
        if en_paralelo > len(CABINAS_SEDE):
            exceso_paralelo += 1

    total = (
        solapamientos_cabina
        + colisiones_maquina
        + invasiones_buffer
        + excesos_cierre
        + exceso_paralelo
    )
    return {
        "solapamientos_cabina": solapamientos_cabina,
        "colisiones_maquina": colisiones_maquina,
        "invasiones_buffer": invasiones_buffer,
        "excesos_cierre": excesos_cierre,
        "exceso_paralelo": exceso_paralelo,
        "total": total,
    }


def _asignar_m1_esteticloud(
    solicitudes: Sequence[SolicitudSimulada],
    procedimientos_por_id: Dict[int, Procedimiento],
    parametros: Parametros,
) -> Tuple[List[CitaProgramada], List[SolicitudSimulada]]:
    """M1: primer hueco libre por orden de llegada, duración nominal mu,
    sin buffers ni alistamiento, sin validar capacidad (permite sobreagendar).
    """
    agenda: List[CitaProgramada] = []
    paso = float(parametros.paso_rejilla)
    T = float(parametros.T)

    for idx, sol in enumerate(solicitudes):
        proc = procedimientos_por_id[sol.procedimiento_id]
        dur_nominal = float(proc.mu)

        # Buscar primer instante en rejilla [0, T - mu] donde alguna cabina no tenga cita propia
        asignada = False
        s_cand = 0.0
        while s_cand + dur_nominal <= T + 1e-9:
            for cab in CABINAS_SEDE:
                libre_en_cab = all(
                    not intervalos_se_solapan(
                        s_cand,
                        s_cand + dur_nominal,
                        c.inicio_programado,
                        c.fin_programado,
                    )
                    for c in agenda
                    if c.cabina == cab
                )
                if libre_en_cab:
                    agenda.append(
                        CitaProgramada(
                            id=idx + 1,
                            cabina=cab,
                            inicio_programado=round(s_cand, 6),
                            delta_bloque=dur_nominal,
                            usa_maquina=proc.usa_maquina,
                            cliente=f"Sim_{idx + 1}",
                            procedimiento_nombre=proc.nombre,
                        )
                    )
                    asignada = True
                    break
            if asignada:
                break
            s_cand = round(s_cand + paso, 6)

        # Si ya no cabe sin solapamiento, M1 permite sobreagendar sin validar capacidad ni máquina
        if not asignada:
            # Elige la cabina con menor carga acumulada y sobreagenda en el primer hueco parcial o t=0
            cab_sobre = min(CABINAS_SEDE, key=lambda c: (calcular_carga_cabina(c, agenda), c))
            citas_cab = [c for c in agenda if c.cabina == cab_sobre]
            # Buscar el inicio menos congestionado dentro de [0, max(0, T - dur_nominal)]
            limite = max(0.0, T - dur_nominal)
            mejor_t = 0.0
            menor_solape = float("inf")
            t_probe = 0.0
            while t_probe <= limite + 1e-9:
                solapes = sum(
                    1
                    for c in citas_cab
                    if intervalos_se_solapan(
                        t_probe,
                        t_probe + dur_nominal,
                        c.inicio_programado,
                        c.fin_programado,
                    )
                )
                if solapes < menor_solape:
                    menor_solape = solapes
                    mejor_t = t_probe
                    if solapes == 0:
                        break
                t_probe = round(t_probe + paso, 6)

            agenda.append(
                CitaProgramada(
                    id=idx + 1,
                    cabina=cab_sobre,
                    inicio_programado=round(mejor_t, 6),
                    delta_bloque=dur_nominal,
                    usa_maquina=proc.usa_maquina,
                    cliente=f"Sim_{idx + 1}",
                    procedimiento_nombre=proc.nombre,
                )
            )

    # M1 nunca rechaza (sobreagenda todo lo que llega)
    return agenda, []


def _asignar_m2_primer_hueco_validado(
    solicitudes: Sequence[SolicitudSimulada],
    procedimientos_por_id: Dict[int, Procedimiento],
    buffers: Sequence[IntervaloBuffer],
    parametros: Parametros,
) -> Tuple[List[CitaProgramada], List[SolicitudSimulada]]:
    """M2: primer hueco libre por orden de llegada respetando cabinas, máquina y buffers (k = 0)."""
    params_sin_k = replace(parametros, k=0.0)
    agenda: List[CitaProgramada] = []
    rechazadas: List[SolicitudSimulada] = []
    paso = float(params_sin_k.paso_rejilla)
    T = float(params_sin_k.T)

    for idx, sol in enumerate(solicitudes):
        proc = procedimientos_por_id[sol.procedimiento_id]
        delta_bloque = calcular_delta(proc, params_sin_k)

        asignada = False
        s_cand = 0.0
        while s_cand + delta_bloque <= T + 1e-9:
            for cab in CABINAS_SEDE:
                if es_franja_factible(
                    cabina=cab,
                    inicio=s_cand,
                    delta_bloque=delta_bloque,
                    usa_maquina=proc.usa_maquina,
                    citas_existentes=agenda,
                    buffers=buffers,
                    T=T,
                ):
                    agenda.append(
                        CitaProgramada(
                            id=idx + 1,
                            cabina=cab,
                            inicio_programado=round(s_cand, 6),
                            delta_bloque=delta_bloque,
                            usa_maquina=proc.usa_maquina,
                            cliente=f"Sim_{idx + 1}",
                            procedimiento_nombre=proc.nombre,
                        )
                    )
                    asignada = True
                    break
            if asignada:
                break
            s_cand = round(s_cand + paso, 6)

        if not asignada:
            rechazadas.append(sol)

    return agenda, rechazadas


def _asignar_heuristica(
    solicitudes: Sequence[SolicitudSimulada],
    procedimientos_por_id: Dict[int, Procedimiento],
    buffers: Sequence[IntervaloBuffer],
    parametros: Parametros,
) -> Tuple[List[CitaProgramada], List[SolicitudSimulada]]:
    """M3 (si k=0) y M4 (con k activo): heurística constructiva Best-Fit + Least-Loaded."""
    agenda: List[CitaProgramada] = []
    rechazadas: List[SolicitudSimulada] = []

    for idx, sol in enumerate(solicitudes):
        proc = procedimientos_por_id[sol.procedimiento_id]
        opciones = recomendar_franjas(
            procedimiento=proc,
            citas_existentes=agenda,
            buffers=buffers,
            parametros=parametros,
            max_alternativas=1,
        )
        if not opciones:
            rechazadas.append(sol)
            continue

        mejor = opciones[0]
        agenda.append(
            CitaProgramada(
                id=idx + 1,
                cabina=mejor.cabina,
                inicio_programado=mejor.inicio_programado,
                delta_bloque=mejor.delta_bloque,
                usa_maquina=mejor.usa_maquina,
                cliente=f"Sim_{idx + 1}",
                procedimiento_nombre=proc.nombre,
            )
        )

    return agenda, rechazadas


def planear_jornada_por_metodo(
    metodo: str,
    solicitudes: Sequence[SolicitudSimulada],
    procedimientos_por_id: Dict[int, Procedimiento],
    buffers: Sequence[IntervaloBuffer],
    parametros: Parametros,
) -> Tuple[List[CitaProgramada], List[SolicitudSimulada]]:
    """Ejecuta el método de agendamiento indicado sobre la secuencia de solicitudes."""
    if metodo == "M1":
        return _asignar_m1_esteticloud(solicitudes, procedimientos_por_id, parametros)
    if metodo == "M2":
        return _asignar_m2_primer_hueco_validado(
            solicitudes, procedimientos_por_id, buffers, parametros
        )
    if metodo == "M3":
        params_k0 = replace(parametros, k=0.0)
        return _asignar_heuristica(solicitudes, procedimientos_por_id, buffers, params_k0)
    if metodo == "M4":
        return _asignar_heuristica(solicitudes, procedimientos_por_id, buffers, parametros)
    raise ValueError(f"Método de simulación no reconocido: '{metodo}'. Use M1, M2, M3 o M4.")
