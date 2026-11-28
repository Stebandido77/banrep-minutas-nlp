# Fase 5, tanda 2: tablas de resultados

Generado por `banrep-minutas analyze`. Especificación: `docs/metodologia.md` §4.4-4.6; decisiones: D26. Núcleo comparable sin boilerplate salvo donde se indica. Ventana de 8 reuniones; semilla 42.

## 0. Especificación principal congelada (D28)

Regresión segmentada `base` de D25 sobre el núcleo sin boilerplate. `placebo_support` aplica la regla de D28 al salto local de la salida: «respalda» si queda en el percentil 5 o menos frente a fechas al azar y frente a cortes del periodo posterior, «en parte» si en uno de los dos, «no» si en ninguno. Todo lo demás en este archivo es robustez o exploratorio (columna `role` en cada CSV).

| metric | quantity | estimate | ci_low | ci_high | n_minutes_soto | placebo_percentile_random_dates | placebo_percentile_post_period | placebo_support |
|---|---|---|---|---|---|---|---|---|
| mtld (minuta) | cambio de nivel en la entrada (Soto − pre) | 7.654 | -2.086 | 17.394 | 24 | 16.800 | 3.800 |  |
| mtld (minuta) | durante − después en la salida (Soto − post) | 21.070 | 12.443 | 29.697 | 24 | 3.200 | 0.000 | respalda |
| mattr (minuta) | cambio de nivel en la entrada (Soto − pre) | 0.020 | 0.001 | 0.039 | 26 | 89.800 | 100.000 |  |
| mattr (minuta) | durante − después en la salida (Soto − post) | 0.037 | 0.019 | 0.054 | 26 | 32.200 | 16.200 | no |
| ttr (segmento) | cambio de nivel en la entrada (Soto − pre) | 0.001 | -0.025 | 0.027 | 26 | 88.600 | 97.600 |  |
| ttr (segmento) | durante − después en la salida (Soto − post) | 0.042 | 0.014 | 0.070 | 26 | 14.800 | 6.400 | no |

## 1. Event study: contrastes entre ventanas (robustez)

| metric | break | contrast | estimate | ci_low | ci_high |
|---|---|---|---|---|---|
| mtld (minuta) | entrada | inmediato (k=0..2) − previo (k=-3..-1) | -4.745 | -17.205 | 7.716 |
| mtld (minuta) | entrada | tardío (k=5..7) − previo (k=-3..-1) | -2.710 | -15.338 | 9.917 |
| mtld (minuta) | entrada | tardío (k=5..7) − inmediato (k=0..2) | 2.034 | -10.693 | 14.761 |
| mtld (minuta) | entrada | previo lejano (k=-7..-4) − previo (k=-3..-1) | -10.515 | -22.147 | 1.118 |
| mtld (minuta) | salida | inmediato (k=0..2) − previo (k=-3..-1) | -10.775 | -23.994 | 2.445 |
| mtld (minuta) | salida | tardío (k=5..7) − previo (k=-3..-1) | -12.518 | -25.772 | 0.736 |
| mtld (minuta) | salida | tardío (k=5..7) − inmediato (k=0..2) | -1.743 | -14.978 | 11.491 |
| mtld (minuta) | salida | previo lejano (k=-7..-4) − previo (k=-3..-1) | -14.414 | -34.918 | 6.090 |
| mattr (minuta) | entrada | inmediato (k=0..2) − previo (k=-3..-1) | 0.023 | -0.011 | 0.056 |
| mattr (minuta) | entrada | tardío (k=5..7) − previo (k=-3..-1) | 0.001 | -0.033 | 0.035 |
| mattr (minuta) | entrada | tardío (k=5..7) − inmediato (k=0..2) | -0.022 | -0.056 | 0.012 |
| mattr (minuta) | entrada | previo lejano (k=-7..-4) − previo (k=-3..-1) | -0.004 | -0.035 | 0.027 |
| mattr (minuta) | salida | inmediato (k=0..2) − previo (k=-3..-1) | -0.018 | -0.054 | 0.019 |
| mattr (minuta) | salida | tardío (k=5..7) − previo (k=-3..-1) | -0.019 | -0.055 | 0.018 |
| mattr (minuta) | salida | tardío (k=5..7) − inmediato (k=0..2) | -0.001 | -0.038 | 0.035 |
| mattr (minuta) | salida | previo lejano (k=-7..-4) − previo (k=-3..-1) | -0.028 | -0.075 | 0.019 |
| ttr (segmento) | entrada | inmediato (k=0..2) − previo (k=-3..-1) | 0.025 | -0.012 | 0.062 |
| ttr (segmento) | entrada | tardío (k=5..7) − previo (k=-3..-1) | -0.021 | -0.058 | 0.017 |
| ttr (segmento) | entrada | tardío (k=5..7) − inmediato (k=0..2) | -0.046 | -0.083 | -0.008 |
| ttr (segmento) | entrada | previo lejano (k=-7..-4) − previo (k=-3..-1) | 0.008 | -0.026 | 0.043 |
| ttr (segmento) | salida | inmediato (k=0..2) − previo (k=-3..-1) | -0.021 | -0.062 | 0.019 |
| ttr (segmento) | salida | tardío (k=5..7) − previo (k=-3..-1) | -0.020 | -0.060 | 0.021 |
| ttr (segmento) | salida | tardío (k=5..7) − inmediato (k=0..2) | 0.002 | -0.039 | 0.042 |
| ttr (segmento) | salida | previo lejano (k=-7..-4) − previo (k=-3..-1) | -0.041 | -0.093 | 0.011 |

