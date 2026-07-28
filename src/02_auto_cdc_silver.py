# Databricks notebook source
"""
Flujo AUTO CDC: aplica los eventos de bronze_asistencia_cambios sobre
silver_asistencia como SCD Type 2. Reemplaza un patron delete-then-reload
por procesamiento incremental ordenado por fecha_modificacion (no por
orden de llegada), eliminando la ventana de inconsistencia entre borrado
y recarga completa.

Ver README.md para la query de verificacion y el resultado esperado.
"""

from pyspark import pipelines as dp
from pyspark.sql.functions import expr

dp.create_streaming_table(
    name="silver_asistencia",
    comment="Historial de asistencia con SCD Type 2 via AUTO CDC",
)

dp.create_auto_cdc_flow(
    target="silver_asistencia",
    source="bronze_asistencia_cambios",
    keys=["empleado_id", "fecha", "empresa_id"],
    sequence_by="fecha_modificacion",
    apply_as_deletes=expr("operacion = 'DELETE'"),
    stored_as_scd_type="2",
    track_history_column_list=["horas_trabajadas", "estado"],
    except_column_list=["operacion"],
)
