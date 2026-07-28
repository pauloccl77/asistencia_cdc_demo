# asistencia_cdc_demo

Demo de pipeline **AUTO CDC (SCD Type 2)** para datos de asistencia, construida
con **Databricks Asset Bundles (DABs)** y **Lakeflow Declarative Pipelines**
serverless sobre Databricks Free Edition.

Reemplaza el patrón *delete-then-reload* por un flujo de aplicación de cambios
incremental, ordenado por `fecha_modificacion` en vez del orden de llegada.
Los datos son sintéticos, pero replican la estructura real de Assistcad:
`empleado_id`, `fecha`, `empresa_id`, `horas_trabajadas`, `estado`,
`fecha_modificacion`.

## Arquitectura

```
bronze_asistencia_cambios          silver_asistencia
  (eventos INSERT/UPDATE/DELETE) ──▶ (SCD Type 2 vía AUTO CDC)
```

- **`src/01_generar_datos_bronze.py`** — genera eventos sintéticos de cambio
  (`bronze_asistencia_cambios`), sin dependencias externas.
- **`src/02_auto_cdc_silver.py`** — aplica esos eventos sobre
  `silver_asistencia` con `dp.create_auto_cdc_flow`, usando
  `sequence_by=fecha_modificacion`, `apply_as_deletes` para bajas lógicas y
  `track_history_column_list` para versionar `horas_trabajadas` y `estado`.
- **`databricks.yml`** — definición del bundle: pipeline serverless, catálogo
  y schema destino, y target `dev`.

## Estructura del repo

```
.
├── databricks.yml                  # Definición del Asset Bundle
├── src/
│   ├── 01_generar_datos_bronze.py  # Generador de eventos sintéticos (bronze)
│   └── 02_auto_cdc_silver.py       # Flujo AUTO CDC bronze → silver (SCD2)
└── README.md
```

## Requisitos

- Un workspace de Databricks (Free Edition es suficiente).
- [Databricks CLI](https://docs.databricks.com/en/dev-tools/cli/install.html)
  para desplegar vía Asset Bundle (opcional si se prueba manualmente en el
  workspace).
- Personal Access Token con scope **`all-apis`** — `databricks bundle
  deploy` necesita leer/escribir un endpoint de estado interno que los
  scopes granulares (`workspace files pipelines sql`) no cubren.

## Uso

### Vía CLI / Asset Bundle

```bash
databricks configure --token   # host + PAT
databricks bundle validate
databricks bundle deploy
databricks bundle run asistencia_pipeline
```

Antes de desplegar, ajustar en `databricks.yml` el `host` del workspace y el
`catalog` (en Free Edition el catálogo administrado por defecto es
`workspace`, no `main`).

### Manual, en el workspace

En **Jobs & Pipelines → ETL Pipeline → Create**, agregar
`src/01_generar_datos_bronze.py` y `src/02_auto_cdc_silver.py` como archivos
fuente (en ese orden) y correr el pipeline. Databricks arma el grafo de
dependencias solo, ya que silver lee de bronze.

## Verificación

```sql
SELECT * FROM workspace.asistencia_demo.silver_asistencia
ORDER BY empleado_id, __START_AT
```

También disponible vía la API de SQL Statement Execution:

```bash
databricks api post /api/2.0/sql/statements --json '{"warehouse_id":"<tu-warehouse-id>","statement":"SELECT * FROM workspace.asistencia_demo.silver_asistencia ORDER BY empleado_id, __START_AT","wait_timeout":"50s"}'
```

### Resultado esperado

| empleado_id | fecha | empresa_id | horas_trabajadas | estado | fecha_modificacion | __START_AT | __END_AT | Versión |
|---|---|---|---|---|---|---|---|---|
| 101 | 2026-07-01 | 1 | 8.0 | PRESENTE | 07-01 18:00 | 07-01 18:00 | 07-03 10:15 | histórica (cerrada) |
| 101 | 2026-07-01 | 1 | **6.5** | PRESENTE | 07-03 10:15 | 07-03 10:15 | **null** | **actual (vigente)** |
| 102 | 2026-07-01 | 1 | 8.0 | PRESENTE | 07-01 18:00 | 07-01 18:00 | 07-04 11:00 | histórica (cerrada), **sin versión vigente** |
| 103 | 2026-07-01 | 2 | 0.0 | AUSENTE | 07-01 18:00 | 07-01 18:00 | 07-02 09:00 | histórica (cerrada) |
| 103 | 2026-07-01 | 2 | 0.0 | **LICENCIA_MEDICA** | 07-02 09:00 | 07-02 09:00 | **null** | **actual (vigente)** |

- **Empleado 101** — 2 versiones: carga inicial (8.0h, cerrada) y corrección
  tardía (6.5h, vigente). El AUTO CDC aplica el orden correcto vía
  `sequence_by=fecha_modificacion`, no el orden de llegada en bronze.
- **Empleado 102** — queda una sola fila, cerrada, sin versión vigente: así
  representa `apply_as_deletes` una baja lógica en SCD Type 2 — se preserva
  el historial, pero no queda un estado "actual".
- **Empleado 103** — 2 versiones: `AUSENTE` (cerrada) → `LICENCIA_MEDICA`
  (vigente), reflejando el cambio de estado real.

## Caveats de Free Edition

- 1 pipeline activo por tipo — otro Lakeflow pipeline corriendo puede dejar
  este en cola.
- Máximo 5 tareas de job concurrentes por cuenta.
- Internet saliente restringido a dominios de confianza — por eso el
  generador de datos no usa `pip install`, solo PySpark puro.
- El PAT/CLI a nivel de workspace funciona sin problema; Free Edition solo
  restringe APIs a nivel de cuenta.
- El catálogo administrado por defecto se llama `workspace`, no `main`.

## Troubleshooting

| Error | Causa / solución |
|---|---|
| `Catalog 'main' does not exist (404 CATALOG_DOES_NOT_EXIST)` | El catálogo por defecto en Free Edition es `workspace`, no `main`. Ajustar en `databricks.yml`. |
| `TypeError: apply_changes() got an unexpected keyword argument 'track_history_columns'` | El parámetro correcto es `track_history_column_list` (con `_list`). |
| `Provided access token does not have required scopes: all-apis` | Los scopes granulares no cubren el endpoint interno que usa `bundle deploy`; generar el PAT con `all-apis`. |
| `UNITY_CREDENTIAL_SCOPE_MISSING_SCOPE` (Missing Credential Scope) | Error transitorio reportado para Free Edition; se resuelve reintentando `databricks bundle run`. |

**Nota Windows:** la consola clásica (`cmd.exe`) y Git Bash (MinTTY) tienen
bugs de compatibilidad con el prompt interactivo de la CLI. Usar
**PowerShell**, o configurar `.databrickscfg` manualmente:

```ini
[DEFAULT]
host  = https://<tu-workspace>.cloud.databricks.com
token = <tu-token>
```
