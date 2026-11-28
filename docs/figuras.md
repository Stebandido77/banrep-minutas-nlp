# Figuras para publicar

Catálogo de las figuras del análisis gráfico (D27): qué muestra cada una, de dónde salen sus datos y qué limitaciones tiene. El código vive en `src/banrep_minutas/viz/`; el notebook `notebooks/01_analisis_completo.ipynb` solo llama esas funciones.

## Cómo se generan

```bash
banrep-minutas terms     # data/processed/term_counts_core.csv (requiere data/interim/)
banrep-minutas textstats # tablas de las figuras 14 a 25 en data/processed/ (requiere data/interim/)
banrep-minutas rebuild   # tablas de las figuras 7 a 9 en outputs/tables/ (requiere data/interim/)
banrep-minutas figures   # outputs/figures/: PNG 16:9 y 4:5, textos alternativos y README.md
make notebook            # ejecuta el notebook de arriba abajo
```

- **Formatos:** 16:9 (2880 × 1620 px) y 4:5 (2160 × 2700 px), definidos en `config.yaml` (`viz.formats`). Cada formato se dibuja con su propio diseño: en 4:5 los paneles se apilan, los años van de dos en dos y algunas figuras muestran menos elementos.
- **Pie:** "Fuente: Banco de la República, minutas de la Junta Directiva; cálculos propios." y "Análisis personal; no representa a mi empleador."
- **Base:** todas las figuras dicen en el encabezado que la base es el núcleo comparable sin boilerplate (`*_core_clean`). La figura 1 muestra también la minuta completa, como referencia.
- **Texto alternativo:** uno por PNG (`<figura>_<formato>.alt.txt`), calculado con los mismos datos de la figura. `outputs/figures/README.md` los reúne.
- **Notebook:** cada figura lleva dos párrafos, "Qué pregunta responde" y "Cómo leerla". La primera figura del notebook es la 30, la línea de tiempo.
- **Tablas publicadas (D40):** `banrep-minutas label-tables` agrega a las tablas que se pueden ubicar en el tiempo dos columnas, `soto_period` (antes, soto o después) y `pandemic_window` (sí, no o, para una fila que es un periodo entero, en parte). Edita los CSV como texto: ninguna cifra cambia. `banrep-minutas rebuild` lo corre al final.
- **Datos:** el notebook y el exportador leen solo `data/processed/` y las listas de `lexicons/` (palabras funcionales, pandemia, posiciones). Las figuras se regeneran; no se versionan (como dice `.gitignore`).

## Estado de revisión de léxicos

Ningún léxico ni patrón de `lexicons/` tiene revisión manual todavía: todos siguen con `reviewed = no`. Mientras sea así:

- **Subtítulo.** Las figuras que dibujan un léxico añaden al subtítulo "Léxico preliminar, sin revisión manual: …" con el nombre del léxico. La marca se calcula al dibujar, a partir de la columna `reviewed` (`viz.style.preliminary_note`), y desaparece sola cuando todas las filas del archivo digan "sí". Cada `FigureSpec` declara sus léxicos en `lexicons`.
- **Figura 4.** No se dibuja. El notebook muestra en su lugar el aviso "pendiente de revisión de léxicos" (`viz.show_or_notice`) y el exportador la salta.
- **Tabla.** `viz.lexicon_status(cfg)` imprime este cuadro con el estado al momento de correrla.

| Léxico o patrón | Archivo | `reviewed` | Figuras |
|---|---|---|---|
| Técnico | `lexicons/technical_terms.csv` | no | 4 (pendiente) |
| Cautela | `lexicons/hedging_terms.csv` | no | 4 (pendiente) |
| Adversativos | `lexicons/adversatives_terms.csv` | no | 4 (pendiente) |
| Pandemia | `lexicons/pandemic_terms.csv` | no | 5, 13, 21 y 22 (términos rayados) |
| Posiciones | `lexicons/position_expressions.csv` | no | 24 |
| Votos | `lexicons/vote_count_patterns.csv` | no | 29 |

**Dependencia indirecta.** El núcleo v2 (D38) agrega las oraciones del contexto que reportan el voto, y para reconocerlas usa los patrones de `vote_count_patterns.csv` además de palabras como "vot*" o "unanim*". Por eso todas las figuras sobre el núcleo v2 dependen en parte de ese patrón sin revisar. No llevan la marca porque no lo dibujan; la v1, que no lo usa, es la comparación de robustez. La figura 23 tampoco la lleva: ninguna de sus doce palabras está en el léxico de pandemia.

## Núcleo de las figuras (D39)

Todas las figuras, salvo la 29, usan el núcleo comparable v2: el núcleo de D21 más las oraciones del contexto que reportan la decisión o el voto. Los números de este documento son de la v2. Donde la v1 daba otra cifra, se indica entre paréntesis. La figura 29 usa el texto completo sin la lista de asistentes.

## Gramática visual (D40)

Todas las figuras giran en torno al **periodo de Carolina Soto en la Junta** (jul-2018 a ago-2021), el objeto de estudio. La pandemia es una **capa secundaria**. La gramática vive en `src/banrep_minutas/viz/style.py`.

