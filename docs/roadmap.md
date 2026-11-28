# Roadmap

Marca cada casilla al terminar. Cada fase termina con tests en verde y una entrada en `docs/decisiones.md` si se tomó alguna decisión no trivial.

**Alcance (D19):** el plan se mantiene completo, desde el scraping hasta los placebos y la robustez de la Fase 5, para dejar abierta la opción de un paper. Los resultados se publican en dos niveles: descriptivo para el público y tablas completas para auditar.

**Orden de trabajo:**

1. Cerrar las fases 1 a 3: filtro de título de julio de 2025, D4 por fechas donde no hay asistencia, núcleo comparable, `format_regime`, boilerplate, oraciones y sílabas. **Hecho el 2026-11-12 (D20-D22), salvo la lematización opcional.**
2. Fase 4, primero las métricas clave: MATTR, MTLD, longitud de oración, Fernández-Huerta, densidad numérica y términos técnicos. **Hecho el 2026-11-13 (D23).** Falta revisar a mano el léxico técnico y los núcleos de `docs/revision_nucleos.md`.
3. Fase 4, complementarias: cautela, adversativos, subordinación, novedad de bigramas y similitud TF-IDF. Además, segmentos y párrafos como unidades finas. **Hecho el 2026-11-13 (D24).**
4. Fase 4, al final: embeddings y BERTopic. Son opcionales para el resultado central: si se atrasan o fallan, no bloquean las fases 5 y 6, que corren con las métricas clave.

## Fase 0 — Esqueleto

- [x] Estructura de carpetas, `pyproject.toml`, `Makefile`, CI
- [x] `CLAUDE.md`, README, docs
- [x] Métricas léxicas puras con tests (MATTR, MTLD, TTR, Herdan, Yule, hápax)

## Fase 1 — Scraping

- [x] Leer `robots.txt` y registrar el resultado en `docs/decisiones.md`
- [x] `iter_listing_pages`: recorrer `?page=0..N` hasta que no haya más resultados
- [x] `parse_listing`: extraer fecha, título y URL; descartar documentos de trabajo
- [x] `fetch_minute`: descargar HTML con pausa, reintentos y caché por checksum
- [x] `manifest.jsonl` con `url, slug, fetched_at, status, sha256`
- [x] Verificar si hay minutas solo en PDF y, si es así, agregar descarga de PDF (descarga implementada, D11; la verificación con páginas reales sigue pendiente por D10)
- [x] Completar `board_events` en `config.yaml` con todos los cambios de la Junta (56 eventos con `verified: false`, D13; confirmar con las listas de asistencia en la Fase 2)
- [x] Tests con fixtures HTML, sin red
- [x] `ingest <carpeta>`: registrar en el manifest las minutas guardadas a mano (HTML o PDF), sin red ni duplicados (D14)
- [ ] Corrida real completa, con `scrape` o con `ingest`
- [x] `wayback`: descargar 2012-2026 desde el Internet Archive (copia más vieja con cuerpo, reporte de descartes, sin tocar banrep.gov.co) (D16)
- [x] Corrida real de `wayback` completa con el índice sembrado (2026-11-12): 129 copias válidas, 4 URL sin copia válida, 2 alias (D16)
- [ ] `wayback --refresh-index` completo (la primera corrida se detuvo por un 503 de archive.org en el índice CDX)
- [x] Auditoría del corpus sin red: `docs/auditoria_corpus.md`, `banrep-minutas audit` y `provenance_risk` en el manifest (D17)
- [x] Arreglar el filtro de título que rechazó la copia con cuerpo de julio de 2025: el título ya no es criterio de rechazo, solo una marca (`title_without_minuta`); test con fixture real recortado `minute_2025_07.html` (D20)
- [x] `wayback --only <slug>` y copias rechazadas guardadas en `data/raw/rejected/` con su manifest y motivo, reevaluadas desde disco sin volver a descargar (D20)
- [x] Julio de 2025 recuperado (2026-11-12): una sola corrida de `wayback --only minutas-banrep-julio-2025`, una petición, sin 429 ni 503 (D20)
- [ ] Recuperar los faltantes de `docs/auditoria_corpus.md` §5 (queda marzo de 2018 como prioridad)
- [ ] 2007-2011: brecha documentada en `docs/fuentes.md`; resolver con derecho de petición o `ingest`
- [x] `acquire`, inventario persistente, fuentes independientes configurables y reporte `coverage` (D15)
- [x] ZIP local y exportación ZIP autorizada con índice explícito (D15)
- [ ] Verificar y configurar un repositorio alternativo con acceso automatizado permitido
- [ ] Completar inventario y corpus real de 2007 en adelante; comprobar conteos anuales

