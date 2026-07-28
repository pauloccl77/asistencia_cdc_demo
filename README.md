# Demo AUTO CDC — pipeline de asistencia

Reemplaza el patrón delete-then-reload por un flujo AUTO CDC (SCD Type 2)
sobre datos sintéticos que imitan la estructura real de Assistcad
(empleado_id, fecha, empresa_id, horas_trabajadas, estado, fecha_modificacion).

## Opción A — Manual, en el workspace (más rápido para probar hoy)

1. En tu Free Edition, ve a **Jobs & Pipelines → ETL Pipeline → Create**.
2. Sube o pega el contenido de `src/01_generar_datos_bronze.py` como primer
   archivo fuente del pipeline.
3. Agrega `src/02_auto_cdc_silver.py` como segundo archivo fuente.
4. Catalog/schema destino: usa `main` / crea un schema `asistencia_demo`
   (ajusta si tu metastore tiene otro nombre disponible).
5. Corre el pipeline (Start). Databricks arma el grafo solo: bronze antes
   que silver, porque silver lee de bronze.
6. Verifica con la query al final de `02_auto_cdc_silver.py`.

## Opción B — CLI / Claude Code (evidencia de código real para tu CV)

Esto **no lo puedo ejecutar yo desde este chat** — se hace en tu máquina,
donde Claude Code sí tiene salida de red real.

```bash
# 1. Instalar la CLI (macOS/Linux)
brew tap databricks/tap
brew install databricks

# 2. Autenticarte (revisa antes Settings > Developer > Access tokens
#    en tu workspace Free Edition -- confirma que la opción exista)
databricks configure --token
# Host: https://<tu-workspace>.cloud.databricks.com
# Token: <tu PAT>

# 3. Desde la carpeta asistencia_cdc_demo/
databricks bundle deploy
databricks bundle run asistencia_pipeline
```

Antes de correr `bundle deploy`, edita `databricks.yml` y reemplaza el
`host` placeholder por la URL real de tu workspace.

## Caveats de Free Edition a tener presentes

- **1 pipeline activo por tipo** — si ya tienes otro Lakeflow pipeline
  corriendo, este puede quedar en cola.
- **Máximo 5 tareas de job concurrentes** por cuenta.
- **Internet saliente restringido** a dominios de confianza (se amplía con
  verificación LinkedIn) — por eso el generador de datos no usa `pip
  install`, solo PySpark puro. Si más adelante conectas la API real de
  Assistcad desde un notebook Free Edition, valida primero que el dominio
  esté permitido.
- El PAT/CLI a nivel de **workspace** debería funcionar (Free Edition solo
  bloquea APIs a nivel de *cuenta*), pero no hay confirmación oficial
  explícita — verifícalo tú antes de instalar la CLI.
