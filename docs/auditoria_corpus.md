# Auditoría del corpus de Wayback (antes de la Fase 2)

Fecha: 2026-11-12. Sin red: no se descargó nada. Fuentes: `data/raw/manifest.jsonl` (129 registros), `data/raw/wayback_report.json` (135 entradas, generado el 2026-11-12), `data/raw/wayback_index.json` y los 129 HTML de `data/raw/html/`. Las cifras se reproducen con `banrep-minutas audit` y `banrep-minutas parse` (D17, D18).

## Resumen

| Concepto | Valor |
|---|---|
| URL de minuta en el reporte | 135 |
| Con copia válida descargada | 129 |
| Sin copia válida | 4 |
| Alias omitidos (mismo slug en dos rutas, 2026) | 2 |
| Reuniones únicas en el corpus | 128 (129 menos el duplicado de diciembre de 2014) |
| Copias con desfase mayor a 365 días (`provenance_risk: true`) | 33 |
| Minutas sin fecha de referencia en el reporte | 19, todas resueltas por el parser |
| Minutas con lista de asistentes | 75 (de mayo de 2012 a mayo de 2020) |

**Límite del índice.** `wayback_index.json` sigue siendo el índice sembrado en la exploración del 2026-11-05: **una sola copia por URL** (la más vieja, `collapse=urlkey`). Por eso todas las entradas del reporte tienen `n_captures: 1`, y una URL cuya única copia falla no tuvo una segunda opción. `--refresh-index` no se ha completado nunca: la primera corrida se detuvo por un 503 de archive.org (D16).

## 1. URL sin copia válida y posible duplicado

| URL | Única copia en el índice | Motivo del rechazo | Lectura |
|---|---|---|---|
| `/es/noticias/junta-directiva/minutas-abril-2013` | 2024-08-17 | `http_404` | El archivo guardó un 404 del sitio migrado. Puede haber otra copia con 200 que el índice sembrado no trae. |
| `/es/minutas-02-2014` | 2024-08-17 | `http_404` | Igual que la anterior: 404 en 2024. Las demás minutas de 2014 tienen copias de 2019 a 2021 o de agosto de 2024. |
| `/es/minutas-reunion-junta-directiva-banco-republica-29-abril-2022` | 2022-06-28 | `no_minute_body` (0 caracteres) | La única copia es de la URL con `?ajax_form=1`: la respuesta de un formulario de Drupal, no la página. |
| `/es/noticias/minutas-banrep-julio-2025` | 2025-08-06 | `not_a_minute_page` (cuerpo de 10.492 caracteres) | La copia **sí tenía cuerpo**; se rechazó porque el título no contenía "minuta". Es probable que sea un falso negativo del filtro de título (desde 2023 el `<h1>` es un titular del tipo "Minutas BanRep: la Junta…", y esta copia pudo traer otro). Las copias rechazadas no se guardan, así que no se puede comprobar sin red. **Resuelto (2026-11-12, D20):** el `<h1>` era el titular "La Junta Directiva del Banco de la República decidió por mayoría mantener inalterada la tasa…", sin "minuta". La copia se recuperó y es la reunión del 31 de julio de 2025. |

**Posible duplicado (misma fecha de reunión, 2014-12-19):**

| URL | Copia | Desfase |
|---|---|---|
| `/es/minutas-12-2014` | 2015-03-21 | 92 días |
| `/es/noticias/junta-directiva/minutas-diciembre-2014` | 2024-08-17 | 3.529 días |

Son la misma minuta en dos rutas: la del sitio Drupal 7 y la del sitio migrado en 2024. Se comparó el texto del cuerpo palabra por palabra: 1.373 y 1.374 palabras, con una sola diferencia, la firma ("Bogotá DC" frente a "Bogotá, D. C."). **Decisión:** la Fase 2 conserva `minutas-12-2014` (la copia más cercana a la reunión, como pide D16) y marca la otra con `duplicate_of` en `minutes_meta.parquet`. Esta pareja es también la única evidencia directa sobre la migración de 2024: el texto de 2014 no cambió en nueve años de distancia entre copias.

