"""Heurística constructiva en línea (Sección 5 de la especificación).

Reglas:
1. Dimensionar: Delta = rho + mu + k * sigma + m * delta.
2. Filtrar franjas factibles por cabina sobre la rejilla dentro de cada hueco.
3. Best-Fit: menor tiempo libre sobrante en el hueco que ocupa (tamaño del hueco - Delta).
   Los buffers y los límites de la jornada [0, T] cuentan como bordes del hueco.
4. Least-Loaded: en empate de Best-Fit, cabina con menos minutos reservados en el día.
5. Empate residual: hora más temprana y luego cabina de menor número.
"""

from typing import Iterable, List, Optional, Tuple

from .modelos import (
    CABINAS_SEDE,
    CitaProgramada,
    IntervaloBuffer,
    OpcionCandidata,
    Parametros,
    Procedimiento,
)
from .restricciones import (
    TOLERANCIA_FLOAT,
    calcular_delta_desglosado,
    es_franja_factible,
)


def _fusionar_intervalos(intervalos: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Ordena y fusiona intervalos cerrados/semiabiertos que se solapan o son adyacentes."""
    if not intervalos:
        return []
    ordenados = sorted(intervalos, key=lambda par: (par[0], par[1]))
    fusionados: List[Tuple[float, float]] = [ordenados[0]]
    for ini, fin in ordenados[1:]:
        ult_ini, ult_fin = fusionados[-1]
        if ini <= ult_fin + TOLERANCIA_FLOAT:
            fusionados[-1] = (ult_ini, max(ult_fin, fin))
        else:
            fusionados.append((ini, fin))
    return fusionados


def obtener_huecos_cabina(
    cabina: int,
    citas_existentes: Iterable[CitaProgramada],
    buffers: Iterable[IntervaloBuffer],
    T: float,
) -> List[Tuple[float, float]]:
    """Calcula los huecos libres [h_inicio, h_fin] de una cabina dentro de [0, T].

    Los buffers B, las citas activas de esa cabina y los bordes 0 y T delimitan los huecos.
    """
    ocupados: List[Tuple[float, float]] = []

    for buf in buffers:
        ini = max(0.0, buf.inicio)
        fin = min(T, buf.fin)
        if fin > ini + TOLERANCIA_FLOAT:
            ocupados.append((ini, fin))

    for cita in citas_existentes:
        if not cita.esta_activa_en_agenda or cita.cabina != cabina:
            continue
        ini = max(0.0, cita.inicio_programado)
        fin = min(T, cita.fin_programado)
        if fin > ini + TOLERANCIA_FLOAT:
            ocupados.append((ini, fin))

    fusionados = _fusionar_intervalos(ocupados)

    huecos: List[Tuple[float, float]] = []
    cursor = 0.0
    for ini, fin in fusionados:
        if ini > cursor + TOLERANCIA_FLOAT:
            huecos.append((cursor, ini))
        cursor = max(cursor, fin)

    if T > cursor + TOLERANCIA_FLOAT:
        huecos.append((cursor, T))

    return huecos


def calcular_carga_cabina(
    cabina: int,
    citas_existentes: Iterable[CitaProgramada],
) -> float:
    """Retorna el total de minutos reservados en la cabina hasta ese momento."""
    return sum(
        c.delta_bloque
        for c in citas_existentes
        if c.esta_activa_en_agenda and c.cabina == cabina
    )


def recomendar_franjas(
    procedimiento: Procedimiento,
    citas_existentes: Iterable[CitaProgramada],
    buffers: Iterable[IntervaloBuffer],
    parametros: Parametros,
    max_alternativas: Optional[int] = 5,
) -> List[OpcionCandidata]:
    """Ejecuta la heurística constructiva en línea y devuelve opciones ordenadas.

    - opciones[0] es la mejor recomendación según Best-Fit -> Least-Loaded -> hora -> cabina.
    - Si no existe ninguna franja factible ese día, devuelve una lista vacía [].
    """
    citas_lista = list(citas_existentes)
    buffers_lista = list(buffers)

    desglose = calcular_delta_desglosado(procedimiento, parametros)
    delta_bloque = desglose["total"]
    paso = float(parametros.paso_rejilla)

    candidatas: List[OpcionCandidata] = []

    for cabina in CABINAS_SEDE:
        carga_actual = calcular_carga_cabina(cabina, citas_lista)
        huecos = obtener_huecos_cabina(cabina, citas_lista, buffers_lista, parametros.T)

        for h_ini, h_fin in huecos:
            tam_hueco = h_fin - h_ini
            if tam_hueco + TOLERANCIA_FLOAT < delta_bloque:
                continue

            sobrante = max(0.0, tam_hueco - delta_bloque)

            # Rejilla de paso_rejilla minutos dentro de cada hueco
            indice = 0
            while True:
                s_n = round(h_ini + indice * paso, 6)
                if s_n + delta_bloque > h_fin + TOLERANCIA_FLOAT:
                    break

                if es_franja_factible(
                    cabina=cabina,
                    inicio=s_n,
                    delta_bloque=delta_bloque,
                    usa_maquina=procedimiento.usa_maquina,
                    citas_existentes=citas_lista,
                    buffers=buffers_lista,
                    T=parametros.T,
                ):
                    candidatas.append(
                        OpcionCandidata(
                            cabina=cabina,
                            inicio_programado=s_n,
                            delta_bloque=delta_bloque,
                            desglose_delta=dict(desglose),
                            sobrante_hueco=round(sobrante, 6),
                            carga_cabina=round(carga_actual, 6),
                            usa_maquina=procedimiento.usa_maquina,
                            hueco_inicio=h_ini,
                            hueco_fin=h_fin,
                        )
                    )
                indice += 1

    # Orden: 1) Best-Fit (menor sobrante_hueco), 2) Least-Loaded (menor carga_cabina),
    #        3) hora más temprana, 4) cabina de menor número.
    candidatas.sort(
        key=lambda op: (
            round(op.sobrante_hueco, 6),
            round(op.carga_cabina, 6),
            round(op.inicio_programado, 6),
            op.cabina,
        )
    )

    if max_alternativas is not None:
        return candidatas[:max_alternativas]
    return candidatas
