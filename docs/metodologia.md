# Metodología

## 1. Objeto de estudio

Minutas de las reuniones de la Junta Directiva del Banco de la República, publicadas desde 2007. Se publican en español e inglés; se usa la versión en español.

## 2. Definición operativa de "finura"

La hipótesis habla de "variedad y finura en las palabras". Se mide con cinco familias. Ninguna es "la" medida de finura: la conclusión debe sostenerse en varias a la vez.

### 2.1 Variedad léxica

| Métrica | Definición | Nota |
|---|---|---|
| TTR | tipos / tokens | Depende de la longitud. Solo como referencia |
| MATTR | promedio del TTR en ventanas móviles de `w` tokens | Principal. `w = 100` |
| MTLD | tokens por "factor" léxico con umbral TTR 0.72, promedio hacia adelante y atrás | Principal |
| C de Herdan | log(tipos) / log(tokens) | Complementaria |
| K de Yule | 10⁴ · (Σ i²·Vᵢ − N) / N² | Mayor K = vocabulario más repetitivo |
| Razón de hápax | palabras que aparecen una vez / tipos | Complementaria |

Referencias: McCarthy y Jarvis (2010) sobre MTLD; Covington y McFall (2010) sobre MATTR.

### 2.2 Matiz y precisión

- Marcadores de cautela y modalidad ("podría", "probablemente", "en general"; léxico en `lexicons/hedging_terms.csv`, ver 2.7).
- Adversativos y concesivos ("sin embargo", "no obstante", "si bien"; léxico en `lexicons/adversatives_terms.csv`, ver 2.7).
- Términos técnicos de política monetaria (léxico versionado en `lexicons/technical_terms.csv`; ver 2.6).
- Densidad numérica: cifras por 100 tokens.

### 2.3 Sintaxis y legibilidad

- Longitud media de oración.
- Fernández-Huerta: `206.84 − 60·(sílabas/palabras) − 1.02·(palabras/oraciones)`.
- Proxy de subordinación con el parser de dependencias de spaCy.

### 2.4 Semántica

- Dispersión de embeddings de párrafos dentro de una minuta (distancia coseno media entre pares).
- Entropía de la distribución de tópicos (BERTopic) por minuta.

### 2.5 Novedad

- Proporción de bigramas que no aparecen en las N minutas anteriores.
- Similitud TF-IDF con la minuta previa (alta similitud = texto más "plantilla").

### 2.6 Métricas clave implementadas (Fase 4, D23)

`banrep-minutas features` escribe `data/processed/metrics_by_minute.csv`, con una fila por reunión. Cada métrica se calcula en cuatro versiones del texto:

| Sufijo | Texto | Boilerplate |
|---|---|---|
| `_core_clean` | núcleo comparable: discusión y decisión (D21) | sin las oraciones marcadas (D22) |
| `_core_all` | núcleo comparable | con todas las oraciones |
| `_full_clean` | minuta completa sin la lista de asistentes | sin las oraciones marcadas |
| `_full_all` | minuta completa sin la lista de asistentes | con todas las oraciones |

La especificación base es `_core_clean`. Las demás son robustez. Notación: N son los tokens de palabra (sin cifras) y S las oraciones con al menos una palabra.

| Métrica | Columna | Fórmula | Referencia | Limitaciones |
|---|---|---|---|---|
| MATTR | `mattr_*` | promedio del TTR en todas las ventanas de 100 tokens consecutivos | Covington y McFall (2010) | NaN si N < 100 (`mattr_short_*`). Depende del tamaño de ventana; la Fase 5 la varía como robustez |
| MTLD | `mtld_*` | N dividido por el número de "factores" (tramos cuyo TTR cae a 0,72), promedio hacia adelante y atrás | McCarthy y Jarvis (2010) | NaN si N < 200 (`mtld_short_*`). En el núcleo correlaciona 0,22-0,29 con N |
| Longitud media de oración | `mean_sentence_length_*` | N / S | — | Depende de la segmentación de spaCy (D22). Las listas de elementos (desde 2021) producen oraciones largas con punto y coma |
| Fernández-Huerta | `fernandez_huerta_*` | 206,84 − 60·(sílabas/N) − 1,02·(N/S) | Fernández Huerta (1959), adaptación de Flesch al español | Mayor = más fácil. Las sílabas salen de reglas (D22): no separa prefijos ni trata extranjerismos. No mide comprensión real |
| Densidad numérica | `numeric_density_*` | expresiones numéricas por cada 100 tokens de palabra | — | "5,2" y "1.500" cuentan como una expresión. Las fechas en cifras también cuentan |
| Densidad técnica | `technical_density_*` | términos del léxico técnico por cada 100 tokens | léxico propio, `lexicons/technical_terms.csv` | El léxico está pendiente de revisión manual. Un término de varias palabras cuenta una vez (coincidencia más larga, sin solapes, sin tildes) |
| Variedad técnica | `technical_types_*` | términos técnicos distintos usados | ídem | Es un conteo: crece con N (Spearman 0,72-0,83). Solo con control de longitud |

