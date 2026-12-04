"""Capa de acceso a datos (CRUD) sobre SQLite para SteticPro."""

from datetime import datetime
import json
import sqlite3
from typing import Any, Dict, List, Optional


def _fila_a_dict(fila: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    return dict(fila) if fila is not None else None


class RepositorioSteticPro:
    """Encapsula todas las consultas y escrituras en SQLite."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    # --- Procedimientos ---

    def listar_procedimientos(self) -> List[Dict[str, Any]]:
        filas = self.conn.execute(
            "SELECT * FROM procedimientos ORDER BY id ASC"
        ).fetchall()
        return [dict(f) for f in filas]

    def obtener_procedimiento(self, proc_id: int) -> Optional[Dict[str, Any]]:
        fila = self.conn.execute(
            "SELECT * FROM procedimientos WHERE id = ?",
            (proc_id,),
        ).fetchone()
        return _fila_a_dict(fila)

    def actualizar_procedimiento(
        self,
        proc_id: int,
        mu: float,
        sigma: float,
        usa_maquina: int,
    ) -> bool:
        with self.conn:
            cur = self.conn.execute(
                """
                UPDATE procedimientos
                SET mu = ?, sigma = ?, usa_maquina = ?
                WHERE id = ?
                """,
                (mu, sigma, int(bool(usa_maquina)), proc_id),
            )
            return cur.rowcount > 0

    # --- Parámetros ---

    def obtener_parametros_vigentes(
        self,
        fecha: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Retorna el último conjunto de parámetros vigente para la fecha indicada."""
        if fecha is None:
            fila = self.conn.execute(
                "SELECT * FROM parametros ORDER BY fecha_vigencia DESC, id DESC LIMIT 1"
            ).fetchone()
        else:
            fila = self.conn.execute(
                """
                SELECT * FROM parametros
                WHERE fecha_vigencia <= ?
                ORDER BY fecha_vigencia DESC, id DESC
                LIMIT 1
                """,
                (fecha,),
            ).fetchone()
            if fila is None:
                fila = self.conn.execute(
                    "SELECT * FROM parametros ORDER BY fecha_vigencia ASC, id ASC LIMIT 1"
                ).fetchone()
        return _fila_a_dict(fila)

    def guardar_parametros(self, params: Dict[str, Any]) -> int:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO parametros (
                    rho, delta, k, tau, T, w1, w2, w3,
                    paso_rejilla, hora_apertura, fecha_vigencia
                )
                VALUES (
                    :rho, :delta, :k, :tau, :T, :w1, :w2, :w3,
                    :paso_rejilla, :hora_apertura, :fecha_vigencia
                )
                """,
                {
                    "rho": params["rho"],
                    "delta": params["delta"],
                    "k": params["k"],
                    "tau": params["tau"],
                    "T": params["T"],
                    "w1": params["w1"],
                    "w2": params["w2"],
                    "w3": params["w3"],
                    "paso_rejilla": params.get("paso_rejilla", 5),
                    "hora_apertura": params.get("hora_apertura", "08:00"),
                    "fecha_vigencia": params["fecha_vigencia"],
                },
            )
            return int(cur.lastrowid)

    # --- Buffers ---

    def listar_buffers(self, fecha: str) -> List[Dict[str, Any]]:
        filas = self.conn.execute(
            "SELECT * FROM buffers WHERE fecha = ? ORDER BY inicio ASC",
            (fecha,),
        ).fetchall()
        return [dict(f) for f in filas]

    def agregar_buffer(self, fecha: str, inicio: float, fin: float) -> int:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO buffers (fecha, inicio, fin) VALUES (?, ?, ?)",
                (fecha, inicio, fin),
            )
            return int(cur.lastrowid)

    def eliminar_buffer(self, buffer_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM buffers WHERE id = ?", (buffer_id,))
            return cur.rowcount > 0

    # --- Citas ---

    def crear_cita(
        self,
        fecha: str,
        cliente: str,
        procedimiento_id: int,
        cabina: int,
        inicio_programado: float,
        delta_bloque: float,
        fue_recomendada: bool = True,
        fecha_solicitud: Optional[str] = None,
        estado: str = "programada",
    ) -> int:
        ts = fecha_solicitud or datetime.now().isoformat(timespec="seconds")
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO citas (
                    fecha, cliente, procedimiento_id, cabina,
                    inicio_programado, delta_bloque, estado,
                    fecha_solicitud, fue_recomendada
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fecha,
                    cliente,
                    procedimiento_id,
                    cabina,
                    inicio_programado,
                    delta_bloque,
                    estado,
                    ts,
                    int(bool(fue_recomendada)),
                ),
            )
            return int(cur.lastrowid)

    def listar_citas_por_fecha(self, fecha: str) -> List[Dict[str, Any]]:
        filas = self.conn.execute(
            """
            SELECT c.*, p.nombre AS procedimiento_nombre, p.mu, p.sigma, p.usa_maquina
            FROM citas c
            JOIN procedimientos p ON p.id = c.procedimiento_id
            WHERE c.fecha = ?
            ORDER BY c.inicio_programado ASC, c.cabina ASC
            """,
            (fecha,),
        ).fetchall()
        return [dict(f) for f in filas]


    def obtener_cita(self, cita_id: int) -> Optional[Dict[str, Any]]:
        fila = self.conn.execute(
            """
            SELECT c.*, p.nombre AS procedimiento_nombre, p.mu, p.sigma, p.usa_maquina
            FROM citas c
            JOIN procedimientos p ON p.id = c.procedimiento_id
            WHERE c.id = ?
            """,
            (cita_id,),
        ).fetchone()
        return _fila_a_dict(fila)

    def obtener_cierre_por_fecha(self, fecha: str) -> Optional[Dict[str, Any]]:
        fila = self.conn.execute(
            "SELECT * FROM cierres_jornada WHERE fecha = ?",
            (fecha,),
        ).fetchone()
        if fila is None:
            return None
        d = dict(fila)
        d["parametros"] = json.loads(d["parametros_json"])
        return d

    def actualizar_estado_cita(self, cita_id: int, nuevo_estado: str) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "UPDATE citas SET estado = ? WHERE id = ?",
                (nuevo_estado, cita_id),
            )
            return cur.rowcount > 0

    # --- Ejecución ---

    def registrar_ejecucion(
        self,
        id_cita: int,
        llegada_real: Optional[float] = None,
        inicio_real: Optional[float] = None,
        fin_real: Optional[float] = None,
    ) -> None:
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO ejecucion (id_cita, llegada_real, inicio_real, fin_real)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id_cita) DO UPDATE SET
                    llegada_real = excluded.llegada_real,
                    inicio_real = excluded.inicio_real,
                    fin_real = excluded.fin_real
                """,
                (id_cita, llegada_real, inicio_real, fin_real),
            )

    def obtener_ejecucion(self, id_cita: int) -> Optional[Dict[str, Any]]:
        fila = self.conn.execute(
            "SELECT * FROM ejecucion WHERE id_cita = ?",
            (id_cita,),
        ).fetchone()
        return _fila_a_dict(fila)

    # --- Cierres de jornada ---

    def guardar_cierre_jornada(
        self,
        fecha: str,
        z1: float,
        z2: float,
        z3: float,
        z: float,
        parametros: Dict[str, Any],
    ) -> int:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO cierres_jornada (fecha, z1, z2, z3, z, parametros_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (fecha, z1, z2, z3, z, json.dumps(parametros, ensure_ascii=False)),
            )
            return int(cur.lastrowid)

    def listar_cierres_jornada(self) -> List[Dict[str, Any]]:
        filas = self.conn.execute(
            "SELECT * FROM cierres_jornada ORDER BY fecha DESC"
        ).fetchall()
        resultados = []
        for f in filas:
            d = dict(f)
            d["parametros"] = json.loads(d["parametros_json"])
            resultados.append(d)
        return resultados

    # --- Simulaciones ---

    def guardar_simulacion(
        self,
        configuracion: Dict[str, Any],
        metodo: str,
        escenario: str,
        resultados: List[Dict[str, Any]],
        fecha_ejecucion: Optional[str] = None,
    ) -> int:
        ts = fecha_ejecucion or datetime.now().isoformat(timespec="seconds")
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO simulaciones (
                    fecha_ejecucion, configuracion_json, metodo, escenario, resultados_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    ts,
                    json.dumps(configuracion, ensure_ascii=False),
                    metodo,
                    escenario,
                    json.dumps(resultados, ensure_ascii=False),
                ),
            )
            return int(cur.lastrowid)

    def listar_simulaciones(self) -> List[Dict[str, Any]]:
        filas = self.conn.execute(
            "SELECT * FROM simulaciones ORDER BY id DESC"
        ).fetchall()
        salida = []
        for f in filas:
            d = dict(f)
            d["configuracion"] = json.loads(d["configuracion_json"])
            d["resultados"] = json.loads(d["resultados_json"])
            salida.append(d)
        return salida
