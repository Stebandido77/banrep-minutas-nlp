# Regresión segmentada (Fase 5, tanda 1)

Generado por `banrep-minutas analyze`. Especificación: `docs/metodologia.md` §4.2; decisiones: D25. Intervalos del 95 %. Núcleo comparable sin boilerplate. Muestra base sin reuniones de transición.

## `base` (principal)

todas las minutas; efectos fijos de formato y log(n_tokens). Especificación principal congelada (D28).

| Métrica | Cantidad | Estimación | IC 95 % | n (pre/Soto/post) | Errores |
|---|---|---|---|---|---|
| mattr (minuta) | pendiente pre (por año) | 0.0054 | [0.0005, 0.0103] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de nivel en la entrada (Soto − pre) | 0.0199 | [0.0005, 0.0393] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | pendiente Soto (por año) | 0.0096 | [-0.0211, 0.0402] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de pendiente en la entrada | 0.0042 | [-0.0270, 0.0353] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de nivel en la salida (post − Soto) | -0.0365 | [-0.0543, -0.0188] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | durante − después en la salida (Soto − post) | 0.0365 | [0.0188, 0.0543] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | pendiente post (por año) | 0.0043 | [0.0001, 0.0084] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de pendiente en la salida | -0.0053 | [-0.0359, 0.0253] | 61/26/39 | HAC(maxlags=2) |
| mtld (minuta) | pendiente pre (por año) | 1.40 | [-0.94, 3.74] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de nivel en la entrada (Soto − pre) | 7.65 | [-2.09, 17.39] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | pendiente Soto (por año) | 9.38 | [-4.49, 23.25] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de pendiente en la entrada | 7.98 | [-6.10, 22.06] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de nivel en la salida (post − Soto) | -21.07 | [-29.70, -12.44] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | durante − después en la salida (Soto − post) | 21.07 | [12.44, 29.70] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | pendiente post (por año) | 2.05 | [0.07, 4.03] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de pendiente en la salida | -7.33 | [-21.39, 6.72] | 59/24/39 | HAC(maxlags=2) |
| ttr (segmento) | pendiente pre (por año) | 0.0058 | [-0.0002, 0.0118] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de nivel en la entrada (Soto − pre) | 0.0008 | [-0.0253, 0.0269] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | pendiente Soto (por año) | 0.0132 | [-0.0153, 0.0417] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de pendiente en la entrada | 0.0074 | [-0.0218, 0.0365] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de nivel en la salida (post − Soto) | -0.0422 | [-0.0699, -0.0144] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | durante − después en la salida (Soto − post) | 0.0422 | [0.0144, 0.0699] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | pendiente post (por año) | 0.0058 | [0.0018, 0.0098] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de pendiente en la salida | -0.0074 | [-0.0359, 0.0212] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |

## `base_sin_formato` (exploratorio)

todas las minutas; sin efectos fijos de formato (comparación, no especificación base).

| Métrica | Cantidad | Estimación | IC 95 % | n (pre/Soto/post) | Errores |
|---|---|---|---|---|---|
| mattr (minuta) | pendiente pre (por año) | -0.0022 | [-0.0059, 0.0015] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de nivel en la entrada (Soto − pre) | 0.0380 | [0.0209, 0.0551] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | pendiente Soto (por año) | -0.0040 | [-0.0111, 0.0031] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de pendiente en la entrada | -0.0018 | [-0.0104, 0.0068] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de nivel en la salida (post − Soto) | -0.0266 | [-0.0419, -0.0112] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | durante − después en la salida (Soto − post) | 0.0266 | [0.0112, 0.0419] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | pendiente post (por año) | 0.0023 | [-0.0019, 0.0064] | 61/26/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de pendiente en la salida | 0.0063 | [-0.0025, 0.0151] | 61/26/39 | HAC(maxlags=2) |
| mtld (minuta) | pendiente pre (por año) | -1.73 | [-3.49, 0.04] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de nivel en la entrada (Soto − pre) | 15.23 | [6.58, 23.87] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | pendiente Soto (por año) | 0.53 | [-3.20, 4.27] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de pendiente en la entrada | 2.26 | [-1.96, 6.48] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de nivel en la salida (post − Soto) | -15.28 | [-22.88, -7.67] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | durante − después en la salida (Soto − post) | 15.28 | [7.67, 22.88] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | pendiente post (por año) | 1.21 | [-0.84, 3.25] | 59/24/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de pendiente en la salida | 0.67 | [-3.93, 5.28] | 59/24/39 | HAC(maxlags=2) |
| ttr (segmento) | pendiente pre (por año) | -0.0048 | [-0.0085, -0.0010] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de nivel en la entrada (Soto − pre) | 0.0193 | [-0.0051, 0.0438] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | pendiente Soto (por año) | 0.0058 | [-0.0045, 0.0162] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de pendiente en la entrada | 0.0106 | [-0.0004, 0.0216] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de nivel en la salida (post − Soto) | -0.0324 | [-0.0525, -0.0123] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | durante − después en la salida (Soto − post) | 0.0324 | [0.0123, 0.0525] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | pendiente post (por año) | 0.0043 | [0.0003, 0.0084] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de pendiente en la salida | -0.0015 | [-0.0126, 0.0095] | 61/26/39 (126 minutas, 710 segmentos) | cluster(minute_id) |