`n_tokens_*` y `n_sentences_*` acompañan cada versión. `metrics_length_correlations.csv` trae la correlación de Pearson y de Spearman de cada métrica con `n_tokens` de su misma versión, y `metrics_report.md` resume los textos cortos por régimen y esas correlaciones.

Las figuras de `outputs/figures/exploratory/` muestran cada métrica en el tiempo, con las cuatro versiones, los regímenes de formato sombreados y las fechas de Soto. Solo sirven para inspeccionar artefactos y no forman parte del reporte.

El léxico técnico se calcula también en dos sublistas: solo los términos derivados del corpus (`technical_corpus_density_*`) y solo los candidatos manuales (`technical_manual_density_*`). Así se ve si un resultado depende de la elección de términos (D24). `metrics_by_minute.csv` trae el SHA-256 de cada léxico. Los léxicos se congelan antes de la Fase 5.

### 2.7 Métricas complementarias (Fase 4, D24)

| Métrica | Columna | Fórmula | Referencia | Limitaciones |
|---|---|---|---|---|
| Cautela | `hedging_density_*` | marcadores de cautela por cada 100 tokens (48 términos: modales, condicional de conjetura, adverbios, adjetivos y verbos epistémicos, aproximadores) | Hyland (1998); Salager-Meyer (1994); RAE y ASALE (2009) | "puede" también expresa capacidad. El condicional aparece en estilo indirecto. "Se espera" o "se prevé" son más de pronóstico que de cautela. No se desambigua por contexto |
| Adversativos y concesivos | `adversative_density_*` | conectores por cada 100 tokens (15 términos) | RAE y ASALE (2009); Martín Zorraquino y Portolés (1999) | "pero" y "sino" también unen frases nominales. Cuenta la presencia del conector, no la estructura argumentativa |
| Subordinación | `subordination_*` | cláusulas `advcl`, `acl`, `acl:relcl`, `ccomp` y `csubj` por oración, según el parser de spaCy `es_core_news_md` | etiquetas de Universal Dependencies | Depende de la precisión del parser, que no se validó a mano. No incluye `xcomp`. Sube con la longitud de oración |
| Novedad de bigramas | `bigram_novelty_*` | tipos de bigrama (dentro de la oración) que no aparecen en las 8 minutas previas, sobre el total de tipos de bigrama de la minuta | — | NaN en las primeras 8 minutas. Los huecos del corpus (`days_since_previous`) alargan la historia real. Depende del vocabulario del contexto macroeconómico en la minuta completa |
| Similitud con la minuta anterior | `tfidf_similarity_prev_*` | coseno entre vectores TF-IDF de palabras (con `sublinear_tf`; IDF ajustado sobre todas las minutas de esa versión) | — | Usa el IDF de todo el periodo, futuro incluido (es descriptiva). Es muy sensible al formato: en 2019-2021 salta entre 0,2 y 0,7 |

### 2.8 Unidades finas: segmentos y párrafos (D24)

- **Segmento:** bloque consecutivo de 100 tokens del núcleo comparable, sin solaparse. El resto incompleto se descarta. Por segmento se calculan el TTR y el MATTR con ventana de 50. Como todos los segmentos miden lo mismo, el TTR es comparable sin corrección por longitud. La comparación entre periodos usa un intervalo bootstrap que remuestrea minutas, no segmentos. Archivos: `data/processed/segments_core.csv` y `segment_contrasts.csv`.
- **Párrafo:** longitud media de oración, Fernández-Huerta, densidad numérica y densidad técnica, con y sin boilerplate (`data/processed/paragraph_metrics.csv`). **No lleva variedad léxica:** el párrafo mediano del núcleo tiene 63 tokens, y solo el 28 % llega a 100 y el 10 % a 200. Un TTR de párrafo dependería de la longitud. MATTR y MTLD excluirían la mayoría de los párrafos, y no al azar: los cortos se concentran en ciertos formatos.

Referencias:

