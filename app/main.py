"""Punto de entrada principal de la interfaz Streamlit de SteticPro.

Ejecución:
    streamlit run app/main.py
"""

from pathlib import Path
import sys

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROYECTO))

import streamlit as st

from app.pantalla_agenda import renderizar_pantalla_agenda
from app.pantalla_agendar import renderizar_pantalla_agendar
from app.pantalla_cierre import renderizar_pantalla_cierre
from app.pantalla_ejecucion import renderizar_pantalla_ejecucion
from app.pantalla_parametros import renderizar_pantalla_parametros
from app.pantalla_simulacion import renderizar_pantalla_simulacion
from app.servicios_planeacion import ServicioPlaneacion
from app.servicios_simulacion import ServicioSimulacion
from datos.conexion import inicializar_bd
from ejecucion import GestorEjecucion


@st.cache_resource
def obtener_conexion_app():
    return inicializar_bd(RAIZ_PROYECTO / "steticpro.db", cargar_semilla=True)


def main() -> None:
    st.set_page_config(
        page_title="SteticPro — Punto Láser Center Manizales",
        page_icon="📅",
        layout="wide",
    )

    conn = obtener_conexion_app()
    servicio = ServicioPlaneacion(conn)
    gestor_ej = GestorEjecucion(conn)
    servicio_sim = ServicioSimulacion(conn)

    with st.sidebar:
        st.title("SteticPro")
        st.caption("Punto Láser Center · Sede Manizales")
        st.divider()

        pantalla = st.radio(
            "Navegación",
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
            st.caption(
                f"Jornada: `t = 0..{params_act['T']:g} min` "
                f"(apertura `{params_act['hora_apertura']}`) · "
                f"Rejilla `{params_act['paso_rejilla']} min`"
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