**Aceptación:** el manifest cubre 2007 hasta hoy, el conteo por año es plausible, y una segunda ejecución no descarga nada.

| Condición | Estado |
|---|---|
| El manifest cubre 2007 hasta hoy | **parcial: 2012-2026** (código listo; corrida real pendiente). 2007-2011 es una brecha sin fuente (`docs/fuentes.md`) |
| El conteo por año es plausible | **parcial: 2012-2026** (pendiente de la corrida; el índice muestra entre 7 y 13 URL por año) |
| Una segunda ejecución no descarga nada | **parcial: 2012-2026** (verificado con fixtures en `test_run_end_to_end_is_idempotent`; falta confirmarlo con la corrida real) |

> **Estado (2026-11-05):** código y tests completos; la idempotencia está verificada con fixtures. Falta la corrida real: el gestor de bots del sitio bloquea los requests automatizados (D10). Las dos primeras condiciones de aceptación quedan abiertas hasta que se resuelva el acceso.
>
> **Estado (2026-11-05, reintento):** un segundo intento de `scrape` se bloqueó otra vez en el primer request (código de salida 2, manifest vacío). Se agregó `banrep-minutas ingest <carpeta>` para registrar minutas guardadas a mano (D14). Siguen abiertas las tres condiciones de aceptación: cobertura de 2007 a hoy, conteo por año plausible y segunda corrida real sin descargas. La idempotencia de `ingest` está verificada con fixtures.
>
> **Estado (2026-11-05, Wayback):** se agregó `banrep-minutas wayback` (D16). La primera corrida real se detuvo por un 503 de archive.org en el índice CDX, antes de descargar copias; el manifest sigue vacío. 2007-2011 queda como brecha documentada.

## Fase 2 — Parsing

- [x] Revisión manual del HTML de una minuta real por época antes de escribir el parser (2012-2014, 2015-2017, 2018-2021, 2022-2026; D18)
- [x] `parse_minute_html`: fecha de reunión (con su regla), fecha de publicación, título, párrafos, encabezados de sección (D18)
- [x] Extraer lista de asistentes si existe (mayo de 2012 a mayo de 2020: 75 minutas)
- [x] Salida `data/interim/minutes.parquet` (una fila por párrafo) y `minutes_meta.parquet`
- [x] Fixtures reales recortados por época; `minute_page.html` ya no es sintético
- [x] Deduplicar reuniones con dos URL (diciembre de 2014, D17)
- [x] Muestra para la revisión manual del núcleo: `docs/revision_nucleos.md`, con 10 minutas (semilla 42, 2 por régimen de formato, una de 2019-2021 y una sin encabezados), texto y núcleo lado a lado (D23)
- [ ] Revisión manual de esas 10 minutas: se revisa sobre `docs/revision_nucleos.md` (local, no versionado desde D33) y el resultado se anota en `docs/revision_nucleos_resultado.md`. 2007-2011 no tiene corpus (`docs/fuentes.md`)
- [ ] Extracción de PDF (hoy no hace falta: ninguna minuta del corpus es solo PDF)
- [x] D4 por fechas: `treatment_basis` (`attendance` en 15 y `dates` en 13 de las 28 minutas de Soto), `regime`, `transition` (2018-07-27 y 2021-09-30) y `attendance_agrees_with_dates` en `minutes_meta.parquet` (D21)
- [x] `format_regime` por minuta con cinco regímenes; las fechas de cambio se confirmaron con el texto: el formato inferido de cada minuta coincide con el de su régimen en las 129 reuniones (D21)
- [x] Núcleo comparable: columnas `block` e `in_core` en `minutes.parquet`; ninguna minuta queda con núcleo vacío (D21)