- Covington, M. A. y McFall, J. D. (2010). Cutting the Gordian knot: The moving-average type-token ratio (MATTR). *Journal of Quantitative Linguistics*, 17(2), 94-100.
- Fernández Huerta, J. (1959). Medidas sencillas de lecturabilidad. *Consigna*, 214, 29-32.
- Hyland, K. (1998). *Hedging in Scientific Research Articles*. Ámsterdam: John Benjamins.
- Martín Zorraquino, M. A. y Portolés, J. (1999). Los marcadores del discurso. En I. Bosque y V. Demonte (dirs.), *Gramática descriptiva de la lengua española*, vol. 3. Madrid: Espasa.
- McCarthy, P. M. y Jarvis, S. (2010). MTLD, vocd-D, and HD-D: A validation study of sophisticated approaches to lexical diversity assessment. *Behavior Research Methods*, 42(2), 381-392.
- Real Academia Española y Asociación de Academias de la Lengua Española (2009). *Nueva gramática de la lengua española*. Madrid: Espasa.
- Salager-Meyer, F. (1994). Hedges and textual communicative function in medical English written discourse. *English for Specific Purposes*, 13(2), 149-170.

### 2.9 Vocabulario por periodo y por año (figuras 5 y 6, D27)

- **Conteos:** `banrep-minutas terms` cuenta los tokens del núcleo sin boilerplate de cada minuta (`data/processed/term_counts_core.csv`: `minute_id, term, count`). Los tokens son los de `preprocess` (minúsculas, con tildes, sin cifras).
- **Log-odds con prior informativo de Dirichlet** (Monroe, Colaresi y Quinn 2008, "Fightin' Words", *Political Analysis* 16(4), §3.5). Para la palabra *w*, los grupos *i* y *j* con conteos *y* y totales *n*, y un prior α_w = α₀·π_w tomado de un corpus de fondo:
  - δ_w = log[(y_iw + α_w) / (n_i + α₀ − y_iw − α_w)] − log[(y_jw + α_w) / (n_j + α₀ − y_jw − α_w)]
  - σ²_w ≈ 1/(y_iw + α_w) + 1/(y_jw + α_w)
  - z_w = δ_w / σ_w
  - El fondo es el corpus completo y α₀ es su tamaño (`viz.log_odds.prior_scale = 1`). El prior encoge las palabras raras hacia cero, así que no hace falta quitar las palabras funcionales antes de estimar; solo se ocultan al graficar.
  - **Limitaciones:** z sin corrección por comparaciones múltiples; trata las palabras como independientes; mezcla estilo, formato y coyuntura.
- **Frecuencia por año:** apariciones por cada 1.000 tokens del núcleo de ese año (el denominador incluye las palabras funcionales). En el mapa de calor se divide por el máximo de cada término, para comparar cuándo se usa, no cuánto.

### 2.10 Estructura del vocabulario y del estilo (figuras 14 a 25, D34)

Todas sobre el núcleo sin boilerplate, con las oraciones en orden de texto (`textstats.core_sentences`), la misma secuencia que `mtld_core_clean`. Las minutas de transición quedan fuera de las comparaciones por periodo.

- **Concentración:** proporción de los tokens de una minuta que pertenecen a sus *k* tipos más frecuentes, con *k* = 10, 20 y 50 (`textstats.top_share`). Baja con la longitud.
- **Hápax:** tipos que aparecen una vez, sobre el total de tipos (`hapax_share`).
- **Curva de crecimiento del vocabulario:** V(N), tipos distintos tras leer N tokens. Para cada periodo se unen sus minutas en 200 órdenes aleatorios (semilla fija) y se promedia V(N); la banda va del percentil 5 al 95 entre órdenes. Para comparar a igual tamaño, se corta cada orden en N\* = 75 % del periodo más chico (redondeado a 250 tokens). Mide la variedad entre minutas, no la repetición dentro de cada una (Baayen 2001, *Word Frequency Distributions*, cap. 1).
- **Rango-frecuencia:** frecuencia relativa contra rango, en log-log; la pendiente se ajusta por mínimos cuadrados en los rangos 1 a 1.000 (Zipf).
- **MTLD sin una palabra:** para cada una de las 30 palabras más repetidas en los dos periodos que se comparan, se quita de todas las minutas y se recalcula MTLD (umbral 0,72, mínimo 200 tokens). La contribución es la diferencia de promedios original menos la diferencia sin la palabra. No es una descomposición: MTLD no es lineal y las contribuciones no se suman.
- **Similitud entre minutas:** coseno entre vectores TF-IDF de palabras (tf sublineal, idf suavizado, scikit-learn), con los conteos de `term_counts_core.csv`.
- **Novedad de bigramas y similitud con la anterior:** las métricas de Fase 4 (`bigram_novelty`, `tfidf_similarity_prev`, §2.7).
- **Frases distintivas:** el log-odds de §2.9 sobre bigramas y trigramas dentro de cada oración, contados por periodo. Solo entran los n-gramas que aparecen al menos 5 veces en el corpus.
- **Expresiones de posición:** conteo de las 65 expresiones de `lexicons/position_expressions.csv`, sin tildes, como tokens completos y sin cruzar oraciones. El léxico no está revisado (columna `reviewed`).
- **Limitaciones comunes:** los tokens no tienen puntuación ni cifras, así que un n-grama puede unir dos cláusulas y "4 miembros" no se cuenta. Todo mezcla periodo y formato: el periodo de Soto tiene cuatro formatos y solo 3 minutas en el formato que usa después todo el periodo posterior.

