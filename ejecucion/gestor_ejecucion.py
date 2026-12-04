"""Módulo de ejecución del día real y motor común de ejecución (Secciones 6 y 7.3).

Reglas implementadas:
- Estados: programada -> llego -> en_curso -> finalizada;
  alternativos finales: cancelada_tolerancia (d_n > tau) y no_asistio.
- Si d_n = a_n - s_n > tau, la cita pasa automáticamente a cancelada_tolerancia.
- Una cita no inicia antes de su hora programada s_n aunque el cliente llegue antes.
- Validaciones:
  * El fin no puede ser anterior al inicio.
  * No se puede iniciar una cita sin llegada registrada.
  * El inicio no puede ser anterior a la llegada ni anterior a s_n.
  * Una cabina no puede tener dos citas en curso a la vez.
  * La máquina láser no puede estar en dos citas en curso a la vez.
- Alertas informativas en vivo sin reprogramar citas.
"""

from dataclasses import dataclass
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from app.servicios_planeacion import ServicioPlaneacion
from datos.repositorio import RepositorioSteticPro
from nucleo import (
    CABINAS_SEDE,
    CitaEjecutada,
    CitaProgramada,
    Parametros,
    ResultadoZ,
    calcular_funcion_objetivo,
)

ESTADOS_FINALES = frozenset({"finalizada", "cancelada_tolerancia", "no_asistio"})


@dataclass(frozen=True)
class AlertaEjecucion:
    """Alerta informativa en vivo durante la ejecución de la jornada."""

    nivel: str  # "warning" o "error"
    tipo: str   # "cabina" o "maquina"
    cabina: int
    cita_origen_id: Optional[int]
    cita_afectada_id: int
    mensaje: str