- **Eje principal, tres periodos con color fijo:** antes de Soto (2012-2018) = azul `#4a78bf`, periodo de Carolina Soto en la Junta = naranja `#e65a17`, después de Soto (2021-2026) = aguamarina `#39a17a`. El naranja es el tono más saturado; el azul y el aguamarina van atenuados, y en las comparaciones el periodo de Soto lleva además marcas más grandes o líneas más gruesas. El color sigue al periodo, nunca a su rango.
- **Series de tiempo:** una banda naranja con bordes en la entrada y la salida marca el periodo de Soto en todos los paneles. La serie misma va en un gris pizarra oscuro (`#33415c`), que no es color de ningún periodo; la minuta completa (referencia) va en gris.
- **Capa secundaria, la pandemia:** la emergencia sanitaria (`controls.pandemic`, del 2020-03-12 al 2022-06-30, fin legal por la Resolución 666 de 2022, como en D32) nunca usa un color de periodo. En las series es un rayado a 45° más tenue que la banda de Soto. En las comparaciones es un marcador hueco (minutas o párrafos dentro de la ventana) o una trama sobre la parte de la barra o de la curva que cae en ella. Los términos del léxico de pandemia llevan barra rayada y texto gris (figuras 5, 13, 21 y 22).
- **Leyenda compacta:** debajo del subtítulo, una o dos filas explican las dos capas: los periodos (o la banda de Soto) y cómo se ve la pandemia en esa figura. En las series incluye también la línea punteada del cambio de formato.
- **Rótulos:** "Antes de Soto (2012-2018)", "Periodo de Carolina Soto en la Junta (jul-2018 a ago-2021)" y "Después de Soto (2021-2026)", en `config.yaml` (`viz.period_labels`), con formas cortas para espacios estrechos (`viz.period_short`). Los subtítulos siguen siendo descriptivos, sin lenguaje causal: las minutas son textos colectivos de la Junta.
- **Paleta validada:** el validador de la guía de visualización da, con todos los pares en modo claro, ΔE mínimo 11,5 con daltonismo y 18,3 con visión normal, y los tres colores pasan 3:1 de contraste sobre el fondo. No vienen de la identidad visual de ningún banco. Cada serie lleva además una etiqueta directa en texto.
- **Contexto temporal:** las series de tiempo traen una franja superior con el periodo de Soto, la pandemia y los cinco formatos de las minutas (largo, estándar, corto, mixto y por elementos). Una línea punteada vertical marca cada cambio de formato en todos los paneles. La figura 30 es la línea de tiempo completa.

### Cómo se aplica la capa de pandemia en cada figura

| Figura | Periodos | Pandemia |
|---|---|---|
| 1, 2, 3, 14, 20, 24, 29 (series) | banda de Soto | rayado tenue en la ventana |
| 23 (paneles pequeños) | banda de Soto | rayado tenue en la ventana |
| 5, 21 (palabras y frases distintivas) | color por periodo | trama en los términos del léxico de pandemia |
| 13 | antes de Soto frente a Soto antes de la pandemia | la pandemia queda fuera de la comparación |
| 22 | color de Soto y de después | trama en los términos del léxico de pandemia |
| 6, 27 (mapas de calor por año) | barra naranja sobre los años de Soto | barra rayada sobre los años de la pandemia |
| 18 (similitud) | barra naranja sobre las minutas de Soto | barra rayada sobre las de la pandemia |
| 19 (longitud de oración) | color por periodo | trama sobre la parte de cada curva que aportan las minutas de la pandemia |
| 25 (base) | color por periodo | trama sobre la parte de cada barra que cae en la pandemia |
| 26 (UMAP) | color por periodo | marcador hueco para los párrafos de la pandemia |
| 30 (línea de tiempo) | bloques por periodo | fila rayada y marcas huecas |
| 15, 16, 17, 28 | color por periodo | **no se separa**: la tabla de origen junta cada periodo entero (15, 16, 28) o compara dos periodos completos (17) |

- **Números:** separadores en español (1.234,5).
- **Tipografía:** la primera disponible de Source Sans 3, Inter, Segoe UI, Helvetica Neue y Arial.

## Tanda A: descriptivas

### 1. Longitud y cambios de formato (`01_longitud_formato`)

- **Qué muestra:** palabras por minuta de la minuta completa (sin lista de asistentes) y de su núcleo comparable sin boilerplate, de 2012 a 2026.
- **Para qué:** es la historia del cambio de formato. Cualquier métrica que dependa de la longitud hereda estos saltos.
- **Limitaciones:** 2007-2011 no tiene corpus (`docs/fuentes.md`). Hay huecos de reuniones sin copia (`docs/auditoria_corpus.md`); la línea los une sin marcarlos.

### 2. Variedad léxica (`02_variedad_lexica`)

- **Qué muestra:** tres paneles. MATTR por minuta (ventana de 100 palabras), MTLD por minuta y TTR en bloques de 100 palabras (un punto por bloque). Cada panel tiene una mediana móvil de 5 reuniones (`viz.rolling_meetings`) y la correlación de Spearman con la longitud del núcleo.
- **Limitaciones:** los núcleos de menos de 100 palabras (MATTR) o 200 palabras (MTLD) quedan fuera (D23); el subtítulo dice cuántas minutas faltan. La mediana móvil cruza los cambios de formato y suaviza saltos reales. La correlación con la longitud es baja (ρ entre 0,10 y 0,22), pero no es cero.

### 3. Longitud de oración y legibilidad (`03_oracion_legibilidad`)

- **Qué muestra:** palabras por oración y el índice de Fernández-Huerta por minuta, con mediana móvil.
- **Limitaciones:** las dos métricas dependen de cómo spaCy corta las oraciones (D22); las listas de elementos de 2021 en adelante pueden contar como oraciones largas. Fernández-Huerta se diseñó para textos generales, no técnicos: sirve para comparar en el tiempo, no como nivel absoluto.

### 4. Densidad técnica, de cautela y de adversativos (`04_densidades_lexicos`) — pendiente de revisión de léxicos

Usa los tres léxicos de `lexicons/`, que todavía no se han revisado a mano ni congelado (D24). Se dibujará cuando se congelen y se registren sus hashes. Hasta entonces, el notebook muestra un aviso en su lugar y no falla.

