"""Modelos de dominio inmutables del núcleo de SteticPro.

Regla clave: este módulo no depende de SQLite ni de Streamlit.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional


CABINAS_SEDE = (1, 2, 3)

ESTADOS_CANCELADOS = frozenset({"cancelada_tolerancia", "no_asistio"})


@dataclass(frozen=True)
class Procedimiento:
    """Representa un procedimiento estético de la Tabla 1."""

    id: int
    nombre: str
    mu: float
    sigma: float
    usa_maquina: bool
    categoria: str = ""

    def __post_init__(self) -> None:
        if self.mu <= 0:
            raise ValueError("mu debe ser mayor que 0.")
        if self.sigma < 0:
            raise ValueError("sigma no puede ser negativo.")


@dataclass(frozen=True)
class Parametros:
    """Parámetros operativos y pesos de la función objetivo."""

    rho: float
    delta: float
    k: float
    tau: float
    T: float
    w1: float
    w2: float
    w3: float
    paso_rejilla: int = 5
    hora_apertura: str = "08:00"

    def __post_init__(self) -> None:
        if self.rho < 0 or self.delta < 0 or self.k < 0 or self.tau < 0:
            raise ValueError("rho, delta, k y tau deben ser no negativos.")
        if self.T <= 0:
            raise ValueError("T (hora de cierre) debe ser mayor que 0.")
        if self.w1 < 0 or self.w2 < 0 or self.w3 < 0:
            raise ValueError("Los pesos w1, w2 y w3 deben ser no negativos.")
        if self.paso_rejilla <= 0:
            raise ValueError("paso_rejilla debe ser mayor que 0.")


@dataclass(frozen=True)
class IntervaloBuffer:
    """Bloque buffer fijo no asignable [inicio, fin] dentro de la jornada."""

    inicio: float
    fin: float

    def __post_init__(self) -> None:
        if self.inicio < 0:
            raise ValueError("El inicio del buffer no puede ser negativo.")
        if self.fin <= self.inicio:
            raise ValueError("El fin del buffer debe ser mayor que el inicio.")


@dataclass(frozen=True)
class CitaProgramada:
    """Cita agendada en una cabina y franja [inicio_programado, inicio_programado + delta_bloque]."""

    cabina: int
    inicio_programado: float
    delta_bloque: float
    usa_maquina: bool
    id: Optional[int] = None
    cliente: str = ""
    procedimiento_nombre: str = ""
    estado: str = "programada"

    def __post_init__(self) -> None:
        if self.cabina not in CABINAS_SEDE:
            raise ValueError(f"Cabina inválida: {self.cabina}. Debe estar en {CABINAS_SEDE}.")
        if self.inicio_programado < 0:
            raise ValueError("inicio_programado debe ser >= 0.")
        if self.delta_bloque <= 0:
            raise ValueError("delta_bloque debe ser > 0.")

    @property
    def fin_programado(self) -> float:
        return self.inicio_programado + self.delta_bloque

    @property
    def esta_activa_en_agenda(self) -> bool:
        return self.estado not in ESTADOS_CANCELADOS


@dataclass(frozen=True)
class OpcionCandidata:
    """Opción factible devuelta por la heurística constructiva con su justificación."""

    cabina: int
    inicio_programado: float
    delta_bloque: float
    desglose_delta: Dict[str, float]
    sobrante_hueco: float
    carga_cabina: float
    usa_maquina: bool
    hueco_inicio: float
    hueco_fin: float

    @property
    def fin_programado(self) -> float:
        return self.inicio_programado + self.delta_bloque

    @property
    def tamano_hueco(self) -> float:
        return self.hueco_fin - self.hueco_inicio


@dataclass(frozen=True)
class CitaEjecutada:
    """Registro real o simulado de ejecución de una cita programada."""

    cita: CitaProgramada
    llegada_real: Optional[float]
    inicio_real: Optional[float]
    fin_real: Optional[float]
    estado: str

    @property
    def fue_atendida(self) -> bool:
        return (
            self.estado == "finalizada"
            and self.llegada_real is not None
            and self.inicio_real is not None
            and self.fin_real is not None
        )


@dataclass(frozen=True)
class ResultadoZ:
    """Resultado de la evaluación única de la función objetivo Z sobre una jornada ejecutada."""

    z1: float
    z2: float
    z3: float
    z: float
    citas_atendidas: int
    citas_excluidas: int
    detalle_cabinas: Dict[int, Dict[str, float]] = field(default_factory=dict)
