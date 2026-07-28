# Demo AUTO CDC — pipeline de asistencia

Reemplaza el patrón delete-then-reload por un flujo AUTO CDC (SCD Type 2)
sobre datos sintéticos que imitan la estructura real de Assistcad
(empleado_id, fecha, empresa_id, horas_trabajadas, estado, fecha_modificacion).

Desplegado con **Databricks Asset Bundles (DABs)** sobre un **Lakeflow
Declarative Pipeline** serverless, corriendo en Databricks Free Edition.

## Opción A — Manual, en el workspace (más rápido para probar hoy)

1. En tu Free Edition, ve a **Jobs & Pipelines → ETL Pipeline → Create**.
2. Sube o pega el contenido de `src/01_generar_datos_bronze.py` como primer
   archivo fuente del pipeline.
3. Agrega `src/02_auto_cdc_silver.py` como segundo archivo fuente.
4. Catalog/schema destino: usa `workspace` / crea un schema `asistencia_demo`
   (en Free Edition el catálogo administrado por defecto se llama
   `workspace`, no `main` — ajusta si tu metastore tiene otro nombre).
5. Corre el pipeline (Start). Databricks arma el grafo solo: bronze antes
   que silver, porque silver lee de bronze.
6. Verifica con la query de la sección "Verificación" más abajo.

## Opción B — CLI / Databricks Asset Bundle (evidencia de código real para tu CV)

### 1. Instalar la CLI

**Windows:**
```bash
winget install --id Databricks.DatabricksCLI -e
```

**macOS/Linux:**
```bash
brew tap databricks/tap
brew install databricks
```

### 2. Generar un Personal Access Token

En tu workspace: **Settings → Developer → Access tokens → Generate new
token**. Si tu workspace ofrece ámbitos (scopes) acotados, usa al menos:
`workspace`, `files`, `pipelines`, `sql`. **Nota importante:** `databricks
bundle deploy` internamente también necesita leer/escribir un archivo de
estado interno vía un endpoint que, en la práctica, exige el scope
**`all-apis`** — los scopes granulares por sí solos no bastaron para
completar el deploy. Si vas a usar Asset Bundles, genera el token con
`all-apis` directamente para evitarte esta vuelta.

### 3. Autenticarte

```bash
databricks configure --token
# Host: https://<tu-workspace>.cloud.databricks.com
# Token: <tu PAT>
```

Verifica sin exponer el token:
```bash
databricks current-user me
```

**Nota Windows:** la consola clásica (`cmd.exe` / "Símbolo del sistema") y
Git Bash (MinTTY) tienen bugs de compatibilidad con el prompt interactivo
de la CLI (inyectan bytes nulos y corrompen el input). Usa **PowerShell**.
Si aun así falla, crea `.databrickscfg` a mano en tu carpeta de usuario:

```ini
[DEFAULT]
host  = https://<tu-workspace>.cloud.databricks.com
token = <tu-token>
```

### 4. Editar `databricks.yml`

Reemplaza el `host` placeholder por la URL real de tu workspace, y
confirma que `catalog:` apunte al catálogo administrado que exista en tu
metastore (en Free Edition suele ser `workspace`).

### 5. Validar, desplegar y correr

```bash
databricks bundle validate
databricks bundle deploy
databricks bundle run asistencia_pipeline
```

## Verificación

### Por CLI (API de SQL Statement Execution)

```bash
databricks api post /api/2.0/sql/statements --json '{"warehouse_id":"<tu-warehouse-id>","statement":"SELECT * FROM workspace.asistencia_demo.silver_asistencia ORDER BY empleado_id, __START_AT","wait_timeout":"50s"}'
```

### Por la web

1. **SQL Editor** (menú lateral) → pega la query de abajo → elige el
   warehouse serverless disponible ("Serverless Starter Warehouse" en Free
   Edition) → Run.
2. **Catalog** (menú lateral) → `workspace` → `asistencia_demo` → click en
   `silver_asistencia` → pestaña **Sample Data** para ver filas sin
   escribir SQL, o **Schema** para ver las columnas (incluye `__START_AT` /
   `__END_AT`, generadas por el AUTO CDC).

