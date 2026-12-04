"""Pantalla 3: Módulo de ejecución en vivo (llegadas, inicios, fines, estados y alertas)."""

from datetime import date
import streamlit as st

from app.utilidades_tiempo import (
    formatear_intervalo,
    hora_reloj_a_minutos,
    minutos_a_hora_reloj,
)
from app.estilos import renderizar_cabecera_pantalla
from ejecucion import GestorEjecucion
from nucleo import CABINAS_SEDE

ETIQUETAS_ESTADO = {
    "programada": "🕒 Programada",
    "llego": "🟡 Llegó (en espera)",
    "en_curso": "🔵 En curso",
    "finalizada": "🟢 Finalizada",
    "cancelada_tolerancia": "🔴 Cancelada por tolerancia",
    "no_asistio": "⚫ No asistió",
}


def _selector_tiempo(
    etiqueta: str,
    valor_defecto_min: float,
    hora_apertura: str,
    clave: str,
) -> float:
    """Permite ingresar el tiempo real en minutos t o en formato reloj HH:MM."""
    c1, c2 = st.columns([1.4, 1])
    with c1:
        min_val = st.number_input(
            f"{etiqueta} (min desde apertura)",
            value=float(valor_defecto_min),
            step=1.0,
            key=f"{clave}_min",
        )
    with c2:
        st.caption("Equivalente reloj")
        st.markdown(f"**`{minutos_a_hora_reloj(min_val, hora_apertura)}`**")
    return float(min_val)