## 2. Copias con desfase mayor a 365 días

Desfase = fecha de la copia − fecha de referencia. La fecha de referencia es la de publicación de la página, salvo que falte o sea una republicación de la migración (más de 120 días después de la reunión); entonces es la fecha de reunión (D16). En los 33 casos se usó la fecha de reunión: las páginas de 2012-2018 no traen fecha de publicación, y las de 2012-2013 traen "16 de agosto de 2024" (la migración). Las 33 quedaron marcadas en el manifest con `provenance_risk: true`, junto con `snapshot_lag_days`, `lag_reference_date` y `lag_reference_basis`. Los 96 registros restantes de Wayback quedaron con `provenance_risk: false`.

| Slug | Fecha de la copia | Fecha de referencia | Desfase (días) |
|---|---|---|---|
| minutas-mayo-2012 | 2024-08-17 | 2012-05-28 | 4.464 |
| minutas-junio-2012 | 2024-08-17 | 2012-06-29 | 4.432 |
| minutas-julio-2012 | 2024-08-17 | 2012-07-27 | 4.404 |
| minutas-agosto-2012 | 2024-08-17 | 2012-08-24 | 4.376 |
| minutas-septiembre-2012 | 2024-08-17 | 2012-09-28 | 4.341 |
| minutas-octubre-2012 | 2024-08-17 | 2012-10-26 | 4.313 |
| minutas-noviembre-2012 | 2024-08-17 | 2012-11-23 | 4.285 |
| minutas-diciembre-2012 | 2024-08-18 | 2012-12-21 | 4.258 |
| minutas-enero-2013 | 2024-08-17 | 2013-01-28 | 4.219 |
| minutas-febrero-2013 | 2024-08-17 | 2013-02-22 | 4.194 |
| minutas-marzo-2013 | 2024-08-17 | 2013-03-22 | 4.166 |
| minutas-mayo-2013 | 2024-08-17 | 2013-05-31 | 4.096 |
| minutas-junio-2013 | 2024-08-17 | 2013-06-28 | 4.068 |
| minutas-julio-2013 | 2024-05-26 | 2013-07-26 | 3.957 |
| minutas-august-2013 | 2024-08-17 | 2013-08-30 | 4.005 |
| minutas-septiembre-2013 | 2024-08-17 | 2013-09-27 | 3.977 |
| minutas-octubre-2013 | 2024-08-17 | 2013-10-25 | 3.949 |
| minutas-noviembre-2013 | 2024-07-28 | 2013-11-29 | 3.894 |
| minutas-04-2014 | 2024-08-17 | 2014-04-25 | 3.767 |
| minutas-05-2014 | 2021-06-21 | 2014-05-30 | 2.579 |
| minutas-06-2014 | 2020-10-20 | 2014-06-20 | 2.314 |
| minutas-08-2014 | 2019-12-11 | 2014-08-29 | 1.930 |
| minutas-10-2014 | 2024-08-17 | 2014-10-30 | 3.579 |
| minutas-diciembre-2014 | 2024-08-17 | 2014-12-19 | 3.529 |
| minutas-03-2015 | 2018-07-08 | 2015-03-20 | 1.206 |
| minutas-04-2015 | 2018-07-08 | 2015-04-24 | 1.171 |
| minutas-05-2015 | 2019-09-21 | 2015-05-22 | 1.583 |
| minutas-06-2015 | 2018-07-11 | 2015-06-24 | 1.113 |
| minutas-07-2015 | 2019-10-17 | 2015-07-31 | 1.539 |
| minutas-10-2015 | 2018-07-08 | 2015-10-30 | 982 |
| minutas-11-2015 | 2018-07-07 | 2015-11-27 | 953 |
| minutas-12-2015 | 2018-07-05 | 2015-12-18 | 930 |
| minutas-06-2017 | 2020-10-20 | 2017-06-30 | 1.208 |

Tres grupos:

