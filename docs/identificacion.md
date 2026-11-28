# Identificación: minutas por régimen de tratamiento y de formato

Generado por `banrep-minutas analyze` (D25). No se edita a mano.

- Régimen de tratamiento (`analysis.label_regimes`): asistencia donde la minuta la lista y fechas donde no (`treatment_basis`). Entrada de Carolina Soto: 2018-07-26; salida: 2021-08-27.
- **transición**: la primera reunión en o después de cada fecha. Se marca y queda fuera de la muestra base; no se borra.
- Régimen de formato: D21.

## Minutas por régimen

| régimen | `elements_2021` | `long_2012` | `mixed_2020` | `short_2019` | `standard_2014` | total |
|---|---|---|---|---|---|---|
| pre | 0 | 19 | 0 | 0 | 42 | 61 |
| Soto | 3 | 0 | 7 | 11 | 6 | 27 |
| transición | 1 | 0 | 0 | 0 | 1 | 2 |
| post | 39 | 0 | 0 | 0 | 0 | 39 |
| total | 43 | 19 | 7 | 11 | 49 | 129 |

Reuniones de transición: 2018-07-27 (`standard_2014`, Soto); 2021-09-30 (`elements_2021`, post).

## ¿Hay minutas de ambos lados del cambio de régimen dentro de un mismo formato?

Muestra base (sin transiciones). Solo donde hay minutas de los dos lados, el efecto se puede separar del formato comparando dentro del formato.

| Comparación | Formato | Lado A | Lado B | Ambos lados |
|---|---|---|---|---|
| entrada (antes vs. Soto) | `elements_2021` | pre: 0 | Soto: 3 | no |
| entrada (antes vs. Soto) | `long_2012` | pre: 19 | Soto: 0 | no |
| entrada (antes vs. Soto) | `mixed_2020` | pre: 0 | Soto: 7 | no |
| entrada (antes vs. Soto) | `short_2019` | pre: 0 | Soto: 11 | no |
| entrada (antes vs. Soto) | `standard_2014` | pre: 42 | Soto: 6 | **sí** |
| salida (Soto vs. post) | `elements_2021` | Soto: 3 | post: 39 | **sí** |
| salida (Soto vs. post) | `mixed_2020` | Soto: 7 | post: 0 | no |
| salida (Soto vs. post) | `short_2019` | Soto: 11 | post: 0 | no |
| salida (Soto vs. post) | `standard_2014` | Soto: 6 | post: 0 | no |

## Lectura

- **Entrada:** la única comparación dentro de un formato es `standard_2014`: las minutas de antes contra las primeras minutas de Soto (de agosto de 2018 a mayo de 2019).
- **Salida:** la única comparación dentro de un formato es `elements_2021`: las minutas de Soto de abril a julio de 2021 contra las de después.
- `short_2019` y `mixed_2020` solo tienen minutas de Soto, y `long_2012` solo de antes. Con efectos fijos de formato, esas minutas no informan el salto de nivel: lo absorbe su efecto fijo. Sí informan la tendencia dentro del régimen.
- Por eso la especificación base con efectos fijos de formato se apoya, para los saltos de nivel, en las pocas minutas de Soto de `standard_2014` y `elements_2021`.
