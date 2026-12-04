# SteticPro — Punto Láser Center (Sede Manizales)

Herramienta de apoyo a la decisión para la programación en línea de citas, gestión de cabinas y máquina compartida, seguimiento de ejecución diaria y simulación comparativa en **Punto Láser Center (sede Manizales)**.

---

## 1. Arquitectura del proyecto

```text
steticpro/
├── nucleo/                  # Modelo matemático puro (sin UI ni BD)
│   ├── modelos.py           # Entidades: Procedimiento, Parametros, CitaProgramada, CitaEjecutada, ResultadoZ
│   ├── restricciones.py     # Factibilidad en 3 cabinas, máquina láser única, buffers B y cierre T
│   ├── heuristica.py        # Heurística constructiva en línea: Best-Fit → Least-Loaded
│   └── metricas.py          # Fórmula única de Z = w1·Z1 + w2·Z2 + w3·Z3 sobre agenda ejecutada
├── datos/                   # Persistencia SQLite (horas en minutos desde apertura t = 0)
│   ├── esquema.py           # 7 tablas: procedimientos, parametros, buffers, citas, ejecucion, cierres_jornada, simulaciones
│   ├── conexion.py          # Inicialización y conexión SQLite
│   ├── repositorio.py       # Capa CRUD completa
│   └── semilla.py           # Carga inicial con los 9 procedimientos de la Tabla 1 y parámetros provisionales
├── ejecucion/               # Seguimiento del día real y motor determinista común
│   └── gestor_ejecucion.py  # Estados, cancelación por tolerancia (d > τ), validaciones, alertas en vivo y cierre
├── simulacion/              # Simulador de réplicas y análisis estadístico
│   ├── generador.py         # Generador reproducible con semilla fija (escenarios tranquilo, normal, saturado)
│   ├── metodos.py           # Métodos comparados M1 (estilo EstetiCloud), M2, M3 (k=0) y M4 (heurística completa)
│   ├── motor.py             # Ejecución simulada reutilizando la fórmula única de Z
│   └── analisis.py          # Media, desv. estándar, mediana, P5, P95, diferencias pareadas (IC 95%), sensibilidad y CSV/JSON
├── app/                     # Interfaz web en Streamlit (6 pantallas)
│   ├── main.py              # Navegación principal
│   ├── pantalla_agendar.py  # Pantalla 1: Agendar solicitud con recomendaciones justificadas
│   ├── pantalla_agenda.py   # Pantalla 2: Agenda del día por cabina y línea de tiempo
│   ├── pantalla_ejecucion.py# Pantalla 3: Ejecución del día en vivo con alertas
│   ├── pantalla_cierre.py   # Pantalla 4: Cierre oficial de jornada, cálculo de Z e histórico real
│   ├── pantalla_simulacion.py# Pantalla 5: Simulación M1-M4, análisis pareado, sensibilidad y exportación CSV/JSON
│   ├── pantalla_parametros.py# Pantalla 6: Edición de ρ, δ, k, τ, T, w1..w3, μ, σ y buffers B
│   ├── servicios_planeacion.py
│   ├── servicios_simulacion.py
│   └── utilidades_tiempo.py
├── scripts/
│   └── verificar_proyecto.py# Verificación integral CLI y smoke test de escenarios
├── pruebas/                 # Batería de pruebas automatizadas (Etapas 1 a 7)
├── .gitignore
└── requirements.txt
```

---

## 2. Instalación y ejecución

### Requisitos previos
- Python 3.10 o superior.

### Pasos de instalación

```bash
python -m venv .venv

# En Windows (PowerShell):
.venv\Scripts\Activate.ps1

# En macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### Ejecutar verificación integral y pruebas

```bash
python scripts/verificar_proyecto.py
pytest -v
```

### Iniciar la aplicación web (Streamlit)

```bash
streamlit run app/main.py
```

---

## 3. Pantallas de la aplicación

1. **Agendar:** Ingresa nombre del cliente, fecha y procedimiento; muestra las mejores opciones ordenadas por **Best-Fit → Least-Loaded** con desglose de $\Delta = \rho + \mu + k\cdot\sigma + m\cdot\delta$ y registra si el colaborador acepta la recomendación o elige una alternativa.
2. **Agenda del día:** Visualiza la ocupación planeada por cabina (Cabinas 1, 2 y 3), buffers $B$, uso de la máquina depiladora láser y citas agendadas.
3. **Ejecución:** Registra llegada real ($a_n$), inicio real ($I_n$), fin real o inasistencia; cancela automáticamente si $d_n = a_n - s_n > \tau$ y muestra alertas operativas en vivo sin reprogramar citas confirmadas.
4. **Cierre y resultados del día:** Calcula oficialmente $Z_1, Z_2, Z_3$ y $Z$ sobre la agenda ejecutada, presenta el desglose por cabina y guarda el cierre en el histórico real de SQLite.
5. **Simulación:** Compara **M1** (estilo EstetiCloud, sin validación ni buffers), **M2** (primer hueco validado), **M3** (heurística con $k=0$) y **M4** (heurística completa) sobre $N$ réplicas con semilla fija; incluye estadísticos (media, desviación estándar, mediana, P5, P95), comparación pareada con IC del 95 %, análisis de sensibilidad ($k$, $\tau$, pesos $w$) y descarga en **CSV** y **JSON**.
6. **Parámetros y procedimientos:** Permite editar los parámetros del modelo ($\rho, \delta, k, \tau, T, w_1, w_2, w_3$, paso de rejilla, hora de apertura), los tiempos ($\mu, \sigma$, uso de máquina) de cada procedimiento y los bloques buffer $B$ por fecha.

---

## 4. Calibración con datos reales de la sede Manizales

Los valores iniciales cargados en `datos/semilla.py` y las distribuciones de `simulacion/generador.py` están marcados como **provisionales**. Cuando el equipo disponga de mediciones reales de la sede:

1. **Desviaciones estándar ($\sigma$) y medias ($\mu$) por procedimiento:** actualizar directamente desde la pantalla **6. Parámetros y procedimientos** (se guardan en SQLite).
2. **Parámetros operativos ($\rho, \delta, \tau, k, T$) y bloques buffer ($B$):** editar en la pantalla **6. Parámetros y procedimientos** con su fecha de vigencia.
3. **Pesos de la función objetivo ($w_1, w_2, w_3$):** ajustar desde la pantalla **6** evaluando su impacto mediante el análisis de sensibilidad de la pantalla **5. Simulación**.
4. **Distribuciones del generador de simulación:** ajustar `ConfiguracionGenerador` en `simulacion/generador.py` con las distribuciones empíricas de desfases de llegada $d_n$ y duraciones reales observadas.

---

## 5. Control de versiones (Git)

El archivo `.gitignore` excluye automáticamente `*.db`, `.venv/` y archivos temporales para evitar subir datos reales de clientes al repositorio privado de GitHub.
