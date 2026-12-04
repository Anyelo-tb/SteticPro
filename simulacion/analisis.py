"""Análisis estadístico, diferencias pareadas, sensibilidad y exportación CSV/JSON (Sección 7.4).

Implementado con biblioteca estándar de Python para mantener el módulo `simulacion/`
ligero, determinista y libre de dependencias externas.
"""

import csv
from dataclasses import replace
import io
import json
import math
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from nucleo import IntervaloBuffer, Parametros, Procedimiento
from .generador import ConfiguracionGenerador, generar_lote_jornadas
from .motor import ResultadoReplica, simular_metodo_sobre_jornadas


def calcular_percentil(valores: Sequence[float], p: float) -> float:
    """Calcula el percentil p en [0, 100] mediante interpolación lineal (estándar R-7)."""
    if not valores:
        return 0.0
    if not (0.0 <= p <= 100.0):
        raise ValueError("El percentil p debe estar entre 0 y 100.")
    ordenados = sorted(float(v) for v in valores)
    n = len(ordenados)
    if n == 1:
        return ordenados[0]
    pos = (p / 100.0) * (n - 1)
    idx_inf = math.floor(pos)
    idx_sup = math.ceil(pos)
    if idx_inf == idx_sup:
        return ordenados[idx_inf]
    frac = pos - idx_inf
    return ordenados[idx_inf] + frac * (ordenados[idx_sup] - ordenados[idx_inf])


def calcular_estadisticos_serie(valores: Sequence[float]) -> Dict[str, float]:
    """Retorna media, desviación estándar muestral, mediana, P5 y P95 de una serie."""
    if not valores:
        return {
            "media": 0.0,
            "desv_std": 0.0,
            "mediana": 0.0,
            "p5": 0.0,
            "p95": 0.0,
        }
    datos = [float(v) for v in valores]
    n = len(datos)
    media = sum(datos) / n
    if n > 1:
        var = sum((x - media) ** 2 for x in datos) / (n - 1)
        desv = math.sqrt(max(0.0, var))
    else:
        desv = 0.0

    return {
        "media": media,
        "desv_std": desv,
        "mediana": calcular_percentil(datos, 50.0),
        "p5": calcular_percentil(datos, 5.0),
        "p95": calcular_percentil(datos, 95.0),
    }


def resumir_resultados_metodo(
    metodo: str,
    replicas: Sequence[ResultadoReplica],
) -> Dict[str, Any]:
    """Genera el resumen estadístico completo de un método sobre sus N réplicas."""
    n = len(replicas)
    escenario = replicas[0].escenario if replicas else ""

    est_z = calcular_estadisticos_serie([r.z for r in replicas])
    est_z1 = calcular_estadisticos_serie([r.z1 for r in replicas])
    est_z2 = calcular_estadisticos_serie([r.z2 for r in replicas])
    est_z3 = calcular_estadisticos_serie([r.z3 for r in replicas])

    def _prom(vals: Sequence[float]) -> float:
        return sum(vals) / len(vals) if vals else 0.0

    prom_solicitadas = _prom([r.citas_solicitadas for r in replicas])
    prom_agendadas = _prom([r.citas_agendadas for r in replicas])
    prom_rechazadas = _prom([r.citas_rechazadas for r in replicas])
    prom_atendidas = _prom([r.citas_atendidas for r in replicas])
    prom_excluidas = _prom([r.citas_excluidas for r in replicas])
    prom_conflictos = _prom([r.conflictos_total for r in replicas])
    pct_replicas_con_conflicto = (
        100.0 * sum(1 for r in replicas if r.conflictos_total > 0) / n if n > 0 else 0.0
    )

    return {
        "tipo_resultado": "simulado",
        "metodo": metodo,
        "escenario": escenario,
        "num_replicas": n,
        "Z": est_z,
        "Z1": est_z1,
        "Z2": est_z2,
        "Z3": est_z3,
        "prom_solicitadas": prom_solicitadas,
        "prom_agendadas": prom_agendadas,
        "prom_rechazadas": prom_rechazadas,
        "prom_atendidas": prom_atendidas,
        "prom_excluidas": prom_excluidas,
        "prom_conflictos": prom_conflictos,
        "pct_replicas_con_conflicto": pct_replicas_con_conflicto,
    }


def resumir_experimento(
    resultados_por_metodo: Mapping[str, Sequence[ResultadoReplica]],
) -> List[Dict[str, Any]]:
    """Construye la lista ordenada de resúmenes estadísticos por método."""
    return [
        resumir_resultados_metodo(metodo, replicas)
        for metodo, replicas in resultados_por_metodo.items()
    ]