## 2. Quiebre de fecha desconocida, las 3 mayores separadas por 4 reuniones (robustez)

Valor crítico asintótico del 5 % (Andrews 1993, una restricción, recorte del 15 %): 8.85.

| metric | spec | rank | meeting_date | wald | above_andrews_5pct | nearest_event | days_from_event | days_from_soto_entry | days_from_soto_exit |
|---|---|---|---|---|---|---|---|---|---|
| mtld (minuta) | sin efectos fijos de formato | 1 | 2017-12-14 | 39.33 | sí | Junta: Adolfo Meisel (exit, codirector) | -198 | -224 | -1352 |
| mtld (minuta) | sin efectos fijos de formato | 2 | 2017-06-30 | 21.73 | sí | Junta: Gerardo Hernández (entry, codirector) | 107 | -391 | -1519 |
| mtld (minuta) | sin efectos fijos de formato | 3 | 2022-01-28 | 19.04 | sí | Junta: Alberto Carrasquilla (entry, codirector) | 149 | 1282 | 154 |
| mtld (minuta) | con efectos fijos de formato | 1 | 2021-12-17 | 28.88 | sí | Junta: Alberto Carrasquilla (entry, codirector) | 107 | 1240 | 112 |
| mtld (minuta) | con efectos fijos de formato | 2 | 2018-12-21 | 21.33 | sí | Junta: Mauricio Cárdenas (exit, minhacienda) | 136 | 148 | -980 |
| mtld (minuta) | con efectos fijos de formato | 3 | 2018-01-29 | 19.17 | sí | Junta: Adolfo Meisel (exit, codirector) | -152 | -178 | -1306 |
| mattr (minuta) | sin efectos fijos de formato | 1 | 2017-07-27 | 26.71 | sí | Junta: Gerardo Hernández (entry, codirector) | 134 | -364 | -1492 |
| mattr (minuta) | sin efectos fijos de formato | 2 | 2018-06-29 | 21.94 | sí | Junta: Adolfo Meisel (exit, codirector) | -1 | -27 | -1155 |
| mattr (minuta) | sin efectos fijos de formato | 3 | 2022-01-28 | 20.60 | sí | Junta: Alberto Carrasquilla (entry, codirector) | 149 | 1282 | 154 |
| mattr (minuta) | con efectos fijos de formato | 1 | 2021-12-17 | 32.04 | sí | Junta: Alberto Carrasquilla (entry, codirector) | 107 | 1240 | 112 |
| mattr (minuta) | con efectos fijos de formato | 2 | 2018-06-29 | 19.94 | sí | Junta: Adolfo Meisel (exit, codirector) | -1 | -27 | -1155 |
| mattr (minuta) | con efectos fijos de formato | 3 | 2022-10-28 | 10.63 | sí | Junta: Alberto Carrasquilla (exit, codirector) | -27 | 1555 | 427 |
| ttr (segmento) | sin efectos fijos de formato | 1 | 2014-06-20 | 17.39 | sí | formato: standard_2014 | 21 | -1497 | -2625 |
| ttr (segmento) | sin efectos fijos de formato | 2 | 2017-07-27 | 17.04 | sí | Junta: Gerardo Hernández (entry, codirector) | 134 | -364 | -1492 |
| ttr (segmento) | sin efectos fijos de formato | 3 | 2015-01-30 | 14.17 | sí | formato: standard_2014 | 245 | -1273 | -2401 |
| ttr (segmento) | con efectos fijos de formato | 1 | 2021-09-30 | 9.50 | sí | Junta: Alberto Carrasquilla (entry, codirector) | 29 | 1162 | 34 |
| ttr (segmento) | con efectos fijos de formato | 2 | 2022-03-31 | 8.27 | no | Junta: José Manuel Restrepo (exit, minhacienda) | -129 | 1344 | 216 |
| ttr (segmento) | con efectos fijos de formato | 3 | 2017-07-27 | 7.57 | no | Junta: Gerardo Hernández (entry, codirector) | 134 | -364 | -1492 |