### 5. Palabras que distinguen cada periodo (`05_palabras_distintivas`)

- **Qué muestra:** dos comparaciones, antes de Soto frente al periodo de Soto y el periodo de Soto frente a después de Soto. Para cada una, las palabras con mayor z del log-odds con prior informativo de Dirichlet (Monroe, Colaresi y Quinn, 2008), 10 por lado en 16:9 y 8 en 4:5. Las líneas punteadas marcan |z| = 1,96.
- **Método:** `metodologia.md` §2.9. El prior es el corpus completo (`viz.log_odds.prior_scale = 1`). Las minutas de transición quedan fuera.
- **Filtro de presentación:** el modelo usa todas las palabras. El gráfico oculta las palabras funcionales (`lexicons/stopwords_es.txt`), los tokens de menos de 3 letras, los números romanos de los encabezados ("iv", "v") y las palabras con menos de 10 apariciones en los dos periodos.
- **Limitaciones:**
  - Los cambios de formato ocurren dentro del periodo de Soto. Varias palabras reflejan el formato ("directores", "destacaron"), la coyuntura ("pandemia", "liquidez") o una convención de escritura ("pbs" frente a "pb"), no el estilo de la Junta.
  - Los z no están corregidos por comparaciones múltiples: con miles de palabras, algunas pasan 1,96 por azar.
  - El z trata cada palabra como independiente; las minutas no lo son.

### 6. Términos más frecuentes por año (`06_terminos_por_ano`)

- **Qué muestra:** mapa de calor de los 20 términos de contenido más frecuentes (28 en 4:5), por año. El color es la frecuencia por cada 1.000 palabras del núcleo, relativa al año de mayor uso de cada término. Las filas van ordenadas por el año promedio de uso. Una barra naranja marca los años del periodo de Soto y una barra rayada más fina, los de la pandemia.
- **Limitaciones:** 2012 empieza en mayo y 2026 termina en septiembre. La escala relativa por fila hace ver como grandes cambios pequeños de un término estable: sirve para ver cuándo se usa más cada término, no cuánto. Los años 2018 y 2021 mezclan meses de dentro y de fuera del periodo de Soto (empieza en julio de 2018 y termina en agosto de 2021).

### 13. Soto antes de la pandemia frente al periodo anterior a Soto (`13_palabras_distintivas_prepandemia`)

- **Qué muestra:** las palabras que distinguen las minutas del periodo de Soto anteriores a la emergencia sanitaria ("Soto antes de la pandemia", jul-2018 a feb-2020; la última minuta es de enero de 2020) de las del periodo anterior a Soto. Son 12 minutas frente a 61, y el título del panel lo dice.
- **Método:** el mismo de la figura 5. Las minutas del periodo de Soto desde el 2020-03-12 quedan fuera, así que el vocabulario de la pandemia no entra en la comparación.
- **Para qué sirve:** separa lo que distingue al periodo de Soto de lo que trajo la pandemia. Las primeras palabras no cambian frente a la figura 5 ("directores", "destacaron", "liquidez", "preocupación", "financiamiento"), y "reactivación" ya aparece antes de la pandemia.
- **Limitaciones:** las 12 minutas son todas de los formatos estándar y corto, así que el contraste sigue mezclado con el formato. Con tan pocas minutas, los z son más inestables.
- **Marcas de la figura 5:** en las figuras 5 y 13, los términos de una palabra del léxico de pandemia (`lexicons/pandemic_terms.csv`) llevan barra rayada y texto gris. Se marcan, no se ocultan.

## Grupo 1: de dónde viene la diferencia de MTLD (D34)

El MTLD promedio es 65,9 en el periodo de Soto y 58,7 después (núcleo v2, D39; con la v1 era 66,2) (minutas con al menos 200 palabras de núcleo, sin las de transición). Estas figuras buscan qué parte del texto sostiene esa diferencia. Las tablas salen de `banrep-minutas textstats` (`src/banrep_minutas/textstats.py`), que reproduce `mtld_core_clean` antes de escribir (diferencia máxima 5·10⁻⁵).

**Hallazgo del grupo:** la diferencia no viene de un vocabulario más pobre después de 2021, sino de más repetición dentro de cada minuta, sobre todo de "de".

- **Más variedad entre minutas después de 2021:** a igual número de palabras, las minutas posteriores juntas usan más vocabulario distinto (figura 15).
- **Una sola palabra sostiene casi toda la diferencia de promedios:** quitar "de" cierra 5,8 de los 7,2 puntos de MTLD (figura 17; con la v1, 6,1 de 7,5). Su frecuencia sube de 94,0 a 101,0 por cada 1.000 palabras. En la regresión con tendencia y formato, en cambio, la diferencia sigue sin "de" (D35).
- **La relación se ve también minuta a minuta:** la frecuencia de "de" y el MTLD tienen una correlación de Spearman de −0,64.
- **Coincide con un estilo más nominal en el formato por elementos:** oraciones más largas (mediana 34 palabras frente a 28) y fórmulas como "reducción de pbs", "tasa de interés de política" y "directores que votaron" (figuras 19 y 21). Es una lectura descriptiva; las tres minutas del periodo en ese formato no bastan para separar periodo y formato.

### 14. Concentración en las palabras más repetidas (`14_concentracion`)

- **Pregunta:** ¿las minutas de un periodo concentran más sus palabras en las más repetidas?
- **Qué muestra:** el porcentaje de las palabras de cada minuta que son sus 10, 20 o 50 palabras más frecuentes (palabras funcionales incluidas), con la mediana de cada periodo.
- **Método:** `textstats.top_share` sobre el núcleo sin boilerplate de cada minuta.
- **Resultado:** las medianas apenas cambian con 10 palabras (37,9 %, 36,5 % y 36,2 %). Con 50 palabras, el periodo posterior concentra menos (59,4 % frente a 63,5 %).
- **Limitaciones:** depende mucho de la longitud (ρ = −0,82 con 50 palabras), porque una minuta larga reparte sus palabras entre más tipos. Las minutas posteriores son más largas, así que su menor concentración se explica en parte por eso. Por eso la figura 15 compara a igual número de palabras.