def renderizar_pantalla_ejecucion(gestor: GestorEjecucion) -> None:
    renderizar_cabecera_pantalla(
        "Módulo 03 · Control en piso",
        "Ejecución del día en vivo",
        "Registra llegada real (aₙ), inicio real (Iₙ) y fin real. "
        "Si el desfase dₙ = aₙ − sₙ supera la tolerancia τ, la cita se cancela automáticamente.",
    )

    c_fecha, c_reloj, c_modo = st.columns([1.2, 1.4, 1.4])
    with c_fecha:
        fecha_sel = st.date_input("Fecha de atención", value=date.today(), key="ej_fecha")
    fecha_str = fecha_sel.isoformat()
    params = gestor.planeacion.obtener_parametros_modelo(fecha_str)

    with c_modo:
        usar_reloj_vivo = st.checkbox(
            "Simular reloj en vivo para alertas",
            value=False,
            help="Permite evaluar alertas si una cita en curso supera el minuto actual t.",
        )
    with c_reloj:
        if usar_reloj_vivo:
            t_vivo = st.number_input(
                "Minuto actual de referencia (t)",
                min_value=0.0,
                value=60.0,
                step=5.0,
                key="ej_t_vivo",
            )
            st.caption(f"Hora reloj simulada: `{minutos_a_hora_reloj(t_vivo, params.hora_apertura)}`")
        else:
            t_vivo = None
            st.caption(f"Tolerancia τ = `{params.tau:g} min` · Cierre T = `{params.T:g} min`")

    # Alertas en vivo
    alertas = gestor.obtener_alertas_en_vivo(fecha_str, tiempo_actual=t_vivo)
    st.subheader("Alertas operativas en vivo")
    if not alertas:
        st.success("Sin alertas de retraso o conflictos de máquina láser en este momento.")
    else:
        for al in alertas:
            if al.nivel == "error":
                st.error(al.mensaje)
            else:
                st.warning(al.mensaje)

    citas = gestor.listar_citas_con_ejecucion(fecha_str)
    if not citas:
        st.info(f"No hay citas agendadas para el **{fecha_str}**.")
        return

    st.divider()
    st.subheader("Agenda planeada vs. ejecución real por cabina")

    cols_cabinas = st.columns(len(CABINAS_SEDE))
    for idx, cab in enumerate(CABINAS_SEDE):
        with cols_cabinas[idx]:
            st.markdown(f"### Cabina {cab}")
            citas_cab = [c for c in citas if int(c["cabina"]) == cab]
            if not citas_cab:
                st.caption("Sin citas asignadas en esta cabina.")
                continue

            for c in citas_cab:
                cid = int(c["id"])
                s_n = float(c["inicio_programado"])
                fin_p = s_n + float(c["delta_bloque"])
                estado = c["estado"]

                with st.container(border=True):
                    st.markdown(
                        f"**#{cid} · {c['cliente']}**  \n"
                        f"{c['procedimiento_nombre']} "
                        f"{'`[Láser]`' if int(c['usa_maquina']) == 1 else ''}"
                    )
                    st.caption(
                        f"Planeado: {formatear_intervalo(s_n, fin_p, params.hora_apertura)} | "
                        f"Estado: **{ETIQUETAS_ESTADO.get(estado, estado)}**"
                    )

                    # Mostrar tiempos reales ya registrados
                    if c["llegada_real"] is not None:
                        st.write(
                            f"• Llegada (aₙ): `{c['llegada_real']:g} min` "
                            f"({minutos_a_hora_reloj(c['llegada_real'], params.hora_apertura)}) · "
                            f"Desfase dₙ: `{c['desfase']:+g} min`"
                        )
                    if c["inicio_real"] is not None:
                        st.write(
                            f"• Inicio real (Iₙ): `{c['inicio_real']:g} min` "
                            f"({minutos_a_hora_reloj(c['inicio_real'], params.hora_apertura)}) · "
                            f"Espera: `{c['espera_real']:g} min`"
                        )
                    if c["fin_real"] is not None:
                        dur = float(c["fin_real"]) - float(c["inicio_real"])
                        st.write(
                            f"• Fin real: `{c['fin_real']:g} min` "
                            f"({minutos_a_hora_reloj(c['fin_real'], params.hora_apertura)}) · "
                            f"Duración efectiva: `{dur:g} min`"
                        )

                    # Acciones disponibles según estado actual
                    if estado == "programada":
                        a_input = _selector_tiempo(
                            "Llegada aₙ", s_n, params.hora_apertura, f"lleg_{cid}"
                        )
                        b1, b2 = st.columns(2)
                        with b1:
                            if st.button("Registrar llegada", key=f"btn_lleg_{cid}", type="primary", use_container_width=True):
                                try:
                                    res = gestor.registrar_llegada(cid, a_input)
                                    if res["estado"] == "cancelada_tolerancia":
                                        st.warning(
                                            f"Desfase dₙ = {res['desfase']:g} min > τ ({res['tau']:g} min). "
                                            "Cita cancelada por tolerancia."
                                        )
                                    else:
                                        st.success("Llegada registrada.")
                                    st.rerun()
                                except ValueError as err:
                                    st.error(str(err))
                        with b2:
                            if st.button("No asistió", key=f"btn_noasist_{cid}", use_container_width=True):
                                try:
                                    gestor.marcar_no_asistio(cid)
                                    st.rerun()
                                except ValueError as err:
                                    st.error(str(err))

                    elif estado == "llego":
                        defecto_ini = max(s_n, float(c["llegada_real"]))
                        i_input = _selector_tiempo(
                            "Inicio real Iₙ", defecto_ini, params.hora_apertura, f"ini_{cid}"
                        )
                        if st.button("Iniciar atención", key=f"btn_ini_{cid}", type="primary", use_container_width=True):
                            try:
                                gestor.registrar_inicio(cid, i_input)
                                st.success("Atención iniciada.")
                                st.rerun()
                            except ValueError as err:
                                st.error(str(err))

                    elif estado == "en_curso":
                        defecto_fin = float(c["inicio_real"]) + float(c["mu"])
                        f_input = _selector_tiempo(
                            "Fin real", defecto_fin, params.hora_apertura, f"fin_{cid}"
                        )
                        if st.button("Finalizar atención", key=f"btn_fin_{cid}", type="primary", use_container_width=True):
                            try:
                                gestor.registrar_fin(cid, f_input)
                                st.success("Cita finalizada.")
                                st.rerun()
                            except ValueError as err:
                                st.error(str(err))
