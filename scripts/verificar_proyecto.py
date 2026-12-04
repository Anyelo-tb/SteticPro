"""Script de verificación integral y smoke test CLI para SteticPro.

Ejecución:
    python scripts/verificar_proyecto.py
"""

from pathlib import Path
import py_compile
import sys

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from app.servicios_planeacion import ServicioPlaneacion
from datos.conexion import inicializar_bd
from nucleo import IntervaloBuffer
from simulacion import (
    calcular_diferencias_pareadas,
    ejecutar_experimento_simulacion,
    resumir_experimento,
)

TABLAS_ESPERADAS = {
    "procedimientos",
    "parametros",
    "buffers",
    "citas",
    "ejecucion",
    "cierres_jornada",
    "simulaciones",
}


def verificar_compilacion() -> int:
    archivos = sorted(RAIZ.rglob("*.py"))
    for archivo in archivos:
        py_compile.compile(str(archivo), doraise=True)
    return len(archivos)


def verificar_base_datos() -> None:
    conn = inicializar_bd(":memory:", cargar_semilla=True)
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tablas = {row[0] for row in cur.fetchall()}
    faltantes = TABLAS_ESPERADAS - tablas
    assert not faltantes, f"Faltan tablas en SQLite: {faltantes}"

    srv = ServicioPlaneacion(conn)
    procs = srv.repo.listar_procedimientos()
    assert len(procs) == 9, f"Se esperaban 9 procedimientos semilla, hay {len(procs)}"
    params = srv.repo.obtener_parametros_vigentes()
    assert params is not None, "No se cargaron parámetros iniciales"
    conn.close()


def ejecutar_smoke_test_simulacion() -> None:
    conn = inicializar_bd(":memory:", cargar_semilla=True)
    srv = ServicioPlaneacion(conn)
    procs = [srv.obtener_procedimiento_modelo(p["id"]) for p in srv.repo.listar_procedimientos()]
    params = srv.obtener_parametros_modelo()
    buffers = [IntervaloBuffer(240.0, 300.0)]

    print("\n=== SMOKE TEST DE SIMULACIÓN [DATOS SIMULADOS] (N=30, semilla=42) ===")
    for escenario in ("tranquilo", "normal", "saturado"):
        res = ejecutar_experimento_simulacion(
            procedimientos=procs,
            buffers=buffers,
            parametros=params,
            escenario=escenario,
            num_replicas=30,
            semilla=42,
            metodos=("M1", "M2", "M3", "M4"),
        )
        resumenes = resumir_experimento(res)
        pares = {
            p["metodo_comparado"]: p
            for p in calcular_diferencias_pareadas(res, metodo_referencia="M1", metrica="z")
        }
        print(f"\nEscenario: {escenario.upper()}")
        print(f"{'Método':<8} {'Z Media':>10} {'Z1 Esp':>10} {'Z2 Ext':>10} {'Z3 Ina':>10} {'Conflictos':>12} {'Reducc. vs M1':>15}")
        for r in resumenes:
            m = r["metodo"]
            red = f"{pares[m]['reduccion_pct']:+.1f}%" if m in pares else "Baseline"
            print(
                f"{m:<8} "
                f"{r['Z']['media']:>10.2f} "
                f"{r['Z1']['media']:>10.2f} "
                f"{r['Z2']['media']:>10.2f} "
                f"{r['Z3']['media']:>10.2f} "
                f"{r['prom_conflictos']:>12.2f} "
                f"{red:>15}"
            )
    conn.close()


def main() -> None:
    total_py = verificar_compilacion()
    print(f"[OK] Compilación verificada: {total_py} archivos Python sin errores de sintaxis.")
    verificar_base_datos()
    print("[OK] Base de datos SQLite verificada: 7 tablas y semilla de 9 procedimientos.")
    ejecutar_smoke_test_simulacion()
    print("\n[OK] Verificación integral de SteticPro finalizada con éxito.")


if __name__ == "__main__":
    main()
