"""Pantalla 2: Agenda del día por cabina y línea de tiempo."""

from datetime import date
import html
import streamlit as st

from app.estilos import renderizar_cabecera_pantalla
from app.servicios_planeacion import ServicioPlaneacion
from app.utilidades_tiempo import formatear_intervalo, minutos_a_hora_reloj
from nucleo import CABINAS_SEDE


def _construir_html_timeline(resumen: dict) -> str:
    """Genera una línea de tiempo visual oscura por cabina y para la máquina láser."""
    params = resumen["parametros"]
    T = max(1.0, float(params.T))
    apertura = params.hora_apertura
    buffers = resumen["buffers"]
    citas_por_cabina = resumen["citas_por_cabina"]
    uso_maquina = resumen["uso_maquina"]

    marcas_html = []
    t = 0
    while t <= T:
        pct = min(100.0, (t / T) * 100.0)
        hora_lbl = minutos_a_hora_reloj(t, apertura)
        marcas_html.append(
            f'<div style="position:absolute; left:{pct:.2f}%; transform:translateX(-50%); '
            f'font-size:11px; font-weight:600; color:#94a3b8;">{hora_lbl}</div>'
        )
        t += 60

    filas_html = []

    for cab in CABINAS_SEDE:
        bloques = []
        for b in buffers:
            ini = max(0.0, float(b["inicio"]))
            fin = min(T, float(b["fin"]))
            if fin > ini:
                left = (ini / T) * 100.0
                width = ((fin - ini) / T) * 100.0
                bloques.append(
                    f'<div title="Buffer B: {formatear_intervalo(ini, fin, apertura)}" '
                    f'style="position:absolute; left:{left:.2f}%; width:{width:.2f}%; top:4px; bottom:4px; '
                    f'background:repeating-linear-gradient(45deg, rgba(100,116,139,0.22), rgba(100,116,139,0.22) 6px, rgba(51,65,85,0.35) 6px, rgba(51,65,85,0.35) 12px); '
                    f'border:1px dashed #64748b; border-radius:6px; '
                    f'font-size:11px; font-weight:600; color:#cbd5e1; display:flex; align-items:center; '
                    f'justify-content:center; overflow:hidden; white-space:nowrap;">Buffer</div>'
                )

        for c in citas_por_cabina[cab]:
            if c["estado"] in ("cancelada_tolerancia", "no_asistio"):
                continue
            ini = float(c["inicio_programado"])
            fin = ini + float(c["delta_bloque"])
            left = max(0.0, (ini / T) * 100.0)
            width = max(1.0, (min(T, fin) - max(0.0, ini)) / T * 100.0)
            usa_maq = int(c["usa_maquina"]) == 1
            bg = (
                "linear-gradient(135deg, #e11d48 0%, #be123c 100%)"
                if usa_maq
                else "linear-gradient(135deg, #0d9488 0%, #0f766e 100%)"
            )
            borde = "#fb7185" if usa_maq else "#2dd4bf"
            cliente_esc = html.escape(str(c["cliente"]))
            proc_esc = html.escape(str(c["procedimiento_nombre"]))
            titulo_tip = (
                f"{cliente_esc} — {proc_esc} | "
                f"{formatear_intervalo(ini, fin, apertura)}"
            )
            bloques.append(
                f'<div title="{titulo_tip}" '
                f'style="position:absolute; left:{left:.2f}%; width:{width:.2f}%; top:4px; bottom:4px; '
                f'background:{bg}; border:1px solid {borde}; border-radius:6px; color:#ffffff; '
                f'padding:0 7px; font-size:11px; font-weight:600; display:flex; align-items:center; '
                f'box-shadow:0 2px 8px rgba(0,0,0,0.35); '
                f'overflow:hidden; white-space:nowrap; text-overflow:ellipsis;">'
                f'{"⚡ " if usa_maq else ""}{cliente_esc}</div>'
            )

        filas_html.append(
            f'<div style="display:flex; align-items:center; margin-bottom:10px;">'
            f'<div style="width:128px; font-weight:700; font-size:13px; color:#e2e8f0;">Cabina {cab}</div>'
            f'<div style="flex:1; position:relative; height:42px; background:#0b1120; '
            f'border:1px solid #1e293b; border-radius:8px;">{"".join(bloques)}</div>'
            f'</div>'
        )

    bloques_maq = []
    for c in uso_maquina:
        ini = float(c["inicio_programado"])
        fin = ini + float(c["delta_bloque"])
        left = max(0.0, (ini / T) * 100.0)
        width = max(1.0, (min(T, fin) - max(0.0, ini)) / T * 100.0)
        cliente_esc = html.escape(str(c["cliente"]))
        bloques_maq.append(
            f'<div title="Cabina {c["cabina"]}: {cliente_esc} ({formatear_intervalo(ini, fin, apertura)})" '
            f'style="position:absolute; left:{left:.2f}%; width:{width:.2f}%; top:4px; bottom:4px; '
            f'background:linear-gradient(135deg, #7c3aed 0%, #6d28d9 100%); border:1px solid #a78bfa; '
            f'border-radius:6px; color:#ffffff; padding:0 7px; font-size:11px; font-weight:600; '
            f'display:flex; align-items:center; box-shadow:0 2px 8px rgba(124,58,237,0.35); '
            f'overflow:hidden; white-space:nowrap;">Cab {c["cabina"]} · {cliente_esc}</div>'
        )

    filas_html.append(
        f'<div style="display:flex; align-items:center; margin-top:14px; padding-top:12px; border-top:1px solid #1e293b;">'
        f'<div style="width:128px; font-weight:700; font-size:13px; color:#c4b5fd;">⚡ Máquina Láser</div>'
        f'<div style="flex:1; position:relative; height:38px; background:rgba(88,28,135,0.16); '
        f'border:1px solid rgba(139,92,246,0.45); border-radius:8px;">{"".join(bloques_maq)}</div>'
        f'</div>'
    )

    return (
        f'<div style="padding:16px 18px; background:linear-gradient(145deg, #111827 0%, #0f172a 100%); '
        f'border:1px solid #1e293b; border-radius:14px; box-shadow:0 8px 24px rgba(0,0,0,0.3);">'
        f'<div style="display:flex; margin-bottom:20px;">'
        f'<div style="width:128px;"></div>'
        f'<div style="flex:1; position:relative; height:18px;">{"".join(marcas_html)}</div>'
        f'</div>'
        f'{"".join(filas_html)}'
        f'<div style="margin-top:12px; font-size:12px; color:#94a3b8;">'
        f'Leyenda: <span style="color:#fb7185; font-weight:600;">■ Con máquina láser</span> · '
        f'<span style="color:#2dd4bf; font-weight:600;">■ Sin máquina</span> · '
        f'<span style="color:#c4b5fd; font-weight:600;">■ Ocupación láser compartida</span> · '
        f'<span style="color:#94a3b8; font-weight:600;">▨ Buffer fijo B</span>'
        f'</div></div>'
    )