## 3. Preprocesamiento

1. Extraer solo el cuerpo de la minuta; quitar menús, pies y encabezados fijos.
2. Normalizar espacios y comillas.
3. Tokenizar en minúsculas conservando tildes y ñ. Los números se excluyen de los tokens y se cuentan aparte.
4. Para métricas léxicas se usan formas tal cual aparecen. Para tópicos y novedad, lemas.

## 4. Diseño de análisis

### 4.1 Regímenes

`analysis.label_regimes` asigna `pre` (antes de la entrada), `focal` (Soto presente), `focal_absent` (en el cargo pero ausente según la lista; hoy ningún caso) y `post` (después de la salida). La presencia sale de la lista de asistentes si la minuta la trae y de las fechas si no (`treatment_basis`). Las `transition_meetings` reuniones que siguen a cada fecha se marcan como `transition`: quedan fuera de la muestra base, pero no se borran. La tabla de minutas por régimen y formato, con las comparaciones que tienen minutas de ambos lados dentro de un formato, está en `docs/identificacion.md` (D25).

### 4.2 Modelos

- **Regresión segmentada** (series de tiempo interrumpidas, D25), por MCO. **Es la especificación principal, congelada en D28**, sobre el núcleo sin boilerplate y con MTLD, MATTR y TTR por segmento. Todo lo demás de esta sección es robustez o exploratorio:

  `y = a + b·t + c1·D1 + d1·(t − T1)·D1 + c2·D2 + d2·(t − T2)·D2 + Σ efectos fijos de formato + g·log(n_tokens) + e`

  t son los años desde la entrada (T1); T2 es la salida; D1 = 1 desde T1 y D2 = 1 desde T2.

  | Cantidad | Combinación |
  |---|---|
  | Tendencia previa | b |
  | Salto en la entrada (Soto − pre) | c1 |
  | Pendiente durante Soto | b + d1 |
  | Salto en la salida (post − Soto) | c2 |
  | Durante − después en la salida | −c2 |
  | Pendiente post | b + d1 + d2 |

  - **Datos:** núcleo sin boilerplate. MATTR y MTLD por minuta, con errores HAC (Newey-West, `analysis.hac_maxlags`). TTR por segmento, con errores agrupados por minuta. Intervalos del 95 %.
  - **Especificaciones:** la base y cuatro alternativas, todas en `analysis.SPECS`: sin efectos fijos de formato; solo `standard_2014` (entrada, con y sin pendiente propia); solo `elements_2021` (salida, solo nivel).
  - **Límites:**
    - Con efectos fijos de formato, los saltos se identifican con las pocas minutas de Soto que comparten formato con el otro régimen: 6 en la entrada y 3 en la salida.
    - Las pendientes propias estimadas con menos de 10 minutas no son interpretables.
    - El HAC supone minutas equiespaciadas; hay huecos (`days_since_previous`).
- **Event study** (D26): un coeficiente por reunión `k = −8…8` respecto de cada fecha, con `k = −1` como referencia. Las reuniones más lejanas se agrupan en `k = ±8`. Los controles son efectos fijos de formato y `log(n_tokens)`. Usa errores clásicos, porque cada dummy toma una sola reunión y la varianza HAC se degenera. El TTR por segmento entra como media por minuta. Para distinguir un escalón de una pendiente se comparan los promedios de `k = 0..2`, `k = 5..7` y `k = −3..−1`.
- **Unidad fina:** segmentos de 100 tokens con errores agrupados por minuta (D24). Los párrafos no llevan variedad léxica.
- **Quiebre con fecha desconocida** (D26): Wald HAC de un salto de nivel en cada corte candidato, con un recorte del 15 %, con y sin efectos fijos de formato. Valor crítico del 5 %: 8,85 (Andrews 1993, una restricción). Con efectos fijos de formato se excluyen los cortes a menos de 3 reuniones de un cambio de formato.

