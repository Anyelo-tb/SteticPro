"""Capa de aplicación que conecta SQLite (datos/) con el núcleo puro (nucleo/)."""

import sqlite3
from typing import Any, Dict, List, Optional

from datos.repositorio import RepositorioSteticPro
from nucleo import (
    CABINAS_SEDE,
    CitaProgramada,
    IntervaloBuffer,
    OpcionCandidata,
    Parametros,
    Procedimiento,
    calcular_carga_cabina,
    es_franja_factible,
    recomendar_franjas,
)


class ServicioPlaneacion:
    """Orquesta la consulta de recomendaciones, confirmación de citas y parámetros."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.repo = RepositorioSteticPro(conn)

    # --- Conversores de registros SQLite a modelos del núcleo ---

    def obtener_parametros_modelo(self, fecha: Optional[str] = None) -> Parametros:
        fila = self.repo.obtener_parametros_vigentes(fecha)
        if fila is None:
            raise ValueError("No hay parámetros configurados en la base de datos.")
        return Parametros(
            rho=float(fila["rho"]),
            delta=float(fila["delta"]),
            k=float(fila["k"]),
            tau=float(fila["tau"]),
            T=float(fila["T"]),
            w1=float(fila["w1"]),
            w2=float(fila["w2"]),
            w3=float(fila["w3"]),
            paso_rejilla=int(fila["paso_rejilla"]),
            hora_apertura=str(fila["hora_apertura"]),
        )

    def obtener_procedimiento_modelo(self, proc_id: int) -> Procedimiento:
        fila = self.repo.obtener_procedimiento(proc_id)
        if fila is None:
            raise ValueError(f"Procedimiento id={proc_id} no encontrado.")
        return Procedimiento(
            id=int(fila["id"]),
            nombre=str(fila["nombre"]),
            mu=float(fila["mu"]),
            sigma=float(fila["sigma"]),
            usa_maquina=bool(fila["usa_maquina"]),
            categoria=str(fila["categoria"]),
        )

    def obtener_buffers_modelo(self, fecha: str) -> List[IntervaloBuffer]:
        filas = self.repo.listar_buffers(fecha)
        return [
            IntervaloBuffer(inicio=float(f["inicio"]), fin=float(f["fin"]))
            for f in filas
        ]

    def obtener_citas_modelo(self, fecha: str) -> List[CitaProgramada]:
        filas = self.repo.listar_citas_por_fecha(fecha)
        return [
            CitaProgramada(
                id=int(f["id"]),
                cabina=int(f["cabina"]),
                inicio_programado=float(f["inicio_programado"]),
                delta_bloque=float(f["delta_bloque"]),
                usa_maquina=bool(f["usa_maquina"]),
                cliente=str(f["cliente"]),
                procedimiento_nombre=str(f["procedimiento_nombre"]),
                estado=str(f["estado"]),
            )
            for f in filas
        ]

    # --- Planeación / Heurística ---

    def consultar_opciones(
        self,
        fecha: str,
        procedimiento_id: int,
        max_alternativas: int = 5,
    ) -> Dict[str, Any]:
        """Calcula la mejor opción y alternativas usando el núcleo puro."""
        params = self.obtener_parametros_modelo(fecha)
        proc = self.obtener_procedimiento_modelo(procedimiento_id)
        buffers = self.obtener_buffers_modelo(fecha)
        citas = self.obtener_citas_modelo(fecha)

        opciones = recomendar_franjas(
            procedimiento=proc,
            citas_existentes=citas,
            buffers=buffers,
            parametros=params,
            max_alternativas=max_alternativas,
        )
        return {
            "fecha": fecha,
            "parametros": params,
            "procedimiento": proc,
            "buffers": buffers,
            "citas_existentes": citas,
            "opciones": opciones,
        }

    def confirmar_cita(
        self,
        fecha: str,
        cliente: str,
        procedimiento_id: int,
        opcion_elegida: OpcionCandidata,
        es_mejor_recomendacion: bool,
    ) -> int:
        """Valida factibilidad al instante de confirmar y guarda la cita en SQLite.

        Registra `fue_recomendada = False` si el colaborador eligió una alternativa distinta
        de la mejor opción propuesta por la heurística (Sección 5).
        """
        cliente_limpio = cliente.strip()
        if not cliente_limpio:
            raise ValueError("El nombre del cliente es obligatorio.")

        params = self.obtener_parametros_modelo(fecha)
        proc = self.obtener_procedimiento_modelo(procedimiento_id)
        buffers = self.obtener_buffers_modelo(fecha)
        citas = self.obtener_citas_modelo(fecha)

        factible = es_franja_factible(
            cabina=opcion_elegida.cabina,
            inicio=opcion_elegida.inicio_programado,
            delta_bloque=opcion_elegida.delta_bloque,
            usa_maquina=proc.usa_maquina,
            citas_existentes=citas,
            buffers=buffers,
            T=params.T,
        )
        if not factible:
            raise ValueError(
                "La franja seleccionada ya no es factible (posible conflicto con otra cita o buffer)."
            )

        return self.repo.crear_cita(
            fecha=fecha,
            cliente=cliente_limpio,
            procedimiento_id=procedimiento_id,
            cabina=opcion_elegida.cabina,
            inicio_programado=opcion_elegida.inicio_programado,
            delta_bloque=opcion_elegida.delta_bloque,
            fue_recomendada=es_mejor_recomendacion,
        )

    # --- Resumen para Pantalla Agenda del día ---

    def obtener_resumen_agenda_dia(self, fecha: str) -> Dict[str, Any]:
        params = self.obtener_parametros_modelo(fecha)
        buffers_filas = self.repo.listar_buffers(fecha)
        citas_filas = self.repo.listar_citas_por_fecha(fecha)
        citas_modelo = self.obtener_citas_modelo(fecha)

        citas_por_cabina: Dict[int, List[Dict[str, Any]]] = {c: [] for c in CABINAS_SEDE}
        for fila in citas_filas:
            cab = int(fila["cabina"])
            if cab in citas_por_cabina:
                citas_por_cabina[cab].append(fila)

        cargas_cabina = {
            c: calcular_carga_cabina(c, citas_modelo)
            for c in CABINAS_SEDE
        }

        uso_maquina = [
            fila
            for fila in citas_filas
            if int(fila["usa_maquina"]) == 1
            and fila["estado"] not in ("cancelada_tolerancia", "no_asistio")
        ]
        uso_maquina.sort(key=lambda r: (float(r["inicio_programado"]), int(r["cabina"])))

        return {
            "fecha": fecha,
            "parametros": params,
            "buffers": buffers_filas,
            "citas": citas_filas,
            "citas_por_cabina": citas_por_cabina,
            "cargas_cabina": cargas_cabina,
            "uso_maquina": uso_maquina,
        }