**Aceptación:** 100% de minutas con fecha de reunión, ninguna con cuerpo vacío, tests con fixtures de cada época.

| Condición | Estado |
|---|---|
| 100% de minutas con fecha de reunión | **cumple:** 128 de 128 reuniones. 21 de 2024-2026 con fecha estimada (`meeting_date_basis`), con error medio de 1 día |
| Ninguna con cuerpo vacío | **cumple:** 129 de 129 registros parseados, sin errores; mínimo 5 párrafos por minuta |
| Tests con fixtures de cada época | **cumple para 2012-2026** (2013, 2015, 2019, 2021, 2024, 2025). 2007-2011 no tiene corpus |

> **Estado (2026-11-12, tarde):** 130 registros y 129 reuniones tras recuperar julio de 2025. Tratamiento, `format_regime` y núcleo comparable listos (D21).
>
> **Estado (2026-11-12):** parser y salidas listos y validados contra las 129 copias. Falta la revisión de 10 minutas al azar. Antes de la Fase 4, leer `docs/auditoria_corpus.md` §6: el formato cambia de junio de 2019 a marzo de 2021, dentro del periodo de Soto.

## Fase 3 — Preprocesamiento

- [x] Boilerplate: oraciones repetidas (normalizadas) en 5 o más minutas, marcadas con `boilerplate` y no borradas; 262 de 6.943 (D22)
- [x] `split_sentences` con spaCy (`es_core_news_md`) y unión de cortes falsos ("p.b.", "pbs.", "p.p.", "vs.", marcadores de lista) (D22)
- [ ] Lematización opcional
- [x] Conteo de sílabas en español para Fernández-Huerta (`count_syllables_es`, D22)
- [x] `banrep-minutas preprocess` → `data/interim/sentences.parquet` (oración, tokens, sílabas, cifras, bloque, boilerplate)

**Aceptación:** tokens, oraciones y lemas por minuta guardados en `data/interim/`.

> **Estado (2026-11-12):** tokens y oraciones guardados en `sentences.parquet` (6.943 oraciones, 129 minutas). Faltan los lemas, que son opcionales y no bloquean las métricas clave de la Fase 4.

## Fase 4 — Features

Cada métrica se calcula sobre el núcleo comparable y sobre la minuta completa.

**Métricas clave (primero):**

- [x] Textos cortos reportados antes de calcular, por régimen: 4 núcleos con boilerplate (5 sin él) bajo 200 tokens y 1 bajo 100; 3 de los 4 son del periodo de Soto. Quedan como NaN con bandera (D23)
- [x] MATTR y MTLD por minuta, en las cuatro versiones (núcleo o minuta completa, con o sin boilerplate) (D23)
- [x] Nivel fino (D3, D24): segmentos de 100 tokens del núcleo con TTR y MATTR (`segments_core.csv`); párrafos sin variedad léxica, por ser cortos (`paragraph_metrics.csv`)
- [x] Contraste de MTLD en segmentos con bootstrap por minuta: la dirección se mantiene, incluso dentro de `standard_2014` (`segment_contrasts.csv`, D24)
- [x] Tabla de núcleos en NaN por régimen y umbral: `docs/nucleos_cortos.md` (generada)
- [x] Longitud media de oración
- [x] Fernández-Huerta
- [x] Densidad numérica (cifras por cada 100 tokens)
- [x] Términos técnicos: léxico versionado en `lexicons/technical_terms.csv` con 100 términos y su fuente; densidad y variedad (D23)
- [x] Densidad técnica con tres léxicos (completo, solo corpus, solo manual) y hash de cada léxico en el CSV (D24)
- [ ] Revisión manual del léxico técnico (`reviewed`, `external_reference`); los candidatos manuales cambian el orden entre durante y después de Soto (D24)
- [x] `data/processed/metrics_by_minute.csv` con las métricas clave, más `metrics_length_correlations.csv`, `metrics_columns.csv` y `metrics_report.md`
- [x] Gráficos exploratorios por métrica con los regímenes de formato marcados (`outputs/figures/exploratory/`)
- [x] Documentar cada métrica en `docs/metodologia.md` (§2.6)

