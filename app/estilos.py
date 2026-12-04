"""Estilos CSS personalizados y componentes visuales para la interfaz SteticPro."""

import html
import streamlit as st


CSS_GLOBAL = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

/* Fondo principal */
.stApp {
    background: radial-gradient(circle at 15% 10%, #172033 0%, #0b1120 45%, #070b14 100%);
    color: #f1f5f9;
}

/* Contenedor principal más limpio */
.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1320px;
}

/* Sidebar elegante */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f172a 0%, #090d16 100%);
    border-right: 1px solid #1e293b;
}

section[data-testid="stSidebar"] .stRadio > div {
    gap: 0.35rem;
}

section[data-testid="stSidebar"] .stRadio label {
    background: rgba(30, 41, 59, 0.45);
    border: 1px solid rgba(51, 65, 85, 0.6);
    border-radius: 10px;
    padding: 0.55rem 0.75rem;
    transition: all 0.18s ease;
    cursor: pointer;
}

section[data-testid="stSidebar"] .stRadio label:hover {
    background: rgba(225, 29, 72, 0.14);
    border-color: rgba(244, 63, 94, 0.55);
}

/* Tarjetas de métricas KPI */
div[data-testid="stMetric"] {
    background: linear-gradient(145deg, #111827 0%, #0f172a 100%);
    border: 1px solid #1e293b;
    border-radius: 14px;
    padding: 1rem 1.15rem;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
}

div[data-testid="stMetricLabel"] {
    color: #94a3b8 !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.03em;
}

div[data-testid="stMetricValue"] {
    color: #f8fafc !important;
    font-weight: 700 !important;
}

/* Contenedores con borde */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(17, 24, 39, 0.82);
    border: 1px solid #1e293b !important;
    border-radius: 14px !important;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.22);
}

/* Formularios */
div[data-testid="stForm"] {
    background: linear-gradient(145deg, rgba(17, 24, 39, 0.92), rgba(15, 23, 42, 0.92));
    border: 1px solid #1e293b;
    border-radius: 16px;
    padding: 1.25rem 1.35rem;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
}

/* Botones primarios con degradado rose-crimson */
button[kind="primary"], div.stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button {
    background: linear-gradient(135deg, #e11d48 0%, #be123c 100%) !important;
    color: #ffffff !important;
    border: 1px solid #fb7185 !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    padding: 0.5rem 1.15rem !important;
    box-shadow: 0 4px 14px rgba(225, 29, 72, 0.32) !important;
    transition: transform 0.12s ease, box-shadow 0.12s ease !important;
}

button[kind="primary"]:hover, div.stButton > button[kind="primary"]:hover, div[data-testid="stFormSubmitButton"] > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 18px rgba(225, 29, 72, 0.48) !important;
}

/* Botones secundarios */
button[kind="secondary"] {
    background: #1e293b !important;
    color: #e2e8f0 !important;
    border: 1px solid #334155 !important;
    border-radius: 10px !important;
    font-weight: 500 !important;
}

button[kind="secondary"]:hover {
    border-color: #64748b !important;
    background: #273549 !important;
}

/* Pestañas (tabs) */
button[data-baseweb="tab"] {
    background: rgba(15, 23, 42, 0.7) !important;
    border-radius: 10px 10px 0 0 !important;
    color: #94a3b8 !important;
    font-weight: 600 !important;
    padding: 0.6rem 1.1rem !important;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: #fb7185 !important;
    border-bottom: 2px solid #e11d48 !important;
    background: rgba(225, 29, 72, 0.08) !important;
}

/* Tablas y DataFrames */
div[data-testid="stDataFrame"] {
    border: 1px solid #1e293b;
    border-radius: 12px;
    overflow: hidden;
}

/* Badges y cabeceras personalizadas */
.sp-hero {
    background: linear-gradient(125deg, #111827 0%, #1e1b2e 55%, #0f172a 100%);
    border: 1px solid #293548;
    border-left: 4px solid #e11d48;
    border-radius: 16px;
    padding: 1.15rem 1.4rem;
    margin-bottom: 1.25rem;
    box-shadow: 0 8px 28px rgba(0, 0, 0, 0.3);
}

.sp-hero-kicker {
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #fb7185;
    background: rgba(225, 29, 72, 0.14);
    border: 1px solid rgba(244, 63, 94, 0.35);
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
    margin-bottom: 0.45rem;
}

.sp-hero-title {
    font-size: 1.55rem;
    font-weight: 800;
    color: #f8fafc;
    margin: 0 0 0.3rem 0;
    line-height: 1.2;
}

.sp-hero-sub {
    font-size: 0.92rem;
    color: #94a3b8;
    margin: 0;
}

.sp-pill {
    display: inline-block;
    font-size: 0.78rem;
    font-weight: 600;
    padding: 0.22rem 0.62rem;
    border-radius: 8px;
    margin-right: 0.35rem;
    margin-bottom: 0.25rem;
}

.sp-pill-rose {
    background: rgba(225, 29, 72, 0.16);
    color: #fda4af;
    border: 1px solid rgba(244, 63, 94, 0.35);
}

.sp-pill-sky {
    background: rgba(14, 165, 233, 0.15);
    color: #7dd3fc;
    border: 1px solid rgba(56, 189, 248, 0.35);
}

.sp-pill-emerald {
    background: rgba(16, 185, 129, 0.15);
    color: #6ee7b7;
    border: 1px solid rgba(52, 211, 153, 0.35);
}

.sp-pill-slate {
    background: rgba(100, 116, 139, 0.18);
    color: #cbd5e1;
    border: 1px solid rgba(148, 163, 184, 0.3);
}

.sp-rec-best {
    background: linear-gradient(135deg, rgba(225, 29, 72, 0.13) 0%, rgba(15, 23, 42, 0.95) 70%);
    border: 1.5px solid #e11d48;
    border-radius: 14px;
    padding: 1rem 1.2rem;
    margin-bottom: 0.65rem;
}

.sp-rec-alt {
    background: rgba(17, 24, 39, 0.85);
    border: 1px solid #263244;
    border-radius: 14px;
    padding: 0.9rem 1.15rem;
    margin-bottom: 0.65rem;
}

.sp-sidebar-brand {
    background: linear-gradient(135deg, rgba(225, 29, 72, 0.18), rgba(15, 23, 42, 0.9));
    border: 1px solid rgba(244, 63, 94, 0.35);
    border-radius: 14px;
    padding: 0.95rem 1rem;
    margin-bottom: 0.75rem;
}
</style>
"""


def inyectar_estilos() -> None:
    """Inyecta el tema visual ejecutivo oscuro en la página Streamlit."""
    st.markdown(CSS_GLOBAL, unsafe_allow_html=True)


def renderizar_cabecera_pantalla(etiqueta: str, titulo: str, subtitulo: str) -> None:
    """Renderiza una tarjeta de encabezado moderna consistente con el diseño Canvas."""
    et_esc = html.escape(etiqueta)
    tit_esc = html.escape(titulo)
    sub_esc = html.escape(subtitulo)
    st.markdown(
        f"""
        <div class="sp-hero">
            <div class="sp-hero-kicker">{et_esc}</div>
            <div class="sp-hero-title">{tit_esc}</div>
            <p class="sp-hero-sub">{sub_esc}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