### 15. Vocabulario acumulado y hápax a igual número de palabras (`15_crecimiento_vocabulario`)

- **Pregunta:** ¿el periodo posterior tiene un vocabulario más pobre o solo minutas distintas?
- **Qué muestra:** a la izquierda, la curva de crecimiento del vocabulario de cada periodo: palabras distintas según las palabras leídas, con las minutas en 200 órdenes aleatorios (semilla fija). A la derecha, palabras distintas y porcentaje de hápax (palabras que aparecen una sola vez) en las primeras 7.750 palabras de cada orden (v2; 7.500 con la v1), con intervalo del 90 %.
- **Método:** `textstats.growth_table` y `fixed_n_table`. El tamaño fijo es el 75 % del periodo más chico, redondeado a 250 (`textstats.fixed_n_share`), para que el periodo más chico también tenga variación entre órdenes.
- **Resultado (v2):** a 7.750 palabras, 1.301 palabras distintas antes, 1.336 en el periodo de Soto y 1.494 después; hápax 49,2 %, 50,9 % y 55,4 %.
- **Limitaciones:** la curva junta minutas, así que mide la variedad entre minutas (temas distintos), no la repetición dentro de cada una, que es lo que mide MTLD. A 7.750 palabras, el periodo de Soto junta unas 20 minutas y el posterior unas 8: con más minutas hay más temas, y aun así el posterior queda arriba.

### 16. Frecuencia según rango (`16_rango_frecuencia`)

- **Pregunta:** ¿cambia la forma de la distribución de frecuencias?
- **Qué muestra:** la frecuencia relativa contra el rango en escala log-log, una línea por periodo; a la derecha, las 30 primeras palabras. La leyenda da la pendiente ajustada en los rangos 1 a 1.000.
- **Resultado:** las curvas casi se superponen. Las pendientes son −1,06, −1,08 y −1,03, y las 10 primeras palabras suman entre 35,6 % y 36,4 % en los tres periodos. La diferencia de MTLD no está en la forma general de la distribución, sino en unas pocas palabras (figura 17).
- **Limitaciones:** la pendiente depende del rango que se ajusta. La cola (rangos altos) refleja sobre todo el tamaño de cada periodo.

### 17. Contribución de cada palabra a la diferencia de MTLD (`17_mtld_sin_cada_palabra`)

- **Exploratoria (D35):** el ejercicio se hizo después de ver los resultados. Las variantes definidas de antemano en D35 muestran que, en la regresión con tendencia y formato, la diferencia de nivel sigue sin «de», pero deja de ser inusual frente a los placebos. El subtítulo lo dice.

- **Pregunta:** ¿qué palabras sostienen la diferencia de MTLD entre el periodo de Soto y después?
- **Método (ejercicio de reemplazo):** se toman las 30 palabras más repetidas en los dos periodos. Para cada una, se quita de todas las minutas, se recalcula MTLD (umbral 0,72, mínimo 200 palabras) y se compara la diferencia de promedios con la original: contribución = diferencia original − diferencia sin la palabra (`textstats.mtld_word_removal`). Las minutas de transición quedan fuera.
- **Resultado (v2):** "de" cierra 5,8 de los 7,2 puntos; siguen "la" (2,1), "por" (1,8), "su" (1,0) y "del" (0,9). "en" la amplía (−2,0): se repite más en el periodo de Soto (39,1 frente a 35,9 por cada 1.000).
- **Limitaciones:**
  - Las contribuciones no se suman ni son una descomposición. MTLD no es lineal: quitar una palabra cambia dónde se cortan los segmentos, y quitar las 30 a la vez lleva MTLD a otra escala (350 y 458), así que esa fila de la tabla no se grafica.
  - Una palabra muy frecuente mueve MTLD aunque su frecuencia cambie poco ("por", "su"). Por eso la figura da también la frecuencia por cada 1.000 en cada periodo.
  - Compara promedios simples por periodo, sin controles; no reemplaza la especificación principal de D28.

## Grupo 2: estructura y estilo (D34)

### 18. Similitud minuta × minuta (`18_similitud_minutas`)

- **Pregunta:** ¿qué minutas se parecen entre sí? ¿Los bloques siguen los periodos o los formatos?
- **Qué muestra:** un mapa de calor de 129 × 129 con la similitud de coseno entre los vectores TF-IDF de palabras de cada par de minutas, en orden cronológico. Líneas blancas en los cambios de formato; barra naranja (periodo de Soto) y rayado (pandemia) arriba. Al lado, la similitud promedio dentro y entre periodos, sin la diagonal.
- **Método:** `structure.similarity_matrix` sobre `term_counts_core.csv` (tf sublineal, idf suavizado, scikit-learn).
- **Resultado:** similitud dentro de cada periodo de 0,22 antes, 0,21 en el periodo de Soto y 0,24 después. Los bloques más oscuros coinciden con los formatos (largo de 2012-2014, corto de 2019-2020).
- **Limitaciones:** TF-IDF es una bolsa de palabras e ignora el orden. La escala de color se recorta entre los percentiles 2 y 99,5 fuera de la diagonal.

### 19. Distribución de la longitud de oración (`19_longitud_oracion`)