**Complementarias:**

- [x] Léxicos de cautela (48 términos) y adversativos (15), con fuente por término, en `lexicons/` (D24)
- [ ] Revisión manual de los léxicos de cautela y adversativos
- [x] Subordinación con spaCy: cláusulas dependientes por oración (`n_subordinate` en `sentences.parquet`)
- [x] Novedad de bigramas frente a las 8 minutas previas y similitud TF-IDF con la minuta anterior (con `days_since_previous` para los huecos)

**Opcionales (al final; no bloquean las fases 5 y 6):**

- [ ] Embeddings: dispersión por minuta. Validar el modelo en español
- [ ] BERTopic: entropía de tópicos

**Aceptación:** tabla con una fila por minuta, sin NaN inesperados, y un reporte de correlación de cada métrica con `n_tokens`.

> **Estado (2026-11-13):** se cumple para las métricas clave: 129 filas, una por reunión. Los únicos NaN son MATTR o MTLD con bandera `*_short_*`. La correlación con `n_tokens` está en `data/processed/metrics_length_correlations.csv`. Siguen abiertas las complementarias y las opcionales.

## Fase 5 — Análisis

**Tanda 1 (hecha el 2026-11-13, D25):**

- [x] Etiquetar regímenes con asistencia o con fechas (`analysis.label_regimes`, con `treatment_basis`; transición marcada, no borrada)
- [x] Tabla de identificación por régimen y formato: `docs/identificacion.md`. Solo la entrada en `standard_2014` (42 contra 6) y la salida en `elements_2021` (3 contra 39) tienen minutas de ambos lados
- [x] Regresión segmentada con HAC: MATTR y MTLD por minuta, TTR por segmento (agrupado por minuta), núcleo sin boilerplate, efectos fijos de formato y `log(n_tokens)`, tendencia previa, niveles y pendientes por régimen con intervalos (`outputs/tables/its_*`)
- [x] Comparación durante − después en la salida, y versiones dentro de `standard_2014` y de `elements_2021`
- [x] Revisión de la tanda 1 por el autor antes de seguir

**Tanda 2 (hecha el 2026-11-14, D26):**

