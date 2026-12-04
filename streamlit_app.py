"""Punto de entrada principal en la raíz para Streamlit Community Cloud.

También puede ejecutarse localmente con:
    streamlit run streamlit_app.py
"""

from pathlib import Path
import sys

RAIZ_PROYECTO = Path(__file__).resolve().parent
if str(RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROYECTO))

from app.main import main

if __name__ == "__main__":
    main()