def calcular_diferencias_pareadas(
    resultados_por_metodo: Mapping[str, Sequence[ResultadoReplica]],
    metodo_referencia: str = "M1",
    metrica: str = "z",
) -> List[Dict[str, Any]]:
    """Calcula diferencias pareadas (referencia − comparado) sobre réplicas idénticas (Sección 7.4).

    Un valor positivo en `diferencia_media` indica que el método comparado reduce `metrica`
    respecto al `metodo_referencia` (menor es mejor en Z, Z1, Z2, Z3).
    """
    if metodo_referencia not in resultados_por_metodo:
        raise ValueError(f"Método de referencia '{metodo_referencia}' no está en los resultados.")
    if metrica not in ("z", "z1", "z2", "z3"):
        raise ValueError("La métrica debe ser 'z', 'z1', 'z2' o 'z3'.")

    reps_ref = resultados_por_metodo[metodo_referencia]
    n = len(reps_ref)
    vals_ref = [float(getattr(r, metrica)) for r in reps_ref]
    media_ref = sum(vals_ref) / n if n > 0 else 0.0

    salida: List[Dict[str, Any]] = []
    for metodo, reps_comp in resultados_por_metodo.items():
        if metodo == metodo_referencia:
            continue
        if len(reps_comp) != n:
            raise ValueError("Todos los métodos deben tener el mismo número de réplicas pareadas.")

        diffs = [
            float(getattr(r_ref, metrica)) - float(getattr(r_cmp, metrica))
            for r_ref, r_cmp in zip(reps_ref, reps_comp)
        ]
        est_diff = calcular_estadisticos_serie(diffs)
        media_d = est_diff["media"]
        se = est_diff["desv_std"] / math.sqrt(n) if n > 0 else 0.0
        margen_95 = 1.96 * se
        reduccion_pct = (100.0 * media_d / media_ref) if abs(media_ref) > 1e-12 else 0.0

        salida.append(
            {
                "tipo_resultado": "simulado",
                "metodo_referencia": metodo_referencia,
                "metodo_comparado": metodo,
                "metrica": metrica.upper(),
                "num_replicas": n,
                "diferencia_media": media_d,
                "desv_std_diff": est_diff["desv_std"],
                "ic95_inf": media_d - margen_95,
                "ic95_sup": media_d + margen_95,
                "reduccion_pct": reduccion_pct,
            }
        )
    return salida


def ejecutar_analisis_sensibilidad(
    procedimientos: Sequence[Procedimiento],
    buffers: Sequence[IntervaloBuffer],
    parametros_base: Parametros,
    parametro_variado: str,
    valores: Sequence[Any],
    escenario: str = "normal",
    num_replicas: int = 100,
    semilla: int = 42,
    metodo: str = "M4",
    config_generador: ConfiguracionGenerador | None = None,
) -> List[Dict[str, Any]]:
    """Ejecuta un barrido pareado de sensibilidad sobre `k`, `tau` o `pesos` (Sección 7.4).

    Usa exactamente las mismas jornadas generadas con `semilla` para aislar el efecto
    puro del parámetro variado.
    """
    if parametro_variado not in ("k", "tau", "pesos"):
        raise ValueError("parametro_variado debe ser 'k', 'tau' o 'pesos'.")
    if not valores:
        raise ValueError("Debe proporcionar al menos un valor para el análisis de sensibilidad.")

    jornadas = generar_lote_jornadas(
        procedimientos=procedimientos,
        escenario=escenario,
        num_replicas=num_replicas,
        semilla=semilla,
        config=config_generador,
    )

    filas: List[Dict[str, Any]] = []
    for val in valores:
        if parametro_variado == "k":
            p_mod = replace(parametros_base, k=float(val))
            etiqueta = f"k = {float(val):g}"
        elif parametro_variado == "tau":
            p_mod = replace(parametros_base, tau=float(val))
            etiqueta = f"τ = {float(val):g} min"
        else:
            w1, w2, w3 = (float(val[0]), float(val[1]), float(val[2]))
            p_mod = replace(parametros_base, w1=w1, w2=w2, w3=w3)
            etiqueta = f"(w₁={w1:g}, w₂={w2:g}, w₃={w3:g})"

        reps = simular_metodo_sobre_jornadas(
            metodo=metodo,
            jornadas=jornadas,
            procedimientos=procedimientos,
            buffers=buffers,
            parametros=p_mod,
        )
        res = resumir_resultados_metodo(metodo, reps)
        filas.append(
            {
                "tipo_resultado": "simulado",
                "parametro": parametro_variado,
                "valor_etiqueta": etiqueta,
                "metodo": metodo,
                "escenario": escenario,
                "num_replicas": num_replicas,
                "Z_media": round(res["Z"]["media"], 3),
                "Z_mediana": round(res["Z"]["mediana"], 3),
                "Z_p95": round(res["Z"]["p95"], 3),
                "Z1_media": round(res["Z1"]["media"], 3),
                "Z2_media": round(res["Z2"]["media"], 3),
                "Z3_media": round(res["Z3"]["media"], 3),
                "prom_agendadas": round(res["prom_agendadas"], 2),
                "prom_rechazadas": round(res["prom_rechazadas"], 2),
                "prom_atendidas": round(res["prom_atendidas"], 2),
                "prom_conflictos": round(res["prom_conflictos"], 3),
            }
        )
    return filas