- [x] Event study alrededor de la entrada y de la salida (ventana de 8, efectos fijos de formato, `log(n_tokens)`). La caída en la salida es un escalón, no una pendiente
- [x] Pruebas de quiebre estructural (barrido de cortes, Wald HAC, Andrews 5 % = 8,85). Los quiebres a la baja caen justo después de la salida; los al alza, antes de la entrada (2017 y el primer semestre de 2018)
- [x] Placebos: fechas aleatorias (500 y exhaustivo), otros cambios de la Junta, cambios de formato y cortes dentro del periodo posterior, con el percentil de Soto en cada nulo
- [x] Pocas minutas: aleatorización por bloques como inferencia principal, bootstrap y leave-one-out como complemento, y novedad del formato
- [x] `docs/resumen_resultados.md`: qué se sostiene y qué no, en lenguaje descriptivo
- [x] Especificación principal congelada: regresión segmentada `base` sobre el núcleo sin boilerplate, con MTLD, MATTR y TTR por segmento; el resto, etiquetado como `robustez` o `exploratorio` (D28)
- [x] Controles como robustez (D29): pandemia e inflación (DANE) estimados; ministro de Hacienda no identificado (colineal con el periodo de Soto)
- [ ] Control de tasa de política: falta que el autor descargue la serie a mano (`data/external/README.md`)
- [ ] Verificar todas las fechas de `board_events` con fuente fechada (D30; quedan pendientes)
- [x] Tabla cronológica de la salida con ministro y codirectores según fechas verificadas, y placebo de cambios de la Junta repetido solo con fechas verificadas (D31)
- [x] Auditoría previa a la publicación, solo lectura (`docs/auditoria_publicacion.md`)
- [x] Pandemia como robustez (D32): léxico a priori, proporción de términos como control, métricas sin esos términos y ventanas con fin en dic-2020, dic-2021 y jun-2022
- [ ] Revisión del léxico de pandemia por el autor (`reviewed`)
- [x] Palabras funcionales (D35): MTLD sin «de», solo con palabras de contenido y con «de» como covariable, con regresión y placebos. El nivel de la salida sigue; el respaldo de los placebos no
- [x] Figura 29 y criterio de conteo de votos (D36), verificado a mano en 10 minutas; subtítulo de la figura 24 ajustado
- [ ] Revisión del criterio de conteo de votos por el autor (`lexicons/vote_count_patterns.csv`, `reviewed`)
- [x] Entorno de modelos de lenguaje en `%LOCALAPPDATA%\banrep-nlp-env` (Python 3.12, `.[nlp]`, `es_core_news_md`) y figuras 26 a 28 (D37)
- [x] Auditoría del voto en el núcleo y núcleo v2 lado a lado con v1 (D38)
- [x] Núcleo v2 como principal (D39); v1 como robustez, recalculada al lado en todas las tablas (`banrep-minutas rebuild`)
- [x] Decisión sobre los datos publicados (D33): conteos de palabras se mantienen; fixtures reales recortados al mínimo de los tests; `docs/revision_nucleos.md` fuera de git y de la historia local
- [x] Robustez: ventanas de MATTR, minuta de transición, sin `provenance_risk`, minuta completa contra núcleo, con y sin boilerplate, nivel segmento agrupado por minuta (D26)
- [x] Bootstrap de los saltos con pocas minutas y comparación con otros cambios de formato (D26)
- [ ] Densidad técnica en la regresión, después de congelar los léxicos
- [ ] Especificación base sobre el núcleo comparable (hecho en la tanda 1); la minuta completa como robustez. En ambas, `format_regime` entra como control
- [x] Robustez sin las copias con `provenance_risk` (D17, D26)
- [ ] **Antes de estimar:** congelar los tres léxicos y registrar sus hashes (`*_lexicon_sha256`). Un cambio posterior exige una entrada en `docs/decisiones.md` y volver a correr todo (D24)
- [ ] `format_regime` como control, sobre todo para la similitud TF-IDF y la novedad de bigramas (D24)

**Aceptación:** una tabla de resultados por métrica con coeficientes, intervalos y posición dentro de la distribución placebo.

> **Estado (2026-11-14, cierre):** pandemia tratada como robustez (D32). La caída de MTLD en la salida se mantiene en todas las variantes; MATTR y TTR la pierden si la ventana termina en diciembre de 2021. Figuras con la pandemia rayada y figura 13 (antes de la pandemia).
>
> **Estado (2026-11-14, noche):** tabla cronológica de la salida y placebo b' con fechas verificadas (D31): el percentil de la salida no cambia con MTLD ni con TTR por segmento. Auditoría de publicación hecha; las figuras hablan del periodo 2018-2021 de la Junta.
>
> **Estado (2026-11-14, tarde):** especificación principal congelada (D28). Controles de pandemia e inflación estimados como robustez (D29) y verificación de fechas de la Junta (D30). Conclusión en `docs/resumen_resultados.md`.
>
> **Estado (2026-11-14):** tanda 2 lista. Se cumple la aceptación para MTLD, MATTR y TTR por segmento: hay coeficientes, intervalos y posición en las distribuciones placebo. Faltan los controles de pandemia, inflación y ministro de Hacienda, y las métricas de léxico (pendientes de congelar). Resumen en `docs/resumen_resultados.md`.
>
> **Estado (2026-11-13):** tanda 1 lista. La tabla tiene coeficientes e intervalos; falta la posición en la distribución placebo (tanda 2). Con tendencia previa y controles, el salto de MTLD en la entrada no excluye el cero. La diferencia durante − después sí, pero dentro del formato descansa en 3 minutas.

