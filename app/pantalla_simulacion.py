"""Pantalla 5: Simulador comparativo M1-M4, estadísticas, análisis pareado, sensibilidad y exportación."""

import json
import streamlit as st

from app.estilos import renderizar_cabecera_pantalla
from app.servicios_simulacion import ServicioSimulacion
from app.utilidades_tiempo import minutos_a_hora_reloj
from nucleo import IntervaloBuffer
from simulacion import (
    ConfiguracionGenerador,
    DESCRIPCIONES_METODOS,
    ESCENARIOS_DEMANDA,
    calcular_diferencias_pareadas,
    ejecutar_analisis_sensibilidad,
    exportar_replicas_csv,
)


def _construir_datos_barras_componentes(resumenes):
    datos = []
    for r in resumenes:
        metodo = r["metodo"]
        datos.append({"Método": metodo, "Componente": "Z₁ (Espera prom.)", "Minutos": round(r["Z1"]["media"], 2)})
        datos.append({"Método": metodo, "Componente": "Z₂ (Tiempo extra prom.)", "Minutos": round(r["Z2"]["media"], 2)})
        datos.append({"Método": metodo, "Componente": "Z₃ (Tiempo inactivo prom.)", "Minutos": round(r["Z3"]["media"], 2)})
    return datos


def _construir_datos_replicas_z(resultados_por_metodo):
    datos = []
    for metodo, replicas in resultados_por_metodo.items():
        for rep in replicas:
            datos.append(
                {
                    "Método": metodo,
                    "Réplica": rep.indice_replica,
                    "Z": round(rep.z, 3),
                    "Z1": round(rep.z1, 3),
                    "Z2": round(rep.z2, 3),
                    "Z3": round(rep.z3, 3),
                    "Conflictos": rep.conflictos_total,
                }
            )
    return datos