def renderizar_pantalla_agenda(servicio: ServicioPlaneacion) -> None:
    renderizar_cabecera_pantalla(
        "Módulo 02 · Vista consolidada",
        "Agenda del día",
        "Visualización tipo Gantt de las 3 cabinas simultáneas, bloques buffer B y uso exclusivo de la máquina depiladora láser.",
    )

    fecha_sel = st.date_input("Seleccionar fecha", value=date.today(), key="agenda_fecha")
    fecha_str = fecha_sel.isoformat()

    resumen = servicio.obtener_resumen_agenda_dia(fecha_str)
    params = resumen["parametros"]
    citas = resumen["citas"]
    cargas = resumen["cargas_cabina"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Citas agendadas", len(citas))
    m2.metric("Carga Cabina 1", f"{cargas[1]:g} / {params.T:g} min")
    m3.metric("Carga Cabina 2", f"{cargas[2]:g} / {params.T:g} min")
    m4.metric("Carga Cabina 3", f"{cargas[3]:g} / {params.T:g} min")

    st.subheader("Línea de tiempo por cabina y máquina láser")
    st.markdown(_construir_html_timeline(resumen), unsafe_allow_html=True)

    st.subheader("Detalle de citas programadas")
    if not citas:
        st.info(f"No hay citas programadas para el **{fecha_str}**.")
    else:
        filas_tabla = []
        for c in citas:
            ini = float(c["inicio_programado"])
            fin = ini + float(c["delta_bloque"])
            filas_tabla.append(
                {
                    "ID": c["id"],
                    "Cabina": f"Cabina {c['cabina']}",
                    "Horario": formatear_intervalo(ini, fin, params.hora_apertura),
                    "Cliente": c["cliente"],
                    "Procedimiento": c["procedimiento_nombre"],
                    "Δ (min)": c["delta_bloque"],
                    "Máquina": "Sí" if int(c["usa_maquina"]) == 1 else "No",
                    "Estado": c["estado"],
                    "Heurística": "Recomendada" if int(c["fue_recomendada"]) == 1 else "Alternativa",
                }
            )
        st.dataframe(filas_tabla, use_container_width=True, hide_index=True)
