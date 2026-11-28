# banrep-minutas-nlp

Análisis del lenguaje de las minutas de la Junta Directiva del Banco de la República (Colombia), 2012-2026, con métricas de variedad léxica y figuras descriptivas.

> Análisis personal; no representa a ningún empleador.

## Pregunta

¿Cambió la **variedad léxica** de las minutas en el **periodo de Carolina Soto en la Junta** (julio de 2018 a agosto de 2021), frente a los años anteriores y posteriores?

El periodo de Soto es la ventana de comparación. Las minutas son textos colectivos, redactados por el equipo técnico y aprobados por la Junta: el análisis compara periodos de la Junta y no mide la influencia de una persona. Todo lo que sigue describe asociaciones en el tiempo.

## Datos

- **129 minutas, de mayo de 2012 a septiembre de 2026**, recuperadas del Internet Archive (Wayback Machine). El sitio del Banco respondió con un captcha a la descarga automática, así que el scraper se detuvo y se cambió de fuente (D10, D16). Cada copia lleva su URL de origen y su fecha de captura en `data/raw/manifest.jsonl` (no versionado).
- **Faltan las minutas de 2007-2011**, que no tienen copias útiles, y la de **marzo de 2018**, que nunca se archivó. La comparación con el periodo anterior empieza en 2012 (`docs/auditoria_corpus.md`).
- **Periodos:** 61 minutas antes de Soto, 27 en su periodo y 39 después, más 2 de transición que quedan fuera de las comparaciones.
- **Unidad de medida:** el *núcleo comparable* de cada minuta, es decir, la discusión, la decisión de política y el voto, presentes en todos los formatos, sin frases fijas de plantilla. La versión v2 del núcleo es la principal y la v1, sin las oraciones del voto en el contexto, es la de robustez (D38, D39).

## Método

1. **Adquisición y auditoría:** copias de Wayback con control de procedencia (`provenance_risk`, D17) y una auditoría de cobertura por año.
2. **Parsing:** párrafos, fecha de la reunión, asistentes, formato (cinco formatos entre 2012 y 2026) y núcleo comparable.
3. **Preprocesamiento:** oraciones, tokens y detección de frases repetidas entre minutas.
4. **Métricas:** MATTR y MTLD por minuta y TTR por bloques de 100 palabras. El TTR crudo no se usa como métrica principal porque depende de la longitud, y cada métrica reporta su correlación con el número de palabras (D2, `docs/metodologia.md`).
5. **Análisis:** regresión segmentada con tendencia previa, efectos fijos de formato, control de longitud y errores HAC; estudio de eventos; y placebos con fechas al azar, con otros cambios de la Junta, con cambios de formato y con cortes dentro del periodo posterior (D25, D28). Pandemia e inflación entran como robustez (D32).
6. **Figuras:** 26 figuras en 16:9 y 4:5 con texto alternativo (`docs/figuras.md`), y un notebook que las recorre en orden (`notebooks/01_analisis_completo.ipynb`).

## Resultados

Detalle y tablas en [`docs/resumen_resultados.md`](docs/resumen_resultados.md). Las cifras son del núcleo v2; la v1 va entre paréntesis.

- **Promedios por periodo (figura 7):** MTLD de 56,4 antes, 65,9 en el periodo de Soto y 58,7 después. Son promedios simples, sin ajustar por longitud ni formato.
- **Entrada (julio de 2018):** la variedad léxica sube, pero el aumento empieza antes de julio de 2018 y no se distingue de la tendencia previa. El cambio de nivel de MTLD es 7,7, con intervalo de −2,1 a 17,4 (7,8 con la v1), y frente a fechas al azar queda en el percentil 17.
- **Salida (agosto de 2021):** después del periodo el núcleo es menos variado, en un solo escalón. La diferencia de MTLD es 21,1, con intervalo de 12,4 a 29,7 (23,0 con la v1). Solo MTLD resulta poco común frente a los placebos (percentil 3,2 frente a fechas al azar); MATTR y TTR por bloque, no.
- **De dónde viene la diferencia de MTLD:** sobre todo de la frecuencia de «de» y del formato. Sin «de», el nivel se mantiene, pero el salto deja de ser poco común frente a fechas al azar (D35).
- **v1 frente a v2:** la lectura no cambia. Con la v2 la salida baja algo y TTR por bloque pierde el respaldo parcial de los placebos que tenía con la v1.

## Limitaciones

- **Textos colectivos.** Un cambio de estilo de las minutas no se puede atribuir a un miembro de la Junta.
- **Formato nuevo con poca base.** Dentro del periodo de Soto solo hay **3 minutas en el formato nuevo** (abril, junio y julio de 2021). La comparación de la salida dentro de un mismo formato descansa en ellas: sin la de julio de 2021, la diferencia de MTLD baja de 19,6 a 11,0.
- **Coincidencia con otros cambios.** La salida coincide con un formato nuevo, tres codirectores nuevos y un ministro de Hacienda nuevo. Alberto Carrasquilla fue ministro en 25 de las 27 minutas del periodo y en ninguna otra, así que el ministro no se puede separar del periodo. La pandemia (marzo de 2020 a junio de 2022) cubre 15 minutas del periodo y 5 posteriores.
- **Fechas de la Junta.** 12 de las 48 fechas de cambios de la Junta desde 2012 están sin verificar (`verified: false` en `config/config.yaml`, D30). Las figuras y el placebo principal con cambios de la Junta usan solo las verificadas.
- **Control de tasa de política pendiente.** Necesita una descarga manual que todavía no se ha hecho (`data/external/README.md`). Inflación sí está como control de robustez.
- **Pocas observaciones.** Unas 8 reuniones al año. Los intervalos son amplios y los p-valores no se sobreinterpretan.
- **Léxicos preliminares.** Ver la sección siguiente.

