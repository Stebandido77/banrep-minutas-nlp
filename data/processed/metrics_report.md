# Métricas por minuta (Fase 4)

Archivo generado por `banrep-minutas features`. No se edita a mano. Decisiones: `docs/decisiones.md` D23 y D24. Definiciones: `docs/metodologia.md`.

- 129 minutas (una por reunión).
- Cada métrica tiene cuatro columnas: `_core_clean` y `_core_all` son del **núcleo comparable** (discusión y decisión), sin y con boilerplate; `_full_clean` y `_full_all` son de la **minuta completa** sin la lista de asistentes, sin y con boilerplate. El detalle por columna está en `metrics_columns.csv`.
- MATTR es NaN con menos de 100 tokens y MTLD con menos de 200; la columna `*_short_*` lo marca. No se imputa. Detalle en `docs/nucleos_cortos.md`.

## Versión de los léxicos

Hay que congelar estos léxicos antes de la Fase 5. Si un hash cambia, las métricas de léxico de corridas anteriores dejan de ser comparables.

- `technical`: `b215ff476d9f7ddb2355a37fa7e64a0cd720bbc672ccf7e700383578a5581183`
- `hedging`: `e423c37b344be5b16558df508bb6bc81905128846d1b52e67c33d1b3ea296d30`
- `adversatives`: `5970b3f0c2db292262a330b8d4bd812086af9de9711a6093d3b0e1b9d7530957`

## Textos cortos en el núcleo, por régimen de formato

| format_regime | variant | n_minutes | below_100 | below_200 |
|---|---|---|---|---|
| elements_2021 | core_clean | 43 | 0 | 0 |
| elements_2021 | core_all | 43 | 0 | 0 |
| long_2012 | core_clean | 19 | 0 | 0 |
| long_2012 | core_all | 19 | 0 | 0 |
| mixed_2020 | core_clean | 7 | 1 | 2 |
| mixed_2020 | core_all | 7 | 1 | 2 |
| short_2019 | core_clean | 11 | 0 | 1 |
| short_2019 | core_all | 11 | 0 | 1 |
| standard_2014 | core_clean | 49 | 0 | 2 |
| standard_2014 | core_all | 49 | 0 | 1 |

## Densidad técnica según el léxico

Promedios por periodo. `same_as_full_lexicon` dice si los signos de las dos diferencias y el orden de los periodos coinciden con los del léxico completo.

| lexicon | variant | mean_pre | mean_focal | mean_post | order | same_as_full_lexicon |
|---|---|---|---|---|---|---|
| full_lexicon | core_clean | 3.68 | 2.94 | 2.82 | pre > focal > post | sí |
| manual_only | core_clean | 0.64 | 0.53 | 0.55 | pre > post > focal | no |
| corpus_only | core_clean | 3.13 | 2.57 | 2.33 | pre > focal > post | sí |
| full_lexicon | core_all | 3.64 | 2.99 | 2.82 | pre > focal > post | sí |
| manual_only | core_all | 0.69 | 0.63 | 0.55 | pre > focal > post | sí |
| corpus_only | core_all | 3.04 | 2.50 | 2.33 | pre > focal > post | sí |
| full_lexicon | full_clean | 2.81 | 2.99 | 3.10 | post > focal > pre | sí |
| manual_only | full_clean | 0.37 | 0.54 | 0.50 | focal > post > pre | no |
| corpus_only | full_clean | 2.51 | 2.62 | 2.67 | post > focal > pre | sí |
| full_lexicon | full_all | 2.74 | 2.96 | 3.07 | post > focal > pre | sí |
| manual_only | full_all | 0.38 | 0.59 | 0.50 | focal > post > pre | no |
| corpus_only | full_all | 2.43 | 2.53 | 2.65 | post > focal > pre | sí |

## Con y sin boilerplate

¿Cambian los signos de las diferencias entre periodos o su orden al quitar el boilerplate?

| metric | scope | order_clean | order_all | same_signs_and_order |
|---|---|---|---|---|
| mattr | core | focal > post > pre | focal > post > pre | sí |
| mtld | core | focal > post > pre | focal > post > pre | sí |
| mean_sentence_length | core | post > focal > pre | post > focal > pre | sí |
| fernandez_huerta | core | pre > focal > post | pre > focal > post | sí |
| numeric_density | core | pre > post > focal | pre > post > focal | sí |
| technical_density | core | pre > focal > post | pre > focal > post | sí |
| technical_manual_density | core | pre > post > focal | pre > focal > post | no |
| technical_corpus_density | core | pre > focal > post | pre > focal > post | sí |
| hedging_density | core | focal > pre > post | focal > pre > post | sí |
| adversative_density | core | focal > pre > post | focal > pre > post | sí |
| technical_types | core | post > pre > focal | post > pre > focal | sí |
| subordination | core | post > focal > pre | post > focal > pre | sí |
| bigram_novelty | core | post > focal > pre | post > focal > pre | sí |
| tfidf_similarity_prev | core | focal > pre > post | focal > pre > post | sí |
| mattr | full | focal > post > pre | focal > post > pre | sí |
| mtld | full | focal > pre > post | focal > post > pre | no |
| mean_sentence_length | full | post > focal > pre | post > focal > pre | sí |
| fernandez_huerta | full | pre > focal > post | pre > focal > post | sí |
| numeric_density | full | pre > post > focal | pre > post > focal | sí |
| technical_density | full | post > focal > pre | post > focal > pre | sí |
| technical_manual_density | full | focal > post > pre | focal > post > pre | sí |
| technical_corpus_density | full | post > focal > pre | post > focal > pre | sí |
| hedging_density | full | pre > focal > post | pre > focal > post | sí |
| adversative_density | full | pre > focal > post | pre > focal > post | sí |
| technical_types | full | pre > post > focal | pre > post > focal | sí |
| subordination | full | post > focal > pre | post > focal > pre | sí |
| bigram_novelty | full | post > focal > pre | post > focal > pre | sí |
| tfidf_similarity_prev | full | pre > focal > post | pre > focal > post | sí |