## 3. Placebos: posición del salto local de Soto en cada distribución nula (robustez)

`percentile`: porcentaje de la distribución nula por debajo o igual a la estimación observada. `p_two_sided`: (1 + #|nulo| ≥ |obs|) / (1 + n). Los nulos excluyen los cortes cuya ventana contiene una fecha de Soto. El nulo b' repite b solo con las fechas de `board_events` verificadas (D31); en `placebo_draws.csv`, `dates_verified` dice si las fechas de cada corte de b están verificadas (sí, no o parcial).

| metric | break | null | observed | observed_n_before | observed_n_after | n_null | n_distinct_cuts | percentile | p_two_sided |
|---|---|---|---|---|---|---|---|---|---|
| mtld (minuta) | entrada | a. fechas aleatorias | -10.631 | 8 | 8 | 500 | 84 | 16.800 | 0.220 |
| mtld (minuta) | salida | a. fechas aleatorias | -16.625 | 8 | 8 | 500 | 84 | 3.200 | 0.050 |
| mtld (minuta) | entrada | a'. todos los cortes (exhaustivo) | -10.631 | 8 | 8 | 85 | 85 | 14.118 | 0.186 |
| mtld (minuta) | salida | a'. todos los cortes (exhaustivo) | -16.625 | 8 | 8 | 85 | 85 | 4.706 | 0.070 |
| mtld (minuta) | entrada | b. otros cambios de la Junta | -10.631 | 8 | 8 | 15 | 21 | 0.000 | 0.125 |
| mtld (minuta) | salida | b. otros cambios de la Junta | -16.625 | 8 | 8 | 15 | 21 | 0.000 | 0.062 |
| mtld (minuta) | entrada | b'. otros cambios de la Junta (solo fechas verificadas) | -10.631 | 8 | 8 | 11 | 17 | 0.000 | 0.167 |
| mtld (minuta) | salida | b'. otros cambios de la Junta (solo fechas verificadas) | -16.625 | 8 | 8 | 11 | 17 | 0.000 | 0.083 |
| mtld (minuta) | entrada | c. cambios de formato | -10.631 | 8 | 8 | 2 | 4 | 50.000 | 0.667 |
| mtld (minuta) | salida | c. cambios de formato | -16.625 | 8 | 8 | 2 | 4 | 0.000 | 0.333 |
| mtld (minuta) | entrada | d. cortes dentro del periodo posterior | -10.631 | 8 | 8 | 500 | 29 | 3.800 | 0.064 |
| mtld (minuta) | salida | d. cortes dentro del periodo posterior | -16.625 | 8 | 8 | 500 | 29 | 0.000 | 0.002 |
| mattr (minuta) | entrada | a. fechas aleatorias | 0.026 | 8 | 8 | 500 | 84 | 89.800 | 0.311 |
| mattr (minuta) | salida | a. fechas aleatorias | -0.016 | 8 | 8 | 500 | 84 | 32.200 | 0.551 |
| mattr (minuta) | entrada | a'. todos los cortes (exhaustivo) | 0.026 | 8 | 8 | 85 | 85 | 89.412 | 0.291 |
| mattr (minuta) | salida | a'. todos los cortes (exhaustivo) | -0.016 | 8 | 8 | 85 | 85 | 31.765 | 0.558 |
| mattr (minuta) | entrada | b. otros cambios de la Junta | 0.026 | 8 | 8 | 15 | 21 | 86.667 | 0.250 |
| mattr (minuta) | salida | b. otros cambios de la Junta | -0.016 | 8 | 8 | 15 | 21 | 13.333 | 0.438 |
| mattr (minuta) | entrada | b'. otros cambios de la Junta (solo fechas verificadas) | 0.026 | 8 | 8 | 11 | 17 | 81.818 | 0.333 |
| mattr (minuta) | salida | b'. otros cambios de la Junta (solo fechas verificadas) | -0.016 | 8 | 8 | 11 | 17 | 9.091 | 0.417 |
| mattr (minuta) | entrada | c. cambios de formato | 0.026 | 8 | 8 | 2 | 4 | 100.000 | 0.667 |
| mattr (minuta) | salida | c. cambios de formato | -0.016 | 8 | 8 | 2 | 4 | 100.000 | 1.000 |
| mattr (minuta) | entrada | d. cortes dentro del periodo posterior | 0.026 | 8 | 8 | 500 | 29 | 100.000 | 0.066 |
| mattr (minuta) | salida | d. cortes dentro del periodo posterior | -0.016 | 8 | 8 | 500 | 29 | 16.200 | 0.307 |
| ttr (segmento) | entrada | a. fechas aleatorias | 0.022 | 8 | 8 | 500 | 84 | 88.600 | 0.379 |
| ttr (segmento) | salida | a. fechas aleatorias | -0.032 | 8 | 8 | 500 | 84 | 14.800 | 0.240 |
| ttr (segmento) | entrada | a'. todos los cortes (exhaustivo) | 0.022 | 8 | 8 | 85 | 85 | 88.235 | 0.372 |
| ttr (segmento) | salida | a'. todos los cortes (exhaustivo) | -0.032 | 8 | 8 | 85 | 85 | 12.941 | 0.221 |
| ttr (segmento) | entrada | b. otros cambios de la Junta | 0.022 | 8 | 8 | 15 | 21 | 80.000 | 0.438 |
| ttr (segmento) | salida | b. otros cambios de la Junta | -0.032 | 8 | 8 | 15 | 21 | 0.000 | 0.250 |
| ttr (segmento) | entrada | b'. otros cambios de la Junta (solo fechas verificadas) | 0.022 | 8 | 8 | 11 | 17 | 81.818 | 0.417 |
| ttr (segmento) | salida | b'. otros cambios de la Junta (solo fechas verificadas) | -0.032 | 8 | 8 | 11 | 17 | 0.000 | 0.250 |
| ttr (segmento) | entrada | c. cambios de formato | 0.022 | 8 | 8 | 2 | 4 | 100.000 | 1.000 |
| ttr (segmento) | salida | c. cambios de formato | -0.032 | 8 | 8 | 2 | 4 | 0.000 | 0.333 |
| ttr (segmento) | entrada | d. cortes dentro del periodo posterior | 0.022 | 8 | 8 | 500 | 29 | 97.600 | 0.156 |
| ttr (segmento) | salida | d. cortes dentro del periodo posterior | -0.032 | 8 | 8 | 500 | 29 | 6.400 | 0.066 |

## 4. Comparaciones con pocas minutas: aleatorización por bloques como inferencia principal de estas comparaciones, bootstrap como complemento (robustez)

| metric | comparison | estimate | n_minutes_treated | n_minutes_control | randomization_n | randomization_percentile | randomization_p_one_sided | bootstrap_ci_low | bootstrap_ci_high | leave_one_out_min | leave_one_out_max | leave_one_out_weakest_without |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mtld (minuta) | entrada dentro de standard_2014 (Soto − pre) | 9.855 | 6 | 42 | 22 | 100.000 | 0.043 | -0.299 | 19.016 | 8.102 | 12.845 | minutas-01-2019 |
| mtld (minuta) | salida dentro de elements_2021 (Soto − post) | 19.559 | 3 | 39 | 22 | 100.000 | 0.043 | 6.990 | 34.575 | 10.955 | 25.089 | minutas-reunion-junta-directiva-del-banco-republica-del-30-julio-2021 |
| mattr (minuta) | entrada dentro de standard_2014 (Soto − pre) | 0.020 | 6 | 42 | 22 | 90.909 | 0.130 | 0.000 | 0.040 | 0.015 | 0.022 | minutas-09-2018 |
| mattr (minuta) | salida dentro de elements_2021 (Soto − post) | 0.034 | 3 | 39 | 22 | 100.000 | 0.043 | 0.010 | 0.061 | 0.020 | 0.045 | minutas-reunion-junta-directiva-del-banco-republica-del-30-julio-2021 |
| ttr (segmento) | entrada dentro de standard_2014 (Soto − pre) | -0.000 | 6 | 42 | 22 | 31.818 | 0.348 | -0.029 | 0.028 | -0.006 | 0.009 | minutas-01-2019 |
| ttr (segmento) | salida dentro de elements_2021 (Soto − post) | 0.041 | 3 | 39 | 22 | 100.000 | 0.043 | 0.014 | 0.065 | 0.024 | 0.049 | minutas-reunion-junta-directiva-del-banco-republica-del-30-julio-2021 |

### Novedad del formato: primeras minutas de cada formato contra el resto (exploratorio)

| metric | format_regime | first_minutes | n_rest | estimate_first_minus_rest | note |
|---|---|---|---|---|---|
| mtld (minuta) | elements_2021 | 3 | 39 | 19.559 |  |
| mtld (minuta) | long_2012 | 3 | 16 | 3.781 | corpus empieza en 2012: no son las primeras del formato |
| mtld (minuta) | mixed_2020 | 3 | 4 | 10.360 |  |
| mtld (minuta) | short_2019 | 3 | 8 | -8.632 |  |
| mtld (minuta) | standard_2014 | 3 | 45 | 2.703 |  |
| mattr (minuta) | elements_2021 | 3 | 39 | 0.034 |  |
| mattr (minuta) | long_2012 | 3 | 16 | 0.009 | corpus empieza en 2012: no son las primeras del formato |
| mattr (minuta) | mixed_2020 | 3 | 4 | 0.024 |  |
| mattr (minuta) | short_2019 | 3 | 8 | -0.025 |  |
| mattr (minuta) | standard_2014 | 3 | 45 | 0.002 |  |
| ttr (segmento) | elements_2021 | 3 | 39 | 0.041 |  |
| ttr (segmento) | long_2012 | 3 | 16 | 0.009 | corpus empieza en 2012: no son las primeras del formato |
| ttr (segmento) | mixed_2020 | 3 | 4 | 0.013 |  |
| ttr (segmento) | short_2019 | 3 | 8 | -0.030 |  |
| ttr (segmento) | standard_2014 | 3 | 45 | -0.001 |  |

## 5. Robustez y variantes exploratorias

| variant | role | metric | spec | quantity | estimate | ci_low | ci_high | n_minutes_pre | n_minutes_soto | n_minutes_post |
|---|---|---|---|---|---|---|---|---|---|---|
| base | principal | mtld_core_clean | base | cambio de nivel en la entrada (Soto − pre) | 7.654 | -2.086 | 17.394 | 59 | 24 | 39 |
| base | principal | mtld_core_clean | base | durante − después en la salida (Soto − post) | 21.070 | 12.443 | 29.697 | 59 | 24 | 39 |
| base | robustez | mtld_core_clean | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 9.855 | 0.714 | 18.996 | 40 | 6 | 0 |
| base | robustez | mtld_core_clean | elements_2021_nivel | durante − después en la salida (Soto − post) | 19.559 | 10.954 | 28.163 | 0 | 3 | 39 |
| con minuta de transición | robustez | mtld_core_clean | base | cambio de nivel en la entrada (Soto − pre) | 6.826 | -1.799 | 15.452 | 59 | 25 | 40 |
| con minuta de transición | robustez | mtld_core_clean | base | durante − después en la salida (Soto − post) | 20.934 | 11.628 | 30.240 | 59 | 25 | 40 |
| con minuta de transición | robustez | mtld_core_clean | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 8.690 | -0.235 | 17.614 | 40 | 7 | 0 |
| con minuta de transición | robustez | mtld_core_clean | elements_2021_nivel | durante − después en la salida (Soto − post) | 19.235 | 9.891 | 28.579 | 0 | 3 | 40 |
| sin copias con provenance_risk | robustez | mtld_core_clean | base | cambio de nivel en la entrada (Soto − pre) | 6.332 | -5.184 | 17.847 | 28 | 24 | 39 |
| sin copias con provenance_risk | robustez | mtld_core_clean | base | durante − después en la salida (Soto − post) | 21.118 | 12.339 | 29.898 | 28 | 24 | 39 |
| sin copias con provenance_risk | robustez | mtld_core_clean | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 9.252 | -2.522 | 21.026 | 28 | 6 | 0 |
| sin copias con provenance_risk | robustez | mtld_core_clean | elements_2021_nivel | durante − después en la salida (Soto − post) | 19.559 | 10.954 | 28.163 | 0 | 3 | 39 |
| minuta completa | exploratorio | mtld_full_clean | base | cambio de nivel en la entrada (Soto − pre) | 1.030 | -5.855 | 7.914 | 61 | 27 | 39 |
| minuta completa | exploratorio | mtld_full_clean | base | durante − después en la salida (Soto − post) | 20.886 | 15.426 | 26.347 | 61 | 27 | 39 |
| minuta completa | exploratorio | mtld_full_clean | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 6.563 | -0.330 | 13.455 | 42 | 6 | 0 |
| minuta completa | exploratorio | mtld_full_clean | elements_2021_nivel | durante − después en la salida (Soto − post) | 18.418 | 12.394 | 24.443 | 0 | 3 | 39 |
| núcleo con boilerplate | robustez | mtld_core_all | base | cambio de nivel en la entrada (Soto − pre) | 2.655 | -5.725 | 11.035 | 60 | 24 | 39 |
| núcleo con boilerplate | robustez | mtld_core_all | base | durante − después en la salida (Soto − post) | 20.844 | 12.268 | 29.420 | 60 | 24 | 39 |
| núcleo con boilerplate | robustez | mtld_core_all | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 4.497 | -3.359 | 12.353 | 41 | 6 | 0 |
| núcleo con boilerplate | robustez | mtld_core_all | elements_2021_nivel | durante − después en la salida (Soto − post) | 19.559 | 10.954 | 28.163 | 0 | 3 | 39 |
| base | principal | mattr_core_clean | base | cambio de nivel en la entrada (Soto − pre) | 0.020 | 0.001 | 0.039 | 61 | 26 | 39 |
| base | principal | mattr_core_clean | base | durante − después en la salida (Soto − post) | 0.037 | 0.019 | 0.054 | 61 | 26 | 39 |
| base | robustez | mattr_core_clean | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.020 | 0.005 | 0.035 | 42 | 6 | 0 |
| base | robustez | mattr_core_clean | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.034 | 0.019 | 0.050 | 0 | 3 | 39 |
| con minuta de transición | robustez | mattr_core_clean | base | cambio de nivel en la entrada (Soto − pre) | 0.022 | 0.005 | 0.039 | 61 | 27 | 40 |
| con minuta de transición | robustez | mattr_core_clean | base | durante − después en la salida (Soto − post) | 0.036 | 0.017 | 0.054 | 61 | 27 | 40 |
| con minuta de transición | robustez | mattr_core_clean | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.021 | 0.006 | 0.035 | 42 | 7 | 0 |
| con minuta de transición | robustez | mattr_core_clean | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.034 | 0.017 | 0.050 | 0 | 3 | 40 |
| sin copias con provenance_risk | robustez | mattr_core_clean | base | cambio de nivel en la entrada (Soto − pre) | 0.015 | -0.006 | 0.035 | 29 | 26 | 39 |
| sin copias con provenance_risk | robustez | mattr_core_clean | base | durante − después en la salida (Soto − post) | 0.037 | 0.019 | 0.054 | 29 | 26 | 39 |
| sin copias con provenance_risk | robustez | mattr_core_clean | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.016 | 0.001 | 0.031 | 29 | 6 | 0 |
| sin copias con provenance_risk | robustez | mattr_core_clean | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.034 | 0.019 | 0.050 | 0 | 3 | 39 |
| minuta completa | exploratorio | mattr_full_clean | base | cambio de nivel en la entrada (Soto − pre) | 0.000 | -0.014 | 0.014 | 61 | 27 | 39 |
| minuta completa | exploratorio | mattr_full_clean | base | durante − después en la salida (Soto − post) | 0.038 | 0.026 | 0.049 | 61 | 27 | 39 |
| minuta completa | exploratorio | mattr_full_clean | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.009 | -0.002 | 0.020 | 42 | 6 | 0 |
| minuta completa | exploratorio | mattr_full_clean | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.033 | 0.021 | 0.044 | 0 | 3 | 39 |
| núcleo con boilerplate | robustez | mattr_core_all | base | cambio de nivel en la entrada (Soto − pre) | 0.019 | 0.000 | 0.038 | 61 | 26 | 39 |
| núcleo con boilerplate | robustez | mattr_core_all | base | durante − después en la salida (Soto − post) | 0.037 | 0.019 | 0.054 | 61 | 26 | 39 |
| núcleo con boilerplate | robustez | mattr_core_all | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.020 | 0.005 | 0.034 | 42 | 6 | 0 |
| núcleo con boilerplate | robustez | mattr_core_all | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.034 | 0.019 | 0.050 | 0 | 3 | 39 |
| MATTR ventana 50 | exploratorio | mattr_w50 | base | cambio de nivel en la entrada (Soto − pre) | 0.021 | 0.001 | 0.041 | 61 | 27 | 39 |
| MATTR ventana 50 | exploratorio | mattr_w50 | base | durante − después en la salida (Soto − post) | 0.038 | 0.023 | 0.053 | 61 | 27 | 39 |
| MATTR ventana 50 | exploratorio | mattr_w50 | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.024 | 0.007 | 0.041 | 42 | 6 | 0 |
| MATTR ventana 50 | exploratorio | mattr_w50 | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.034 | 0.020 | 0.049 | 0 | 3 | 39 |
| MATTR ventana 75 | exploratorio | mattr_w75 | base | cambio de nivel en la entrada (Soto − pre) | 0.018 | -0.003 | 0.039 | 61 | 27 | 39 |
| MATTR ventana 75 | exploratorio | mattr_w75 | base | durante − después en la salida (Soto − post) | 0.038 | 0.021 | 0.054 | 61 | 27 | 39 |
| MATTR ventana 75 | exploratorio | mattr_w75 | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.020 | 0.004 | 0.036 | 42 | 6 | 0 |
| MATTR ventana 75 | exploratorio | mattr_w75 | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.034 | 0.018 | 0.050 | 0 | 3 | 39 |
| MATTR ventana 100 | robustez | mattr_w100 | base | cambio de nivel en la entrada (Soto − pre) | 0.020 | 0.001 | 0.039 | 61 | 26 | 39 |
| MATTR ventana 100 | robustez | mattr_w100 | base | durante − después en la salida (Soto − post) | 0.037 | 0.019 | 0.054 | 61 | 26 | 39 |
| MATTR ventana 100 | robustez | mattr_w100 | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.020 | 0.005 | 0.035 | 42 | 6 | 0 |
| MATTR ventana 100 | robustez | mattr_w100 | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.034 | 0.019 | 0.050 | 0 | 3 | 39 |
| MATTR ventana 150 | exploratorio | mattr_w150 | base | cambio de nivel en la entrada (Soto − pre) | 0.024 | 0.004 | 0.044 | 60 | 26 | 39 |
| MATTR ventana 150 | exploratorio | mattr_w150 | base | durante − después en la salida (Soto − post) | 0.036 | 0.017 | 0.054 | 60 | 26 | 39 |
| MATTR ventana 150 | exploratorio | mattr_w150 | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.022 | 0.004 | 0.039 | 41 | 6 | 0 |
| MATTR ventana 150 | exploratorio | mattr_w150 | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.035 | 0.019 | 0.051 | 0 | 3 | 39 |
| segmento: TTR, agrupado por minuta | principal | ttr | base | cambio de nivel en la entrada (Soto − pre) | 0.001 | -0.025 | 0.027 | 61 | 26 | 39 |
| segmento: TTR, agrupado por minuta | principal | ttr | base | durante − después en la salida (Soto − post) | 0.042 | 0.014 | 0.070 | 61 | 26 | 39 |
| segmento: TTR, agrupado por minuta | robustez | ttr | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | -0.000 | -0.028 | 0.028 | 42 | 6 | 0 |
| segmento: TTR, agrupado por minuta | robustez | ttr | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.041 | 0.015 | 0.067 | 0 | 3 | 39 |
| segmento: MATTR(50), agrupado por minuta | exploratorio | mattr | base | cambio de nivel en la entrada (Soto − pre) | 0.014 | -0.010 | 0.038 | 61 | 26 | 39 |
| segmento: MATTR(50), agrupado por minuta | exploratorio | mattr | base | durante − después en la salida (Soto − post) | 0.050 | 0.022 | 0.078 | 61 | 26 | 39 |
| segmento: MATTR(50), agrupado por minuta | exploratorio | mattr | standard_2014_nivel | cambio de nivel en la entrada (Soto − pre) | 0.004 | -0.023 | 0.031 | 42 | 6 | 0 |
| segmento: MATTR(50), agrupado por minuta | exploratorio | mattr | elements_2021_nivel | durante − después en la salida (Soto − post) | 0.051 | 0.024 | 0.078 | 0 | 3 | 39 |
