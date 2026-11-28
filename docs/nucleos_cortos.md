# Núcleos cortos: MATTR y MTLD en NaN

Generado por `banrep-minutas features` (D23, D24). No se edita a mano.

- MATTR queda en NaN si el texto tiene menos de 100 tokens; MTLD, si tiene menos de 200. Se marca con `mattr_short_*` y `mtld_short_*` en `data/processed/metrics_by_minute.csv`. No se imputa.
- `core_clean`: núcleo sin boilerplate (especificación base). `core_all`: núcleo con boilerplate.
- La minuta completa no tiene ningún caso bajo 200 tokens.

## Por régimen de formato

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

## Por régimen de tratamiento

| regime | variant | n_minutes | below_100 | below_200 |
|---|---|---|---|---|
| focal | core_clean | 28 | 1 | 3 |
| focal | core_all | 28 | 1 | 3 |
| post | core_clean | 40 | 0 | 0 |
| post | core_all | 40 | 0 | 0 |
| pre | core_clean | 61 | 0 | 2 |
| pre | core_all | 61 | 0 | 1 |

## Minutas afectadas

| meeting_date | minute_id | format_regime | regime | n_tokens_core_clean | n_tokens_core_all |
|---|---|---|---|---|---|
| 2014-10-30 | minutas-10-2014 | standard_2014 | pre | 148 | 162 |
| 2015-01-30 | minutas-01-2015 | standard_2014 | pre | 199 | 213 |
| 2020-04-30 | minutas-reunion-junta-directiva-del-banco-republica-abril-30-2020 | short_2019 | focal | 180 | 180 |
| 2020-08-31 | minutas-reunion-junta-directiva-del-banco-republica-agosto-31-2020 | mixed_2020 | focal | 77 | 77 |
| 2020-09-25 | minutas-reunion-junta-directiva-del-banco-republica-septiembre-25-2020 | mixed_2020 | focal | 194 | 194 |
