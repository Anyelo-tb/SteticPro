"""Cálculo del bloque reservado Delta y verificación de restricciones (Sección 4)."""

from typing import Dict, Iterable, List, Tuple

from .modelos import (
    CABINAS_SEDE,
    CitaProgramada,
    IntervaloBuffer,
    Parametros,
    Procedimiento,
)

TOLERANCIA_FLOAT = 1e-9


def intervalos_se_solapan(
    inicio_a: float,
    fin_a: float,
    inicio_b: float,
    fin_b: float,
) -> bool:
    """Retorna True si [inicio_a, fin_a) y [inicio_b, fin_b) tienen intersección positiva.

    Dos intervalos que solo se tocan en un extremo (ej. [0, 60] y [60, 120]) NO se solapan.
    """
    return (inicio_a < fin_b - TOLERANCIA_FLOAT) and (inicio_b < fin_a - TOLERANCIA_FLOAT)


def calcular_delta_desglosado(
    procedimiento: Procedimiento,
    parametros: Parametros,
) -> Dict[str, float]:
    """Calcula Delta = rho + mu + k * sigma + m * delta y retorna cada componente.

    Si m = 0 (usa_maquina is False), el término de delta no aplica (vale 0.0).
    """
    termino_sigma = parametros.k * procedimiento.sigma
    termino_maquina = parametros.delta if procedimiento.usa_maquina else 0.0
    total = parametros.rho + procedimiento.mu + termino_sigma + termino_maquina
    return {
        "rho": float(parametros.rho),
        "mu": float(procedimiento.mu),
        "k_sigma": float(termino_sigma),
        "m_delta": float(termino_maquina),
        "total": float(total),
    }


def calcular_delta(procedimiento: Procedimiento, parametros: Parametros) -> float:
    """Calcula el tamaño total del bloque reservado Delta en minutos."""
    return calcular_delta_desglosado(procedimiento, parametros)["total"]


def es_franja_factible(
    cabina: int,
    inicio: float,
    delta_bloque: float,
    usa_maquina: bool,
    citas_existentes: Iterable[CitaProgramada],
    buffers: Iterable[IntervaloBuffer],
    T: float,
) -> bool:
    """Verifica las 5 restricciones de la Sección 4.3 para una cita candidata (s_n, c_n)."""
    if cabina not in CABINAS_SEDE:
        return False

    fin = inicio + delta_bloque

    # Restricción 4: s_n >= 0
    if inicio < -TOLERANCIA_FLOAT:
        return False

    # Restricción 5: s_n + Delta <= T
    if fin > T + TOLERANCIA_FLOAT:
        return False

    # Restricción 3: Ninguna cita se solapa con los bloques buffer B
    for buf in buffers:
        if intervalos_se_solapan(inicio, fin, buf.inicio, buf.fin):
            return False

    # Restricción 1 (por cabina) y Restricción 2 (máquina láser compartida)
    for cita in citas_existentes:
        if not cita.esta_activa_en_agenda:
            continue
        if cita.cabina == cabina:
            if intervalos_se_solapan(inicio, fin, cita.inicio_programado, cita.fin_programado):
                return False
        if usa_maquina and cita.usa_maquina:
            if intervalos_se_solapan(inicio, fin, cita.inicio_programado, cita.fin_programado):
                return False

    return True


def validar_agenda_factible(
    citas: Iterable[CitaProgramada],
    buffers: Iterable[IntervaloBuffer],
    T: float,
) -> Tuple[bool, List[str]]:
    """Audita una agenda completa contra todas las restricciones del modelo (Secciones 4.3 y 11)."""
    errores: List[str] = []
    activas = [c for c in citas if c.esta_activa_en_agenda]

    for idx, c in enumerate(activas):
        if c.cabina not in CABINAS_SEDE:
            errores.append(f"Cita {idx}: cabina {c.cabina} inválida.")
        if c.inicio_programado < -TOLERANCIA_FLOAT:
            errores.append(f"Cita {idx}: inicio {c.inicio_programado} < 0.")
        if c.fin_programado > T + TOLERANCIA_FLOAT:
            errores.append(f"Cita {idx}: fin {c.fin_programado} > T ({T}).")
        for buf in buffers:
            if intervalos_se_solapan(c.inicio_programado, c.fin_programado, buf.inicio, buf.fin):
                errores.append(
                    f"Cita {idx} [{c.inicio_programado}, {c.fin_programado}] "
                    f"invade buffer [{buf.inicio}, {buf.fin}]."
                )

    # Verificar pares de citas activas (solapamiento en misma cabina o doble uso de máquina)
    for i in range(len(activas)):
        for j in range(i + 1, len(activas)):
            c1, c2 = activas[i], activas[j]
            if intervalos_se_solapan(
                c1.inicio_programado, c1.fin_programado,
                c2.inicio_programado, c2.fin_programado,
            ):
                if c1.cabina == c2.cabina:
                    errores.append(
                        f"Solapamiento en cabina {c1.cabina} entre citas {i} y {j}."
                    )
                if c1.usa_maquina and c2.usa_maquina:
                    errores.append(
                        f"Doble uso simultáneo de máquina láser entre citas {i} y {j}."
                    )

    # Verificar que en ningún instante haya más de 3 citas en paralelo
    puntos = sorted({c.inicio_programado for c in activas} | {c.fin_programado for c in activas})
    for k_idx in range(len(puntos) - 1):
        mid = 0.5 * (puntos[k_idx] + puntos[k_idx + 1])
        en_paralelo = sum(
            1 for c in activas if c.inicio_programado <= mid < c.fin_programado
        )
        if en_paralelo > len(CABINAS_SEDE):
            errores.append(
                f"Más de {len(CABINAS_SEDE)} citas en paralelo en t={mid}: {en_paralelo}."
            )

    return (len(errores) == 0, errores)
