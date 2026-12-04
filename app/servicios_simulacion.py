"""Servicio de aplicación para ejecutar, persistir y exportar simulaciones en SQLite."""

import sqlite3
from typing import Any, Dict, List, Optional, Sequence

from app.servicios_planeacion import ServicioPlaneacion
from datos.repositorio import RepositorioSteticPro
from nucleo import IntervaloBuffer
from simulacion import (
    ConfiguracionGenerador,
    ESCENARIOS_DEMANDA,
    ResultadoReplica,
    construir_tabla_resumen_plana,
    ejecutar_experimento_simulacion,
    exportar_experimento_json,
    exportar_replicas_csv,
    exportar_resumen_csv,
    resumir_experimento,
)


class ServicioSimulacion:
    """Coordina ejecuciones del simulador, estadísticas, persistencia en BD y exportación."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.repo = RepositorioSteticPro(conn)
        self.planeacion = ServicioPlaneacion(conn)

    def correr_y_guardar(
        self,
        escenario: str = "normal",
        num_replicas: int = 500,
        semilla: int = 42,
        metodos: Sequence[str] = ("M1", "M2", "M3", "M4"),
        buffers: Optional[Sequence[IntervaloBuffer]] = None,
        config_generador: Optional[ConfiguracionGenerador] = None,
        num_solicitudes_override: Optional[int] = None,
        guardar_en_bd: bool = True,
        fecha_parametros: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Ejecuta el experimento, calcula estadísticos, guarda en `simulaciones` y prepara exportaciones."""
        if not metodos:
            raise ValueError("Debe seleccionar al menos un método de agendamiento (M1..M4).")

        procs = [
            self.planeacion.obtener_procedimiento_modelo(p["id"])
            for p in self.repo.listar_procedimientos()
        ]
        params = self.planeacion.obtener_parametros_modelo(fecha_parametros)
        buffers_lista = list(buffers) if buffers is not None else []
        cfg = config_generador or ConfiguracionGenerador()

        resultados_por_metodo = ejecutar_experimento_simulacion(
            procedimientos=procs,
            buffers=buffers_lista,
            parametros=params,
            escenario=escenario,
            num_replicas=num_replicas,
            semilla=semilla,
            metodos=metodos,
            config_generador=cfg,
            num_solicitudes_override=num_solicitudes_override,
        )

        resumenes = resumir_experimento(resultados_por_metodo)
        tabla_plana = construir_tabla_resumen_plana(resumenes)

        solicitudes_efectivas = (
            int(num_solicitudes_override)
            if num_solicitudes_override is not None
            else int(ESCENARIOS_DEMANDA[escenario]["num_solicitudes"])
        )

        config_dict: Dict[str, Any] = {
            "escenario": escenario,
            "num_replicas": int(num_replicas),
            "semilla": int(semilla),
            "num_solicitudes_por_dia": solicitudes_efectivas,
            "metodos": list(metodos),
            "buffers": [{"inicio": b.inicio, "fin": b.fin} for b in buffers_lista],
            "parametros_modelo": {
                "rho": params.rho,
                "delta": params.delta,
                "k": params.k,
                "tau": params.tau,
                "T": params.T,
                "w1": params.w1,
                "w2": params.w2,
                "w3": params.w3,
                "paso_rejilla": params.paso_rejilla,
                "hora_apertura": params.hora_apertura,
            },
            "generador_provisional": {
                "distribucion_duracion": cfg.distribucion_duracion,
                "media_desfase": cfg.media_desfase,
                "desv_desfase": cfg.desv_desfase,
                "min_desfase": cfg.min_desfase,
                "max_desfase": cfg.max_desfase,
                "min_duracion": cfg.min_duracion,
                "proporcion_laser": cfg.proporcion_laser,
            },
        }

        ids_guardados: Dict[str, int] = {}
        if guardar_en_bd:
            for metodo, replicas in resultados_por_metodo.items():
                sim_id = self.repo.guardar_simulacion(
                    configuracion=config_dict,
                    metodo=metodo,
                    escenario=escenario,
                    resultados=[r.a_dict() for r in replicas],
                )
                ids_guardados[metodo] = sim_id

        csv_replicas = exportar_replicas_csv(resultados_por_metodo)
        csv_resumen = exportar_resumen_csv(resumenes)
        json_experimento = exportar_experimento_json(
            configuracion=config_dict,
            resumenes=resumenes,
            resultados_por_metodo=resultados_por_metodo,
        )

        return {
            "configuracion": config_dict,
            "resultados_por_metodo": resultados_por_metodo,
            "resumenes": resumenes,
            "tabla_resumen": tabla_plana,
            "ids_guardados": ids_guardados,
            "csv_replicas": csv_replicas,
            "csv_resumen": csv_resumen,
            "json_experimento": json_experimento,
        }

    def listar_historico_simulaciones(self) -> List[Dict[str, Any]]:
        """Retorna las simulaciones persistidas en SQLite con estadísticas rápidas de Z."""
        registros = self.repo.listar_simulaciones()
        salida: List[Dict[str, Any]] = []
        for reg in registros:
            replicas_dicts = reg.get("resultados", [])
            replicas_obj = [
                ResultadoReplica(
                    indice_replica=int(d["indice_replica"]),
                    metodo=str(d["metodo"]),
                    escenario=str(d["escenario"]),
                    z1=float(d["z1"]),
                    z2=float(d["z2"]),
                    z3=float(d["z3"]),
                    z=float(d["z"]),
                    citas_solicitadas=int(d["citas_solicitadas"]),
                    citas_agendadas=int(d["citas_agendadas"]),
                    citas_rechazadas=int(d["citas_rechazadas"]),
                    citas_atendidas=int(d["citas_atendidas"]),
                    citas_excluidas=int(d["citas_excluidas"]),
                    conflictos_total=int(d["conflictos_total"]),
                    detalle_conflictos=dict(d.get("detalle_conflictos", {})),
                )
                for d in replicas_dicts
            ]
            resumen = resumir_experimento({reg["metodo"]: replicas_obj})[0] if replicas_obj else None
            salida.append(
                {
                    "id": reg["id"],
                    "fecha_ejecucion": reg["fecha_ejecucion"],
                    "metodo": reg["metodo"],
                    "escenario": reg["escenario"],
                    "configuracion": reg["configuracion"],
                    "num_replicas": len(replicas_obj),
                    "resumen": resumen,
                    "replicas_obj": replicas_obj,
                }
            )
        return salida
