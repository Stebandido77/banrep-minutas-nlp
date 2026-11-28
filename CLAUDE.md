# CLAUDE.md — banrep-minutas-nlp

Guía para Claude Code. Léela completa antes de tocar código.

**Idioma:** documentación y commits en español; código, identificadores y docstrings en inglés. Los comentarios del código también van en inglés. Los mensajes de commit van en modo imperativo y dicen qué cambió y por qué ("Agrega…", "Corrige…").

## Qué es este proyecto

Pipeline público y reproducible que:

1. Descarga todas las minutas de la Junta Directiva del Banco de la República (desde 2007).
2. Las procesa a párrafos, oraciones y tokens.
3. Mide variedad léxica y "finura" del lenguaje con NLP.
4. Contrasta si esas métricas cambian alrededor de la entrada (jul-2018) y la salida (ago-2021) de Carolina Soto como codirectora.

El producto final es un repo de GitHub con código, métricas derivadas y un reporte.

## Decisiones ya tomadas

Detalle y razonamiento en `docs/decisiones.md`. No las reabras sin una razón nueva y documentada.

1. **Fuente:** páginas HTML de `banrep.gov.co/es/minutas` (listado paginado con `?page=N`). Algunas minutas viejas podrían estar solo en PDF: verifícalo en la Fase 1.
2. **Longitud:** nunca uses TTR crudo como métrica principal. Usa MATTR y MTLD, y reporta la correlación de cada métrica con `n_tokens`.
3. **Unidad de análisis:** minuta (reunión) y también párrafo, porque hay pocas minutas por régimen.
4. **Tratamiento:** si las minutas listan asistentes, úsalos como variable de tratamiento por reunión. Si no, usa las fechas de `config/config.yaml`.
5. **Placebos:** toda comparación se repite con otros cambios de composición de la Junta y con fechas aleatorias.
6. **Datos:** no se commitea el corpus crudo ni el intermedio. Sí se commitea `data/processed/metrics_by_minute.csv`.
7. **Lenguaje del reporte:** asociación, no causalidad, salvo evidencia de los placebos.

## Estructura

```
config/config.yaml          # única fuente de verdad de parámetros y fechas
src/banrep_minutas/
  config.py                 # carga y valida config
  schema.py                 # dataclasses (MinuteMeta, Minute)
  scrape.py                 # Fase 1 (stubs)
  parse.py                  # Fase 2 (stubs)
  preprocess.py             # Fase 3 (tokenize implementado; resto stubs)
  features.py               # Fase 4 (métricas léxicas implementadas; resto stubs)
  analysis.py               # Fase 5 (stubs)
  terms.py                  # conteos de términos y log-odds de Monroe et al.
  textstats.py              # tablas de las figuras 14-25 (vocabulario, n-gramas, posiciones)
  viz/                      # figuras: style, data, descriptive, structure, export, exploratory
  viz/results.py            # figuras 7-9 (resultados de la Fase 5)
  cli.py                    # typer: scrape, parse, features, terms, textstats, figures, analyze, report
notebooks/                  # solo llaman funciones del paquete (make notebook)
tests/                      # pytest, sin red; fixtures en tests/fixtures/
docs/                       # metodologia, fuentes, decisiones, roadmap
```

## Comandos

```bash
make install   # pip install -e ".[dev]"
make test      # pytest
make lint      # ruff check + ruff format --check
make scrape | parse | features | analyze | report
make terms | textstats | figures   # figuras para publicar (docs/figuras.md)
make notebook              # ejecuta notebooks/01_analisis_completo.ipynb
```

## Plan por fases

El checklist con criterios de aceptación está en `docs/roadmap.md`. Trabaja una fase a la vez, en este orden: 1 scraping, 2 parsing, 3 preprocesamiento, 4 features, 5 análisis, 6 reporte. Al terminar cada fase, marca el checklist y deja los tests en verde.

## Convenciones de código

- Python 3.12 en un solo entorno (`make doctor`, D41), type hints en todo, `ruff` para lint y formato.
- Funciones puras en `features.py`: reciben `list[str]` y devuelven números. Sin I/O.
- Rutas y parámetros salen de `config.yaml` vía `config.py`. Nada hardcodeado.
- Semillas fijas (`config.random_seed`) en todo lo estocástico (bootstrap, BERTopic, placebos aleatorios).
- `notebooks/` solo llama funciones del paquete; la lógica y los gráficos viven en `src/banrep_minutas/viz.py` (hoy el subpaquete `src/banrep_minutas/viz/`). Los notebooks leen solo `data/processed/` y `outputs/`.
- Los tests no usan red. Guarda HTML de ejemplo en `tests/fixtures/`.
- Cada métrica nueva se documenta en `docs/metodologia.md` con fórmula, referencia y limitaciones.

## Reglas de scraping

- User-Agent genérico: `banrep-minutas-nlp (research; github.com/Stebandido77/banrep-minutas-nlp)`. No incluyas correos ni datos personales.
- Revisa `robots.txt` y respétalo.
- Pausa de al menos 1 s entre requests, reintentos con backoff, timeout explícito.
- Idempotente: si el archivo ya existe y el checksum coincide, no vuelvas a descargar.
- Guarda un `manifest.jsonl` con `url, slug, fetched_at, status, sha256`.

## Cuándo preguntar y cuándo decidir

Decide tú y registra la decisión con su razonamiento en `docs/decisiones.md`. Pregunta solo si algo bloquea de verdad: términos de uso que prohíban el scraping, credenciales, o publicar el repo.

## Trampas conocidas

- **TTR y longitud:** el TTR cae al crecer el texto. Las minutas cambian de longitud con el tiempo, y eso puede fabricar un "efecto".
- **Boilerplate:** encabezados, pies y frases fijas inflan la similitud entre minutas. Quítalos antes de medir.
- **Cambios de formato:** la estructura de las minutas pudo cambiar entre 2007 y hoy. Revisa a mano muestras de cada época antes de confiar en el parser.
- **Fechas:** el slug del mes no siempre coincide con la fecha de publicación. Usa la fecha de la reunión que aparece en el texto o en el listado.
- **Pocas observaciones:** con ~8 minutas al año, usa errores estándar robustos (HAC) y bootstrap, y no sobreinterpretes p-valores.
- **Confusores:** cambios simultáneos en la composición de la Junta, la pandemia de 2020 y el ciclo de inflación. Inclúyelos como controles o placebos.