- **Pregunta:** ¿las oraciones son más largas en un periodo, y eso viene del periodo o del formato?
- **Qué muestra:** gráficos de crestas (densidad suavizada) de palabras por oración, por periodo y por formato, con la mediana y el número de oraciones. El eje se corta en el percentil 99.
- **Resultado:** medianas de 25, 28 y 34 palabras por periodo. Por formato: 24 (largo), 28 (estándar), 27 (corto), 28 (mixto) y 34 (por elementos). La diferencia del periodo posterior coincide con el formato por elementos.
- **Limitaciones:** depende del corte de oraciones de spaCy (D22). Los elementos de una lista pueden quedar unidos en una oración larga.

### 20. Lenguaje nuevo frente a las minutas previas (`20_novedad`)

- **Pregunta:** ¿cuánto lenguaje nuevo trae cada minuta?
- **Qué muestra:** el porcentaje de bigramas de cada minuta que no aparecen en ninguna de las 8 minutas anteriores (`features.novelty_history`) y la similitud TF-IDF con la minuta anterior. Son las columnas `bigram_novelty_core_clean` y `tfidf_similarity_prev_core_clean` de `metrics_by_minute.csv` (Fase 4).
- **Resultado:** medianas de bigramas nuevos de 54 %, 55 % y 55 %; similitud con la anterior de 0,31, 0,27 y 0,29. Los movimientos más grandes caen cerca de los cambios de formato de 2019 y 2020.
- **Limitaciones:** las primeras 8 minutas no tienen valor. Un hueco en el corpus (una minuta faltante) infla la novedad de la minuta siguiente.

### 21. Frases que distinguen cada periodo (`21_frases_distintivas`)

- **Pregunta:** ¿qué frases de dos o tres palabras caracterizan cada periodo?
- **Método:** el log-odds con prior informativo de Dirichlet de la figura 5, sobre bigramas y trigramas dentro de cada oración, contados por periodo (`ngram_counts_core.csv`, solo los que aparecen al menos 5 veces en el corpus). Se ocultan al graficar las frases que empiezan o terminan en palabra funcional o tienen tokens de una letra. Las frases con un término del léxico de pandemia llevan barra rayada.
- **Resultado:** después de 2021 destacan "interés de política", "reducción de pbs", "tasa de interés", "salario mínimo", "decisión adoptada" y "directores que votaron". En el periodo de Soto, "interés de intervención", "junta destacaron" y "directores destacaron".
- **Limitaciones:** las mismas de la figura 5. Además, bigramas y trigramas se solapan ("tasa de interés" contiene "tasa de"), y como los tokens no tienen puntuación, una frase puede unir el final de una cláusula con el principio de otra.

## Grupo 3: contenido y matiz (D34)

### 22. Vocabulario que sale y que entra al terminar el periodo de Soto (`22_vocabulario_salida`)

- **Pregunta:** ¿qué palabras de las últimas minutas del periodo de Soto desaparecen después, y cuáles aparecen después sin estar en ellas?
- **Qué muestra:** las 14 palabras de contenido más frecuentes de cada lado, con apariciones y número de minutas. "Las 3 minutas" son las del periodo desde abril de 2021 (30 de abril, 28 de junio y 30 de julio, `viz.vocab_turnover.start`); "después" son las 40 minutas posteriores, incluida la de transición.
- **Resultado (v2):** 92 palabras están en esas 3 minutas y en ninguna posterior, y 88 de ellas aparecen una sola vez. 2.757 palabras aparecen después y no en esas 3 ("votaron", "alimentos", "incrementos", "empleo", "salario mínimo").
- **Limitaciones:** la base es muy desigual: 3 minutas y 1.639 palabras frente a 40 minutas y unas 35.000. Casi todo lo que "sale" es vocabulario raro, y mucho de lo que "entra" entra porque hay más texto. La figura no compara frecuencias relativas; para eso están las figuras 5 y 21.

### 23. Trayectoria de doce palabras (`23_trayectoria_palabras`)

- **Pregunta:** ¿cómo evoluciona el uso de palabras centrales de la política monetaria?
- **Qué muestra:** paneles pequeños con la frecuencia por cada 1.000 palabras del núcleo de cada minuta y su mediana móvil de 5 reuniones. Cada panel tiene su escala.
- **Palabras:** seis pedidas por el autor (inflación, incertidumbre, riesgos, crecimiento, tasa, expectativas) y seis elegidas con este criterio:
  - **demanda:** la brecha del producto y la transmisión de la política; es de las 30 palabras de contenido más frecuentes.
  - **choques:** separa la discusión de choques de oferta y externos de la de demanda.
  - **petróleo:** el choque de términos de intercambio de 2014-2016, una coyuntura fuera del periodo de Soto que sirve de contraste.
  - **fiscal:** la regla fiscal y la reforma tributaria de 2021, cerca de la salida.
  - **empleo:** el mercado laboral, que entra en la discusión con la pandemia.
  - **liquidez:** la palabra más distintiva del periodo de Soto en la figura 5. Hay que ver si es del periodo o de la pandemia.
  - Ninguna de las doce está en el léxico de pandemia. Si alguna estuviera, su panel lo diría en el título.
- **Limitaciones:** las palabras sueltas pierden contexto ("tasa" de interés, de cambio o de desempleo). Las frecuencias por minuta son ruidosas porque muchas minutas son cortas; la mediana móvil ayuda, pero cruza los cambios de formato.

### 24. Cómo se reportan las posiciones de la Junta (`24_posiciones`)

