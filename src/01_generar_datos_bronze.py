# Databricks notebook source
"""
Genera datos sinteticos de eventos de asistencia (INSERT/UPDATE/DELETE) para
alimentar el flujo AUTO CDC de este proyecto. No requiere dependencias
externas -- compatible con las restricciones de red saliente de Databricks
Free Edition.
"""

from pyspark import pipelines as dp
from pyspark.sql import Row
from datetime import datetime


@dp.table(
    name="bronze_asistencia_cambios",
    comment="Eventos de cambio de asistencia (inserts, updates, deletes) sinteticos",
)
def bronze_asistencia_cambios():
    datos = [
        # Carga inicial
        Row(empleado_id=101, fecha="2026-07-01", empresa_id=1, horas_trabajadas=8.0,
            estado="PRESENTE", fecha_modificacion=datetime(2026, 7, 1, 18, 0, 0),
            operacion="INSERT"),
        Row(empleado_id=102, fecha="2026-07-01", empresa_id=1, horas_trabajadas=8.0,
            estado="PRESENTE", fecha_modificacion=datetime(2026, 7, 1, 18, 0, 0),
            operacion="INSERT"),
        Row(empleado_id=103, fecha="2026-07-01", empresa_id=2, horas_trabajadas=0.0,
            estado="AUSENTE", fecha_modificacion=datetime(2026, 7, 1, 18, 0, 0),
            operacion="INSERT"),

        # Correccion tardia de horas mal cargadas (empleado 101)
        Row(empleado_id=101, fecha="2026-07-01", empresa_id=1, horas_trabajadas=6.5,
            estado="PRESENTE", fecha_modificacion=datetime(2026, 7, 3, 10, 15, 0),
            operacion="UPDATE"),

        # Actualizacion de estado tras reporte real (empleado 103)
        Row(empleado_id=103, fecha="2026-07-01", empresa_id=2, horas_trabajadas=0.0,
            estado="LICENCIA_MEDICA", fecha_modificacion=datetime(2026, 7, 2, 9, 0, 0),
            operacion="UPDATE"),

        # Anulacion de registro por carga duplicada (empleado 102)
        Row(empleado_id=102, fecha="2026-07-01", empresa_id=1, horas_trabajadas=8.0,
            estado="PRESENTE", fecha_modificacion=datetime(2026, 7, 4, 11, 0, 0),
            operacion="DELETE"),
    ]
    return spark.createDataFrame(datos)