- **2012-2014 en el sitio migrado (19 copias, julio y agosto de 2024).** Son las páginas tal como quedaron tras la migración de 2024, con otro marcado (h2/h3) y sin la página original. El par de diciembre de 2014 sugiere que el texto no cambió, pero es un solo caso.
- **2014-2015 en Drupal 7 (13 copias, de 2018 a 2021).** El archivo guardó estas páginas años después, en barridos generales del sitio. El riesgo es una corrección silenciosa del texto entre la publicación y la copia.
- **2017-06 (una copia, 2020).** Caso aislado; las demás minutas de 2017 tienen copias de 14 a 49 días.

Ninguna minuta del periodo de Soto (julio de 2018 a agosto de 2021) está marcada: sus 28 copias se archivaron entre 0 y 54 días después de la fecha de referencia (el máximo es la de enero de 2020, copiada el 28 de marzo).

## 3. Minutas sin fecha de referencia (resueltas en la Fase 2)

El reporte de Wayback dejó 19 minutas sin fecha de referencia porque solo leía `<time>`. Las páginas sí traen fecha de publicación, en otro marcado: `<span class="date-display-single" content="2020-05-04…">` en 2019-2020 y texto plano ("Martes, 06 mayo 2025") en 2024-2026. El parser lee los tres formatos. Con eso las 19 tienen fecha de referencia, y ninguna supera 27 días de desfase.

| Slug | Copia | Publicación (parser) | Reunión (parser) | Regla de la fecha de reunión | Desfase (días) |
|---|---|---|---|---|---|
| …-abril-30-2020 | 2020-05-07 | 2020-05-04 | 2020-04-30 | título | 3 |
| …-junio-30-2020 | 2020-07-01 | 2020-07-01 | 2020-06-30 | título | 0 |
| …-julio-31-2020 | 2020-08-06 | 2020-08-03 | 2020-07-31 | título | 3 |
| …-agosto-31-2020 | 2020-09-01 | 2020-09-01 | 2020-08-31 | título | 0 |
| …-septiembre-25-2020 | 2020-09-30 | 2020-09-28 | 2020-09-25 | título | 2 |
| minutas-banrep-septiembre-2024 | 2024-10-03 | 2024-10-03 | 2024-09-30 | estimada | 0 |
| minutas-banrep-octubre-2024 | 2024-11-06 | 2024-11-06 | 2024-10-31 | estimada | 0 |
| minutas-banrep-diciembre-2024 | 2024-12-28 | 2024-12-26 | 2024-12-24 | estimada | 2 |
| minutas-banrep-enero-2025 | 2025-03-04 | 2025-02-05 | 2025-01-31 | estimada | 27 |
| minutas-banrep-marzo-2025 | 2025-04-03 | 2025-04-03 | 2025-03-31 | estimada | 0 |
| minutas-banrep-abril-2025 | 2025-05-06 | 2025-05-06 | 2025-04-30 | estimada | 0 |
| minutas-banrep-junio-2025 | 2025-07-03 | 2025-07-03 | 2025-06-30 | estimada | 0 |
| minutas-banrep-septiembre-2025 | 2025-10-03 | 2025-10-03 | 2025-09-30 | estimada | 0 |
| minutas-banrep-octubre-2025 | 2025-11-07 | 2025-11-06 | 2025-10-31 | estimada | 1 |
| minutas-banrep-diciembre-2025 | 2025-12-24 | 2025-12-24 | 2025-12-22 | estimada | 0 |
| minutas-banrep-enero-2026 | 2026-02-05 | 2026-02-04 | 2026-01-30 | estimada | 1 |
| minutas-banrep-marzo-2026 | 2026-04-08 | 2026-04-07 | 2026-03-31 | estimada | 1 |
| minutas-banrep-abril-2026 | 2026-05-07 | 2026-05-06 | 2026-04-30 | estimada | 1 |
| minutas-banrep-junio-2026 | 2026-07-04 | 2026-07-03 | 2026-06-30 | estimada | 1 |