- **Pregunta:** ¿las minutas cuentan las decisiones como unánimes, por mayoría, por grupos o con el número de votos?
- **Léxico:** `lexicons/position_expressions.csv` tiene 65 expresiones en seis categorías: unanimidad ("por unanimidad", "unánime", "todos los miembros"), mayoría ("por mayoría", "la mayoría de los directores"), grupos sin número ("algunos", "varios", "otros" o "los demás" más miembros, codirectores o directores; "un grupo de"), un miembro ("un codirector", "uno de los miembros"), número de miembros ("cuatro miembros", "cinco directores") y votación ("votaron", "votó", "voto", "votos"). La columna `reviewed` está en "no" para que el autor la revise, como el léxico de pandemia.
- **Método:** conteo de cada expresión por minuta sobre los tokens del núcleo sin boilerplate, sin tildes y dentro de cada oración (`textstats.position_counts`). El hash del léxico se imprime al correr `textstats`.
- **Qué muestra:** una fila por categoría y un círculo por minuta, con área proporcional a las apariciones.
- **Resultado (preliminar):** porcentaje de minutas que usan cada tipo, antes, en el periodo de Soto y después:
  - Unanimidad: 34 %, 70 % y 49 % (v2; con la v1, 34 %, 67 % y 49 %).
  - Votación: 26 %, 15 % y 82 % (v2; con la v1, 26 %, 4 % y 82 %).
  - Número de miembros: 18 %, 7 % y 69 %.
  - Desde 2021 las minutas reportan cuántos directores votaron por cada opción; en el formato corto de 2019-2020 casi no lo hacen.
  - **El 4 % de la v1 (D36, D39):** esta figura cuenta el núcleo. Con la v1, en 4 de las 5 minutas del periodo de Soto que dan el conteo (2020-12-18, 2021-01-29, 2021-04-30 y 2021-07-30), la oración del voto quedaba fuera del núcleo y la votación aparecía en el 4 % de las minutas. Con la v2, que incluye esa oración, es 15 %. Sobre el texto completo es 19 % (figura 29).
  - **El recuento también refleja la plantilla:** expresiones como "algunos miembros" o "la mayoría" dependen de cómo cada formato reporta el voto, y no solo del matiz del debate. El subtítulo lo dice.
- **Limitaciones:**
  - El léxico no está revisado.
  - "por unanimidad" aparece también en frases marcadas como boilerplate (22 veces), que aquí no se cuentan.
  - Los números en cifras no están en los tokens, así que "4 miembros" no cuenta. "voto" también aparece fuera del contexto de las votaciones.

### 25. Cuánta base hay detrás de cada comparación (`25_base_comparaciones`)

- **Pregunta:** ¿cuántas minutas y palabras sostienen cada periodo y cada formato?
- **Qué muestra:** barras con el número de minutas y de palabras del núcleo por combinación de periodo y formato, con las 2 minutas de transición aparte.
- **Resultado:** el periodo de Soto tiene 27 minutas repartidas en cuatro formatos: 6, 11, 7 y 3 minutas, con entre 1.639 y 3.846 palabras cada uno (v2). El periodo posterior tiene 39 minutas de un solo formato y 34.686 palabras.
- **Limitaciones:** cuenta palabras del núcleo sin boilerplate; MTLD y MATTR dejan fuera además las minutas cortas (D23).

### 29. ¿Dice la minuta cuántos directores votaron por cada opción? (`29_conteo_votos`)

- **Pregunta:** por minuta, ¿el texto dice cuántos directores votaron por cada opción?
- **Criterio de detección:** `lexicons/vote_count_patterns.csv`, con columna `reviewed` en "no" para tu revisión. Una minuta cuenta como "sí" si alguna oración, fuera de la lista de asistentes, cumple uno de estos cuatro patrones:
  1. **Número de miembros y voto:** un número (en cifra o en palabra, de uno a siete) seguido de "miembros", "directores" o "codirectores", en una oración que también habla de votar, de estar a favor, de respaldar o de preferir. Por ejemplo, "cinco directores votaron", "cuatro de los miembros de la Junta votaron", "un director votó".
  2. **"Los N restantes"** en una oración de votación.
  3. **Un marcador:** "votación 4-3".
  4. **"N votos".**
- **Cómo se aplica:**
  - El texto se pasa a minúsculas y sin tildes. Se lee la oración completa y no los tokens, porque los tokens no guardan las cifras ("los 3 restantes").
  - "Por unanimidad" y "la mayoría" sin número no cuentan como conteo.
  - Aparte, se marca si la minuta menciona unanimidad.
- **Qué muestra:** una marca por minuta, en tres filas: sí; no y la decisión fue unánime; no y sin mención de unanimidad. Llevan los formatos y el periodo de Soto marcados. Es la única figura sobre el texto completo y no sobre el núcleo, y su pie lo dice.
- **Resultado:** minutas con el conteo, sin las de transición: 14 de 61 antes (23 %), 5 de 27 en el periodo de Soto (19 %) y 31 de 39 después (79 %). Sin conteo hay 24, 19 y 7 minutas unánimes, y 23, 3 y 1 sin conteo ni unanimidad.
- **Verificación a mano (D36):** muestra de 10 minutas con semilla 42, estratificada por periodo y por resultado de la detección. Se leyeron todas las oraciones sobre la decisión y el voto. La detección acierta en las 10:

  | Minuta | Periodo | Detección | Lectura |
  |---|---|---|---|
  | `minutas-reunion-junta-directiva-del-banco-republica-del-18-diciembre-2020` | Soto | sí | correcta: cinco contra dos |
  | `minutas-reunion-junta-directiva-del-banco-republica-septiembre-25-2020` | Soto | sí | correcta: votación 4-3 |
  | `minutas-reunion-junta-directiva-del-banco-republica-abril-30-2020` | Soto | no | correcta: decisión unánime |
  | `minutas-12-2018` | Soto | no | correcta: decisión unánime |
  | `minutas-banrep-junio-2026` | después | sí | correcta: cuatro, dos y uno |
  | `minutas-banrep-enero-2025` | después | sí | correcta: cinco, uno y uno |
  | `minutas-banrep-30-06-2023` | después | no | correcta: decisión unánime |
  | `minutas-banrep-enero-2026` | después | no | correcta, pero en el límite: nombra "el grupo mayoritario", "los directores que votaron" y "el miembro que votó", sin el número de cada grupo |
  | `minutas-10-2017` | antes | sí | correcta: cinco contra dos |
  | `minutas-julio-2012` | antes | no | correcta: "por mayoría" y "otros miembros", sin número |

