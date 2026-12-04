"""Motor de ejecución simulado (Sección 7.3 de la especificación).

Usa exactamente la misma lógica y código de cálculo de Z que el módulo de ejecución real
(`simular_ejecucion_determinista` -> `calcular_funcion_objetivo`).
"""

from dataclasses import dataclass, field
from typing import Dict, List, Sequence

from ejecucion import simular_ejecucion_determinista
from nucleo import IntervaloBuffer, Parametros, Procedimiento
from .generador import (
    ConfiguracionGenerador,
    JornadaSimulada,
    generar_lote_jornadas,
)
from .metodos import contar_conflictos_agenda, planear_jornada_por_metodo


@dataclass(frozen=True)
class ResultadoReplica:
    """Resultados completos de una réplica simulada para un método dado."""

    indice_replica: int
    metodo: str
    escenario: str
    z1: float
    z2: float
    z3: float
    z: float
    citas_solicitadas: int
    citas_agendadas: int
    citas_rechazadas: int
    citas_atendidas: int
    citas_excluidas: int
    conflictos_total: int
    detalle_conflictos: Dict[str, int] = field(default_factory=dict)

    def a_dict(self) -> Dict:
        return {
            "indice_replica": self.indice_replica,
            "metodo": self.metodo,
            "escenario": self.escenario,
            "z1": self.z1,
            "z2": self.z2,
            "z3": self.z3,
            "z": self.z,
            "citas_solicitadas": self.citas_solicitadas,
            "citas_agendadas": self.citas_agendadas,
            "citas_rechazadas": self.citas_rechazadas,
            "citas_atendidas": self.citas_atendidas,
            "citas_excluidas": self.citas_excluidas,
            "conflictos_total": self.conflictos_total,
            "detalle_conflictos": dict(self.detalle_conflictos),
        }


def simular_metodo_sobre_jornadas(
    metodo: str,
    jornadas: Sequence[JornadaSimulada],
    procedimientos: Sequence[Procedimiento],
    buffers: Sequence[IntervaloBuffer],
    parametros: Parametros,
) -> List[ResultadoReplica]:
    """Evalúa un método (M1..M4) sobre exactamente las mismas jornadas simuladas."""
    procs_por_id = {p.id: p for p in procedimientos}
    resultados: List[ResultadoReplica] = []

    for jornada in jornadas:
        # Mapa por orden_llegada para recuperar desfase y duración real de las citas agendadas
        sol_por_id = {sol.orden_llegada + 1: sol for sol in jornada.solicitudes}

        citas_agendadas, rechazadas = planear_jornada_por_metodo(
            metodo=metodo,
            solicitudes=jornada.solicitudes,
            procedimientos_por_id=procs_por_id,
            buffers=buffers,
            parametros=parametros,
        )

        conflictos = contar_conflictos_agenda(citas_agendadas, buffers, parametros.T)

        desfases = [sol_por_id[int(c.id)].desfase for c in citas_agendadas]
        duraciones = [sol_por_id[int(c.id)].duracion_real for c in citas_agendadas]

        _, res_z = simular_ejecucion_determinista(
            citas_programadas=citas_agendadas,
            desfases_por_cita=desfases,
            duraciones_reales_por_cita=duraciones,
            parametros=parametros,
        )

        resultados.append(
            ResultadoReplica(
                indice_replica=jornada.indice_replica,
                metodo=metodo,
                escenario=jornada.escenario,
                z1=res_z.z1,
                z2=res_z.z2,
                z3=res_z.z3,
                z=res_z.z,
                citas_solicitadas=len(jornada.solicitudes),
                citas_agendadas=len(citas_agendadas),
                citas_rechazadas=len(rechazadas),
                citas_atendidas=res_z.citas_atendidas,
                citas_excluidas=res_z.citas_excluidas,
                conflictos_total=conflictos["total"],
                detalle_conflictos=conflictos,
            )
        )

    return resultados


def ejecutar_experimento_simulacion(
    procedimientos: Sequence[Procedimiento],
    buffers: Sequence[IntervaloBuffer],
    parametros: Parametros,
    escenario: str = "normal",
    num_replicas: int = 500,
    semilla: int = 42,
    metodos: Sequence[str] = ("M1", "M2", "M3", "M4"),
    config_generador: ConfiguracionGenerador | None = None,
    num_solicitudes_override: int | None = None,
) -> Dict[str, List[ResultadoReplica]]:
    """Genera N jornadas con semilla fija y evalúa todos los métodos solicitados sobre ellas."""
    jornadas = generar_lote_jornadas(
        procedimientos=procedimientos,
        escenario=escenario,
        num_replicas=num_replicas,
        semilla=semilla,
        config=config_generador,
        num_solicitudes_override=num_solicitudes_override,
    )

    resultados_por_metodo: Dict[str, List[ResultadoReplica]] = {}
    for metodo in metodos:
        resultados_por_metodo[metodo] = simular_metodo_sobre_jornadas(
            metodo=metodo,
            jornadas=jornadas,
            procedimientos=procedimientos,
            buffers=buffers,
            parametros=parametros,
        )
    return resultados_por_metodo