def construir_tabla_resumen_plana(
    resumenes: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Convierte los resúmenes anidados en filas planas listas para tabla o CSV."""
    filas: List[Dict[str, Any]] = []
    for r in resumenes:
        fila: Dict[str, Any] = {
            "tipo_resultado": "simulado",
            "metodo": r["metodo"],
            "escenario": r["escenario"],
            "num_replicas": r["num_replicas"],
        }
        for metrica in ("Z", "Z1", "Z2", "Z3"):
            est = r[metrica]
            fila[f"{metrica}_media"] = round(est["media"], 4)
            fila[f"{metrica}_desv_std"] = round(est["desv_std"], 4)
            fila[f"{metrica}_mediana"] = round(est["mediana"], 4)
            fila[f"{metrica}_p5"] = round(est["p5"], 4)
            fila[f"{metrica}_p95"] = round(est["p95"], 4)
        fila["prom_solicitadas"] = round(r["prom_solicitadas"], 2)
        fila["prom_agendadas"] = round(r["prom_agendadas"], 2)
        fila["prom_rechazadas"] = round(r["prom_rechazadas"], 2)
        fila["prom_atendidas"] = round(r["prom_atendidas"], 2)
        fila["prom_excluidas"] = round(r["prom_excluidas"], 2)
        fila["prom_conflictos"] = round(r["prom_conflictos"], 3)
        fila["pct_replicas_con_conflicto"] = round(r["pct_replicas_con_conflicto"], 2)
        filas.append(fila)
    return filas


def exportar_replicas_csv(
    resultados_por_metodo: Mapping[str, Sequence[ResultadoReplica]],
) -> str:
    """Exporta los resultados de todas las réplicas y métodos a una cadena CSV."""
    buffer = io.StringIO()
    campos = [
        "tipo_resultado",
        "metodo",
        "escenario",
        "indice_replica",
        "z",
        "z1",
        "z2",
        "z3",
        "citas_solicitadas",
        "citas_agendadas",
        "citas_rechazadas",
        "citas_atendidas",
        "citas_excluidas",
        "conflictos_total",
        "solapamientos_cabina",
        "colisiones_maquina",
        "invasiones_buffer",
        "excesos_cierre",
        "exceso_paralelo",
    ]
    writer = csv.DictWriter(buffer, fieldnames=campos)
    writer.writeheader()
    for metodo, replicas in resultados_por_metodo.items():
        for r in replicas:
            det = r.detalle_conflictos
            writer.writerow(
                {
                    "tipo_resultado": "simulado",
                    "metodo": metodo,
                    "escenario": r.escenario,
                    "indice_replica": r.indice_replica,
                    "z": round(r.z, 6),
                    "z1": round(r.z1, 6),
                    "z2": round(r.z2, 6),
                    "z3": round(r.z3, 6),
                    "citas_solicitadas": r.citas_solicitadas,
                    "citas_agendadas": r.citas_agendadas,
                    "citas_rechazadas": r.citas_rechazadas,
                    "citas_atendidas": r.citas_atendidas,
                    "citas_excluidas": r.citas_excluidas,
                    "conflictos_total": r.conflictos_total,
                    "solapamientos_cabina": det.get("solapamientos_cabina", 0),
                    "colisiones_maquina": det.get("colisiones_maquina", 0),
                    "invasiones_buffer": det.get("invasiones_buffer", 0),
                    "excesos_cierre": det.get("excesos_cierre", 0),
                    "exceso_paralelo": det.get("exceso_paralelo", 0),
                }
            )
    return buffer.getvalue()


def exportar_resumen_csv(resumenes: Sequence[Dict[str, Any]]) -> str:
    """Exporta la tabla resumen estadística (media, desv, mediana, P5, P95) a CSV."""
    filas = construir_tabla_resumen_plana(resumenes)
    buffer = io.StringIO()
    if not filas:
        return ""
    writer = csv.DictWriter(buffer, fieldnames=list(filas[0].keys()))
    writer.writeheader()
    writer.writerows(filas)
    return buffer.getvalue()


def exportar_experimento_json(
    configuracion: Dict[str, Any],
    resumenes: Sequence[Dict[str, Any]],
    resultados_por_metodo: Mapping[str, Sequence[ResultadoReplica]],
) -> str:
    """Exporta configuración, resumen estadístico y todas las réplicas a JSON."""
    payload = {
        "tipo_resultado": "simulado",
        "configuracion": configuracion,
        "resumen": list(resumenes),
        "resultados_por_metodo": {
            metodo: [r.a_dict() for r in replicas]
            for metodo, replicas in resultados_por_metodo.items()
        },
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)