def renderizar_pantalla_simulacion(servicio_sim: ServicioSimulacion) -> None:
    renderizar_cabecera_pantalla(
        "Módulo 05 · Laboratorio estocástico [Resultados Simulados]",
        "Simulación comparativa M1 – M4",
        "Compara M4 (heurística completa) frente a M1 (estilo EstetiCloud), M2 (primer hueco validado) "
        "y M3 (sin margen de seguridad k=0) sobre réplicas reproducibles.",
    )

    st.info(
        "**Etiqueta de origen — DATOS SIMULADOS (distribuciones provisionales):** "
        "Todos los indicadores de esta pantalla corresponden a jornadas sintéticas generadas estocásticamente "
        "con distribuciones provisionales hasta calibrarse con datos reales de la sede Manizales. "
        "Para resultados reales cerrados, consulta la pantalla **4. Cierre y resultados del día**."
    )

    params = servicio_sim.planeacion.obtener_parametros_modelo()

    with st.form("form_config_simulacion"):
        st.subheader("Configuración del experimento simulado")

        c1, c2, c3 = st.columns([1.4, 1, 1])
        with c1:
            escenario = st.selectbox(
                "Escenario de demanda",
                options=list(ESCENARIOS_DEMANDA.keys()),
                index=1,  # "normal" por defecto
                format_func=lambda k: (
                    f"{ESCENARIOS_DEMANDA[k]['nombre']} "
                    f"(~{ESCENARIOS_DEMANDA[k]['num_solicitudes']} citas/día)"
                ),
            )
            st.caption(ESCENARIOS_DEMANDA[escenario]["descripcion"])

        with c2:
            num_replicas = st.number_input(
                "Número de réplicas (N)",
                min_value=1,
                max_value=5000,
                value=500,
                step=50,
                help="La especificación recomienda N = 500 por escenario.",
            )

        with c3:
            semilla = st.number_input(
                "Semilla aleatoria fija",
                min_value=0,
                max_value=9999999,
                value=42,
                step=1,
                help="Misma semilla garantiza exactamente las mismas jornadas y resultados.",
            )

        metodos_sel = st.multiselect(
            "Métodos a comparar",
            options=["M1", "M2", "M3", "M4"],
            default=["M1", "M2", "M3", "M4"],
            format_func=lambda m: DESCRIPCIONES_METODOS[m],
        )

        st.markdown("**Franja buffer de jornada (opcional, ej. almuerzo)**")
        cb1, cb2, cb3 = st.columns([1.2, 1, 1])
        with cb1:
            incluir_buffer = st.checkbox(
                "Incluir franja buffer B (p. ej. almuerzo)",
                value=True,
            )
        with cb2:
            buf_ini = st.number_input(
                "Inicio buffer (min)",
                min_value=0.0,
                max_value=float(params.T),
                value=min(240.0, float(params.T) / 2),
                step=float(params.paso_rejilla),
            )
        with cb3:
            buf_fin = st.number_input(
                "Fin buffer (min)",
                min_value=0.0,
                max_value=float(params.T),
                value=min(300.0, float(params.T)),
                step=float(params.paso_rejilla),
            )
        if incluir_buffer:
            st.caption(
                f"Franja buffer configurada: `{minutos_a_hora_reloj(buf_ini, params.hora_apertura)}` – "
                f"`{minutos_a_hora_reloj(buf_fin, params.hora_apertura)}` (respetada por M2, M3 y M4; ignorada por M1)."
            )

        with st.expander("Parámetros avanzados del generador (provisionales)"):
            g1, g2, g3, g4 = st.columns(4)
            with g1:
                dist_dur = st.selectbox(
                    "Distribución de duración real",
                    options=["normal_truncada", "lognormal"],
                    index=0,
                )
            with g2:
                media_desf = st.number_input(
                    "Media desfase dₙ (min)",
                    min_value=-30.0,
                    max_value=30.0,
                    value=-2.0,
                    step=0.5,
                )
            with g3:
                desv_desf = st.number_input(
                    "Desv. estándar desfase (min)",
                    min_value=0.0,
                    max_value=30.0,
                    value=7.0,
                    step=0.5,
                )
            with g4:
                prop_laser = st.slider(
                    "Proporción citas con máquina láser",
                    min_value=0.0,
                    max_value=1.0,
                    value=0.45,
                    step=0.05,
                )

            usar_override = st.checkbox("Personalizar número exacto de solicitudes por día", value=False)
            override_sol = st.number_input(
                "Solicitudes por día (si se personaliza)",
                min_value=1,
                max_value=100,
                value=int(ESCENARIOS_DEMANDA[escenario]["num_solicitudes"]),
                step=1,
            )

        guardar_bd = st.checkbox(
            "Guardar experimento automáticamente en la base de datos SQLite (tabla `simulaciones`)",
            value=True,
        )

        ejecutar = st.form_submit_button("Ejecutar simulación", type="primary")

    if ejecutar:
        if not metodos_sel:
            st.error("Debes seleccionar al menos un método (M1, M2, M3 o M4).")
        elif incluir_buffer and buf_fin <= buf_ini:
            st.error("El fin del buffer debe ser mayor que el inicio.")
        else:
            buffers_sim = [IntervaloBuffer(buf_ini, buf_fin)] if incluir_buffer else []
            cfg_gen = ConfiguracionGenerador(
                distribucion_duracion=dist_dur,
                media_desfase=float(media_desf),
                desv_desfase=float(desv_desf),
                proporcion_laser=float(prop_laser),
            )
            with st.spinner(
                f"Simulando {int(num_replicas)} jornadas para {', '.join(metodos_sel)}..."
            ):
                resultado_exp = servicio_sim.correr_y_guardar(
                    escenario=escenario,
                    num_replicas=int(num_replicas),
                    semilla=int(semilla),
                    metodos=metodos_sel,
                    buffers=buffers_sim,
                    config_generador=cfg_gen,
                    num_solicitudes_override=int(override_sol) if usar_override else None,
                    guardar_en_bd=guardar_bd,
                )
            st.session_state["ultimo_experimento_sim"] = resultado_exp
            if guardar_bd:
                ids_txt = ", ".join(f"{m}=#{sid}" for m, sid in resultado_exp["ids_guardados"].items())
                st.success(f"Simulación completada y guardada en SQLite ({ids_txt}).")
            else:
                st.success("Simulación completada.")

    # Mostrar resultados del último experimento ejecutado en sesión
    exp = st.session_state.get("ultimo_experimento_sim")
    if exp is not None:
        st.divider()
        cfg_e = exp["configuracion"]
        st.subheader(
            f"[Simulado] Resultados — Escenario '{cfg_e['escenario']}' · "
            f"N = {cfg_e['num_replicas']} réplicas · Semilla = {cfg_e['semilla']}"
        )

        resumenes = exp["resumenes"]
        cols_kpi = st.columns(len(resumenes))
        for col, r in zip(cols_kpi, resumenes):
            col.metric(
                label=f"{r['metodo']} — Z media (simulado)",
                value=f"{r['Z']['media']:.2f}",
                delta=f"Conflictos/día: {r['prom_conflictos']:.2f}",
                delta_color="inverse",
            )

        st.markdown("### Tabla resumen estadística por método [Simulado]")
        metrica_tab = st.radio(
            "Ver detalle estadístico (Media, Desv. Std, Mediana, P5, P95) de:",
            options=["Z", "Z1", "Z2", "Z3"],
            horizontal=True,
            key="sim_metrica_tabla",
        )
        filas_vista = []
        for r in resumenes:
            est = r[metrica_tab]
            filas_vista.append(
                {
                    "Origen": "Simulado",
                    "Método": r["metodo"],
                    f"{metrica_tab} Media": round(est["media"], 2),
                    f"{metrica_tab} Desv. Std": round(est["desv_std"], 2),
                    f"{metrica_tab} Mediana": round(est["mediana"], 2),
                    f"{metrica_tab} P5": round(est["p5"], 2),
                    f"{metrica_tab} P95": round(est["p95"], 2),
                    "Agendadas/día": round(r["prom_agendadas"], 2),
                    "Rechazadas/día": round(r["prom_rechazadas"], 2),
                    "Atendidas/día": round(r["prom_atendidas"], 2),
                    "Conflictos/día": round(r["prom_conflictos"], 2),
                    "% Días con conflicto": f"{r['pct_replicas_con_conflicto']:.1f}%",
                }
            )
        st.dataframe(filas_vista, use_container_width=True, hide_index=True)

        # Comparación pareada (IC 95% y % de reducción)
        metodos_disp = list(exp["resultados_por_metodo"].keys())
        if len(metodos_disp) >= 2:
            st.markdown("### Diferencias pareadas entre métodos (IC 95 % y % de reducción) [Simulado]")
            cp1, cp2 = st.columns(2)
            with cp1:
                m_ref = st.selectbox(
                    "Método de referencia (baseline)",
                    options=metodos_disp,
                    index=0,
                    key="sim_pareado_ref",
                )
            with cp2:
                m_par = st.selectbox(
                    "Métrica pareada (Referencia − Comparado)",
                    options=["z", "z1", "z2", "z3"],
                    format_func=str.upper,
                    key="sim_pareado_met",
                )
            pares = calcular_diferencias_pareadas(
                exp["resultados_por_metodo"],
                metodo_referencia=m_ref,
                metrica=m_par,
            )
            filas_pares = [
                {
                    "Origen": "Simulado",
                    "Comparación": f"{p['metodo_referencia']} − {p['metodo_comparado']}",
                    "Métrica": p["metrica"],
                    "Diferencia media": round(p["diferencia_media"], 3),
                    "IC 95 % inferior": round(p["ic95_inf"], 3),
                    "IC 95 % superior": round(p["ic95_sup"], 3),
                    "% Reducción": f"{p['reduccion_pct']:+.2f}%",
                }
                for p in pares
            ]
            st.dataframe(filas_pares, use_container_width=True, hide_index=True)

        # Gráficos comparativos Vega-Lite nativos de Streamlit
        st.markdown("### Visualización comparativa [Simulado]")
        g_izq, g_der = st.columns(2)

        with g_izq:
            st.markdown("**Distribución de la función objetivo $Z$ — Simulado (Boxplot)**")
            datos_z = _construir_datos_replicas_z(exp["resultados_por_metodo"])
            st.vega_lite_chart(
                datos_z,
                {
                    "mark": {"type": "boxplot", "extent": "min-max", "size": 36},
                    "encoding": {
                        "x": {"field": "Método", "type": "nominal", "title": "Método"},
                        "y": {
                            "field": "Z",
                            "type": "quantitative",
                            "title": "Función objetivo Z [Simulado] (menor es mejor)",
                            "scale": {"zero": False},
                        },
                        "color": {"field": "Método", "type": "nominal", "legend": None},
                    },
                    "height": 320,
                },
                use_container_width=True,
            )

        with g_der:
            st.markdown("**Descomposición media de $Z_1$, $Z_2$ y $Z_3$ — Simulado (minutos)**")
            datos_comp = _construir_datos_barras_componentes(resumenes)
            st.vega_lite_chart(
                datos_comp,
                {
                    "mark": "bar",
                    "encoding": {
                        "x": {"field": "Método", "type": "nominal", "title": "Método"},
                        "xOffset": {"field": "Componente"},
                        "y": {"field": "Minutos", "type": "quantitative", "title": "Minutos promedio [Simulado]"},
                        "color": {"field": "Componente", "type": "nominal", "title": "Indicador"},
                        "tooltip": [
                            {"field": "Método", "type": "nominal"},
                            {"field": "Componente", "type": "nominal"},
                            {"field": "Minutos", "type": "quantitative"},
                        ],
                    },
                    "height": 320,
                },
                use_container_width=True,
            )

        # Botones de exportación CSV y JSON
        st.markdown("### Exportación de resultados [Simulado]")
        prefijo = f"steticpro_simulado_{cfg_e['escenario']}_N{cfg_e['num_replicas']}_seed{cfg_e['semilla']}"
        d1, d2, d3 = st.columns(3)
        with d1:
            st.download_button(
                label="Descargar tabla resumen simulada (CSV)",
                data=exp["csv_resumen"].encode("utf-8"),
                file_name=f"{prefijo}_resumen.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with d2:
            st.download_button(
                label="Descargar todas las réplicas simuladas (CSV)",
                data=exp["csv_replicas"].encode("utf-8"),
                file_name=f"{prefijo}_replicas.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with d3:
            st.download_button(
                label="Descargar experimento simulado completo (JSON)",
                data=exp["json_experimento"].encode("utf-8"),
                file_name=f"{prefijo}.json",
                mime="application/json",
                use_container_width=True,
            )

    # Sección independiente: Análisis de sensibilidad (Sección 7.4)
    st.divider()
    with st.expander("Análisis de sensibilidad (variar k, τ o pesos w₁, w₂, w₃) [Simulado]"):
        st.caption(
            "Evalúa cómo cambian Z, Z₁, Z₂ y Z₃ en M4 sobre exactamente las mismas jornadas simuladas "
            "al variar el factor de seguridad k, la tolerancia τ o los pesos de la función objetivo."
        )
        s1, s2, s3 = st.columns(3)
        with s1:
            param_sens = st.selectbox(
                "Parámetro a variar",
                options=["k", "tau", "pesos"],
                format_func=lambda p: {
                    "k": "Factor de seguridad k",
                    "tau": "Tolerancia de llegada τ (min)",
                    "pesos": "Perfiles de pesos (w₁, w₂, w₃)",
                }[p],
                key="sens_param",
            )
        with s2:
            esc_sens = st.selectbox(
                "Escenario",
                options=list(ESCENARIOS_DEMANDA.keys()),
                index=1,
                key="sens_esc",
            )
        with s3:
            rep_sens = st.number_input(
                "Réplicas pareadas",
                min_value=10,
                max_value=1000,
                value=100,
                step=10,
                key="sens_rep",
            )

        if st.button("Ejecutar análisis de sensibilidad", key="btn_sens"):
            procs_sens = [
                servicio_sim.planeacion.obtener_procedimiento_modelo(p["id"])
                for p in servicio_sim.repo.listar_procedimientos()
            ]
            if param_sens == "k":
                valores_barrido = [0.0, 0.5, 1.0, 1.5, 2.0]
            elif param_sens == "tau":
                valores_barrido = [5.0, 10.0, 15.0, 20.0, 25.0]
            else:
                valores_barrido = [
                    (1.0, 1.0, 1.0),
                    (2.0, 1.0, 0.5),
                    (1.0, 2.0, 0.5),
                    (0.5, 0.5, 2.0),
                ]
            with st.spinner("Ejecutando barrido de sensibilidad..."):
                filas_sens = ejecutar_analisis_sensibilidad(
                    procedimientos=procs_sens,
                    buffers=[],
                    parametros_base=params,
                    parametro_variado=param_sens,
                    valores=valores_barrido,
                    escenario=esc_sens,
                    num_replicas=int(rep_sens),
                    semilla=42,
                    metodo="M4",
                )
            st.session_state["ultimo_sensibilidad"] = filas_sens

        if "ultimo_sensibilidad" in st.session_state:
            st.dataframe(
                st.session_state["ultimo_sensibilidad"],
                use_container_width=True,
                hide_index=True,
            )

    # Histórico de simulaciones guardadas en SQLite
    st.divider()
    st.subheader("Histórico de simulaciones guardadas [Datos Simulados en SQLite]")
    historico = servicio_sim.listar_historico_simulaciones()
    if not historico:
        st.info("Aún no se han guardado simulaciones en la base de datos.")
    else:
        filas_hist = []
        for h in historico:
            r = h["resumen"]
            cfg_h = h["configuracion"]
            filas_hist.append(
                {
                    "ID": h["id"],
                    "Origen": "Simulado",
                    "Fecha ejecución": h["fecha_ejecucion"],
                    "Escenario": h["escenario"],
                    "Método": h["metodo"],
                    "Réplicas": h["num_replicas"],
                    "Semilla": cfg_h.get("semilla", "—"),
                    "Z Media": round(r["Z"]["media"], 2) if r else "—",
                    "Z Mediana": round(r["Z"]["mediana"], 2) if r else "—",
                    "Z P95": round(r["Z"]["p95"], 2) if r else "—",
                    "Conflictos/día": round(r["prom_conflictos"], 2) if r else "—",
                }
            )
        st.dataframe(filas_hist, use_container_width=True, hide_index=True)

        ids_hist = [h["id"] for h in historico]
        sel_hist = st.selectbox(
            "Exportar registro histórico simulado puntual por ID",
            options=ids_hist,
            format_func=lambda sid: next(
                f"#{h['id']} [Simulado] — {h['fecha_ejecucion']} · {h['escenario']} · {h['metodo']} (N={h['num_replicas']})"
                for h in historico
                if h["id"] == sid
            ),
        )
        reg_sel = next(h for h in historico if h["id"] == sel_hist)
        ch1, ch2 = st.columns(2)
        with ch1:
            csv_h = exportar_replicas_csv({reg_sel["metodo"]: reg_sel["replicas_obj"]})
            st.download_button(
                label=f"Descargar réplicas simuladas #{sel_hist} (CSV)",
                data=csv_h.encode("utf-8"),
                file_name=f"simulacion_{sel_hist}_{reg_sel['metodo']}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with ch2:
            json_h = json.dumps(
                {
                    "tipo_resultado": "simulado",
                    "id": reg_sel["id"],
                    "fecha_ejecucion": reg_sel["fecha_ejecucion"],
                    "metodo": reg_sel["metodo"],
                    "escenario": reg_sel["escenario"],
                    "configuracion": reg_sel["configuracion"],
                    "resumen": reg_sel["resumen"],
                    "resultados": [r.a_dict() for r in reg_sel["replicas_obj"]],
                },
                indent=2,
                ensure_ascii=False,
            )
            st.download_button(
                label=f"Descargar registro simulado #{sel_hist} (JSON)",
                data=json_h.encode("utf-8"),
                file_name=f"simulacion_{sel_hist}_{reg_sel['metodo']}.json",
                mime="application/json",
                use_container_width=True,
            )