**Fecha de reunión estimada.** Las 21 minutas de 2024-2026 (las 14 de esta tabla y otras 7 que sí tenían `<time>`) no dicen el día de la reunión en ninguna parte: ni en el título, ni en el texto, ni en el slug (solo el mes). Se estima como la fecha de publicación menos 2 días hábiles, dentro del mes del slug (D18). Validada con las 41 minutas de 2019-2023 que tienen ambas fechas: error absoluto medio de 1,0 días, 35 de 41 con error de ±1 día. Diciembre sale sesgado hacia tarde (por ejemplo, 2024-12-24), porque las reuniones de diciembre son a mediados de mes y la publicación cruza los festivos. Esto no toca el periodo de Soto: todas sus minutas tienen fecha explícita.

## 4. Minutas por año frente a lo esperable

"Esperable" no es constante. El propio corpus muestra tres calendarios: reuniones mensuales hasta 2017 (2016 tiene los 12 meses), ocho reuniones al año desde 2018 (enero, marzo, abril, junio, julio, septiembre, octubre y diciembre, completo en 2019, 2021, 2023 y 2024) y reuniones mensuales de marzo a diciembre de 2020 por la pandemia. Es una inferencia a partir de los meses presentes, no un calendario oficial: hay que confirmarla con el calendario de reuniones del Banco.

| Año | Únicas en el corpus | Esperable (hipótesis) | Meses que faltan frente a esa hipótesis |
|---|---|---|---|
| 2012 | 8 | 12 | enero, febrero, marzo, abril |
| 2013 | 10 | 12 | abril (404), diciembre |
| 2014 | 6 | 12 | enero, febrero (404), marzo, julio, septiembre, noviembre |
| 2015 | 11 | 12 | agosto |
| 2016 | 12 | 12 | — |
| 2017 | 11 | 11-12 | noviembre (por confirmar que hubo reunión) |
| 2018 | 7 | 8 | marzo |
| 2019 | 8 | 8 | — |
| 2020 | 11 | 11 | — |
| 2021 | 8 | 8 | — |
| 2022 | 7 | 8 | abril (solo copia `?ajax_form=1`) |
| 2023 | 8 | 8 | — |
| 2024 | 8 | 8 | — |
| 2025 | 7 | 8 | julio (copia rechazada por el título) |
| 2026 | 6 | 7 a la fecha | octubre (y diciembre, que todavía no ha ocurrido) |

**Hipótesis para los años con 7 o menos:**

- **2014 (6).** Es el año del cambio de sitio. Las minutas de 2012-2013 se migraron en 2024 a `/es/noticias/junta-directiva/`; las de 2014 quedaron repartidas entre el sitio Drupal 7 (`/es/minutas-MM-2014`) y el migrado (`minutas-diciembre-2014`). Las de enero a marzo de 2014 pudieron publicarse todavía en el sitio anterior a 2014, cuyas URL no están en los prefijos consultados (`docs/fuentes.md` registra que esos prefijos devolvieron respuestas vacías). Julio, septiembre y noviembre no están en el índice con ninguna ruta: el archivo no las copió, o las copió con otro slug.
- **2018 (7).** Falta marzo de 2018 (`minutas-03-2018`). Las otras siete minutas de 2018 se copiaron entre 7 y 11 días después de la reunión, lo que sugiere un rastreador que seguía el listado; la de marzo no está en el índice con ningún prefijo. A diferencia de 2012-2014, las URL de Drupal 7 (2014-2019) no se migraron a una ruta nueva en 2024, así que no hubo una segunda oportunidad de copia. Una consulta sin `collapse` (`--refresh-index`) no ayuda si la URL nunca se copió con estado 200; habría que guardarla a mano.
- **2022 (7).** Abril de 2022 solo existe en el índice como respuesta AJAX (`?ajax_form=1`). Con `--refresh-index` podría aparecer una copia de la URL limpia.
- **2025 (7).** Julio de 2025 tiene una copia con cuerpo que el filtro de título rechazó. Es la falta más fácil de recuperar. **Recuperada el 2026-11-12 (D20); 2025 queda con 8.**
- **2026 (6).** La minuta de octubre de 2026 se habría publicado a comienzos de noviembre, después de que se sembró el índice (2026-11-05). Diciembre todavía no ha ocurrido.
- **2012 (8, pero con 4 faltantes).** El índice empieza en mayo de 2012. Las de enero a abril pudieron migrarse con otro slug o no migrarse.

