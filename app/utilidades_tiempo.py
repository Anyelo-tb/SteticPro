"""Utilidades de conversión entre minutos desde apertura (t = 0) y hora reloj HH:MM."""

from typing import Tuple


def parsear_hora_apertura(hora_apertura: str) -> Tuple[int, int]:
    """Convierte 'HH:MM' a (horas, minutos)."""
    partes = hora_apertura.strip().split(":")
    if len(partes) != 2:
        raise ValueError(f"Formato de hora inválido: {hora_apertura}. Use HH:MM.")
    horas = int(partes[0])
    minutos = int(partes[1])
    if not (0 <= horas <= 23 and 0 <= minutos <= 59):
        raise ValueError(f"Hora fuera de rango: {hora_apertura}.")
    return horas, minutos


def minutos_a_hora_reloj(minutos_desde_apertura: float, hora_apertura: str = "08:00") -> str:
    """Convierte minutos desde t=0 (ej. 90.0) a hora reloj legible (ej. '09:30')."""
    h0, m0 = parsear_hora_apertura(hora_apertura)
    total_min = int(round(h0 * 60 + m0 + minutos_desde_apertura))
    signo = "-" if total_min < 0 else ""
    total_abs = abs(total_min)
    horas = (total_abs // 60) % 24
    mins = total_abs % 60
    dias_extra = total_abs // (24 * 60)
    sufijo = f" (+{dias_extra}d)" if dias_extra > 0 and total_min >= 0 else ""
    return f"{signo}{horas:02d}:{mins:02d}{sufijo}"


def hora_reloj_a_minutos(hora_reloj: str, hora_apertura: str = "08:00") -> float:
    """Convierte una hora reloj 'HH:MM' a minutos desde hora_apertura (t = 0)."""
    h0, m0 = parsear_hora_apertura(hora_apertura)
    h1, m1 = parsear_hora_apertura(hora_reloj)
    return float((h1 * 60 + m1) - (h0 * 60 + m0))


def formatear_intervalo(
    inicio_min: float,
    fin_min: float,
    hora_apertura: str = "08:00",
) -> str:
    """Formatea [inicio, fin] mostrando hora reloj y minutos t."""
    h_ini = minutos_a_hora_reloj(inicio_min, hora_apertura)
    h_fin = minutos_a_hora_reloj(fin_min, hora_apertura)
    return f"{h_ini} - {h_fin} (t={inicio_min:g}..{fin_min:g} min)"