```sql
SELECT * FROM workspace.asistencia_demo.silver_asistencia
ORDER BY empleado_id, __START_AT
```

### Resultado esperado

| empleado_id | fecha | empresa_id | horas_trabajadas | estado | fecha_modificacion | __START_AT | __END_AT | Versión |
|---|---|---|---|---|---|---|---|---|
| 101 | 2026-07-01 | 1 | 8.0 | PRESENTE | 07-01 18:00 | 07-01 18:00 | 07-03 10:15 | histórica (cerrada) |
| 101 | 2026-07-01 | 1 | **6.5** | PRESENTE | 07-03 10:15 | 07-03 10:15 | **null** | **actual (vigente)** |
| 102 | 2026-07-01 | 1 | 8.0 | PRESENTE | 07-01 18:00 | 07-01 18:00 | 07-04 11:00 | histórica (cerrada), **sin versión vigente** |
| 103 | 2026-07-01 | 2 | 0.0 | AUSENTE | 07-01 18:00 | 07-01 18:00 | 07-02 09:00 | histórica (cerrada) |
| 103 | 2026-07-01 | 2 | 0.0 | **LICENCIA_MEDICA** | 07-02 09:00 | 07-02 09:00 | **null** | **actual (vigente)** |

Lectura del resultado:

- **Empleado 101** — 2 versiones: la carga inicial (8.0h, cerrada) y la
  corrección tardía (6.5h, vigente). El AUTO CDC aplicó el orden correcto
  usando `sequence_by=fecha_modificacion`, no el orden de llegada en bronze.
- **Empleado 102** — queda **una sola fila, cerrada, sin versión vigente**:
  así es como `apply_as_deletes` representa una baja lógica en SCD Type 2 —
  se preserva el historial, pero no queda un estado "actual".
- **Empleado 103** — 2 versiones: `AUSENTE` (cerrada) → `LICENCIA_MEDICA`
  (vigente), reflejando el cambio de estado real.

## Problemas encontrados durante el deploy (y solución)

Documentado porque son errores reales que se pueden repetir al reproducir
esta demo:

1. **`Catalog 'main' does not exist (404 CATALOG_DOES_NOT_EXIST)`** — el
   catálogo administrado por defecto en Databricks Free Edition se llama
   `workspace`, no `main`. Corregido en `databricks.yml`.
2. **`TypeError: apply_changes() got an unexpected keyword argument
   'track_history_columns'`** — el parámetro correcto de
   `dp.create_auto_cdc_flow` es **`track_history_column_list`** (con
   `_list`), no `track_history_columns`. Corregido en
   `src/02_auto_cdc_silver.py`.
3. **`Provided access token does not have required scopes: all-apis`** —
   ver nota de scopes en el paso 2 de la sección de instalación: los
   scopes granulares (`workspace files pipelines sql`) no cubren el
   endpoint interno de estado que usa `bundle deploy`; se necesita
   `all-apis`.
4. **`UNITY_CREDENTIAL_SCOPE_MISSING_SCOPE` (Missing Credential Scope)** —
   error transitorio reportado en la comunidad de Databricks para Free
   Edition, relacionado con separación interna de catálogos de staging.
   En este caso se resolvió con un simple reintento de
   `databricks bundle run`.

## Caveats de Free Edition a tener presentes

- **1 pipeline activo por tipo** — si ya tienes otro Lakeflow pipeline
  corriendo, este puede quedar en cola.
- **Máximo 5 tareas de job concurrentes** por cuenta.
- **Internet saliente restringido** a dominios de confianza (se amplía con
  verificación LinkedIn) — por eso el generador de datos no usa `pip
  install`, solo PySpark puro. Si más adelante conectas la API real de
  Assistcad desde un notebook Free Edition, valida primero que el dominio
  esté permitido.
- El PAT/CLI a nivel de **workspace** funciona correctamente (confirmado en
  esta demo) — Free Edition solo restringe APIs a nivel de *cuenta*.
- El catálogo administrado por defecto se llama **`workspace`**, no
  `main`.
