"""Pantalla 4: Cierre de jornada, cálculo de Z y consulta de histórico."""

from datetime import date
import streamlit as st

from app.utilidades_tiempo import minutos_a_hora_reloj
from app.estilos import renderizar_cabecera_pantalla
from ejecucion import GestorEjecucion


def renderizar_pantalla_cierre(gestor: GestorEjecucion) -> None:
    renderizar_cabecera_pantalla(
        "Módulo 04 · Evaluación real",
        "Cierre y resultados del día",
        "Calcula la función objetivo Z = w₁·Z₁ + w₂·Z₂ + w₃·Z₃ sobre la agenda ejecutada "
        "y guarda el cierre oficial en el histórico real.",
    )

    fecha_sel = st.date_input("Fecha a evaluar / cerrar", value=date.today(), key="cierre_fecha")
    fecha_str = fecha_sel.isoformat()

    prev = gestor.previsualizar_cierre_jornada(fecha_str)
    params = prev["parametros"]
    res = prev["resultado_z"]
    pendientes = prev["citas_pendientes"]

    # KPIs principales de la función objetivo Z
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Z₁ — Espera promedio", f"{res.z1:.2f} min", help="Promedio de Iₙ − máx(aₙ, sₙ) en citas atendidas")
    k2.metric("Z₂ — Tiempo extra promedio", f"{res.z2:.2f} min", help="Promedio sobre 3 cabinas de máx(0, F_c − T)")
    k3.metric("Z₃ — Tiempo inactivo promedio", f"{res.z3:.2f} min", help="Promedio sobre 3 cabinas de (T − U_c)")
    k4.metric("Z — Función objetivo total", f"{res.z:.2f}", help=f"Pesos: w₁={params.w1:g}, w₂={params.w2:g}, w₃={params.w3:g}")

    st.caption(
        f"Citas atendidas: **{res.citas_atendidas}** · "
        f"Citas excluidas de Z₁ (canceladas / no asistió): **{res.citas_excluidas}** · "
        f"Pesos aplicados: `w₁={params.w1:g}, w₂={params.w2:g}, w₃={params.w3:g}`"
    )

    st.subheader("Desglose por cabina")
    filas_cab = []
    for cab, det in res.detalle_cabinas.items():
        filas_cab.append(
            {
                "Cabina": f"Cabina {cab}",
                "Fin último servicio F_c (min)": round(det["F_c"], 2),
                "Hora reloj F_c": minutos_a_hora_reloj(det["F_c"], params.hora_apertura) if det["F_c"] > 0 else "—",
                "Tiempo efectivo U_c (min)": round(det["U_c"], 2),
                "Tiempo extra máx(0, F_c - T)": round(det["tiempo_extra"], 2),
                "Tiempo inactivo (T - U_c)": round(det["tiempo_inactivo"], 2),
            }
        )
    st.dataframe(filas_cab, use_container_width=True, hide_index=True)

    st.divider()
    if prev["ya_cerrada"]:
        st.success(
            f"La jornada del **{fecha_str}** ya está cerrada oficialmente en el histórico "
            f"(Z guardado = **{prev['cierre_guardado']['z']:.2f}**)."
        )
    else:
        if pendientes:
            st.warning(
                f"Hay **{len(pendientes)}** cita(s) sin estado final (en estado `programada`, `llego` o `en_curso`). "
                "Complétalas en la pantalla **3. Ejecución** antes de cerrar la jornada."
            )
        if st.button(
            "Cerrar jornada oficialmente y guardar en histórico",
            type="primary",
            disabled=bool(pendientes) or not prev["citas"],
        ):
            try:
                cerrado = gestor.cerrar_jornada(fecha_str)
                st.success(
                    f"Jornada del **{fecha_str}** cerrada correctamente (ID cierre #{cerrado['cierre_id']}, "
                    f"Z = **{cerrado['resultado_z'].z:.2f}**)."
                )
                st.rerun()
            except ValueError as err:
                st.error(str(err))

    st.divider()
    st.subheader("Histórico de jornadas cerradas (datos reales)")
    cierres = gestor.repo.listar_cierres_jornada()
    if not cierres:
        st.info("Aún no hay jornadas cerradas registradas en el histórico.")
    else:
        filas_hist = []
        for ch in cierres:
            p_usados = ch["parametros"]
            filas_hist.append(
                {
                    "Fecha": ch["fecha"],
                    "Z₁ (min)": round(float(ch["z1"]), 2),
                    "Z₂ (min)": round(float(ch["z2"]), 2),
                    "Z₃ (min)": round(float(ch["z3"]), 2),
                    "Z total": round(float(ch["z"]), 2),
                    "T (min)": p_usados.get("T"),
                    "τ (min)": p_usados.get("tau"),
                    "k": p_usados.get("k"),
                    "Pesos (w₁, w₂, w₃)": f"({p_usados.get('w1')}, {p_usados.get('w2')}, {p_usados.get('w3')})",
                }
            )
        st.dataframe(filas_hist, use_container_width=True, hide_index=True)
