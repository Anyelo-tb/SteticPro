"""Pantalla 1: Agendar solicitud de cita con recomendación heurística."""

from datetime import date
import html
import streamlit as st

from app.estilos import renderizar_cabecera_pantalla
from app.servicios_planeacion import ServicioPlaneacion
from app.utilidades_tiempo import formatear_intervalo, minutos_a_hora_reloj


def renderizar_pantalla_agendar(servicio: ServicioPlaneacion) -> None:
    renderizar_cabecera_pantalla(
        "Módulo 01 · Planeación en línea",
        "Agendar nueva cita",
        "La heurística evalúa cabinas, máquina láser compartida y buffers en tiempo real "
        "(Best-Fit → Least-Loaded) y recomienda la mejor franja. El colaborador decide y confirma.",
    )

    procedimientos = servicio.repo.listar_procedimientos()
    if not procedimientos:
        st.error("No hay procedimientos registrados en la base de datos.")
        return

    mapa_procs = {
        f"{p['nombre']} (μ={p['mu']:g} min | {'Con láser' if p['usa_maquina'] else 'Sin láser'})": p
        for p in procedimientos
    }

    with st.form("form_solicitud_cita", clear_on_submit=False):
        col1, col2 = st.columns([1, 2])
        with col1:
            fecha_sel = st.date_input("Fecha de la cita", value=date.today())
            cliente = st.text_input("Nombre del cliente", placeholder="Ej. María Gómez")
        with col2:
            etiqueta_proc = st.selectbox("Procedimiento", list(mapa_procs.keys()))
            num_opciones = st.slider(
                "Cantidad máxima de opciones a mostrar",
                min_value=1,
                max_value=10,
                value=5,
            )

        buscar = st.form_submit_button("Buscar franjas recomendadas", type="primary")

    fecha_str = fecha_sel.isoformat()
    proc_sel = mapa_procs[etiqueta_proc]

    if buscar:
        st.session_state["ultima_consulta_agendar"] = {
            "fecha": fecha_str,
            "cliente": cliente,
            "procedimiento_id": int(proc_sel["id"]),
            "max_alternativas": num_opciones,
        }

    consulta = st.session_state.get("ultima_consulta_agendar")
    if not consulta:
        st.info("Completa los datos de la solicitud y presiona **Buscar franjas recomendadas**.")
        return

    resultado = servicio.consultar_opciones(
        fecha=consulta["fecha"],
        procedimiento_id=consulta["procedimiento_id"],
        max_alternativas=consulta["max_alternativas"],
    )
    params = resultado["parametros"]
    proc = resultado["procedimiento"]
    opciones = resultado["opciones"]

    st.divider()
    st.subheader(f"Opciones para {proc.nombre} — {consulta['fecha']}")

    if not opciones:
        st.warning(
            "No hay ninguna franja factible disponible para este procedimiento en la fecha "
            f"**{consulta['fecha']}** (restricción de cabinas, máquina láser, buffers o cierre "
            f"de jornada {minutos_a_hora_reloj(params.T, params.hora_apertura)}). "
            "Por favor, prueba otra fecha."
        )
        return

    mejor = opciones[0]
    d = mejor.desglose_delta
    maquina_pill = (
        '<span class="sp-pill sp-pill-sky">⚡ Requiere máquina láser</span>'
        if mejor.usa_maquina
        else '<span class="sp-pill sp-pill-emerald">✦ Sin máquina láser</span>'
    )
    st.markdown(
        f"""
        <div style="background:rgba(15,23,42,0.88); border:1px solid #1e293b; border-radius:12px; padding:0.85rem 1.1rem; margin-bottom:1rem;">
            <span class="sp-pill sp-pill-rose">Δ reservado = {mejor.delta_bloque:g} min</span>
            {maquina_pill}
            <span class="sp-pill sp-pill-slate">ρ={d['rho']:g} + μ={d['mu']:g} + k·σ={d['k_sigma']:g} + m·δ={d['m_delta']:g} min</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for idx, op in enumerate(opciones):
        es_la_mejor = idx == 0
        intervalo_txt = formatear_intervalo(op.inicio_programado, op.fin_programado, params.hora_apertura)
        hueco_txt = formatear_intervalo(op.hueco_inicio, op.hueco_fin, params.hora_apertura)
        clase_card = "sp-rec-best" if es_la_mejor else "sp-rec-alt"
        etiqueta_badge = (
            '<span class="sp-pill sp-pill-rose">★ MEJOR RECOMENDACIÓN</span>'
            if es_la_mejor
            else f'<span class="sp-pill sp-pill-slate">Alternativa #{idx}</span>'
        )
        titulo_html = html.escape(f"Cabina {op.cabina} · {intervalo_txt}")

        c_info, c_accion = st.columns([3.4, 1.1], vertical_alignment="center")
        with c_info:
            nota_alt = (
                ""
                if es_la_mejor
                else '<div style="margin-top:6px; font-size:0.78rem; color:#94a3b8;">Nota: si confirmas esta alternativa, quedará registrada como desviación de la heurística.</div>'
            )
            st.markdown(
                f"""
                <div class="{clase_card}">
                    <div style="margin-bottom:6px;">{etiqueta_badge}
                        <span style="font-size:1.05rem; font-weight:700; color:#f8fafc;">{titulo_html}</span>
                    </div>
                    <div style="font-size:0.86rem; color:#cbd5e1; line-height:1.5;">
                        <b>Hueco:</b> {html.escape(hueco_txt)} ({op.tamano_hueco:g} min) ·
                        <b>Sobrante Best-Fit:</b> <span style="color:#fda4af; font-weight:700;">{op.sobrante_hueco:g} min</span> ·
                        <b>Carga previa Cabina {op.cabina}:</b> {op.carga_cabina:g} min
                    </div>
                    {nota_alt}
                </div>
                """,
                unsafe_allow_html=True,
            )

        with c_accion:
            texto_btn = "Confirmar recomendada" if es_la_mejor else f"Elegir alternativa #{idx}"
            if st.button(
                texto_btn,
                key=f"confirmar_op_{idx}_{op.cabina}_{op.inicio_programado}",
                type="primary" if es_la_mejor else "secondary",
                use_container_width=True,
            ):
                nombre_cliente = (cliente or consulta["cliente"]).strip()
                if not nombre_cliente:
                    st.error("Ingresa el nombre del cliente antes de confirmar la cita.")
                else:
                    try:
                        cita_id = servicio.confirmar_cita(
                            fecha=consulta["fecha"],
                            cliente=nombre_cliente,
                            procedimiento_id=consulta["procedimiento_id"],
                            opcion_elegida=op,
                            es_mejor_recomendacion=es_la_mejor,
                        )
                        st.session_state.pop("ultima_consulta_agendar", None)
                        tipo_reg = (
                            "opción recomendada"
                            if es_la_mejor
                            else "alternativa (desviación registrada)"
                        )
                        st.success(
                            f"Cita #{cita_id} confirmada para **{nombre_cliente}** en "
                            f"**Cabina {op.cabina}** ({intervalo_txt}) "
                            f"como {tipo_reg}."
                        )
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))