## Correlación con `n_tokens`

Cada métrica contra el número de tokens de su misma versión del texto.

| metric | variant | n | pearson_n_tokens | spearman_n_tokens |
|---|---|---|---|---|
| mattr | core_clean | 128 | 0.13 | 0.10 |
| mtld | core_clean | 124 | 0.18 | 0.22 |
| mean_sentence_length | core_clean | 129 | 0.32 | 0.33 |
| fernandez_huerta | core_clean | 129 | -0.30 | -0.28 |
| numeric_density | core_clean | 129 | 0.05 | 0.02 |
| technical_density | core_clean | 129 | -0.18 | -0.09 |
| technical_manual_density | core_clean | 129 | -0.04 | -0.03 |
| technical_corpus_density | core_clean | 129 | -0.20 | -0.11 |
| hedging_density | core_clean | 129 | -0.02 | 0.02 |
| adversative_density | core_clean | 129 | -0.04 | 0.00 |
| technical_types | core_clean | 129 | 0.82 | 0.82 |
| subordination | core_clean | 129 | 0.34 | 0.33 |
| bigram_novelty | core_clean | 121 | 0.11 | 0.09 |
| tfidf_similarity_prev | core_clean | 128 | 0.06 | 0.23 |
| mattr | core_all | 128 | 0.14 | 0.11 |
| mtld | core_all | 125 | 0.26 | 0.30 |
| mean_sentence_length | core_all | 129 | 0.33 | 0.33 |
| fernandez_huerta | core_all | 129 | -0.32 | -0.30 |
| numeric_density | core_all | 129 | -0.01 | -0.04 |
| technical_density | core_all | 129 | -0.21 | -0.15 |
| technical_manual_density | core_all | 129 | -0.21 | -0.22 |
| technical_corpus_density | core_all | 129 | -0.18 | -0.09 |
| hedging_density | core_all | 129 | 0.02 | 0.05 |
| adversative_density | core_all | 129 | -0.02 | 0.02 |
| technical_types | core_all | 129 | 0.81 | 0.81 |
| subordination | core_all | 129 | 0.32 | 0.32 |
| bigram_novelty | core_all | 121 | 0.11 | 0.11 |
| tfidf_similarity_prev | core_all | 128 | 0.11 | 0.24 |
| mattr | full_clean | 129 | -0.17 | -0.14 |
| mtld | full_clean | 129 | -0.08 | -0.08 |
| mean_sentence_length | full_clean | 129 | -0.16 | 0.03 |
| fernandez_huerta | full_clean | 129 | 0.35 | 0.25 |
| numeric_density | full_clean | 129 | 0.48 | 0.34 |
| technical_density | full_clean | 129 | -0.45 | -0.27 |
| technical_manual_density | full_clean | 129 | -0.44 | -0.35 |
| technical_corpus_density | full_clean | 129 | -0.37 | -0.24 |
| hedging_density | full_clean | 129 | 0.11 | 0.12 |
| adversative_density | full_clean | 129 | 0.11 | 0.02 |
| technical_types | full_clean | 129 | 0.59 | 0.73 |
| subordination | full_clean | 129 | -0.30 | -0.15 |
| bigram_novelty | full_clean | 121 | -0.30 | -0.20 |
| tfidf_similarity_prev | full_clean | 128 | 0.44 | 0.31 |
| mattr | full_all | 129 | -0.15 | -0.11 |
| mtld | full_all | 129 | -0.01 | 0.04 |
| mean_sentence_length | full_all | 129 | -0.17 | 0.01 |
| fernandez_huerta | full_all | 129 | 0.40 | 0.34 |
| numeric_density | full_all | 129 | 0.46 | 0.34 |
| technical_density | full_all | 129 | -0.46 | -0.28 |
| technical_manual_density | full_all | 129 | -0.48 | -0.40 |
| technical_corpus_density | full_all | 129 | -0.36 | -0.22 |
| hedging_density | full_all | 129 | 0.18 | 0.23 |
| adversative_density | full_all | 129 | 0.16 | 0.08 |
| technical_types | full_all | 129 | 0.58 | 0.72 |
| subordination | full_all | 129 | -0.29 | -0.16 |
| bigram_novelty | full_all | 121 | -0.29 | -0.21 |
| tfidf_similarity_prev | full_all | 128 | 0.43 | 0.33 |
