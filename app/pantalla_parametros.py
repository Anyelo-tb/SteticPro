"""Pantalla 6: Edición de parámetros operativos, procedimientos y buffers B."""

from datetime import date
import streamlit as st

from app.estilos import renderizar_cabecera_pantalla
from app.servicios_planeacion import ServicioPlaneacion
from app.utilidades_tiempo import (
    formatear_intervalo,
    hora_reloj_a_minutos,
    minutos_a_hora_reloj,
)
from datos.semilla import BUFFERS_PROVISIONALES_EJEMPLO


def renderizar_pantalla_parametros(servicio: ServicioPlaneacion) -> None:
    renderizar_cabecera_pantalla(
        "Módulo 06 · Calibración de sede",
        "Parámetros y procedimientos",
        "Configura parámetros operativos (ρ, δ, k, τ, T, pesos w), catálogo de procedimientos (Tabla 1) y bloques buffer B.",
    )
    st.warning(
        "Los valores iniciales marcados como **PROVISIONALES** deben calibrarse y confirmarse "
        "con el equipo de Punto Láser Center (sede Manizales) antes de operar en producción."
    )

    tab_params, tab_procs, tab_buffers = st.tabs(
        ["Parámetros del modelo", "Procedimientos (Tabla 1)", "Bloques buffer (B)"]
    )

    # --- Tab 1: Parámetros operativos y pesos ---
    with tab_params:
        actual = servicio.repo.obtener_parametros_vigentes()
        assert actual is not None

        st.caption(
            f"Configuración vigente actual (desde **{actual['fecha_vigencia']}**). "
            "Al guardar se crea un nuevo registro con su fecha de vigencia."
        )

        with st.form("form_editar_parametros"):
            c1, c2, c3 = st.columns(3)
            with c1:
                rho = st.number_input(
                    "ρ — Alistamiento y bioseguridad (min)",
                    min_value=0.0,
                    value=float(actual["rho"]),
                    step=1.0,
                )
                delta = st.number_input(
                    "δ — Higienización/cambio máquina láser (min)",
                    min_value=0.0,
                    value=float(actual["delta"]),
                    step=1.0,
                )
                k = st.number_input(
                    "k — Factor de seguridad",
                    min_value=0.0,
                    value=float(actual["k"]),
                    step=0.1,
                )
            with c2:
                tau = st.number_input(
                    "τ — Tolerancia de retraso del cliente (min)",
                    min_value=0.0,
                    value=float(actual["tau"]),
                    step=1.0,
                )
                T = st.number_input(
                    "T — Duración de jornada / cierre (min desde t=0)",
                    min_value=30.0,
                    value=float(actual["T"]),
                    step=15.0,
                )
                paso_rejilla = st.number_input(
                    "Paso de rejilla de búsqueda (min)",
                    min_value=1,
                    max_value=60,
                    value=int(actual["paso_rejilla"]),
                    step=1,
                )
            with c3:
                w1 = st.number_input(
                    "w₁ — Peso espera promedio (Z₁)",
                    min_value=0.0,
                    value=float(actual["w1"]),
                    step=0.1,
                )
                w2 = st.number_input(
                    "w₂ — Peso tiempo extra promedio (Z₂)",
                    min_value=0.0,
                    value=float(actual["w2"]),
                    step=0.1,
                )
                w3 = st.number_input(
                    "w₃ — Peso tiempo inactivo promedio (Z₃)",
                    min_value=0.0,
                    value=float(actual["w3"]),
                    step=0.1,
                )

            c_hora, c_vig = st.columns(2)
            with c_hora:
                hora_apertura = st.text_input(
                    "Hora reloj de apertura (referencia visual para t = 0)",
                    value=str(actual["hora_apertura"]),
                )
            with c_vig:
                fecha_vig = st.date_input("Fecha de vigencia", value=date.today())

            guardar_p = st.form_submit_button("Guardar parámetros", type="primary")

        if guardar_p:
            try:
                # Validar formato HH:MM
                minutos_a_hora_reloj(0.0, hora_apertura)
                servicio.repo.guardar_parametros(
                    {
                        "rho": rho,
                        "delta": delta,
                        "k": k,
                        "tau": tau,
                        "T": T,
                        "w1": w1,
                        "w2": w2,
                        "w3": w3,
                        "paso_rejilla": int(paso_rejilla),
                        "hora_apertura": hora_apertura.strip(),
                        "fecha_vigencia": fecha_vig.isoformat(),
                    }
                )
                st.success(
                    f"Parámetros guardados con vigencia desde **{fecha_vig.isoformat()}** "
                    f"(cierre en {minutos_a_hora_reloj(T, hora_apertura)})."
                )
                st.rerun()
            except ValueError as err:
                st.error(f"Error en los datos ingresados: {err}")

    # --- Tab 2: Procedimientos (Tabla 1) ---
    with tab_procs:
        st.caption(
            "Edita μ, σ y si el procedimiento requiere la máquina depiladora láser (m ∈ {0, 1})."
        )
        procs = servicio.repo.listar_procedimientos()
        for p in procs:
            with st.container(border=True):
                col_n, col_mu, col_sig, col_maq, col_btn = st.columns([3, 1.2, 1.2, 1.2, 1.2])
                with col_n:
                    st.markdown(f"**{p['nombre']}**")
                    st.caption(f"Categoría: {p['categoria']}")
                with col_mu:
                    nuevo_mu = st.number_input(
                        "μ (min)",
                        min_value=1.0,
                        value=float(p["mu"]),
                        step=1.0,
                        key=f"proc_mu_{p['id']}",
                    )
                with col_sig:
                    nueva_sigma = st.number_input(
                        "σ (min)",
                        min_value=0.0,
                        value=float(p["sigma"]),
                        step=0.5,
                        key=f"proc_sigma_{p['id']}",
                    )
                with col_maq:
                    nueva_maq = st.checkbox(
                        "Usa láser (m=1)",
                        value=bool(p["usa_maquina"]),
                        key=f"proc_maq_{p['id']}",
                    )
                with col_btn:
                    st.write("")
                    if st.button("Actualizar", key=f"btn_proc_{p['id']}", use_container_width=True):
                        servicio.repo.actualizar_procedimiento(
                            proc_id=int(p["id"]),
                            mu=nuevo_mu,
                            sigma=nueva_sigma,
                            usa_maquina=int(nueva_maq),
                        )
                        st.success(f"Actualizado: {p['nombre']}")
                        st.rerun()

    # --- Tab 3: Bloques buffer B ---
    with tab_buffers:
        fecha_buf = st.date_input("Fecha para gestionar bloques buffer B", value=date.today(), key="fecha_buf")
        fecha_buf_str = fecha_buf.isoformat()
        params_dia = servicio.obtener_parametros_modelo(fecha_buf_str)

        buffers_dia = servicio.repo.listar_buffers(fecha_buf_str)
        st.subheader(f"Buffers configurados para {fecha_buf_str}")

        if not buffers_dia:
            st.info("No hay bloques buffer registrados para esta fecha.")
            if st.button("Cargar buffer de ejemplo (12:00 - 13:00 / t=240..300)"):
                for ini_ej, fin_ej in BUFFERS_PROVISIONALES_EJEMPLO:
                    if fin_ej <= params_dia.T:
                        servicio.repo.agregar_buffer(fecha_buf_str, ini_ej, fin_ej)
                st.rerun()
        else:
            for b in buffers_dia:
                c_txt, c_del = st.columns([4, 1])
                with c_txt:
                    st.write(
                        f"• Bloque #{b['id']}: "
                        f"**{formatear_intervalo(float(b['inicio']), float(b['fin']), params_dia.hora_apertura)}**"
                    )
                with c_del:
                    if st.button("Eliminar", key=f"del_buf_{b['id']}"):
                        servicio.repo.eliminar_buffer(int(b["id"]))
                        st.rerun()

        st.divider()
        st.subheader("Agregar nuevo bloque buffer")
        modo_ingreso = st.radio(
            "Modo de ingreso",
            ["Por hora reloj (HH:MM)", "Por minutos desde apertura (t)"],
            horizontal=True,
        )
        with st.form("form_agregar_buffer"):
            if modo_ingreso == "Por hora reloj (HH:MM)":
                cb1, cb2 = st.columns(2)
                with cb1:
                    h_ini = st.text_input("Hora inicio (HH:MM)", value="12:00")
                with cb2:
                    h_fin = st.text_input("Hora fin (HH:MM)", value="13:00")
            else:
                cb1, cb2 = st.columns(2)
                with cb1:
                    min_ini = st.number_input("Inicio (min desde t=0)", min_value=0.0, value=240.0, step=5.0)
                with cb2:
                    min_fin = st.number_input("Fin (min desde t=0)", min_value=5.0, value=300.0, step=5.0)

            agregar_b = st.form_submit_button("Agregar buffer", type="primary")

        if agregar_b:
            try:
                if modo_ingreso == "Por hora reloj (HH:MM)":
                    ini_val = hora_reloj_a_minutos(h_ini, params_dia.hora_apertura)
                    fin_val = hora_reloj_a_minutos(h_fin, params_dia.hora_apertura)
                else:
                    ini_val = float(min_ini)
                    fin_val = float(min_fin)

                if ini_val < 0 or fin_val > params_dia.T or fin_val <= ini_val:
                    st.error(
                        f"El buffer debe estar dentro de [0, {params_dia.T:g}] min y tener fin > inicio."
                    )
                else:
                    servicio.repo.agregar_buffer(fecha_buf_str, ini_val, fin_val)
                    st.success(
                        f"Buffer agregado: {formatear_intervalo(ini_val, fin_val, params_dia.hora_apertura)}"
                    )
                    st.rerun()
            except ValueError as err:
                st.error(f"Error al interpretar horario: {err}")
