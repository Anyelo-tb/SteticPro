"""Generador de jornadas simuladas para SteticPro (Sección 7.1 de la especificación).

NOTA SOBRE DISTRIBUCIONES PROVISIONALES:
La especificación indica que las distribuciones concretas de desfases d_n y duraciones
reales son PENDIENTES de calibración con datos reales de la sede Manizales.
Por defecto se utilizan distribuciones provisionales (normal truncada o lognormal)
completamente parametrizables y reproducibles mediante semilla fija.
"""

from dataclasses import dataclass, field
import math
import random
from typing import Dict, List, Sequence

from nucleo import Procedimiento

ESCENARIOS_DEMANDA: Dict[str, Dict] = {
    "tranquilo": {
        "nombre": "Tranquilo",
        "num_solicitudes": 12,  # PROVISIONAL
        "descripcion": "Demanda baja (~12 solicitudes/día, uso holgado de cabinas).",
    },
    "normal": {
        "nombre": "Normal",
        "num_solicitudes": 20,  # Referencia Sección 7.1 (~20 personas/día)
        "descripcion": "Demanda habitual de referencia de la sede (~20 solicitudes/día).",
    },
    "saturado": {
        "nombre": "Saturado",
        "num_solicitudes": 30,  # PROVISIONAL
        "descripcion": "Alta demanda (~30 solicitudes/día, alta contención de cabinas y máquina).",
    },
}


@dataclass(frozen=True)
class ConfiguracionGenerador:
    """Parámetros del generador estocástico de jornadas (valores provisionales)."""

    distribucion_duracion: str = "normal_truncada"  # "normal_truncada" o "lognormal"
    media_desfase: float = -2.0      # min (negativo = llega antes en promedio, PROVISIONAL)
    desv_desfase: float = 7.0        # min (PROVISIONAL)
    min_desfase: float = -30.0       # min
    max_desfase: float = 45.0        # min
    min_duracion: float = 2.0        # min (cota inferior física para duración real)
    proporcion_laser: float = 0.45   # fracción esperada de solicitudes de depilación láser

    def __post_init__(self) -> None:
        if self.distribucion_duracion not in ("normal_truncada", "lognormal"):
            raise ValueError(
                f"Distribución de duración no soportada: {self.distribucion_duracion}"
            )
        if self.desv_desfase < 0:
            raise ValueError("desv_desfase debe ser >= 0.")
        if not (0.0 <= self.proporcion_laser <= 1.0):
            raise ValueError("proporcion_laser debe estar en [0, 1].")


@dataclass(frozen=True)
class SolicitudSimulada:
    """Una solicitud de cita dentro de una jornada simulada (en orden de llegada)."""

    orden_llegada: int
    procedimiento_id: int
    desfase: float
    duracion_real: float


@dataclass(frozen=True)
class JornadaSimulada:
    """Conjunto completo de solicitudes, desfases y duraciones reales de un día simulado."""

    indice_replica: int
    escenario: str
    solicitudes: List[SolicitudSimulada] = field(default_factory=list)


def _muestrear_normal_truncada(
    rng: random.Random,
    media: float,
    desv: float,
    minimo: float,
    maximo: float,
) -> float:
    """Muestrea una variable normal acotada en [minimo, maximo] por rechazo simple."""
    if desv <= 1e-12:
        return min(maximo, max(minimo, media))
    for _ in range(100):
        val = rng.gauss(media, desv)
        if minimo <= val <= maximo:
            return val
    return min(maximo, max(minimo, rng.gauss(media, desv)))


def _muestrear_lognormal(
    rng: random.Random,
    media: float,
    desv: float,
    minimo: float,
) -> float:
    """Muestrea una lognormal calibrada para tener media y desviación dadas."""
    if desv <= 1e-12:
        return max(minimo, media)
    varianza = desv * desv
    phi = math.log(1.0 + varianza / (media * media))
    mu_ln = math.log(media) - 0.5 * phi
    sigma_ln = math.sqrt(phi)
    return max(minimo, rng.lognormvariate(mu_ln, sigma_ln))


def generar_jornada_simulada(
    rng: random.Random,
    procedimientos: Sequence[Procedimiento],
    escenario: str = "normal",
    config: ConfiguracionGenerador | None = None,
    indice_replica: int = 0,
    num_solicitudes_override: int | None = None,
) -> JornadaSimulada:
    """Genera una única jornada simulada usando el generador `rng`."""
    if escenario not in ESCENARIOS_DEMANDA:
        raise ValueError(
            f"Escenario desconocido '{escenario}'. Opciones: {list(ESCENARIOS_DEMANDA.keys())}"
        )
    if not procedimientos:
        raise ValueError("Se requiere al menos un procedimiento para simular.")

    cfg = config or ConfiguracionGenerador()
    n_solicitudes = (
        int(num_solicitudes_override)
        if num_solicitudes_override is not None
        else int(ESCENARIOS_DEMANDA[escenario]["num_solicitudes"])
    )

    con_laser = [p for p in procedimientos if p.usa_maquina]
    sin_laser = [p for p in procedimientos if not p.usa_maquina]

    solicitudes: List[SolicitudSimulada] = []
    for idx in range(n_solicitudes):
        if con_laser and sin_laser:
            grupo = con_laser if rng.random() < cfg.proporcion_laser else sin_laser
            proc = rng.choice(grupo)
        else:
            proc = rng.choice(procedimientos)

        d_n = _muestrear_normal_truncada(
            rng=rng,
            media=cfg.media_desfase,
            desv=cfg.desv_desfase,
            minimo=cfg.min_desfase,
            maximo=cfg.max_desfase,
        )

        if cfg.distribucion_duracion == "normal_truncada":
            max_dur = max(cfg.min_duracion + 1.0, proc.mu + 4.0 * max(1.0, proc.sigma))
            dur_real = _muestrear_normal_truncada(
                rng=rng,
                media=proc.mu,
                desv=proc.sigma,
                minimo=cfg.min_duracion,
                maximo=max_dur,
            )
        else:
            dur_real = _muestrear_lognormal(
                rng=rng,
                media=proc.mu,
                desv=proc.sigma,
                minimo=cfg.min_duracion,
            )

        solicitudes.append(
            SolicitudSimulada(
                orden_llegada=idx,
                procedimiento_id=proc.id,
                desfase=round(d_n, 4),
                duracion_real=round(dur_real, 4),
            )
        )

    return JornadaSimulada(
        indice_replica=indice_replica,
        escenario=escenario,
        solicitudes=solicitudes,
    )


def generar_lote_jornadas(
    procedimientos: Sequence[Procedimiento],
    escenario: str = "normal",
    num_replicas: int = 500,
    semilla: int = 42,
    config: ConfiguracionGenerador | None = None,
    num_solicitudes_override: int | None = None,
) -> List[JornadaSimulada]:
    """Genera N jornadas reproducibles a partir de una semilla fija."""
    if num_replicas <= 0:
        raise ValueError("num_replicas debe ser mayor que 0.")
    rng = random.Random(semilla)
    return [
        generar_jornada_simulada(
            rng=rng,
            procedimientos=procedimientos,
            escenario=escenario,
            config=config,
            indice_replica=i,
            num_solicitudes_override=num_solicitudes_override,
        )
        for i in range(num_replicas)
    ]