## Fase 6 — Reporte y publicación

**Nivel técnico (para auditar o escribir):**

- [ ] Tablas completas de resultados de la Fase 5 en `outputs/tables/`
- [ ] Figuras técnicas en `outputs/figures/`
- [ ] `docs/reporte.md` con hallazgos, límites y lenguaje de asociación

**Nivel descriptivo (para el público general, D19):**

- [x] Series de cada métrica clave en el tiempo, con el periodo de Soto sombreado y los cambios de formato marcados (figuras 1 a 3, D27; la densidad técnica espera a la figura 4)
- [ ] Tabla por periodo (antes, durante y después de Soto) con promedios y número de minutas
- [ ] Gráfico del placebo: dónde cae el cambio de Soto dentro de la distribución de otros cambios de Junta y fechas aleatorias
- [x] Palabras que más cambian de frecuencia entre periodos (figura 5, log-odds de Monroe et al., D27)
- [ ] README con los hallazgos en lenguaje descriptivo, sin jerga, y enlace al nivel técnico
- [ ] `CITATION.cff`

**Figuras para publicar (`docs/figuras.md`, D27):**

- [x] Subpaquete `viz/`: tema común (`style.py`), cargadores (`data.py`), una función por figura sin I/O, exportador PNG 16:9 y 4:5 con pie y texto alternativo (`banrep-minutas figures`)
- [x] Notebook `notebooks/01_analisis_completo.ipynb` (`make notebook`), que solo llama funciones del paquete
- [x] Tanda A: 1 longitud y formato; 2 MATTR, MTLD y TTR por segmento; 3 oración y Fernández-Huerta; 5 palabras distintivas; 6 términos por año
- [x] Pandemia en las figuras (D32): rayado en las series, términos de pandemia marcados en la 5 y figura 13 con el periodo previo a la pandemia
- [ ] Tanda A, figura 4: densidades técnica, de cautela y de adversativos (espera a congelar los léxicos, D24)
- [x] Tanda B (después de la tanda 2 de la Fase 5): 7 promedios por periodo con intervalos, 8 event study, 9 placebos (D41)
- [x] Entorno único con Python 3.12 y `make doctor`; marca "léxico preliminar" en los subtítulos mientras `reviewed = no` (D41)
- [ ] Tanda C (extra `nlp`): 10 embeddings validados, dispersión semántica y UMAP de párrafos; 11 BERTopic en el tiempo; 12 tono en cero disparos (opcional, con 50 oraciones etiquetadas)
- [x] Grupo 1 (D34): 14 concentración en las palabras más repetidas; 15 vocabulario acumulado y hápax a igual número de palabras; 16 rango-frecuencia; 17 contribución de cada palabra a la diferencia de MTLD (ejercicio de reemplazo)
- [x] Grupo 2 (D34): 18 similitud minuta × minuta (TF-IDF); 19 longitud de oración por periodo y formato; 20 novedad de bigramas; 21 frases distintivas (bigramas y trigramas)
- [x] Grupo 3 (D34): 22 vocabulario que sale y entra alrededor de agosto de 2021; 23 trayectoria de doce palabras; 24 cómo se reportan las posiciones; 25 base de cada comparación
- [x] Tablas de las figuras 14 a 25 (`banrep-minutas textstats`) y párrafos "Qué pregunta responde" y "Cómo leerla" para cada figura del notebook
- [ ] Revisión del léxico de posiciones por el autor (`lexicons/position_expressions.csv`, columna `reviewed`)
- [ ] Grupo 4 (D34): 26 UMAP de párrafos, 27 BERTopic, 28 categorías gramaticales y subordinación con spaCy (espera un entorno con PyTorch y `es_core_news_sm`)
- [ ] Tag `v0.1.0`