## `standard_2014_nivel_pendiente` (robustez)

solo standard_2014 (antes vs. Soto); nivel y pendiente en la entrada.

| Métrica | Cantidad | Estimación | IC 95 % | n (pre/Soto/post) | Errores |
|---|---|---|---|---|---|
| mattr (minuta) | pendiente pre (por año) | 0.0064 | [0.0015, 0.0112] | 42/6/0 | HAC(maxlags=2) |
| mattr (minuta) | cambio de nivel en la entrada (Soto − pre) | 0.0371 | [0.0194, 0.0548] | 42/6/0 | HAC(maxlags=2) |
| mattr (minuta) | pendiente Soto (por año) | -0.0328 | [-0.0555, -0.0101] | 42/6/0 | HAC(maxlags=2) |
| mattr (minuta) | cambio de pendiente en la entrada | -0.0392 | [-0.0629, -0.0155] | 42/6/0 | HAC(maxlags=2) |
| mtld (minuta) | pendiente pre (por año) | 1.89 | [-0.50, 4.28] | 40/6/0 | HAC(maxlags=2) |
| mtld (minuta) | cambio de nivel en la entrada (Soto − pre) | 3.99 | [-6.67, 14.66] | 40/6/0 | HAC(maxlags=2) |
| mtld (minuta) | pendiente Soto (por año) | 14.98 | [-3.17, 33.13] | 40/6/0 | HAC(maxlags=2) |
| mtld (minuta) | cambio de pendiente en la entrada | 13.09 | [-5.57, 31.75] | 40/6/0 | HAC(maxlags=2) |
| ttr (segmento) | pendiente pre (por año) | 0.0082 | [0.0014, 0.0150] | 42/6/0 (48 minutas, 177 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de nivel en la entrada (Soto − pre) | 0.0521 | [0.0218, 0.0824] | 42/6/0 (48 minutas, 177 segmentos) | cluster(minute_id) |
| ttr (segmento) | pendiente Soto (por año) | -0.1078 | [-0.1860, -0.0296] | 42/6/0 (48 minutas, 177 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de pendiente en la entrada | -0.1160 | [-0.1944, -0.0375] | 42/6/0 (48 minutas, 177 segmentos) | cluster(minute_id) |

## `standard_2014_nivel` (robustez)

solo standard_2014 (antes vs. Soto); solo nivel en la entrada, tendencia común.

| Métrica | Cantidad | Estimación | IC 95 % | n (pre/Soto/post) | Errores |
|---|---|---|---|---|---|
| mattr (minuta) | tendencia común (por año) | 0.0062 | [0.0014, 0.0110] | 42/6/0 | HAC(maxlags=2) |
| mattr (minuta) | cambio de nivel en la entrada (Soto − pre) | 0.0195 | [0.0045, 0.0346] | 42/6/0 | HAC(maxlags=2) |
| mtld (minuta) | tendencia común (por año) | 1.95 | [-0.43, 4.33] | 40/6/0 | HAC(maxlags=2) |
| mtld (minuta) | cambio de nivel en la entrada (Soto − pre) | 9.85 | [0.71, 19.00] | 40/6/0 | HAC(maxlags=2) |
| ttr (segmento) | tendencia común (por año) | 0.0076 | [0.0008, 0.0144] | 42/6/0 (48 minutas, 177 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de nivel en la entrada (Soto − pre) | -0.0001 | [-0.0280, 0.0278] | 42/6/0 (48 minutas, 177 segmentos) | cluster(minute_id) |

## `elements_2021_nivel` (robustez)

solo elements_2021 (Soto vs. post); solo nivel en la salida, tendencia común.

| Métrica | Cantidad | Estimación | IC 95 % | n (pre/Soto/post) | Errores |
|---|---|---|---|---|---|
| mattr (minuta) | tendencia común (por año) | -0.0020 | [-0.0105, 0.0065] | 0/3/39 | HAC(maxlags=2) |
| mattr (minuta) | cambio de nivel en la salida (post − Soto) | -0.0345 | [-0.0498, -0.0191] | 0/3/39 | HAC(maxlags=2) |
| mattr (minuta) | durante − después en la salida (Soto − post) | 0.0345 | [0.0191, 0.0498] | 0/3/39 | HAC(maxlags=2) |
| mtld (minuta) | tendencia común (por año) | 0.95 | [-3.04, 4.94] | 0/3/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de nivel en la salida (post − Soto) | -19.56 | [-28.16, -10.95] | 0/3/39 | HAC(maxlags=2) |
| mtld (minuta) | durante − después en la salida (Soto − post) | 19.56 | [10.95, 28.16] | 0/3/39 | HAC(maxlags=2) |
| ttr (segmento) | tendencia común (por año) | 0.0040 | [-0.0024, 0.0105] | 0/3/39 (42 minutas, 342 segmentos) | cluster(minute_id) |
| ttr (segmento) | cambio de nivel en la salida (post − Soto) | -0.0408 | [-0.0670, -0.0146] | 0/3/39 (42 minutas, 342 segmentos) | cluster(minute_id) |
| ttr (segmento) | durante − después en la salida (Soto − post) | 0.0408 | [0.0146, 0.0670] | 0/3/39 (42 minutas, 342 segmentos) | cluster(minute_id) |

## `elements_2021_tendencia_post` (exploratorio)

solo elements_2021; Soto como nivel plano y tendencia propia después de la salida (¿escalón o pendiente?).

| Métrica | Cantidad | Estimación | IC 95 % | n (pre/Soto/post) | Errores |
|---|---|---|---|---|---|
| mattr (minuta) | cambio de nivel en la salida (post − Soto) | -0.0347 | [-0.0496, -0.0199] | 0/3/39 | HAC(maxlags=2) |
| mattr (minuta) | durante − después en la salida (Soto − post) | 0.0347 | [0.0199, 0.0496] | 0/3/39 | HAC(maxlags=2) |
| mattr (minuta) | pendiente post (por año) | -0.0021 | [-0.0107, 0.0064] | 0/3/39 | HAC(maxlags=2) |
| mtld (minuta) | cambio de nivel en la salida (post − Soto) | -19.30 | [-27.84, -10.76] | 0/3/39 | HAC(maxlags=2) |
| mtld (minuta) | durante − después en la salida (Soto − post) | 19.30 | [10.76, 27.84] | 0/3/39 | HAC(maxlags=2) |
| mtld (minuta) | pendiente post (por año) | 0.85 | [-3.21, 4.91] | 0/3/39 | HAC(maxlags=2) |
| ttr (segmento) | cambio de nivel en la salida (post − Soto) | -0.0400 | [-0.0661, -0.0139] | 0/3/39 (42 minutas, 342 segmentos) | cluster(minute_id) |
| ttr (segmento) | durante − después en la salida (Soto − post) | 0.0400 | [0.0139, 0.0661] | 0/3/39 (42 minutas, 342 segmentos) | cluster(minute_id) |
| ttr (segmento) | pendiente post (por año) | 0.0039 | [-0.0025, 0.0104] | 0/3/39 (42 minutas, 342 segmentos) | cluster(minute_id) |