## Estado de revisión de léxicos

Ningún léxico de `lexicons/` tiene todavía revisión manual: todos están con `reviewed = no`. Las figuras que dibujan uno lo dicen en el subtítulo ("Léxico preliminar, sin revisión manual: …"). La marca sale de la columna `reviewed`, así que desaparece sola cuando se revise el archivo. `viz.lexicon_status(cfg)` imprime esta tabla.

| Léxico o patrón | Archivo | `reviewed` | Figuras que dependen de él |
|---|---|---|---|
| Técnico | `lexicons/technical_terms.csv` | no | 4 (no se dibuja) |
| Cautela | `lexicons/hedging_terms.csv` | no | 4 (no se dibuja) |
| Adversativos | `lexicons/adversatives_terms.csv` | no | 4 (no se dibuja) |
| Pandemia | `lexicons/pandemic_terms.csv` | no | 5, 13, 21 y 22 (marcas de términos); robustez de pandemia (D32) |
| Posiciones | `lexicons/position_expressions.csv` | no | 24 |
| Votos | `lexicons/vote_count_patterns.csv` | no | 29; además, el núcleo v2 usa estos patrones para elegir las oraciones del voto (D38) |

La **figura 4** (densidad técnica, de cautela y de adversativos) queda pendiente de revisión de léxicos: el notebook muestra un aviso en su lugar y el exportador la salta.

## Instalación

Un solo entorno corre todo: tests, lint, auditoría, figuras, notebook y las tablas de modelos de lenguaje. Tiene que ser **Python 3.12**, porque PyTorch todavía no tiene ruedas estables para versiones más nuevas (D41).

```bash
# Linux o macOS
python3.12 -m venv .venv && source .venv/bin/activate
make install        # pip install -e ".[dev,notebook,nlp]" y el modelo es_core_news_md de spaCy
make doctor         # comprueba Python 3.12, cada extra y el modelo de spaCy
```

```powershell
# Windows
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,notebook,nlp]"
python -m spacy download es_core_news_md
python scripts/doctor.py
```

En Windows, si el Control de aplicaciones bloquea las DLL de PyTorch dentro de la carpeta del proyecto, crea el entorno fuera de ella (por ejemplo en `%LOCALAPPDATA%`) y pasa su intérprete a make con `make <objetivo> PY=<ruta a python>`. Sin GNU Make, cada objetivo del `Makefile` es un comando de una línea que se puede correr directo.

## Uso

```bash
make test       # pytest, sin red
make lint       # ruff check + ruff format --check
make audit      # ningún archivo versionado con rutas locales ni nombres de usuario
make figures    # outputs/figures/: PNG 16:9 y 4:5, textos alternativos e índice
make notebook   # ejecuta notebooks/01_analisis_completo.ipynb de arriba abajo
```

Reconstruir desde cero (necesita red para Wayback):

```bash
banrep-minutas wayback     # Fase 1: minutas 2012-2026 desde el Internet Archive
banrep-minutas audit       # marca copias con provenance_risk, sin red
make parse preprocess      # Fases 2 y 3
make features              # Fase 4: métricas por minuta, segmento y párrafo
make rebuild               # Fase 5 con el núcleo v2 y la v1 lado a lado
make terms textstats votes # tablas de las figuras
make nlp-tables            # figuras 26 a 28 (PyTorch y spaCy)
```

`banrep-minutas --help` lista el resto de comandos.

## Política de datos (D6)

- **No se publica el corpus.** El texto de las minutas es del Banco de la República; el repo no versiona el HTML crudo (`data/raw/`) ni el texto intermedio (`data/interim/`). Se reconstruye con el código.
- **Sí se publican métricas derivadas** en `data/processed/`: `metrics_by_minute.csv` (D6) y otras tablas sin oraciones de las minutas, como métricas por segmento y párrafo, conteos de términos y n-gramas, y tablas de las figuras (D23, D24, D27, D33). Las tablas de resultados están en `outputs/tables/` (D25).
- **Los fixtures de los tests** son extractos recortados al mínimo, cada uno con su URL de origen y su fecha de captura (`tests/fixtures/README.md`, D33).
- **La revisión manual con el texto completo** de 10 minutas (`docs/revision_nucleos.md`) es local y no se versiona. El resultado de la revisión, sin texto original, está en `docs/revision_nucleos_resultado.md`.

## Estructura

```
config/config.yaml        # única fuente de parámetros y fechas de la Junta
src/banrep_minutas/       # paquete: adquisición, parsing, métricas, análisis, viz, cli
data/processed/           # métricas derivadas publicadas
outputs/tables/           # resultados de la Fase 5
notebooks/                # recorrido por las figuras; solo llama al paquete
lexicons/                 # léxicos y patrones, con columna reviewed
docs/                     # metodología, decisiones, figuras, fuentes, resultados
scripts/doctor.py         # comprobación del entorno
tests/                    # pytest, sin red
```

Decisiones y su razonamiento: [`docs/decisiones.md`](docs/decisiones.md). Fuentes: [`docs/fuentes.md`](docs/fuentes.md).

## Licencia y cita

- Código bajo licencia MIT ([`LICENSE`](LICENSE)).
- Las minutas son documentos públicos del Banco de la República y no se redistribuyen aquí.
- Para citar el repo: [`CITATION.cff`](CITATION.cff).

Análisis personal; no representa a ningún empleador.