## 5. Lo que haría falta guardar a mano o reintentar (sin tocar la red todavía)

Ordenado por año. "Reintentar" significa `banrep-minutas wayback --refresh-index`, que regenera el índice con todas las copias de cada URL (D16). "A mano" significa guardar la página desde un navegador y registrarla con `banrep-minutas ingest <carpeta>` (D14).

| Año | Minuta | Acción | Por qué |
|---|---|---|---|
| 2012 | enero, febrero, marzo y abril | A mano | No están en el índice con ningún prefijo. |
| 2013 | abril | Reintentar; si no, a mano | La única copia es un 404. |
| 2013 | diciembre | A mano | No está en el índice. |
| 2014 | febrero | Reintentar; si no, a mano | La única copia es un 404. |
| 2014 | enero, marzo, julio, septiembre, noviembre | A mano | No están en el índice. Confirmar antes que hubo reunión. |
| 2015 | agosto | A mano | No está en el índice. Confirmar antes que hubo reunión. |
| 2017 | noviembre | Confirmar que hubo reunión; si la hubo, a mano | No está en el índice. |
| 2018 | marzo | A mano | No está en el índice; afecta el año de entrada de Soto. |
| 2022 | abril | Reintentar | Solo hay una copia AJAX. |
| 2025 | julio | Reintentar y revisar el filtro de título | La copia tenía cuerpo. |
| 2026 | octubre | Reintentar | Posterior al índice sembrado. |

Prioridad: marzo de 2018 y julio de 2025. La primera es la única falta dentro de la ventana de comparación de Soto (un año antes y después de su entrada). La segunda es la de recuperación más probable. Las 33 copias con `provenance_risk` no requieren acción ahora: si llega el corpus oficial (derecho de petición, D10), son las primeras que hay que comparar.

## 6. Hallazgos de la revisión manual que afectan el análisis

Al revisar una minuta real de cada época para escribir el parser (D18) aparecieron dos cambios de formato que no son ruido del scraping y que la Fase 5 tiene que tratar como confusores:

1. **La minuta se acortó a un tercio de junio de 2019 a marzo de 2021.** Desde la minuta del 21 de junio de 2019 desaparece la sección "1. Contexto macroeconómico" y queda solo la discusión y la decisión. El largo (palabras de cuerpo y lead) pasa de unas 1.300 en las tres primeras minutas de 2019 a entre 211 y 539 de junio de 2019 a diciembre de 2020, sube a 640-670 en enero y marzo de 2021 y vuelve a 900-1.200 desde abril de 2021. El cambio cae **dentro** del periodo de Soto (julio de 2018 a agosto de 2021). Cualquier métrica sensible a la longitud o a la mezcla de secciones lo va a registrar como "efecto". La columna `section` de `minutes.parquet` permite comparar solo la discusión de política entre épocas.
2. **La lista de asistentes deja de publicarse después de mayo de 2020.** De las 28 minutas del periodo de Soto (2018-07-27 a 2021-07-30), 15 traen la lista y en todas aparece "Carolina Soto Losada". Las 13 restantes (abril de 2020 y de junio de 2020 en adelante) no la traen; solo una minuta posterior (junio de 2024) trae una nota al pie sobre asistencia, sin nombre: "*Un Director estuvo ausente por razones justificadas". Por D4, el tratamiento por reunión usa la asistencia donde existe y las fechas de `config.yaml` en el resto.

Además, de 2012 a 2013 las minutas eran mucho más largas (mediana de unas 3.300 palabras frente a 1.400 en 2014-2016), con subsecciones de inflación, crecimiento, variables financieras y contexto externo.