- **¿El 82 % y el 4 % de la figura 24 son un artefacto?**
  - **El 82 % no:** con el criterio de esta figura sale 79 %.
  - **El 4 % sí, en parte:** salía de contar solo el núcleo v1, que dejaba fuera la oración del voto en varias minutas de 2020 y 2021. Con el núcleo v2 (D39) es 15 %, y con el texto completo, 19 %.
  - **Lo que no es artefacto:** el periodo de Soto da el conteo pocas veces porque casi todas sus decisiones fueron unánimes (19 de 27). Cuando la decisión no fue unánime, 5 de 8 minutas del periodo dan el conteo.
- **Limitaciones:**
  - El criterio no está revisado.
  - Un conteo parcial, como "el miembro que votó", no cuenta.
  - La mención de unanimidad puede referirse a algo distinto de la decisión de tasa.
  - El hallazgo de que la oración del voto quedó fuera del núcleo en 2020 y 2021 es un punto para la revisión de los núcleos (`docs/revision_nucleos_resultado.md`).

## Grupo 4: modelos de lenguaje (D37)

Las tablas salen de `banrep-minutas nlp-tables`, que corre en un entorno aparte con PyTorch y el modelo de spaCy en español (D37). Las figuras leen esas tablas y no necesitan PyTorch. Son exploratorias: no entran en ninguna estimación.

### 26. Mapa de los párrafos según su contenido (`26_umap_parrafos`)

- **Pregunta:** ¿los párrafos del periodo de Soto hablan de cosas distintas a los de antes y después?
- **Método:**
  - Cada párrafo del núcleo sin frases fijas (785, con al menos 15 tokens) se representa con el promedio de los embeddings de sus oraciones (`paraphrase-multilingual-mpnet-base-v2`).
  - UMAP lo lleva a 2 dimensiones con 15 vecinos, distancia coseno y semilla fija.
  - Tres paneles con el mismo mapa: en cada uno se resalta un periodo.
- **Qué muestra:** los párrafos del periodo de Soto se reparten por casi todo el mapa. Los posteriores se concentran en una zona, coherente con la plantilla de 2021.
- **Limitaciones:**
  - Los ejes de UMAP no tienen unidades. Las distancias grandes no se interpretan.
  - El mapa cambia con la semilla y con el modelo.

### 27. De qué hablan los párrafos de cada año (`27_topicos_bertopic`)

- **Pregunta:** ¿qué temas pesan más cada año?
- **Método:**
  - BERTopic sobre los mismos vectores: UMAP de 5 dimensiones, k-means con 10 grupos, semilla fija y c-TF-IDF con `reduce_frequent_words`, sin palabras funcionales.
  - Mapa de calor del porcentaje de los párrafos de cada año en cada tópico. Cada tópico se nombra por sus tres palabras más características.
- **Qué muestra:**
  - En los años del periodo de Soto (2018-2021) pesan algo más los tópicos de crecimiento e inversión y de inflación básica.
  - Después pesan más los de inflación y precios y los de "decisiones futuras", una frase de la plantilla de 2021.
- **Limitaciones:**
  - El número de tópicos se fijó después de ver una primera corrida con HDBSCAN, que juntaba el 83 % de los párrafos en un solo tópico (D37).
  - **Sensibilidad a k (D37, recalculada sobre la v2):** con k = 6, 10 y 15, el índice de Rand ajustado frente a k = 10 es 0,69 y 0,66.
    - **Estables:** inflación básica, párrafos de la decisión, la plantilla "decisiones futuras" e "incremento, inflación, precios".
    - **Con k = 6**, los tópicos de crecimiento se juntan.
    - **Con k = 15** aparece un tópico de "incertidumbre, riesgo, pandemia" que pesa más en el periodo de Soto (14,5 %) que antes (4,3 %) y algo más que después (11,7 %).
    - El subtítulo marca la figura como exploratoria. La tabla completa está en `outputs/tables/topics_k_sensitivity.csv`.
  - 2026 tiene pocas minutas.
  - Algunos tópicos reflejan frases de la plantilla y no temas.

### 28. Categorías gramaticales de las minutas (`28_gramatica_spacy`)

- **Pregunta:** ¿cambia la gramática de las minutas entre periodos?
- **Método:** porcentaje de las palabras del núcleo en cada categoría gramatical (spaCy `es_core_news_md`, sin puntuación), por minuta y luego promedio por periodo, sin las minutas de transición.
- **Qué muestra:** cambios de uno o dos puntos. En el periodo de Soto hay algo menos de preposiciones (19,9 % frente a 21,0 % antes y 21,1 % después) y algo más de adjetivos. Va en la misma dirección que la menor frecuencia de «de» (D35).
- **Limitaciones:**
  - Las etiquetas de spaCy tienen errores, sobre todo en listas y cifras.
  - "Números" incluye cifras.
  - Las diferencias son pequeñas frente a la variación entre minutas.

## Línea de tiempo (D40)

### 30. El periodo de Soto, la pandemia y los formatos (`30_linea_de_tiempo`)

