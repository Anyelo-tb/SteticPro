"""Pantalla 1: Agendar solicitud de cita con recomendación heurística."""

from datetime import date
import streamlit as st

from app.servicios_planeacion import ServicioPlaneacion
from app.utilidades_tiempo import formatear_intervalo, minutos_a_hora_reloj


def renderizar_pantalla_agendar(servicio: ServicioPlaneacion) -> None:
    st.header("1. Agendar nueva cita")
    st.caption(
        "La heurística evalúa cabinas, máquina láser compartida y buffers en tiempo real "
        "(Best-Fit → Least-Loaded) y recomienda la mejor franja. El colaborador decide y confirma."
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
    st.info(
        f"**Bloque reservado Δ = {mejor.delta_bloque:g} min** "
        f"(ρ={d['rho']:g} + μ={d['mu']:g} + k·σ={d['k_sigma']:g} + m·δ={d['m_delta']:g} min) | "
        f"Máquina láser: **{'Sí' if mejor.usa_maquina else 'No'}**"
    )

    # Renderizar la mejor recomendación y las alternativas
    for idx, op in enumerate(opciones):
        es_la_mejor = idx == 0
        titulo = (
            f"★ MEJOR RECOMENDACIÓN — Cabina {op.cabina} | "
            f"{formatear_intervalo(op.inicio_programado, op.fin_programado, params.hora_apertura)}"
            if es_la_mejor
            else f"Alternativa #{idx} — Cabina {op.cabina} | "
            f"{formatear_intervalo(op.inicio_programado, op.fin_programado, params.hora_apertura)}"
        )

        with st.container(border=True):
            c_info, c_accion = st.columns([3, 1])
            with c_info:
                if es_la_mejor:
                    st.markdown(f"### {titulo}")
                else:
                    st.markdown(f"**{titulo}**")

                st.write(
                    f"**Justificación:** Hueco disponible "
                    f"`{formatear_intervalo(op.hueco_inicio, op.hueco_fin, params.hora_apertura)}` "
                    f"({op.tamano_hueco:g} min) → **Sobrante Best-Fit:** `{op.sobrante_hueco:g} min` | "
                    f"**Carga previa Cabina {op.cabina}:** `{op.carga_cabina:g} min` | "
                    f"**Usa máquina láser:** `{'Sí' if op.usa_maquina else 'No'}`"
                )
                if not es_la_mejor:
                    st.caption(
                        "Nota: Esta opción es una alternativa distinta de la recomendación #1; "
                        "si la confirmas, quedará registrada como desviación de la heurística."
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
                                f"**Cabina {op.cabina}** ({formatear_intervalo(op.inicio_programado, op.fin_programado, params.hora_apertura)}) "
                                f"como {tipo_reg}."
                            )
                            st.rerun()
                        except ValueError as err:
                            st.error(str(err))