### 4.3 Controles

- **En la especificación principal (congelada, D28):** `log(n_tokens)` y efectos fijos de `format_regime`.
- **Como robustez (D29, `controls.py`):** se agregan a la especificación principal, de a uno y en conjunto.
  - **Pandemia, calendario:** indicador de la emergencia sanitaria, del 2020-03-12 (Resolución 385 de 2020) al 2022-06-30 (Resolución 666 de 2022). Como sensibilidad, el fin se mueve al 2020-12-31 y al 2021-12-31 (D32). Esas dos fechas son cortes de calendario, no fines legales: la emergencia seguía vigente (Resoluciones 2230 de 2020 y 1913 de 2021).
  - **Pandemia, proporción de términos (D32):** tokens del léxico `lexicons/pandemic_terms.csv` por cada 100 tokens del núcleo sin frases fijas, `100 · n_pandemia / n`. Se calcula con el mismo emparejamiento que los demás léxicos: formas plegadas sin tildes y la coincidencia más larga primero. **Limitación:** sale del mismo texto que se mide, así que puede absorber parte del cambio que se quiere describir. Por eso es solo robustez.
  - **Robustez léxica (D32):** MTLD, MATTR y TTR por segmento recalculados sobre el núcleo sin los términos de pandemia. Al quitar un término se juntan las palabras vecinas; eso solo afecta los tramos donde hubo un término.
  - Las variantes de pandemia entran de a una y nunca en los conjuntos de controles combinados.
  - **Inflación:** la anual del mes previo a la reunión. Se reconstruye a partir de las variaciones mensuales del DANE y se valida contra la cifra "año corrido" de diciembre.
  - **Tasa de política:** la vigente el día anterior a la reunión. Requiere la descarga manual de `data/external/README.md`.
  - **Ministro de Hacienda:** efectos fijos por ministro en funciones. No está identificado, porque es casi colineal con el periodo de Soto.
- **Diseños con rango deficiente:** no se reportan.
- **Fechas de la Junta:** su verificación está en D30.

### 4.4 Placebos (D26)

- **Estadístico común, el salto local:** el cambio de nivel en ±8 reuniones alrededor del corte. Lleva tendencia local, `log(n_tokens)` y los efectos fijos de formato que estén identificados, y excluye la primera reunión después del corte. Cada lado necesita al menos 5 minutas.
- **Distribuciones nulas:**
  - a. 500 fechas al azar (semilla `random_seed`), junto con el nulo exhaustivo de todos los cortes;
  - b. los otros cambios de la Junta de `board_events`;
  - c. los cambios de formato;
  - d. fechas al azar dentro del periodo posterior.
- **Contaminación:** se excluyen los cortes cuya ventana contiene la entrada o la salida de Soto.
- **Se reportan** el percentil de la estimación de Soto dentro de cada nulo y el p de aleatorización (1 + #|nulo| ≥ |obs|) / (1 + n).

### 4.5 Comparaciones con pocas minutas (D26)

- **Cuándo:** si una comparación depende de 3 a 6 minutas, la inferencia principal es por aleatorización.
- **Cómo se arma el nulo:** un bloque de igual tamaño de minutas consecutivas sin tratamiento recorre todas las posiciones posibles, conservando la estructura del caso real (bloque al final de la muestra en la entrada, al comienzo en la salida) y con al menos 15 controles. El p mínimo alcanzable queda en la tabla.
- **Complementos:**
  - un bootstrap estratificado por minutas;
  - el análisis que deja fuera una minuta a la vez;
  - el contraste de "novedad del formato": las primeras 3 minutas de cada formato contra el resto del mismo formato.
- Cada tabla dice cuántas minutas sostienen la estimación.

### 4.6 Robustez (D26)

- **Especificaciones:** la base y las de un solo formato.
- **Variantes:**
  - con la reunión de transición;
  - sin las copias con `provenance_risk`;
  - con la minuta completa;
  - con boilerplate;
  - MATTR con ventanas de 50, 75, 100 y 150;
  - TTR y MATTR(50) por segmento, con errores agrupados por minuta.
- Siempre se reportan intervalos, no solo p-valores.

Referencia: Andrews, D. W. K. (1993). Tests for parameter instability and structural change with unknown change point. *Econometrica*, 61(4), 821-856.

## 5. Limitaciones

- Las minutas son colectivas. El estilo refleja al equipo redactor, la Secretaría y la Junta en conjunto.
- Pocas observaciones por régimen.
- Las métricas léxicas capturan variedad, no calidad ni corrección económica.
- Posibles cambios de formato de las minutas a lo largo de los años.