- **Pregunta:** ¿dónde cae el periodo de Carolina Soto en la Junta frente a la pandemia, a los cambios de formato y a los otros cambios de la Junta en 2021, y cuántas minutas hay en cada tramo?
- **Qué muestra:** arriba, toda la muestra en cuatro filas: los tres periodos (61, 27 y 39 minutas), la ventana de la pandemia (15 minutas del periodo de Soto y 5 posteriores), los cinco formatos con sus minutas y una marca por minuta, hueca dentro de la pandemia. Abajo, un acercamiento a 2020-2021 con los cambios de la Junta de 2021 que tienen `verified: true` en `config.yaml` (D30): Leonardo Villar entra como gerente; salen Maiguashca y Hernández y entran Villamizar y Taboada; entra Jaramillo; sale Carrasquilla del Ministerio de Hacienda y entra Restrepo; sale Soto; Carrasquilla entra como codirector.
- **Qué no muestra:** las fechas sin verificar de 2021 (la salida de Echavarría como gerente y la de Galindo como codirector) no se dibujan.
- **Limitaciones:** los conteos dejan fuera las 2 minutas de transición, como todas las comparaciones. Es la primera figura del notebook porque es la referencia de las demás: la salida de Soto coincide con el formato nuevo, tres codirectores nuevos y un ministro de Hacienda nuevo.

## Tanda B: los resultados de la Fase 5

Las tres figuras usan el núcleo v2 (D39). La 7 calcula sus promedios con `data/processed/` y la copia v1 en `data/processed/core_v1/`; la 8 y la 9 dibujan las tablas de `outputs/tables/` que escribe `banrep-minutas rebuild`. El código está en `src/banrep_minutas/viz/results.py`.

### 7. Variedad léxica promedio en cada periodo (`07_promedios_periodo`)

- **Pregunta:** ¿cuánto difieren los promedios de MTLD, MATTR y TTR entre antes de Soto, el periodo de Soto y después, y con cuánta incertidumbre?
- **Qué muestra:** un panel por métrica, con el promedio por minuta de cada periodo y un intervalo del 95 % por remuestreo de minutas (2.000 réplicas, semilla `random_seed`). Un rombo gris marca el mismo promedio con el núcleo v1. El TTR por bloque se promedia primero dentro de cada minuta.
- **Resultado (v2):** MTLD 56,4, 65,9 y 58,7; MATTR 0,653, 0,675 y 0,658; TTR por bloque 0,651, 0,667 y 0,659. La v1 casi coincide.
- **Limitaciones:** son promedios simples. No ajustan por longitud ni por formato, que cambian entre periodos, y la pandemia no se separa. Las minutas de transición quedan fuera. Los intervalos tratan las minutas como independientes.

### 8. Estudio de eventos alrededor de la entrada y la salida (`08_event_study`)

- **Pregunta:** ¿el cambio aparece en el corte o venía de antes?
- **Qué muestra:** tres métricas por dos cortes. Cada punto es la diferencia de la reunión k (de −8 a 8) frente a la previa al corte (k = −1, fija en 0), con controles de longitud y de formato e intervalos HAC del 95 % (`outputs/tables/event_study.csv`). Los extremos agrupan todas las minutas más lejanas. El color sigue al periodo de cada reunión; los puntos tenues son minutas en otro formato que la de referencia y los huecos caen en la pandemia.
- **Resultado:** en la entrada, los coeficientes posteriores no se separan de los previos. En la salida, casi todos los coeficientes quedan por debajo de la reunión de referencia, antes y después del corte, con intervalos que tocan el cero: la de julio de 2021 (k = −1) es la minuta de MTLD más alto alrededor de la salida (`docs/resumen_resultados.md`).
- **Limitaciones:** cada coeficiente descansa en una o pocas minutas. En la salida, las reuniones previas están en otro formato que la de referencia, salvo k = −3 y k = −2 (las tres minutas del formato nuevo dentro del periodo son k = −3 a −1). Se lee la forma, no cada punto.

### 9. Placebos: qué tan inusual es el cambio en cada corte (`09_placebo`)

- **Pregunta:** ¿el cambio de nivel en la entrada o en la salida es más grande que el que aparece en cortes cualquiera de la serie?
- **Qué muestra:** tres métricas por dos cortes. El histograma gris es el cambio de nivel local (8 minutas antes frente a 8 después, con tendencia, longitud y formato) en 500 fechas de corte al azar; las marcas oscuras, los otros cambios de la Junta con fecha verificada (placebo b'); la línea naranja, el corte real con su percentil frente a las fechas al azar (`placebo_draws.csv` y `placebo_summary.csv`).
- **Resultado:** la salida queda en el percentil 3,2 con MTLD, 32,2 con MATTR y 14,8 con TTR por bloque; la entrada, en el 16,8, el 89,8 y el 88,6. Solo la salida con MTLD cumple la regla de respaldo de D28.
- **Limitaciones:** un percentil extremo dice que el cambio es poco común en la serie, no qué lo produjo. Los cortes al azar se solapan entre sí y las distribuciones no son independientes. El placebo b' tiene 11 cortes, así que su p mínimo es 0,083.

## Tanda C: modelos preentrenados (extra `nlp`) — pendiente

10. Embeddings de oraciones con un modelo multilingüe, validado con una prueba pequeña (oraciones parecidas deben quedar más cerca); dispersión semántica por minuta y mapa 2D (UMAP) de párrafos por periodo.
11. Tópicos con BERTopic y su evolución (área apilada).
12. Opcional: tono en cero disparos, solo si se valida con unas 50 oraciones etiquetadas a mano.

Solo extracción de características con modelos preentrenados: con unas 130 minutas y 7.000 oraciones no hay datos para entrenar ni afinar una red sin sobreajustar, y un modelo afinado sobre este corpus no sería comparable con la literatura.
