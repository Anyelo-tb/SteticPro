"""Punto de entrada principal de la interfaz Streamlit de SteticPro.

Ejecución:
    streamlit run streamlit_app.py
"""

from pathlib import Path
import sys

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROYECTO))

import streamlit as st

from app.estilos import inyectar_estilos
from app.pantalla_agenda import renderizar_pantalla_agenda
from app.pantalla_agendar import renderizar_pantalla_agendar
from app.pantalla_cierre import renderizar_pantalla_cierre
from app.pantalla_ejecucion import renderizar_pantalla_ejecucion
from app.pantalla_parametros import renderizar_pantalla_parametros
from app.pantalla_simulacion import renderizar_pantalla_simulacion
from app.servicios_planeacion import ServicioPlaneacion
from app.servicios_simulacion import ServicioSimulacion
from app.utilidades_tiempo import minutos_a_hora_reloj
from datos.conexion import inicializar_bd
from ejecucion import GestorEjecucion


@st.cache_resource
def obtener_conexion_app():
    return inicializar_bd(RAIZ_PROYECTO / "steticpro.db", cargar_semilla=True)


def main() -> None:
    st.set_page_config(
        page_title="SteticPro — Punto Láser Center Manizales",
        page_icon="✨",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inyectar_estilos()

    conn = obtener_conexion_app()
    servicio = ServicioPlaneacion(conn)
    gestor_ej = GestorEjecucion(conn)
    servicio_sim = ServicioSimulacion(conn)

    with st.sidebar:
        st.markdown(
            """
            <div class="sp-sidebar-brand">
                <div style="font-size:0.72rem; font-weight:700; letter-spacing:0.08em; color:#fda4af; text-transform:uppercase;">
                    Punto Láser Center
                </div>
                <div style="font-size:1.45rem; font-weight:800; color:#f8fafc; margin:2px 0;">
                    ✨ SteticPro
                </div>
                <div style="font-size:0.8rem; color:#94a3b8;">
                    Sede Manizales · 3 Cabinas · 1 Láser
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        pantalla = st.radio(
            "Módulos operativos",
            [
                "1. Agendar",
                "2. Agenda del día",
                "3. Ejecución",
                "4. Cierre y resultados del día",
                "5. Simulación",
                "6. Parámetros y procedimientos",
            ],
        )

        st.divider()
        params_act = servicio.repo.obtener_parametros_vigentes()
        if params_act:
            cierre_hhmm = minutos_a_hora_reloj(float(params_act["T"]), str(params_act["hora_apertura"]))
            st.markdown(
                f"""
                <div style="background:#0f172a; border:1px solid #1e293b; border-radius:12px; padding:0.75rem 0.85rem; font-size:0.78rem; color:#cbd5e1;">
                    <div style="font-weight:700; color:#f8fafc; margin-bottom:4px;">Configuración vigente</div>
                    <div>🕒 Horario: <b>{params_act['hora_apertura']} – {cierre_hhmm}</b> (T={params_act['T']:g}m)</div>
                    <div>📐 Rejilla: <b>{params_act['paso_rejilla']} min</b> · Tolerancia τ: <b>{params_act['tau']:g}m</b></div>
                    <div>⚙️ ρ={params_act['rho']:g}m · δ={params_act['delta']:g}m · k={params_act['k']:g}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    if pantalla == "1. Agendar":
        renderizar_pantalla_agendar(servicio)
    elif pantalla == "2. Agenda del día":
        renderizar_pantalla_agenda(servicio)
    elif pantalla == "3. Ejecución":
        renderizar_pantalla_ejecucion(gestor_ej)
    elif pantalla == "4. Cierre y resultados del día":
        renderizar_pantalla_cierre(gestor_ej)
    elif pantalla == "5. Simulación":
        renderizar_pantalla_simulacion(servicio_sim)
    elif pantalla == "6. Parámetros y procedimientos":
        renderizar_pantalla_parametros(servicio)


if __name__ == "__main__":
    main()