class GestorEjecucion:
    """Gestiona el registro real del día, validaciones, alertas y cierre de jornada."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.repo = RepositorioSteticPro(conn)
        self.planeacion = ServicioPlaneacion(conn)

    # --- Consultas consolidadas ---

    def listar_citas_con_ejecucion(self, fecha: str) -> List[Dict[str, Any]]:
        """Retorna todas las citas del día enriquecidas con sus tiempos reales y desfase."""
        citas = self.repo.listar_citas_por_fecha(fecha)
        resultado: List[Dict[str, Any]] = []
        for c in citas:
            ej = self.repo.obtener_ejecucion(int(c["id"]))
            llegada = ej["llegada_real"] if ej else None
            inicio_r = ej["inicio_real"] if ej else None
            fin_r = ej["fin_real"] if ej else None
            desfase = (
                float(llegada) - float(c["inicio_programado"])
                if llegada is not None
                else None
            )
            espera = None
            if llegada is not None and inicio_r is not None:
                habilitado = max(float(llegada), float(c["inicio_programado"]))
                espera = max(0.0, float(inicio_r) - habilitado)

            fila = dict(c)
            fila["llegada_real"] = llegada
            fila["inicio_real"] = inicio_r
            fila["fin_real"] = fin_r
            fila["desfase"] = desfase
            fila["espera_real"] = espera
            resultado.append(fila)
        return resultado

    # --- Transiciones de estado y registro de tiempos ---

    def registrar_llegada(self, cita_id: int, llegada_real: float) -> Dict[str, Any]:
        """Registra la llegada real a_n. Si d_n = a_n - s_n > tau, cancela por tolerancia."""
        cita = self.repo.obtener_cita(cita_id)
        if cita is None:
            raise ValueError(f"Cita id={cita_id} no encontrada.")
        if cita["estado"] in ESTADOS_FINALES:
            raise ValueError(
                f"No se puede registrar llegada en una cita con estado '{cita['estado']}'."
            )
        if cita["estado"] == "en_curso":
            raise ValueError("La cita ya se encuentra en curso.")

        params = self.planeacion.obtener_parametros_modelo(cita["fecha"])
        s_n = float(cita["inicio_programado"])
        a_n = float(llegada_real)
        d_n = a_n - s_n

        self.repo.registrar_ejecucion(
            id_cita=cita_id,
            llegada_real=a_n,
            inicio_real=None,
            fin_real=None,
        )

        if d_n > params.tau + 1e-9:
            nuevo_estado = "cancelada_tolerancia"
        else:
            nuevo_estado = "llego"

        self.repo.actualizar_estado_cita(cita_id, nuevo_estado)
        return {
            "cita_id": cita_id,
            "estado": nuevo_estado,
            "llegada_real": a_n,
            "desfase": d_n,
            "tau": params.tau,
        }

    def registrar_inicio(self, cita_id: int, inicio_real: float) -> Dict[str, Any]:
        """Registra el inicio real I_n aplicando todas las validaciones de la Sección 6."""
        cita = self.repo.obtener_cita(cita_id)
        if cita is None:
            raise ValueError(f"Cita id={cita_id} no encontrada.")

        estado = cita["estado"]
        if estado in ESTADOS_FINALES:
            raise ValueError(f"La cita ya está en estado final '{estado}'.")
        if estado == "en_curso":
            raise ValueError("La cita ya está en curso.")

        ej = self.repo.obtener_ejecucion(cita_id)
        if ej is None or ej["llegada_real"] is None or estado != "llego":
            raise ValueError(
                "No se puede iniciar una cita sin llegada registrada (estado debe ser 'llego')."
            )

        a_n = float(ej["llegada_real"])
        s_n = float(cita["inicio_programado"])
        i_n = float(inicio_real)

        # Validación: el inicio no puede ser anterior a la llegada
        if i_n < a_n - 1e-9:
            raise ValueError(
                f"El inicio real ({i_n:g} min) no puede ser anterior a la llegada real ({a_n:g} min)."
            )

        # Supuesto confirmado (Sección 6): una cita no inicia antes de s_n
        if i_n < s_n - 1e-9:
            raise ValueError(
                f"Una cita no puede iniciar antes de su hora programada s_n ({s_n:g} min)."
            )

        # Verificar conflictos simultáneos en la misma cabina y en la máquina láser
        citas_dia = self.repo.listar_citas_por_fecha(cita["fecha"])
        cabina_actual = int(cita["cabina"])
        usa_maquina_actual = int(cita["usa_maquina"]) == 1

        for otra in citas_dia:
            if int(otra["id"]) == cita_id:
                continue
            if otra["estado"] == "en_curso":
                if int(otra["cabina"]) == cabina_actual:
                    raise ValueError(
                        f"La Cabina {cabina_actual} ya tiene una cita en curso "
                        f"(#{otra['id']} - {otra['cliente']})."
                    )
                if usa_maquina_actual and int(otra["usa_maquina"]) == 1:
                    raise ValueError(
                        f"La máquina depiladora láser ya está en uso en la Cabina {otra['cabina']} "
                        f"(#{otra['id']} - {otra['cliente']})."
                    )

        self.repo.registrar_ejecucion(
            id_cita=cita_id,
            llegada_real=a_n,
            inicio_real=i_n,
            fin_real=None,
        )
        self.repo.actualizar_estado_cita(cita_id, "en_curso")
        return {
            "cita_id": cita_id,
            "estado": "en_curso",
            "inicio_real": i_n,
        }

    def registrar_fin(self, cita_id: int, fin_real: float) -> Dict[str, Any]:
        """Registra la hora real de fin y marca la cita como finalizada."""
        cita = self.repo.obtener_cita(cita_id)
        if cita is None:
            raise ValueError(f"Cita id={cita_id} no encontrada.")
        if cita["estado"] != "en_curso":
            raise ValueError(
                f"Solo se puede finalizar una cita 'en_curso' (estado actual: '{cita['estado']}')."
            )

        ej = self.repo.obtener_ejecucion(cita_id)
        if ej is None or ej["inicio_real"] is None:
            raise ValueError("La cita no tiene hora de inicio real registrada.")

        i_n = float(ej["inicio_real"])
        f_n = float(fin_real)

        # Validación: el fin no puede ser anterior al inicio
        if f_n < i_n - 1e-9:
            raise ValueError(
                f"La hora de fin ({f_n:g} min) no puede ser anterior al inicio ({i_n:g} min)."
            )

        self.repo.registrar_ejecucion(
            id_cita=cita_id,
            llegada_real=float(ej["llegada_real"]),
            inicio_real=i_n,
            fin_real=f_n,
        )
        self.repo.actualizar_estado_cita(cita_id, "finalizada")
        return {
            "cita_id": cita_id,
            "estado": "finalizada",
            "fin_real": f_n,
        }

    def marcar_no_asistio(self, cita_id: int) -> Dict[str, Any]:
        """Marca una cita programada como 'no_asistio'."""
        cita = self.repo.obtener_cita(cita_id)
        if cita is None:
            raise ValueError(f"Cita id={cita_id} no encontrada.")
        if cita["estado"] in ESTADOS_FINALES:
            raise ValueError(f"La cita ya se encuentra en estado final '{cita['estado']}'.")
        if cita["estado"] == "en_curso":
            raise ValueError("No se puede marcar 'no_asistio' una cita que ya inició.")

        self.repo.actualizar_estado_cita(cita_id, "no_asistio")
        return {"cita_id": cita_id, "estado": "no_asistio"}

    # --- Alertas en vivo (sin reprogramar) ---

    def obtener_alertas_en_vivo(
        self,
        fecha: str,
        tiempo_actual: Optional[float] = None,
    ) -> List[AlertaEjecucion]:
        """Detecta retrasos y extensiones que afectarán próximas citas o el uso de la máquina."""
        citas = self.listar_citas_con_ejecucion(fecha)
        alertas: List[AlertaEjecucion] = []

        # 1. Evaluar citas actualmente en curso
        for c in citas:
            if c["estado"] != "en_curso":
                continue

            cab = int(c["cabina"])
            i_n = float(c["inicio_real"])
            mu_n = float(c["mu"])
            fin_programado = float(c["inicio_programado"]) + float(c["delta_bloque"])

            # Estimación conservadora de fin: max(tiempo_actual, i_n + mu_n, fin_programado si aún no pasa)
            base_fin = i_n + mu_n
            if tiempo_actual is not None and float(tiempo_actual) > base_fin:
                fin_estimado = float(tiempo_actual)
            else:
                fin_estimado = base_fin

            se_extendio = fin_estimado > fin_programado + 1e-9

            # Siguiente cita pendiente en la misma cabina
            siguientes_cabina = [
                sig
                for sig in citas
                if int(sig["cabina"]) == cab
                and int(sig["id"]) != int(c["id"])
                and sig["estado"] in ("programada", "llego")
                and float(sig["inicio_programado"]) >= float(c["inicio_programado"])
            ]
            siguientes_cabina.sort(key=lambda r: float(r["inicio_programado"]))

            if siguientes_cabina:
                sig = siguientes_cabina[0]
                s_sig = float(sig["inicio_programado"])
                if fin_estimado > s_sig + 1e-9:
                    retraso = fin_estimado - s_sig
                    estado_cliente = (
                        "ya llegó y está esperando"
                        if sig["estado"] == "llego"
                        else f"programada en t={s_sig:g} min"
                    )
                    alertas.append(
                        AlertaEjecucion(
                            nivel="warning",
                            tipo="cabina",
                            cabina=cab,
                            cita_origen_id=int(c["id"]),
                            cita_afectada_id=int(sig["id"]),
                            mensaje=(
                                f"Cabina {cab}: la atención de {c['cliente']} se extiende hasta "
                                f"~t={fin_estimado:g} min (+{retraso:g} min sobre s_n={s_sig:g}) "
                                f"y afectará a {sig['cliente']} ({estado_cliente})."
                            ),
                        )
                    )
            elif se_extendio:
                alertas.append(
                    AlertaEjecucion(
                        nivel="warning",
                        tipo="cabina",
                        cabina=cab,
                        cita_origen_id=int(c["id"]),
                        cita_afectada_id=int(c["id"]),
                        mensaje=(
                            f"Cabina {cab}: el servicio de {c['cliente']} supera su bloque "
                            f"reservado (fin programado t={fin_programado:g} min)."
                        ),
                    )
                )

            # Impacto sobre la máquina depiladora láser en otras cabinas
            if int(c["usa_maquina"]) == 1:
                siguientes_maq = [
                    sig
                    for sig in citas
                    if int(sig["usa_maquina"]) == 1
                    and int(sig["id"]) != int(c["id"])
                    and sig["estado"] in ("programada", "llego")
                    and float(sig["inicio_programado"]) >= float(c["inicio_programado"])
                ]
                siguientes_maq.sort(key=lambda r: float(r["inicio_programado"]))
                if siguientes_maq:
                    sig_m = siguientes_maq[0]
                    s_m = float(sig_m["inicio_programado"])
                    if fin_estimado > s_m + 1e-9:
                        retraso_m = fin_estimado - s_m
                        alertas.append(
                            AlertaEjecucion(
                                nivel="error",
                                tipo="maquina",
                                cabina=int(sig_m["cabina"]),
                                cita_origen_id=int(c["id"]),
                                cita_afectada_id=int(sig_m["id"]),
                                mensaje=(
                                    f"Máquina Láser: el uso en Cabina {cab} ({c['cliente']}) "
                                    f"se extiende hasta ~t={fin_estimado:g} min y retrasará "
                                    f"+{retraso_m:g} min la depilación de {sig_m['cliente']} "
                                    f"en Cabina {sig_m['cabina']} (s_n={s_m:g})."
                                ),
                            )
                        )

        # 2. Evaluar citas que ya finalizaron tarde y están generando espera en una cita que ya llegó
        for cab in CABINAS_SEDE:
            finalizadas_cab = [
                c
                for c in citas
                if int(c["cabina"]) == cab and c["estado"] == "finalizada" and c["fin_real"] is not None
            ]
            if not finalizadas_cab:
                continue
            ultimo_fin = max(float(c["fin_real"]) for c in finalizadas_cab)

            en_espera = [
                c
                for c in citas
                if int(c["cabina"]) == cab
                and c["estado"] == "llego"
                and ultimo_fin > float(c["inicio_programado"]) + 1e-9
            ]
            for esp in en_espera:
                espera_acum = ultimo_fin - max(
                    float(esp["inicio_programado"]), float(esp["llegada_real"])
                )
                if espera_acum > 1e-9:
                    alertas.append(
                        AlertaEjecucion(
                            nivel="warning",
                            tipo="cabina",
                            cabina=cab,
                            cita_origen_id=None,
                            cita_afectada_id=int(esp["id"]),
                            mensaje=(
                                f"Cabina {cab}: {esp['cliente']} ya llegó y acumula "
                                f"{espera_acum:g} min de espera (cabina se desocupó en t={ultimo_fin:g})."
                            ),
                        )
                    )

        return alertas

    # --- Evaluación de Z y cierre de jornada ---

    def construir_citas_ejecutadas_modelo(self, fecha: str) -> List[CitaEjecutada]:
        citas_filas = self.listar_citas_con_ejecucion(fecha)
        lista: List[CitaEjecutada] = []
        for f in citas_filas:
            cita_prog = CitaProgramada(
                id=int(f["id"]),
                cabina=int(f["cabina"]),
                inicio_programado=float(f["inicio_programado"]),
                delta_bloque=float(f["delta_bloque"]),
                usa_maquina=bool(f["usa_maquina"]),
                cliente=str(f["cliente"]),
                procedimiento_nombre=str(f["procedimiento_nombre"]),
                estado=str(f["estado"]),
            )
            lista.append(
                CitaEjecutada(
                    cita=cita_prog,
                    llegada_real=float(f["llegada_real"]) if f["llegada_real"] is not None else None,
                    inicio_real=float(f["inicio_real"]) if f["inicio_real"] is not None else None,
                    fin_real=float(f["fin_real"]) if f["fin_real"] is not None else None,
                    estado=str(f["estado"]),
                )
            )
        return lista

    def previsualizar_cierre_jornada(self, fecha: str) -> Dict[str, Any]:
        """Calcula Z1, Z2, Z3 y Z en vivo sin escribir aún en cierres_jornada."""
        params = self.planeacion.obtener_parametros_modelo(fecha)
        citas_filas = self.listar_citas_con_ejecucion(fecha)
        citas_ej = self.construir_citas_ejecutadas_modelo(fecha)
        resultado_z = calcular_funcion_objetivo(citas_ej, params)

        pendientes = [
            c for c in citas_filas if c["estado"] not in ESTADOS_FINALES
        ]
        cierre_existente = self.repo.obtener_cierre_por_fecha(fecha)

        return {
            "fecha": fecha,
            "parametros": params,
            "citas": citas_filas,
            "resultado_z": resultado_z,
            "citas_pendientes": pendientes,
            "ya_cerrada": cierre_existente is not None,
            "cierre_guardado": cierre_existente,
        }

    def cerrar_jornada(self, fecha: str) -> Dict[str, Any]:
        """Cierra oficialmente la jornada, calcula Z y guarda en cierres_jornada."""
        if self.repo.obtener_cierre_por_fecha(fecha) is not None:
            raise ValueError(f"La jornada del {fecha} ya fue cerrada anteriormente.")

        prev = self.previsualizar_cierre_jornada(fecha)
        if prev["citas_pendientes"]:
            ids = ", ".join(f"#{c['id']}" for c in prev["citas_pendientes"])
            raise ValueError(
                f"No se puede cerrar la jornada porque aún hay citas sin estado final: {ids}."
            )

        res: ResultadoZ = prev["resultado_z"]
        params_dict = self.repo.obtener_parametros_vigentes(fecha) or {}

        cierre_id = self.repo.guardar_cierre_jornada(
            fecha=fecha,
            z1=res.z1,
            z2=res.z2,
            z3=res.z3,
            z=res.z,
            parametros=params_dict,
        )
        return {
            "cierre_id": cierre_id,
            "fecha": fecha,
            "resultado_z": res,
        }


def simular_ejecucion_determinista(
    citas_programadas: List[CitaProgramada],
    desfases_por_cita: List[float],
    duraciones_reales_por_cita: List[float],
    parametros: Parametros,
) -> Tuple[List[CitaEjecutada], ResultadoZ]:
    """Motor secuencial de ejecución (Sección 7.3) usando la misma fórmula única de Z.

    Reglas:
    - En orden de hora programada s_n (desempate por cabina):
      * a_n = s_n + d_n
      * Si d_n > tau -> estado = 'cancelada_tolerancia'
      * Si no -> I_n = max(a_n, s_n, fin real anterior en cabina c_n, y si m=1, libre_maquina)
      * fin_real = I_n + duracion_real_n
    - Llama exactamente a `calcular_funcion_objetivo` del núcleo.
    """
    if not (
        len(citas_programadas)
        == len(desfases_por_cita)
        == len(duraciones_reales_por_cita)
    ):
        raise ValueError("Las listas de citas, desfases y duraciones deben tener igual longitud.")

    items = list(zip(citas_programadas, desfases_por_cita, duraciones_reales_por_cita))
    items.sort(key=lambda tupla: (tupla[0].inicio_programado, tupla[0].cabina))

    libre_cabina: Dict[int, float] = {c: 0.0 for c in CABINAS_SEDE}
    libre_maquina: float = 0.0
    ejecutadas: List[CitaEjecutada] = []

    for cita, d_n, dur_real in items:
        s_n = cita.inicio_programado
        a_n = s_n + d_n

        if d_n > parametros.tau + 1e-9:
            ejecutadas.append(
                CitaEjecutada(
                    cita=cita,
                    llegada_real=a_n,
                    inicio_real=None,
                    fin_real=None,
                    estado="cancelada_tolerancia",
                )
            )
            continue

        inicio_posible = max(a_n, s_n, libre_cabina[cita.cabina])
        if cita.usa_maquina:
            inicio_posible = max(inicio_posible, libre_maquina)

        fin_r = inicio_posible + max(0.0, float(dur_real))
        libre_cabina[cita.cabina] = fin_r
        if cita.usa_maquina:
            libre_maquina = fin_r

        ejecutadas.append(
            CitaEjecutada(
                cita=cita,
                llegada_real=a_n,
                inicio_real=inicio_posible,
                fin_real=fin_r,
                estado="finalizada",
            )
        )

    resultado_z = calcular_funcion_objetivo(ejecutadas, parametros)
    return ejecutadas, resultado_z
