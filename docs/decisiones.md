# Decisiones de diseño

Cada decisión tiene su razón. Si cambia, agrega una entrada nueva en vez de borrar la anterior.

## D1. Fuente: HTML del sitio del Banco

- **Decisión:** scrapear `banrep.gov.co/es/minutas` (listado paginado) y las páginas HTML de cada minuta.
- **Razón:** el listado cubre desde 2007, tiene fecha y título, y cada entrada enlaza a una página HTML. No hay una API pública conocida.
- **Riesgo:** minutas antiguas podrían estar solo en PDF. Se verifica en la Fase 1; si es así, se agrega extracción de PDF.

## D2. Métricas robustas a la longitud

- **Decisión:** MATTR (ventana 100) y MTLD como métricas léxicas principales. TTR, C de Herdan, K de Yule y razón de hápax como complementarias.
- **Razón:** el TTR depende de la longitud del texto. Si las minutas se alargaron o acortaron en el tiempo, el TTR produciría un cambio falso.
- **Control:** reportar la correlación de cada métrica con `n_tokens`.

## D3. Doble unidad de análisis

- **Decisión:** calcular todo por minuta y por párrafo.
- **Razón:** hay unas 8 reuniones de política al año, y el periodo de Soto abarca pocas decenas de minutas. El nivel párrafo da más observaciones, con errores estándar agrupados por minuta.

## D4. Tratamiento por asistencia, si existe

- **Decisión:** si las minutas listan a los miembros presentes, la variable de tratamiento por reunión es "Soto presente". Si no, se usan las fechas de `config.yaml` con una ventana de transición de una reunión.
- **Razón:** la asistencia real es más precisa que una fecha de calendario.

## D5. Placebos obligatorios

- **Decisión:** repetir el mismo análisis con (a) otros cambios de composición de la Junta y (b) fechas de quiebre aleatorias.
- **Razón:** si cualquier cambio de composición mueve las métricas, el efecto de Soto no se distingue del ruido. Es el control más importante contra una narrativa atractiva pero no probada.

## D6. Datos publicados

- **Decisión:** el repo publica código y métricas derivadas (`metrics_by_minute.csv`). No publica el corpus crudo ni el intermedio.
- **Razón:** el texto es del Banco de la República. Reconstruirlo con el scraper es suficiente para reproducir. Si los términos de uso lo permiten, se puede revisar.

## D7. Lenguaje de resultados

- **Decisión:** hablar de asociación. Solo usar lenguaje causal si los placebos y los controles lo sostienen.
- **Razón:** las minutas son textos colectivos y redactados por el equipo técnico; además, otros factores cambiaron al mismo tiempo (pandemia, ciclo de inflación, otros miembros).

## D8. Esqueleto con métricas léxicas ya implementadas

- **Decisión:** `features.py` trae MATTR, MTLD, TTR, C de Herdan, K de Yule y hápax con tests.
- **Razón:** son funciones puras, bien definidas y es donde más fácil es introducir errores sutiles. Dejarlas probadas da una base fija para el resto del pipeline.

## D9. robots.txt permite el scraping de minutas

- **Revisión (2026-11-05):** `https://www.banrep.gov.co/robots.txt` (Drupal estándar) solo bloquea `/core/`, `/profiles/`, `/admin/`, `/search/`, `/user/*`, `/node/add/`, `/comment/reply/`, `/filter/tips` y `/media/oembed`. No bloquea `/es/minutas`, `/es/noticias/junta-directiva/*` ni `/sites/default/files/*`. No fija `Crawl-delay` para `User-agent: *` (solo para bots SEO, entre 2 y 5 s).
- **Decisión:** el scraper verifica `robots.txt` al inicio de cada corrida con `urllib.robotparser` y aborta (`PermissionError`) si alguna ruta de minutas queda prohibida. La pausa mínima es 1 s y `ScrapeSettings` rechaza valores menores.
- **Razón:** cumplir las reglas de scraping de `CLAUDE.md` y no depender de que `robots.txt` siga igual.

## D10. Gestor de bots: detenerse, no evadirlo

- **Hallazgo (2026-11-05):** el sitio está detrás de un gestor de bots de Radware (ShieldSquare/perfdrive). La primera página del listado respondió 200. Después, todos los requests (incluida de nuevo `?page=0`) recibieron un 302 a `validate.perfdrive.com`, que es un captcha. Eso pasó con 5 requests separados por 1 a 2 s y con el User-Agent genérico del proyecto.
- **Decisión:** el cliente HTTP trata ese desvío (o un cuerpo con las marcas del desafío) como `BlockedError`. No reintenta, no sigue el redirect al captcha y detiene la corrida. Igual escribe el manifest parcial, así que la siguiente corrida retoma donde quedó. No se falsifica un User-Agent de navegador, no se resuelven captchas y no se automatiza un navegador para saltar el control.
- **Razón:** el desafío es un control de acceso explícito del Banco. Evadirlo contradice el espíritu de las reglas de scraping y es justo el caso de bloqueo que `CLAUDE.md` pide consultar.
- **Pendiente (decisión del dueño del repo):** (a) reintentar más tarde por si el bloqueo es temporal, por IP o por ráfaga; (b) pedir al Banco de la República acceso o el corpus (por ejemplo, con un derecho de petición), o que pongan el User-Agent en una lista blanca; (c) descargar las páginas a mano desde un navegador y dejarlas en `data/raw/html/<slug>.html`. Con (c) faltaría un comando `ingest` pequeño que arme el manifest desde los archivos locales. La Fase 2 no cambiaría.
- **Reintento (2026-11-05, opción a):** se corrió `scrape` una vez más, sin cambiar el scraper (misma pausa de 1 s y mismo User-Agent). El bloqueo apareció en el primer request después de `robots.txt`: 302 a `validate.perfdrive.com`. La corrida terminó con código de salida 2 y el manifest siguió vacío (0 registros). No se reintentó otra vez. El bloqueo no parece pasajero, así que se implementó la opción (c) (D14).

## D11. Detección de minutas en PDF

- **Decisión:** se descarga PDF en dos casos: (1) la entrada del listado apunta directo a un `.pdf`; (2) el cuerpo de la página HTML de la minuta (`article .field--name-body`) tiene menos de `source.min_body_chars` (400) caracteres de texto sin contar enlaces y contiene enlaces a PDF. Solo cuentan los enlaces dentro del cuerpo; los del pie y el menú se ignoran. Los PDF se guardan en `data/raw/pdf/<slug>.pdf` con su propio registro `kind: pdf` en el manifest.
- **Razón:** las minutas recientes son HTML completo con PDFs anexos (presentaciones) que no hay que bajar. Las antiguas podrían ser solo un envoltorio de un PDF. El umbral de longitud separa ambos casos sin depender de nombres de archivo.
- **Límite:** por D10 no se pudo comprobar con páginas reales de 2007 a 2011. Los fixtures `minute_page.html` y `minute_pdf_only.html` son sintéticos. Hay que validar el umbral cuando haya corpus real.

## D12. Manifest e idempotencia

- **Decisión:** `data/raw/manifest.jsonl` tiene una línea por URL descargada, con `url, slug, fetched_at, status, sha256` más `title, listed_date, kind (html|pdf), path`. Se reescribe completo y de forma atómica al final de cada corrida, también si la corrida se interrumpe. Un archivo no se vuelve a pedir si existe y su sha256 coincide con el del manifest (`status: cached`). Si no coincide, se descarga de nuevo. `status` toma uno de estos valores: `downloaded`, `cached`, `http_<código>` o `manual` (archivos registrados con `ingest`, D14).
- **Razón:** la segunda corrida solo pide `robots.txt` y las páginas del listado, que hay que releer para encontrar minutas nuevas, y ninguna minuta. El test `test_scrape_all_end_to_end_and_idempotent` lo verifica.
- **Fechas:** `listed_date` es la fecha de publicación del listado (`<time datetime>`), no la de la reunión. La fecha de reunión se extrae del texto en la Fase 2.
- **Filtro:** se descartan las entradas cuyo título o URL contiene "documento de trabajo". En la página 0 real son 4 de 12.

## D13. Eventos de composición de la Junta

- **Decisión:** `board_events` tiene 56 entradas y salidas desde 2007 de los tres roles con voto: codirectores, gerente general y ministro de Hacienda. Se agregan dos campos: `role` (`codirector|gerente|minhacienda`), necesario porque Echavarría y Carrasquilla tuvieron dos roles, y `confidence` (`high|medium|low`) según la fuente. `focal_events()` filtra por `role: codirector`.
- **Fuente:** prensa (Portafolio, La República, Valora Analitik, El Tiempo y otros), decretos (DMS Jurídica, Ámbito Jurídico) y Wikipedia, revisados el 2026-11-05. No se pudo consultar banrep.gov.co por D10. Todo queda con `verified: false`.
- **Fechas de Soto:** se conservan las de la Fase 0 (2018-07-26 y 2021-08-27). Portafolio fecha la posesión el 2018-07-25. La diferencia no cambia la reunión de entrada, porque la primera sesión fue el 2018-07-26 o después.
- **Límites conocidos:** las fechas de marzo de 2009 y de Galindo (2020 y 2021) solo se conocen a nivel de mes, y se usa el día 1. Varias salidas usan la posesión del sucesor (2013, 2021). La salida de Carrasquilla como codirector cae en algún punto entre el 2022-11-24 y el 2023-01-27. No es claro quién ocupó la silla de Vallejo u Ocampo entre marzo y mayo de 2017. Las listas de asistencia de cada minuta (Fase 2) deben confirmar o reemplazar estas fechas. Según D4, si existen, la asistencia manda.

## D14. Ingesta manual de minutas guardadas a mano

- **Contexto:** el reintento de D10 volvió a toparse con el captcha. Se elige la opción (c): guardar las páginas a mano desde un navegador y registrarlas sin red.
- **Decisión:** `banrep-minutas ingest <carpeta>` recorre la carpeta (recursivo), toma los `.html`, `.htm` y `.pdf` y escribe en el mismo `data/raw/manifest.jsonl` que `scrape`. No hace requests.
  - **URL y slug:** en HTML se usa `<link rel="canonical">` (o `og:url`), que Drupal pone en cada página. Así, la URL y el slug coinciden con los de `scrape`, sin importar el nombre que haya elegido el navegador. Sin URL canónica, y en todos los PDF, el slug sale del nombre del archivo (minúsculas, sin tildes, separado por guiones) y la URL es la seudo-URL `manual:<kind>/<slug>`.
  - **Copia:** el archivo se copia a `data/raw/html/<slug>.html` o `data/raw/pdf/<slug>.pdf`, el mismo esquema de `scrape`. Si ya está en esa ruta, no se copia. La Fase 2 no cambia.
  - **Registro:** mismos campos de D12, con `status: manual`, `source: manual`, `fetched_at: null`, `ingested_at` (hora local de la ingesta, no de una descarga) y `original_name`. `listed_date` sale del `<time>` del artículo (fecha de publicación, igual que en el listado). En los PDF queda vacío y se resuelve en la Fase 2.
  - **Duplicados:** si el manifest ya tiene el mismo sha256 o la misma URL con el mismo contenido, el archivo se omite. Si la URL o la ruta de destino ya existen con otro contenido, es un conflicto: se reporta y no se sobrescribe nada. Correr `ingest` dos veces no cambia el manifest.
  - **Rechazos:** HTML con las marcas del desafío de Radware (`CHALLENGE_MARKERS`) y `.pdf` sin la cabecera `%PDF-`. Así se evita registrar un captcha o una página de error guardada por equivocación.
- **Convivencia con `scrape`:** si después `scrape` vuelve a funcionar, una minuta ingerida con URL canónica queda como `cached`: no se vuelve a descargar y conserva `source: manual`. Las seudo-URL `manual:` no aparecen en el listado y conviven con los registros descargados. Si una misma minuta llegara por las dos vías con contenidos distintos (por ejemplo, un HTML guardado desde el navegador con otro marcado), `scrape` la vuelve a descargar y reemplaza el archivo, como dice D12.
- **Razón:** desbloquea la Fase 2 sin evadir el control de acceso del Banco. Las páginas se obtienen como las obtendría una persona, y la trazabilidad (sha256 y origen manual) queda en el manifest.
- **Límite:** las condiciones de aceptación de la Fase 1 (cobertura de 2007 a hoy y conteo por año plausible) dependen de cuántas minutas se guarden a mano. El conteo por año que imprime `ingest` sirve para revisarlo.

## D15. Inventario y adquisición por fuentes independientes

- **Decisión:** `acquire` guarda un inventario observado en `data/raw/inventory.jsonl`, conserva el manifiesto previo y registra fallos clasificados en `data/raw/acquisition_failures.jsonl`. La cobertura cuenta URLs conocidas por año de publicación; un año sin entradas observadas queda como **desconocido**, no como completo ni como cero minutas esperadas.
- **Fuentes:** el adaptador oficial consulta `robots.txt` y se detiene ante un desafío. Los repositorios institucionales alternativos solo se habilitan en `config.yaml` con `automated_access_verified: true`, índice y host concretos; cada uno verifica `robots.txt`. Los ZIP autorizados requieren `index.jsonl` con `file`, `url`, `kind` y `slug`, sin atribuir URL ni fecha que el índice no traiga. `ingest` admite HTML, PDF y ZIP guardados localmente. Una fuente bloqueada no impide continuar con las demás.
- **Verificación de alternativas (2026-11-04):** se localizaron [un artículo de 2007 en la Revista del Banco](https://publicaciones.banrepcultural.org/index.php/banrep/article/view/9511) y [una réplica de la página de minutas en CloudFront](https://d1b4gd4m8561gs.cloudfront.net/en/minutas). No se pudo verificar de forma fiable sus reglas de acceso automatizado ni que el índice de la revista cubra la serie; por eso ninguna queda configurada por defecto. El repositorio institucional general tampoco confirmó una colección de minutas exhaustiva. Es necesario verificar índice, cobertura y permisos antes de activar un adaptador concreto.
- **Persistencia:** cada archivo válido se escribe atómicamente, se verifica con SHA-256 y se registra de inmediato. Una reanudación omite archivos íntegros y repara los que no coincidan con el checksum. `acquisition_source` es un campo aditivo del manifiesto; `kind: html|pdf`, `url`, `slug`, `listed_date` y `path` siguen disponibles para la Fase 2.
- **Límite:** el inventario actual solo puede crecer con listados accesibles o suministrados localmente. Sin un listado completo no se puede estimar el número total de minutas faltantes desde 2007.

## D16. Copias del Internet Archive (Wayback Machine) para 2012-2026

- **Numeración:** se pidió registrar esto como D14, pero D14 (ingesta manual) y D15 (inventario y adquisición) ya existían en el archivo. Por eso es D16.
- **Por qué es una ruta legítima:** el Internet Archive es una biblioteca digital pública que guarda copias de páginas web y las ofrece para consulta e investigación. `banrep-minutas wayback` solo contacta `web.archive.org`. No pide nada a banrep.gov.co, no pasa por su gestor de bots y no resuelve ni evade ningún captcha: las copias ya existen en el archivo, guardadas por los rastreadores del Internet Archive. El `robots.txt` de `web.archive.org` responde 404 (sin restricciones). El cliente rechaza cualquier URL que no sea de ese host y no sigue redirecciones fuera de él.
- **Cortesía:** una conexión a la vez, pausa mínima de 1 s (`wayback.min_delay_seconds: 1.5`; valores menores a 1 s se rechazan), User-Agent del proyecto, timeout explícito y backoff para errores de red y HTTP 500/502/504. Un **429 o 503 detiene la corrida** (`RateLimitedError`, código de salida 3) sin reintentar, y se guardan el manifest y el reporte parciales.
- **Índice:** `data/raw/wayback_index.json`. Se sembró con la exploración del 2026-11-05 (una copia por URL, la más vieja, por `collapse=urlkey`). `--refresh-index` lo regenera con una sola consulta CDX por prefijo (`wayback.prefixes`), sin `collapse`, para tener todas las copias de cada URL (filtros `statuscode:200` y `mimetype:text/html`). El índice solo se reescribe si las tres consultas terminan.
- **Copia cruda:** se descarga la variante `id_` (`/web/<timestamp>id_/<url>`), que devuelve los bytes originales sin el banner ni los enlaces reescritos de Wayback. Si el archivo redirige a otro timestamp, se registra el timestamp real.
- **Criterio de selección:** para cada URL de minuta, las copias se ordenan por fecha y se toma **la más vieja que tenga el cuerpo de la minuta** (texto ≥ `source.min_body_chars` = 400 caracteres sin enlaces, el mismo umbral de D11) y cuyo título contenga "minuta". El cuerpo se busca en `.field--name-body`, `.field-name-body`, `article` o `main`, según la época del sitio, sin recurrir a todo el `<body>`, para no contar el menú como cuerpo. Se prueban como máximo `max_candidates_per_url` (6) copias por URL. La más vieja es la más cercana a la publicación, y por lo tanto la que menos cambios posteriores puede tener.
- **Radware:** desde 2024 el sitio inserta el script de Radware en todas sus páginas. Una copia de 2026 con el script tenía la minuta completa, y una de 2012 que copió el archivo en agosto de 2024 también. Por eso una copia se descarta como `radware_challenge` solo si tiene las marcas **y** le falta el cuerpo. Las copias válidas que traen el script quedan marcadas con `radware_script_in_page` en el reporte.
- **Registro de descartes:** cada copia rechazada queda en `data/raw/wayback_report.json` con su timestamp y motivo (`radware_challenge`, `no_minute_body`, `not_a_minute_page`, `http_<código>`, `fetch_error`). Las URL que no son minutas también quedan ahí con su motivo: el listado `/es/minutas`, la noticia `junta-directiva-modifica-minutas` y unas 10 URL basura con el texto de la página de bloqueo de Radware pegado (`%0d%0aip...block page`). Esas son las 4 "URL sin año" de la exploración: ninguna es una minuta, así que no se les asigna año. Si una URL de minuta no trae año, el año sale del texto (fecha de reunión), luego de la fecha de publicación y por último de la fecha de la copia, y queda marcada con `url_without_year`. No se adivina.
- **Manifest:** los mismos campos de `scrape` (D12), con `url` = URL canónica `https://www.banrep.gov.co/<ruta>` (sin query, en minúsculas), más `source: wayback`, `snapshot_timestamp`, `wayback_url` y `original_url`. `listed_date` es la fecha de publicación del `<time>` de la página, si existe. Es idempotente por sha256: en una segunda corrida, una URL cuyo archivo coincide queda `cached` y no se pide nada. Los registros de otras fuentes (`scrape`, `ingest`, `acquire`) no se tocan. Si dos URL de minuta comparten slug, la que no consiguió copia válida queda como `alias_skipped` y no cuenta como faltante.
- **Fechas y desfase:** el resumen reporta, para la copia elegida, los días entre la fecha de publicación y la fecha de la copia (mediana y máximo). Cuando la página no trae `<time>` (2014-2022), o la fecha de publicación es una republicación por la migración del sitio (las minutas de 2012-2014 dicen "16 de agosto de 2024"), se usa la fecha de reunión del título o del texto, y el reporte dice qué fecha se usó.
- **Riesgo de procedencia:** la copia es la página tal como la guardó el Internet Archive, no un documento entregado por el Banco. Pudo cambiar después de publicada, la copia puede ser posterior a una corrección y la migración de 2024 pudo reformatear las minutas viejas. Por eso cada registro guarda `wayback_url` y `snapshot_timestamp`, y cualquier cita del reporte final debe decir que el texto viene del Internet Archive. Si se consigue el corpus oficial (derecho de petición), se debe comparar con el texto de Wayback.
- **Consulta indebida al repositorio institucional:** durante la exploración del 2026-11-05 se hizo **una** consulta a la API de búsqueda de `repositorio.banrep.gov.co` (`/server/api/discover/search/objects`) antes de leer su `robots.txt`, que prohíbe `/server` y `/search`. Fue un error de orden. La consulta no se repite y ningún código del proyecto usa esa API.
- **Primera corrida real (2026-11-05):** `wayback --refresh-index` terminó con código 3. archive.org respondió 503 a la segunda consulta CDX (prefijo `banrep.gov.co/es/noticias/minuta`) y la corrida se detuvo sin descargar ninguna copia. El manifest siguió vacío y el índice sembrado no cambió. Hay que relanzar más tarde, con o sin `--refresh-index`.
- **Segunda corrida real (2026-11-12, sin `--refresh-index`):** terminó con el índice sembrado. Descargó 129 copias válidas; 4 URL quedaron sin copia válida y 2 como alias. El reporte es del 2026-11-12 23:38 UTC. La auditoría de ese corpus está en D17.

## D17. Auditoría del corpus de Wayback y riesgo de procedencia

- **Contexto (2026-11-12):** antes de la Fase 2 se auditó el corpus de 129 copias sin tocar la red. Detalle completo, tablas y lista de faltantes en `docs/auditoria_corpus.md`.
- **Decisión:** `banrep-minutas audit` mide, para cada registro `source: wayback` del manifest, el desfase entre la fecha de referencia de la minuta y la fecha de la copia. Lo escribe en el manifest con `snapshot_lag_days`, `lag_reference_date`, `lag_reference_basis` y `provenance_risk` (`true` si el desfase supera `wayback.provenance_risk_days`, 365). La fecha de referencia sigue D16: la de publicación, salvo que falte o sea una republicación (más de 120 días después de la reunión); entonces, la de reunión. Las dos fechas salen del parser de la Fase 2 (D18), no del reporte de Wayback, porque el reporte solo leía `<time>` y dejaba 19 minutas sin referencia.
- **Resultado:** 33 de 129 copias quedan con `provenance_risk: true`: las 19 de 2012-2014 migradas en 2024, 13 de Drupal 7 de 2014-2015 copiadas entre 2018 y 2021, y la de junio de 2017. Ninguna es del periodo de Soto. Los registros de otras fuentes no se tocan.
- **Por qué 365 días:** el umbral separa los dos grupos del corpus sin casos dudosos. Fuera de las 33, el desfase máximo es de 232 días (diciembre de 2021) y casi todas las copias están a menos de 60 días; las 33 marcadas pasan de 900.
- **Uso:** la marca no excluye ninguna minuta. Sirve para (a) una prueba de robustez en la Fase 5 sin estas copias y (b) decidir qué comparar primero si llega el corpus oficial (D10). `minutes_meta.parquet` la trae como columna.
- **Mantenimiento:** una corrida posterior de `wayback` conserva estos campos en los registros `cached`. Si descarga algo nuevo, hay que volver a correr `audit`.
- **Duplicado:** `minutas-12-2014` y `minutas-diciembre-2014` son la misma reunión (2014-12-19), y sus textos coinciden palabra por palabra salvo la firma. La Fase 2 conserva la copia más cercana a la reunión (`minutas-12-2014`, de 2015) y marca la otra con `duplicate_of`, con el mismo criterio de D16.
- **Índice:** el índice en uso sigue siendo el sembrado (una copia por URL). Las cuatro URL sin copia válida y los meses que faltan quedan listados en `docs/auditoria_corpus.md` §5, para reintentar con `--refresh-index` o guardarlos a mano. No se reintentó, porque la tarea pedía no tocar la red.

## D18. Parser de la Fase 2 (`parse_minute_html`)

- **Revisión manual previa (2026-11-12):** antes de escribir reglas se leyó a mano el HTML de minutas reales de cada época: 2012-2014 (`minutas-marzo-2013`, copia de 2024 del sitio migrado), 2015-2017 (`minutas-10-2015`, `minutas-03-2016`, `minutas-08-2017`), 2018-2021 (`minutas-07-2018`, julio de 2019, abril y agosto de 2020, julio de 2021) y 2022-2026 (junio de 2022, marzo de 2024, abril de 2025, julio de 2026). Después se validó el parser contra las 129 copias: la fecha de reunión coincide con la pista del reporte y con el slug en todos los casos, la publicación cae entre 0 y 15 días después de la reunión, y se captura al menos el 90 % del texto del cuerpo en todas.
- **Cuerpo:** el campo de cuerpo del nodo del artículo (`.field-name-body`, `.field--name-body` o `div.body.field` dentro de un elemento con clase `node`). Nunca `<main>`: desde 2019, `<main>` incluye una barra lateral con los nombres de los miembros de la Junta, que un parser ingenuo leería como asistentes. Los bloques laterales del sitio de 2024 usan la misma clase de cuerpo, pero están fuera del nodo y se ignoran.
- **Párrafos:** bloques hoja (`p`, `li`, `h1`-`h6`, `blockquote` y `div` sin bloques dentro), partidos en cada `<br><br>`. En Drupal 7 (2014-2017) la minuta entera es **un solo `<p>`**, con párrafos separados por `<br><br>` y encabezados en `<strong>`. Sin esa partición, minutas como `minutas-06-2014` salían con un solo párrafo. Se descartan los segmentos que son casi todo texto de enlace (listas de adjuntos) y la firma ("Bogotá DC, agosto 3 de 2018"). Las notas de página ("Publicado: 13:43 por problemas tecnológicos", "(Actualización 18/03/2013 16:17)", notas al pie con `*`) se guardan con `kind: note`.
- **Lead:** desde 2022, las primeras frases están en un campo aparte (`field-general-txt`). Se guardan como primer párrafo con `kind: lead`.
- **Encabezados:** `h1`-`h6`, o un segmento corto (≤ 120 caracteres) que no termina en punto y es todo negrita o casi todo mayúsculas. Cada párrafo guarda la última sección vista (`section`), para poder comparar solo la discusión de política entre épocas (consecuencia 1, abajo).
- **Fecha de reunión.** Se prueba en este orden y la regla usada queda en `meeting_date_basis`: (1) `text`, la frase de apertura "El 22 de marzo de 2013 se llevó a cabo"; (2) `title`, "del 18 de marzo de 2016" o "de julio 27 de 2018"; (3) `text_without_year`, "En su sesión del 30 de junio", con el año del slug o de la publicación; (4) `slug`, "30-03-2023", "29-julio-2022" o "abril-30-2020"; (5) `estimated_from_publication`, para las 21 minutas de 2024-2026, que no dicen el día en ninguna parte. Resultado: las 128 reuniones tienen fecha (75 por texto, 25 por título, 7 por slug y 21 estimadas).
- **Estimación:** fecha de publicación menos 2 días hábiles (lunes a viernes, sin festivos), dentro del mes del slug. Se eligió 2 porque minimiza el error en las 41 minutas de 2019-2023 que tienen ambas fechas: error absoluto medio de 1,0 días y 35 de 41 dentro de ±1 día. Con 1 día el error medio es 1,15; con 3, 1,68, y con el último día hábil del mes, 3,0. `docs/fuentes.md` decía "tercer día hábil", pero los datos muestran 1 o 2 días en la mayoría de los casos. En diciembre la estimación sale tarde. Ninguna minuta del periodo de Soto usa la estimación.
- **Fecha de publicación:** el campo "Fecha de publicación" del nodo, en tres formatos: `<time datetime>` (2022 en adelante), `<span content="…">` (2019-2021) y texto plano ("Martes, 06 mayo 2025"). Las páginas de 2014-2018 no la traen. En 2012-2013, la fecha visible es la de la migración (2024-08-16), y `minutes_meta.parquet` la marca con `publication_is_republication`.
- **Asistentes:** la frase "con la presencia del Ministro de Hacienda …, X, el Gerente General, Y y los Directores, A, B y C". Se quitan los cargos y fórmulas ("doctores", "de dedicación exclusiva", "(e)") y se conservan los nombres en orden. La frase existe de mayo de 2012 a mayo de 2020 (75 minutas). No aparece en `minutas-junio-2012`, que empieza directo en la sección 1, ni en abril de 2020, ni de junio de 2020 en adelante; en esos casos `attendees` es `None`. Los nombres se guardan como aparecen ("Echavarria" y "Echavarría", con y sin segundo apellido). El cruce con `board_events` queda para la Fase 5 y debe hacerse por nombre completo, porque "Juan José Echavarría Soto" contiene "Soto".
- **Salida:** `data/interim/minutes.parquet` tiene una fila por párrafo (`minute_id, meeting_date, paragraph_idx, section, kind, text, n_chars`), sin duplicados. `data/interim/minutes_meta.parquet` tiene una fila por registro del manifest, con fechas y su regla, conteos, asistentes, procedencia (`source`, `snapshot_timestamp`, `wayback_url`, `provenance_risk`), `duplicate_of` y `parse_error`. Los registros PDF quedarían con `parse_error: pdf_not_supported`. Hoy no hay ninguno, porque ninguna minuta del corpus es solo PDF.
- **Fixtures:** el fixture sintético `minute_page.html` se reemplazó por una copia real recortada (julio de 2024), y se agregaron copias reales de 2013, 2015, 2019, 2021 y 2025 (`tests/fixtures/README.md`). Cada fixture se parsea igual que su copia completa.
- **Consecuencias para el análisis** (detalle en `docs/auditoria_corpus.md` §6):
  1. De junio de 2019 a marzo de 2021, las minutas omiten la sección de contexto macroeconómico y bajan de unas 1.300 a entre 200 y 670 palabras. El cambio cae dentro del periodo de Soto. Las métricas de la Fase 4 deben reportarse también restringidas a la sección de discusión, y la Fase 5 debe tratar el cambio de formato como confusor.
  2. La asistencia cubre 15 de las 28 minutas del periodo de Soto. Según D4, el tratamiento usa la asistencia donde existe y las fechas donde no.

## D19. Alcance completo y publicación en dos niveles

- **Decisión (2026-11-12):** el alcance de `docs/roadmap.md` se mantiene completo. Se conservan la regresión segmentada con HAC, el event study, las pruebas de quiebre estructural, los placebos (otros cambios de Junta y fechas aleatorias), el bootstrap, los controles y la robustez. No se aplicó ningún recorte, así que no hubo nada que revertir.
- **Razón:** deja abierta la opción de escribir un paper. Sin placebos ni pruebas de quiebre, el resultado no se distingue de una narrativa atractiva (D5, D7).
- **Base de la Fase 5:** la especificación principal usa el núcleo comparable (discusión y decisión de política). La minuta completa queda como robustez. En las dos, `format_regime` entra como control, porque el formato cambia de junio de 2019 a marzo de 2021, dentro del periodo de Soto (D18, consecuencia 1).
- **Publicación en dos niveles:** (a) descriptivo, para el público general: series con el periodo de Soto sombreado y los cambios de formato marcados, tabla por periodo, gráfico del placebo, palabras que más cambian de frecuencia y un README en lenguaje descriptivo; (b) técnico, para quien quiera auditar o escribir: tablas completas de la Fase 5 y `docs/reporte.md`. El nivel descriptivo se suma al técnico, no lo reemplaza, y sigue D7: describe asociaciones.
- **Orden de trabajo:** primero las fases 1 a 3 y las métricas clave de la Fase 4 (MATTR, MTLD, longitud de oración, Fernández-Huerta, densidad numérica y términos técnicos). Embeddings y BERTopic van al final y son opcionales: si se atrasan, las fases 5 y 6 avanzan con las métricas clave.

## D20. El título no es criterio de rechazo; copias rechazadas guardadas; `wayback --only`

- **Contexto:** la única copia de julio de 2025 tenía cuerpo (10.492 caracteres) y se rechazó como `not_a_minute_page` porque su título no decía "minuta" (`docs/auditoria_corpus.md` §5). Las copias rechazadas no se guardaban, así que comprobarlo exigía volver a descargarla.
- **Decisión 1, criterio:** `evaluate_snapshot` ya no rechaza por título. Una copia es válida si tiene el cuerpo de la minuta (D16). Un título sin "minuta" solo deja la marca `title_without_minuta` en el reporte. La URL ya pasó por `classify_url`, que exige una ruta de minuta, así que el título no aporta un filtro adicional útil: desde 2023 el `<h1>` es un titular de prensa.
- **Decisión 2, copias rechazadas:** toda copia rechazada que respondió HTTP 200 se guarda en `data/raw/rejected/<slug>/<timestamp>.html`. Va con su propio manifest, `data/raw/rejected/manifest.jsonl`, con una línea por URL y timestamp: `url, slug, snapshot_timestamp, original_url, wayback_url, fetched_at, status: rejected, reason, body_chars, path, sha256`. En la corrida siguiente la copia se reevalúa desde disco, sin pedirla otra vez, si su sha256 coincide. Si el criterio nuevo la acepta, sale del almacén y pasa a `data/raw/html/` con la marca `accepted_from_rejected_store`. Los errores HTTP y de red no se guardan como archivo: se vuelven a pedir.
- **Por qué un manifest aparte:** el manifest principal tiene una fila por URL y alimenta la Fase 2, `audit`, `ingest` y `coverage`. Meter ahí copias rechazadas, varias por URL, rompería esa llave y obligaría a filtrarlas en cada consumidor. El motivo queda igual en un manifest, con el mismo formato y los mismos campos de D12.
- **Decisión 3, `--only <slug>`:** procesa solo la URL de minuta con ese slug. El resto del reporte se conserva tal como estaba. Si ninguna URL del índice tiene ese slug, el comando falla antes de hacer cualquier petición.
- **Corrida (2026-11-12):** `banrep-minutas wayback --only minutas-banrep-julio-2025`, una sola vez: una petición a archive.org (`20250806003700`), sin 429 ni 503. Se descargó la minuta de la reunión del 31 de julio de 2025 (tasa en 9,25 %, decisión por mayoría). El `<h1>` es "La Junta Directiva del Banco de la República decidió por mayoría mantener inalterada la tasa de interés de política monetaria en 9,25%". El manifest solo ganó ese registro. Después se corrieron `audit` y `parse`: 130 registros y 129 reuniones, sin errores.
- **Riesgo:** sin el filtro de título, una página distinta con más de 400 caracteres de cuerpo en una URL de minuta pasaría como válida. Se mitiga con la marca `title_without_minuta`, que hay que revisar a mano: hoy solo la tiene julio de 2025, y se revisó.

## D21. Tratamiento, régimen de formato y núcleo comparable

- **Módulo:** `src/banrep_minutas/regimes.py` (funciones puras). `parse_all` las aplica y escribe las columnas en `minutes_meta.parquet` y `minutes.parquet`. Los párrafos usan ahora como `minute_id` el slug del manifest, la misma llave que la tabla meta.
- **Tratamiento (D4 por fechas):** si la minuta trae lista de asistencia, `focal_present` sale de la lista, con `treatment_basis: attendance`. Si no, sale de las fechas de `board_events`: entrada ≤ reunión < salida, con `treatment_basis: dates`. La comparación con la lista exige el nombre completo en orden ("Carolina Soto" coincide con "Carolina Soto Losada", no con "Juan José Echavarría Soto"). `regime` toma los valores `pre`, `focal`, `focal_absent` (en el cargo, pero ausente según la lista), `between` y `post`. `attendance_agrees_with_dates` compara las dos fuentes donde existen ambas.
- **Transición:** según `transition_meetings` (1), se marca la primera reunión en o después de cada fecha de entrada o salida: 2018-07-27 y 2021-09-30. Se marca, no se borra. La Fase 5 decide si excluirla.
- **Resultado:** 28 reuniones `focal`, 15 por asistencia y 13 por fechas, que son las cifras de D18. En las 75 minutas con lista, la lista coincide con las fechas. Hay 61 `pre` (una por fechas: `minutas-junio-2012`, sin lista) y 40 `post`.
- **Núcleo comparable:** la discusión y la decisión de política son el único bloque presente en todas las épocas. Cada párrafo recibe `block` (`core`, `context`, `lead`, `note` o `attendance`) y `in_core`. Reglas:
  1. Bajo un encabezado de discusión o decisión: `core`. Bajo uno de contexto (contexto, antecedentes, situación inflacionaria, subsecciones a.-d.): `context`. Un párrafo que empieza con el encabezado pegado ("2. DISCUSIÓN Y OPCIONES DE POLÍTICA Los miembros…", julio de 2016) abre el núcleo.
  2. Sin encabezado, o con uno desconocido (marzo de 2023 tiene un titular leído como encabezado), se aplica una regla de contenido: es contexto hasta el primer párrafo de deliberación ("directores", "miembros de la Junta", "votaron", "por unanimidad", "la decisión adoptada"…), y núcleo desde ahí. Una frase de apertura de contexto ("tuvo en cuenta los siguientes elementos", "revisó la última información") vuelve a contexto. Esto es necesario porque desde 2021 la minuta puede abrir con un resumen del voto, seguir con los elementos y terminar con la deliberación.
  3. El lead (2022 en adelante) queda fuera del núcleo: no existe en las otras épocas, y el voto se repite en el cuerpo.
- **Validación:** se revisaron a mano los bloques de minutas de cada formato (mayo de 2014, julio de 2016, agosto y diciembre de 2020, julio de 2021, octubre de 2022, marzo y octubre de 2023, abril de 2026). Ninguna de las 129 reuniones queda con núcleo vacío. La mediana de palabras del núcleo es 790 (2012-2014), 414 (2014-2019), 373 (2019-2020), 348 (2020-2021) y 850 (desde 2021). **El núcleo también cambia de largo**: sigue haciendo falta MATTR o MTLD y el control `n_tokens` (D2).
- **Régimen de formato:** `config.yaml` → `format_regimes`, donde `start` es la fecha de la primera reunión con el formato nuevo. Cada minuta se clasifica además por su propio texto (`format_regime_text`): `long` si tiene subsecciones a.-d., `standard` si tiene el encabezado "contexto macroeconómico", `short` si tiene menos de 100 palabras de contexto y `elements` si no tiene encabezados pero sí contexto. `format_regime_agrees` dice si esa clase está entre los `text_formats` de su régimen. Coincide en las 129 reuniones.

  | Régimen | Desde | Lo que muestra el texto |
  |---|---|---|
  | `long_2012` | (2012-05-28) | Antecedentes con subsecciones a.-d.; contexto de unas 2.500 palabras |
  | `standard_2014` | 2014-05-30 | 1. Contexto macroeconómico, 2. Discusión, 3. Decisión |
  | `short_2019` | 2019-06-21 | Sin contexto (menos de 30 palabras, salvo julio de 2020 con 78) |
  | `mixed_2020` | 2020-08-31 | 4 de 7 minutas traen un contexto breve (113-342 palabras) y las otras no |
  | `elements_2021` | 2021-04-30 | Sin encabezados; contexto como lista de elementos (210-700 palabras) |

- **Corrección a D18 y a la auditoría §6:** el texto confirma dos de las fechas de cambio: el 2019-06-21 (desaparece el contexto) y el 2021-04-30 (el contexto vuelve de forma estable). El tramo de agosto de 2020 a marzo de 2021 no es "sin contexto": es mixto. Por eso se separa como `mixed_2020`, en lugar de extender `short_2019` hasta marzo de 2021. El primer régimen arranca el 2007-01-01 porque 2007-2011 no tiene corpus. Si esas minutas llegan, la verificación por texto dirá si encajan.

## D22. Preprocesamiento: oraciones, sílabas y boilerplate

- **Oraciones:** se segmentan con spaCy `es_core_news_md`, con el parser y sin NER ni lematizador. spaCy corta después de abreviaturas frecuentes en el corpus ("pbs.": 24 casos, "p.b.": 18, "pb.": 9, "pp.", "vs."). `merge_false_splits` une el corte cuando el trozo siguiente empieza en minúscula o con puntuación, o cuando el anterior termina en una abreviatura conocida y el siguiente no empieza en mayúscula. Un paréntesis de cierre vuelve a la oración anterior, y el resto se juzga solo: "(pb.) En su discusión…" son dos oraciones; "(p.b.) la tasa…", una. Los marcadores de lista ("(iii)", "ii.", "2.") se pegan a su ítem. Sin spaCy, `split_sentences` usa un regex que solo corta antes de mayúscula. Los tests del regex y de la unión no necesitan spaCy; el de spaCy se salta si el modelo no está instalado.
- **Instalación:** se instalaron `spacy` 3.8 y `es_core_news_md`, sin el resto del extra `.[nlp]`: sentence-transformers y BERTopic traen torch y solo hacen falta para las métricas opcionales de la Fase 4.
- **Sílabas:** `count_syllables_es` cuenta núcleos vocálicos. Dos vocales fuertes (a, e, o), o una í/ú tildada junto a una fuerte, forman hiato. Débil con débil es diptongo aunque lleve tilde ("veintiún", "construí"). La u de que/qui/gue/gui es muda, la ü no. La y final es vocal ("hoy", "muy"). La h cuenta como consonante. Los 47 casos del test incluyen diptongos, hiatos, triptongos y la u muda. Límite conocido: no separa prefijos ("subrayar") ni maneja extranjerismos. Para Fernández-Huerta, que promedia sobre todo el texto, el error es pequeño.
- **Boilerplate:** la unidad es la oración. Su llave normalizada pasa a minúsculas, quita tildes, reemplaza las cifras por 0 y los meses por `<m>`. Una oración es boilerplate si su llave aparece en 5 o más minutas (`preprocess.boilerplate_min_minutes`, cerca del 4 % del corpus) y tiene al menos 4 palabras. Se **marca**, no se borra: las métricas de la Fase 4 se calculan sin estas oraciones, y la versión completa queda como robustez. Resultado: 262 de 6.943 oraciones (49 de asistencia, 111 de contexto, 79 del núcleo y 23 del lead). Las del núcleo son fórmulas de decisión ("La Junta Directiva por unanimidad consideró mantener la tasa… en 0%") y cierres fijos ("la política monetaria dependerá de la nueva información disponible").
- **Por qué la oración y no el párrafo:** varias fórmulas viven dentro de párrafos con texto propio, y a nivel de párrafo no se detectarían. Un párrafo repetido entero queda cubierto, porque sus oraciones se repiten.
- **Salida:** `banrep-minutas preprocess` escribe `data/interim/sentences.parquet` con `minute_id, meeting_date, paragraph_idx, sentence_idx, block, in_core, boilerplate, text, tokens, n_tokens, n_syllables, n_numbers`. Hoy son 6.943 oraciones en 129 minutas. Las del núcleo sin boilerplate son 2.492, con 31,3 palabras por oración y 2,15 sílabas por palabra en promedio.
- **Pendiente:** la lematización es opcional y no bloquea las métricas clave (D19).

## D23. Métricas clave de la Fase 4: cuatro versiones, textos cortos, léxico técnico y revisión del núcleo

- **Cuatro versiones por métrica:** cada métrica se calcula sobre el núcleo comparable (`core`) y sobre la minuta completa (`full`), y en cada caso con boilerplate (`_all`) y sin él (`_clean`). La especificación base de la Fase 5 será `core_clean`. Las otras tres son robustez. Las columnas se llaman `<métrica>_<versión>`, y `data/processed/metrics_columns.csv` dice de qué texto sale cada una.
- **"Minuta completa" excluye la lista de asistentes.** La lista solo existe de mayo de 2012 a mayo de 2020 (D18) y son nombres propios. Incluirla subiría la variedad léxica justo en los años previos a la salida de Soto y fabricaría un efecto de formato. El lead (2022 en adelante) sí entra, porque es texto redactado. El parámetro es `features.full_minute_excluded_blocks`.
- **Textos cortos:** MATTR es NaN con menos de 100 tokens (`lexical.mattr_window`) y MTLD con menos de 200 (`lexical.min_tokens`). Cada uno lleva una bandera `*_short_*`. No se imputa. Esto se reporta antes de calcular (`banrep-minutas features` lo imprime y `metrics_report.md` lo guarda). Resultado, núcleo sin boilerplate:

  | Régimen de formato | Minutas | < 100 tokens | < 200 tokens | Cuáles |
  |---|---|---|---|---|
  | `long_2012` | 19 | 0 | 0 | |
  | `standard_2014` | 49 | 0 | 2 | octubre de 2014 (148), enero de 2015 (199) |
  | `short_2019` | 11 | 0 | 1 | 30 de abril de 2020 (180) |
  | `mixed_2020` | 7 | 1 | 2 | 31 de agosto de 2020 (77), 25 de septiembre de 2020 (194) |
  | `elements_2021` | 43 | 0 | 0 | |

  Con boilerplate, enero de 2015 pasa de 200 (213 tokens), así que quedan 4. La minuta completa nunca baja de 200 tokens (mínimo 209). **Tres de los cuatro núcleos cortos con boilerplate son del periodo de Soto** (abril, agosto y septiembre de 2020). Con 28 minutas `focal`, perder hasta 3 en MTLD no es despreciable. La Fase 5 debe reportar cuántas observaciones entran en cada estimación, y la versión `full` sirve de contraste porque no pierde ninguna.
- **Léxico de términos técnicos:** está en `lexicons/technical_terms.csv`, versionado, con 100 términos en 8 categorías (instrumento, inflación, actividad, externo, financiero, fiscal, laboral, análisis). Cada fila trae `source`, el número de núcleos y de minutas completas en que aparece y su primer y último año.
  - `source = ngrama_frecuente_nucleo` (58 términos): salió de los 3.000 n-gramas (1 a 3 palabras) presentes en más minutas en el núcleo sin boilerplate.
  - `source = candidato_manual` (42 términos): término de política monetaria propuesto a mano y conservado solo si aparece al menos una vez en el corpus.
  - **No se citan glosarios externos que no se pudieron consultar:** banrep.gov.co bloquea el acceso automatizado (D10). La columna `external_reference` queda vacía para llenarla al revisar, y `reviewed` está en `no`.
  - Excluidos a propósito: las unidades ("pb", "pbs", "puntos básicos"), porque miden cómo se reportan las cifras, que ya cubre la densidad numérica, y la abreviatura cambia de estilo en 2015. También "incertidumbre", que es una palabra común y pertenece al léxico de cautela. Descartados por no aparecer en ningún texto: "encajes", "forward guidance", "pass-through", "transmisión cambiaria", "ciclo económico", "choques de demanda", "spread", "margen de intermediación", "modelo de pronóstico".
  - El conteo usa coincidencia del término más largo, sin tildes y sin solapes: "tasa de interés de política" cuenta una vez, no también como "tasa de interés".
  - Hay dos medidas. `technical_density` son ocurrencias por cada 100 tokens. `technical_types` son términos distintos, un conteo que crece con la longitud (Spearman 0,72-0,83 con `n_tokens`): no se usa sin controlar por longitud.
- **Correlación con `n_tokens`** (Spearman, `metrics_length_correlations.csv`): MATTR está entre -0,14 y 0,11, así que la ventana resuelve la dependencia de la longitud. MTLD da 0,22-0,29 en el núcleo y cerca de 0 en la minuta completa. La longitud de oración da 0,33 en el núcleo. Fernández-Huerta cambia de signo según el texto (-0,30 en el núcleo, 0,34 en la minuta completa). `log(n_tokens)` sigue siendo un control obligatorio en la Fase 5 (D2).
- **Con y sin boilerplate:** la correlación de rangos entre las dos versiones es de 0,95 o más en todas las métricas. En el núcleo de `post` son idénticas, porque desde 2021 el núcleo no tiene oraciones repetidas en 5 o más minutas. En promedio por régimen, ninguna diferencia entre `pre`, `focal` y `post` cambia de signo al quitar el boilerplate. La que más se mueve es MTLD en el núcleo: la diferencia `focal` - `pre` pasa de 8,5 con boilerplate a 9,5 sin él. Esto es descriptivo y no controla por formato: no es un resultado de la Fase 5.
- **Artefactos visibles en las figuras exploratorias** (`outputs/figures/exploratory/`, no versionadas):
  - En `standard_2014`, el núcleo es corto (mediana de 414 palabras, D21) y concentra términos técnicos: su densidad técnica llega a 6 por cada 100 tokens, mientras la minuta completa ronda 3.
  - En la densidad técnica, el núcleo y la minuta completa no se mueven igual entre periodos: en el núcleo, `focal` queda por debajo de `pre`; en la minuta completa, por encima. Hay que controlar por `format_regime`.
- **Revisión manual del núcleo:** `banrep-minutas review-core` escribe `docs/revision_nucleos.md`. Es una muestra de 10 reuniones con semilla `random_seed`: 2 por régimen de formato, al menos una de 2019-2021 y al menos una sin encabezados. Si la muestra no cumple las condiciones, se vuelve a sortear con el mismo generador, así que el resultado depende solo de los datos y de la semilla. Cada minuta muestra cada párrafo junto a lo que quedó en el núcleo y trae una casilla para marcar. El documento incluye el texto completo de 10 minutas públicas. Se versiona igual que los fixtures (D6 excluye el corpus completo, no extractos para revisión).
- **Código:** las funciones puras siguen en `features.py` (`mean_sentence_length`, `per_100_tokens`, `fold`, `compile_lexicon`, `lexicon_matches`). El pipeline con I/O está en `metrics.py`, y `features.build_metrics_table`, que era un stub con I/O, pasa allí para que `features.py` siga sin I/O.
- **Archivos versionados en `data/processed/`:** además de `metrics_by_minute.csv` (D6), se versionan `metrics_length_correlations.csv`, `metrics_columns.csv` y `metrics_report.md`. Son tablas derivadas y pequeñas, y no contienen texto de las minutas.

## D24. Sensibilidad del léxico técnico, unidades finas y métricas complementarias

### Léxico técnico: tres variantes y hash

- La densidad técnica se calcula con el léxico completo (`technical_density_*`), solo con los 42 candidatos manuales (`technical_manual_density_*`) y solo con los 58 términos derivados del corpus (`technical_corpus_density_*`). El resumen por periodo está en `data/processed/technical_lexicon_sensitivity.csv` y en `metrics_report.md`.
- **Resultado:** el signo de "durante − antes" no cambia con ningún léxico ni en ninguna versión del texto. En el núcleo, durante Soto la densidad es menor que antes; en la minuta completa, mayor. El léxico del corpus reproduce siempre el orden del léxico completo. **Los 42 candidatos manuales no**, y lo cambian en 3 de las 4 versiones del texto:
  - **`core_clean`:** pasa de "antes > durante > después" a "antes > después > durante".
  - **`full_clean` y `full_all`:** pasa de "después > durante > antes" a "durante > después > antes".

  Es decir, con los términos manuales lo que se invierte es "después − durante". Su densidad es baja (unas 0,5 por cada 100 tokens), así que pocas ocurrencias mueven el resultado. **Conclusión:** la diferencia entre antes y durante no depende de la elección de términos. La comparación entre durante y después sí, y no debe interpretarse sin revisar a mano los candidatos manuales.
- **Hash:** `metrics_by_minute.csv` trae `technical_lexicon_sha256`, `hedging_lexicon_sha256` y `adversatives_lexicon_sha256`. Son el SHA-256 de cada archivo con los finales de línea normalizados a LF, para que Git en Windows (CRLF) no cambie el hash. Valores de esta corrida: técnico `b215ff47…`, cautela `e423c37b…`, adversativos `5970b3f0…` (completos en `metrics_report.md`).
- **Congelar antes de la Fase 5:** los léxicos se revisan y se cierran antes de estimar. Después, cualquier cambio de un léxico exige un hash nuevo, una entrada en este archivo y volver a correr todas las especificaciones. Está anotado en `config.yaml`, en `metrics_report.md` y en el roadmap.

### Unidad "segmento"

- **Definición:** bloques consecutivos de 100 tokens del núcleo comparable, sin solaparse. El resto incompleto de cada minuta se descarta. Se calcula en el núcleo sin y con boilerplate. Salen 1.451 filas en `data/processed/segments_core.csv`, con una mediana de 10 segmentos por minuta. La minuta del 31 de agosto de 2020 (77 tokens) no aporta ningún segmento.
- **Medidas:** TTR y MATTR. Como todos los segmentos miden lo mismo, el TTR es comparable entre ellos sin corrección por longitud. La ventana de MATTR dentro del segmento es de 50 tokens (`features.segment_mattr_window`): con una ventana de 100, el MATTR sería igual al TTR.
- **Comparación por periodo:** las diferencias se acompañan de un intervalo del 95 % por bootstrap que remuestrea minutas, no segmentos, porque los segmentos de una minuta no son independientes. Se usan 2.000 réplicas con semilla 42. Es descriptivo: los controles y los placebos son de la Fase 5. Los resultados están en `data/processed/segment_contrasts.csv`.

### ¿Aguanta en los segmentos el MTLD alto durante Soto?

| Medida (núcleo sin boilerplate) | Durante − antes | IC 95 % (bootstrap por minuta) | Dentro de `standard_2014` (mismo formato) |
|---|---|---|---|
| MTLD por minuta | +9,5 (56,4 → 65,9) | 5,0 a 14,4 | +13,7 (7,5 a 19,2) |
| MATTR por minuta (ventana de 100) | +0,022 | 0,012 a 0,032 | +0,036 (0,026 a 0,047) |
| MATTR por segmento (ventana de 50) | +0,018 (0,751 → 0,769) | 0,008 a 0,028 | +0,027 (0,010 a 0,040) |
| TTR por segmento | +0,010 (0,657 → 0,667) | −0,001 a 0,022 | +0,022 (0,000 a 0,040) |

- **La dirección se mantiene:** durante Soto el núcleo es más variado que antes en todas las medidas, y "después − durante" es negativo. Con el MATTR por segmento, el intervalo no incluye el cero. Con el TTR por segmento sí lo roza: el efecto es pequeño, del orden de 1 palabra distinta más por cada 100.
- **El mismo formato descarta parte del confusor.** Dentro de `standard_2014`, el único formato con minutas de antes (42) y de durante (7, de julio de 2018 a mayo de 2019), la diferencia es incluso mayor. Así que la subida no se explica solo por el cambio de formato de 2019.
- **Límites:** solo hay 7 minutas de Soto en ese formato. La pandemia y otros cambios de la Junta coinciden con el periodo. El bootstrap no controla por nada. Hasta la Fase 5, esto es una asociación descriptiva.
- Con boilerplate, los resultados son prácticamente iguales: +0,019 en el MATTR por segmento y +0,011 en el TTR por segmento, con un intervalo de 0,000 a 0,022.

### Párrafos sin variedad léxica

- `data/processed/paragraph_metrics.csv` tiene 2.430 párrafos, sin la lista de asistentes. Para cada uno trae longitud media de oración, Fernández-Huerta, densidad numérica y densidad técnica, con todas las oraciones (`_all`) y sin boilerplate (`_clean`). También trae `block`, `in_core` y el número de oraciones de boilerplate.
- **Por qué los párrafos no llevan TTR, MATTR ni MTLD:** el párrafo mediano del núcleo tiene 63 tokens. Solo el 28 % llega a 100 tokens (la ventana de MATTR) y solo el 10 % a 200 (el mínimo de MTLD). Un TTR de párrafo dependería de su longitud (D2), que cambia con el formato. Un MATTR de párrafo dejaría fuera más de dos tercios de los párrafos, y no al azar: los cortos se concentran en los formatos de 2019-2021. Para variedad léxica a nivel fino, la unidad es el segmento, que tiene longitud fija.

### Métricas complementarias

- **Léxicos de cautela y adversativos:** `lexicons/hedging_terms.csv` (48 términos) y `lexicons/adversatives_terms.csv` (15 términos). Cada término trae su fuente y su frecuencia en el corpus.
  - Fuentes de cautela: la taxonomía de Hyland (1998) (modales, verbos, adverbios y adjetivos epistémicos), los aproximadores de Salager-Meyer (1994) y el condicional de conjetura de RAE y ASALE (2009).
  - Fuentes de adversativos: las conjunciones adversativas y concesivas de RAE y ASALE (2009) y los conectores contraargumentativos de Martín Zorraquino y Portolés (1999). "En contraste" es un candidato manual.
  - Excluidos a propósito:
    - "consideran" y "consideraron": en las minutas atribuyen opiniones ("los directores consideraron que…"), no matizan.
    - "algo": ambiguo entre pronombre y atenuador.
    - "con todo": casi siempre es "con todo el…", no concesivo.
    - "por otra parte" y "por otro lado": son ordenadores aditivos, no de contraste.
    - "mientras" sin "que": suele ser temporal.
    - "incertidumbre": corrige lo dicho en D23. Es un tema, no un marcador epistémico, así que no entra en ningún léxico.
    - Los términos sin ninguna ocurrencia en el corpus.
  - "aún cuando" se fusionó con "aun cuando": sin tildes son el mismo término, y el validador del léxico rechaza duplicados.
  - Las dos densidades son ocurrencias por cada 100 tokens. Su correlación con la longitud es baja (Spearman de 0,00 a 0,23).
- **Subordinación:** `preprocess` vuelve a analizar con spaCy cada oración final (`n_subordinate` en `sentences.parquet`) y cuenta las cláusulas dependientes de UD (`advcl`, `acl`, `acl:relcl`, `ccomp`, `csubj`). La métrica es subordinadas por oración.
  - `xcomp` no se cuenta: en español suele ser un infinitivo tras un verbo modal ("podría bajar"), y el modelo también lo asigna a algunas completivas.
  - **Límite:** depende de la precisión del parser, que no se validó a mano. Correlaciona con la longitud del núcleo (Spearman 0,32), como es de esperar, porque las oraciones largas tienen más cláusulas.
- **Novedad de bigramas:** es la proporción de tipos de bigrama de la minuta, dentro de cada oración, que no aparecen en las 8 minutas anteriores (`features.novelty_history`, alrededor de un año). Las primeras 8 minutas quedan en NaN. Usar menos historia haría que esas minutas parecieran más novedosas.
- **Similitud TF-IDF con la minuta anterior:** coseno entre vectores TF-IDF de palabras, con `sublinear_tf` y el IDF ajustado sobre todas las minutas de la misma versión del texto. La primera minuta queda en NaN.
  - `days_since_previous` marca los huecos del corpus: el máximo es de 147 días, antes de abril de 2014, por las minutas que faltan (`docs/auditoria_corpus.md`). En ese caso, "la minuta anterior" no es la reunión anterior.
  - **Artefacto:** de 2019 a 2021 (formatos `short_2019` y `mixed_2020`) la similitud salta de 0,2 a 0,7 entre minutas consecutivas. Eso coincide con el periodo de Soto y con minutas que alternan entre traer contexto y no traerlo. Esta métrica necesita `format_regime` como control más que ninguna otra.
- **Con y sin boilerplate:** de 28 combinaciones de métrica y ámbito, el orden de los periodos cambia en dos:
  - densidad técnica manual en el núcleo: después y durante se invierten;
  - MTLD de la minuta completa: antes y después se invierten, por menos de 1 punto.

  En las dos, durante Soto queda en la misma posición relativa respecto del periodo anterior. Ningún signo de "durante − antes" cambia.
- **El núcleo y la minuta completa discrepan en varias métricas.** Ejemplos: la cautela y los adversativos son más altos durante Soto en el núcleo y más altos antes en la minuta completa. La similitud TF-IDF también se invierte. La especificación base sigue siendo el núcleo, que es el texto comparable entre épocas. La minuta completa mezcla el contexto macroeconómico, cuyo largo cambia con el formato (D21).
- **Embeddings y BERTopic** siguen siendo opcionales y no se implementaron (D19).

## D25. Fase 5, tanda 1: etiquetas, identificación y regresión segmentada

### Etiquetas de régimen

- `analysis.label_regimes` recalcula el régimen de cada reunión a partir de la lista de asistentes, si la minuta la trae, o de las fechas de `config.yaml`, si no la trae. Usa las mismas funciones de `regimes.py` que `parse` (D21). La columna `treatment_basis` dice qué fuente se usó.
- Al cargar los datos, `analyze` comprueba que estas etiquetas coinciden con las que `parse` guardó en `minutes_meta.parquet`. Si no coinciden, se detiene.
- La reunión de transición (la primera en o después de la entrada y de la salida: 2018-07-27 y 2021-09-30) recibe `analysis_regime = transition`, queda con `in_base_sample = False` y **no se borra**. La tanda 2 la vuelve a incluir como robustez.

### Identificación (`docs/identificacion.md`, generado)

| Régimen | `long_2012` | `standard_2014` | `short_2019` | `mixed_2020` | `elements_2021` |
|---|---|---|---|---|---|
| pre | 19 | 42 | 0 | 0 | 0 |
| Soto | 0 | 6 | 11 | 7 | 3 |
| transición | 0 | 1 | 0 | 0 | 1 |
| post | 0 | 0 | 0 | 0 | 39 |

- **Solo dos comparaciones tienen minutas de ambos lados dentro de un mismo formato:**
  - la entrada, en `standard_2014`: 42 minutas de antes contra 6 de Soto;
  - la salida, en `elements_2021`: 3 minutas de Soto contra 39 de después.
- `short_2019` y `mixed_2020` son 100 % Soto. Con efectos fijos de formato, sus 18 minutas no aportan a los saltos de nivel (los absorbe su efecto fijo), solo a la pendiente dentro del periodo de Soto. **El salto de la especificación base sale, en la práctica, de 6 minutas en la entrada y de 3 en la salida.**

### Especificación

- **Modelo:** regresión segmentada (series de tiempo interrumpidas) por MCO:

  `y = a + b·t + c1·D1 + d1·(t − T1)·D1 + c2·D2 + d2·(t − T2)·D2 + efectos fijos de formato + g·log(n_tokens) + e`

  - **Variables:** t son los años desde la entrada (T1 = 2018-07-26). T2 = 2021-08-27 es la salida. D1 vale 1 desde la entrada y D2 desde la salida.
  - **Pendientes:** b es la tendencia previa. La pendiente de Soto es b + d1 y la de después, b + d1 + d2.
  - **Niveles:** c1 es el salto en la entrada (Soto − antes) y c2 el salto en la salida (después − Soto). **"Durante − después" es −c2**: la recta de Soto menos la de después, en la fecha de salida. Así la salida se reporta igual que la entrada.
- **Datos:** núcleo sin boilerplate (`*_core_clean`). Métricas: MATTR y MTLD por minuta, y TTR por segmento (D24). `log(n_tokens)` es el del núcleo de la minuta, también en los segmentos. La densidad técnica queda fuera hasta que se congelen los léxicos (D24).
- **Errores:**
  - Por minuta: HAC (Newey-West) con `analysis.hac_maxlags = 2`, sobre las minutas ordenadas por fecha.
  - Por segmento: **agrupados por minuta**, no HAC. Los unos 10 segmentos de una minuta no son una serie de tiempo, y un HAC de 2 rezagos sobre segmentos ordenados subestimaría la dependencia entre ellos.
- **Intervalos:** del 95 %. Los niveles y las pendientes por régimen son combinaciones lineales de los coeficientes (`t_test` de statsmodels).
- **Especificaciones** (`analysis.SPECS`):
  1. `base`: todas las minutas, con efectos fijos de formato y `log(n_tokens)`.
  2. `base_sin_formato`: igual, sin efectos fijos de formato. Sirve para ver cuánto cambia; no es la especificación base.
  3. `standard_2014_nivel_pendiente`: solo `standard_2014`, con nivel y pendiente propios en la entrada.
  4. `standard_2014_nivel`: solo `standard_2014`, con salto de nivel en la entrada y tendencia común. Con 6 minutas de Soto, una pendiente propia se ajusta casi al ruido.
  5. `elements_2021_nivel`: solo `elements_2021`, con salto de nivel en la salida y tendencia común. Con 3 minutas de Soto no se puede estimar una pendiente propia.
- **Salidas** en `outputs/tables/`: `its_estimates.csv` (cantidades con intervalo y n por régimen), `its_coefficients.csv`, `identification_counts.csv` e `its_summary.md`. Se versionan: son tablas derivadas, sin texto de las minutas.

### Resultados (descriptivos de la tanda 1; sin placebos todavía)

| Cantidad (núcleo sin boilerplate) | `base` | `base_sin_formato` | Dentro del formato |
|---|---|---|---|
| MTLD, entrada (Soto − antes) | +7,8 [−1,9; 17,5] | +14,8 [6,1; 23,5] | `standard_2014`: +9,9 [0,7; 19,0] solo nivel; +4,0 [−6,7; 14,7] con pendiente |
| MTLD, durante − después | +23,0 [14,1; 31,8] | +16,3 [8,3; 24,3] | `elements_2021`: +21,7 [13,1; 30,4] |
| MATTR, entrada | +0,020 [0,001; 0,039] | +0,038 [0,021; 0,055] | `standard_2014`: +0,020 [0,005; 0,035] solo nivel |
| MATTR, durante − después | +0,037 [0,019; 0,055] | +0,027 [0,012; 0,043] | `elements_2021`: +0,036 [0,021; 0,051] |
| TTR por segmento, entrada | +0,001 [−0,025; 0,027] | +0,019 [−0,006; 0,043] | `standard_2014`: −0,000 [−0,028; 0,028] solo nivel |
| TTR por segmento, durante − después | +0,047 [0,025; 0,069] | +0,033 [0,013; 0,053] | `elements_2021`: +0,046 [0,025; 0,066] |

- **Entrada:** con tendencia previa y controles, el salto de MTLD baja de +9,5 (diferencia simple, D24) a +7,8, y su intervalo incluye el cero. Dentro de `standard_2014` solo sobrevive si se impone una tendencia común, y por poco. Con la tendencia previa, el salto en el TTR por segmento desaparece (+0,001). En la especificación base la tendencia previa es positiva: 1,4 puntos de MTLD por año, con un intervalo que incluye el cero, y 0,005 de MATTR por año, con un intervalo que lo excluye. Parte de la diferencia simple venía de esa tendencia. **El aumento de variedad léxica en la entrada no se sostiene con firmeza.**
- **Salida:** durante Soto el núcleo es más variado que después en las tres métricas y en todas las especificaciones, con intervalos lejos del cero. Pero dentro de `elements_2021` todo descansa en **3 minutas de Soto (abril, junio y julio de 2021)**. Son también las primeras 3 del formato nuevo. Un efecto de "formato recién estrenado" produciría lo mismo. La tanda 2 tiene que comparar con otros cambios de formato y con fechas placebo antes de leer esto como algo asociado a Soto.
- **Las pendientes propias con pocas minutas no son interpretables.** Ejemplo: en `standard_2014_nivel_pendiente`, la pendiente del TTR durante Soto sale en −0,108 por año con 6 minutas. Se reportan para mostrarlo, no para leerlas.
- **Comparaciones con muy pocas observaciones:**
  - Soto en `standard_2014`: 6 minutas.
  - Soto en `elements_2021`: 3 minutas.
  - MTLD de Soto en la base: 24 de 27 minutas, porque 3 núcleos son cortos (D23).
  - Con 3 a 6 minutas en un grupo, los errores HAC y agrupados son asintóticos y pueden quedarse cortos. La tanda 2 los contrastará con bootstrap y placebos.
- **Lenguaje:** todo esto es asociación (D7). Los confusores siguen abiertos: la pandemia coincide con `short_2019` y `mixed_2020`, el cambio de formato de 2021 coincide con la salida y hubo otros cambios en la Junta.

## D26. Fase 5, tanda 2: event study, quiebres, placebos, pocas minutas y robustez

Todas las tablas están en `outputs/tables/` y se resumen en `outputs/tables/phase5_batch2.md`. Métricas: MTLD y MATTR por minuta y TTR por segmento, sobre el núcleo sin boilerplate. La densidad técnica sigue fuera hasta que se congelen los léxicos (D24).

### Especificación

- **Event study** (`events.event_study`): un coeficiente por reunión `k = −8…8` respecto de cada fecha. `k = 0` es la primera reunión en o después de la fecha (la de transición), `k = −1` es la referencia y las reuniones más lejanas se agrupan en `k = ±8`. Los controles son efectos fijos de formato y `log(n_tokens)`.
  - Un efecto fijo de formato colineal con las dummies se descarta, y entonces el coeficiente de una reunión de otro formato incluye el nivel de ese formato. Cada coeficiente trae `same_format_as_reference` para que eso se vea.
  - **Errores clásicos, no HAC.** Cada dummy toma una sola reunión, cuyo residuo es cero, y la varianza HAC de ese coeficiente se degenera (los tests lo detectaron como raíces de números negativos). Por la misma razón, el TTR por segmento entra como media por minuta: un conglomerado por dummy tiene el mismo problema.
  - **Escalón o pendiente:** se compara el promedio de `k = 0..2` (inmediato) con el de `k = 5..7` (tardío) y con el de `k = −3..−1` (previo). Para la salida hay además una especificación dentro de `elements_2021` con Soto como nivel plano y una tendencia propia después (`elements_2021_tendencia_post`, en `analysis.SPECS`).
- **Quiebre con fecha desconocida** (`events.break_scan`): para cada corte candidato, con un recorte del 15 % en cada extremo, se calcula el Wald HAC (o agrupado) de un salto de nivel en `y = a + b·t + c·1[después] + g·log(n)`, con y sin efectos fijos de formato. Se reportan los 3 mayores separados por al menos 4 reuniones. La referencia es el valor crítico asintótico del 5 % de Andrews (1993) para una restricción con recorte del 15 %, 8,85.
  - Con efectos fijos de formato **se excluyen los cortes a menos de 3 reuniones de un cambio de formato.** Sin esa regla, los mayores eran 2021-03-26 (Wald 105) y 2019-04-26 (Wald 81), una reunión antes de un formato nuevo. Ahí la dummy "después" difiere de la de formato en una sola minuta, y el Wald mide esa minuta.
- **Estadístico común de los placebos: el salto local** (`inference.local_break`). Es el cambio de nivel en una ventana de ±8 reuniones alrededor del corte, con tendencia local, `log(n_tokens)` y efectos fijos de formato identificados. Se exige al menos 5 minutas a cada lado y se excluye la primera reunión después del corte (la regla de la transición). La entrada y la salida de Soto se miden igual, y cada una se ubica en cada nulo. Se reportan:
  - el **percentil:** el porcentaje del nulo que queda por debajo o igual a la estimación;
  - un **p de aleatorización:** (1 + #|nulo| ≥ |obs|) / (1 + n).
- **Nulos:**
  - a. **500 fechas de calendario al azar** (semilla 42). Equivalen a solo 84 cortes distintos entre reuniones, así que también se reporta el **nulo exhaustivo**, con cada corte una vez (85).
  - b. **Otros cambios de la Junta** de `board_events`, agrupados por corte (21 cortes distintos).
  - c. **Los 4 cambios de formato.**
  - d. **500 fechas al azar dentro del periodo posterior**, con la ventana restringida a ese periodo (29 cortes distintos).
  - En todos, **se excluyen los cortes cuya ventana contiene la entrada o la salida de Soto.** Si no, el nulo incluiría el mismo quiebre que se quiere evaluar. Con esa regla quedan 15 de los 21 cambios de la Junta y solo 2 de los 4 cambios de formato (2014-05 y 2020-08). Los otros dos (2019-06 y 2021-04) se reportan aparte, marcados.
- **Comparaciones con pocas minutas** (`batch2.run_few_minutes`): la entrada dentro de `standard_2014` (6 minutas de Soto contra 42) y la salida dentro de `elements_2021` (3 contra 39). El estadístico es el salto de nivel con tendencia común y `log(n_tokens)`, como en la tanda 1.
  - **Inferencia principal: aleatorización por bloques.** Se coloca un bloque de igual tamaño de minutas consecutivas sin tratamiento en cada posición posible, y se conserva la estructura de cada caso. En la entrada el bloque cierra la muestra y los controles son los anteriores. En la salida el bloque abre el formato y los controles son los posteriores. Se exigen 15 controles, lo que da 22 colocaciones en cada caso: **el p mínimo alcanzable es 1/23 = 0,043.**
  - **Complemento:** bootstrap estratificado que remuestrea minutas completas dentro de cada grupo (2.000 réplicas; para cada réplica basta un ajuste por mínimos cuadrados con NumPy).
  - **Además:** se deja fuera una minuta a la vez (leave-one-out), para ver si una sola sostiene el resultado.
- **Novedad del formato** (`batch2.run_format_novelty`): las primeras 3 minutas de cada formato contra el resto del mismo formato. La salida dentro de `elements_2021` es exactamente este contraste, así que compararlo con los otros formatos pone a prueba la explicación de "formato recién estrenado".
- **Robustez** (`batch2.run_robustness`): la especificación base y las dos de un solo formato, con estas variantes:
  - con la reunión de transición;
  - sin las 32 reuniones con `provenance_risk`. El manifest marca 33 registros; uno es el duplicado de diciembre de 2014. Todas son de antes de Soto, así que el periodo previo baja de 61 a 29 minutas;
  - con la minuta completa;
  - con boilerplate;
  - MATTR con ventanas de 50, 75, 100 y 150;
  - TTR y MATTR(50) por segmento, con errores agrupados por minuta.

### Resultados

**Salida (durante − después).**
- **Escalón, no pendiente:**
  - En el event study de MTLD, "tardío − inmediato" es −2,2 [−15,4; 11,1]. La caída no sigue después de las primeras reuniones.
  - Dentro de `elements_2021`, con tendencia propia después de la salida, el salto es de −21,5 [−30,1; −12,9] y la pendiente posterior de +0,7 por año [−3,4; 4,8].
  - Con el TTR por segmento, el patrón es el mismo, aunque sin significancia en el event study.
- **Quiebres:** con efectos fijos de formato, el quiebre más fuerte de MTLD y de MATTR cae el 2021-12-17, 112 días después de la salida, a la baja. El del TTR por segmento cae el 2021-09-30, la primera reunión después de la salida.
- **Placebos de MTLD:**
  - Fechas al azar: percentil 3,2 (p = 0,05); exhaustivo: 4,7 (p = 0,07).
  - Cambios de la Junta: es el más bajo de los 15 (p = 0,06).
  - Cambios de formato limpios: es más bajo que los dos (−9,7 y −9,9 contra −19,0).
  - Dentro del periodo posterior: es el más bajo de todos (p = 0,002).
- **Otras métricas:** con el TTR por segmento, el percentil es 11 contra fechas al azar y el más bajo dentro del periodo posterior. **Con MATTR no es inusual:** percentil 32, p = 0,51.
- **Pocas minutas:** con MTLD, MATTR y TTR, la salida es la más extrema de las 22 colocaciones (p = 0,043, el mínimo). El bootstrap de MTLD da [7,5; 37,3].
- **Una sola minuta pesa mucho:** sin julio de 2021, MTLD baja de 21,7 a 12,7, MATTR de 0,036 a 0,022 y TTR de 0,046 a 0,033. Se mantiene el signo, pero la magnitud baja a cerca de la mitad.
- **Novedad del formato:** las primeras 3 minutas de los demás formatos superan al resto en −8,6 a +7,8 de MTLD. Las de `elements_2021` lo superan en +21,7. La explicación de "formato recién estrenado" no se ve en los otros formatos, pero solo hay 4 comparaciones, y la de `mixed_2020` es de 3 contra 4 minutas.
- **Robustez:** el intervalo excluye el cero en todas las variantes. MTLD va de 18,4 a 23,0, MATTR de 0,033 a 0,038 y TTR por segmento de 0,046 a 0,047.

**Entrada (Soto − antes).**
- **El signo depende de la especificación.** Con el salto local de ±8 reuniones, MTLD sale **negativo** (−10,6). La tendencia local y la minuta de junio de 2018, inusualmente alta y justo antes de la entrada, pesan en esa ventana. En la regresión segmentada de la tanda 1 sale +7,8 [−1,9; 17,5].
- **El aumento empieza antes de la entrada:**
  - Sin efectos fijos de formato, el quiebre más fuerte de MTLD es el 2017-12-14 (224 días antes de la entrada), y los de MATTR son el 2017-07-27 y el 2018-06-29 (27 días antes).
  - En el event study, la ventana previa cercana (enero a junio de 2018) ya está por encima de la de 2017: "previo lejano − previo" da −10,5 [−22,4; 1,3].
- **Placebos:** nada inusual en la dirección esperada. Contra fechas al azar, los percentiles van de 13 a 16 para MTLD (salto negativo) y de 88 a 90 para MATTR y TTR, con p de 0,19 a 0,38. Contra los cambios de la Junta, el salto local de MTLD es el más negativo de 15 (p = 0,125), en la dirección contraria a la de la tanda 1.
- **Pocas minutas (dentro de `standard_2014`):**
  - MTLD +9,9 es la más alta de 22 colocaciones (p = 0,043), pero el bootstrap da [−0,3; 19,0]. El leave-one-out va de 8,1 a 12,8, así que no depende de una minuta.
  - MATTR: percentil 91, p = 0,13. TTR: −0,000, percentil 32.
- **Robustez:**
  - MTLD solo excluye el cero dentro de `standard_2014`, con tendencia común. Con la minuta completa (+1,0), con boilerplate (+2,8), sin `provenance_risk` (+6,5) o con la transición (+7,0), el intervalo incluye el cero.
  - MATTR por minuta es estable (de +0,015 a +0,024 según la variante), con el límite inferior en torno a cero. En la minuta completa desaparece (0,000).

### Lectura

- Lo que mejor se sostiene es que **las minutas de Soto en `elements_2021` (abril a julio de 2021) tienen un núcleo más variado que las minutas posteriores**, y que la diferencia es un escalón. Es inusual frente a los placebos de MTLD y de TTR, pero no frente a los de MATTR. Descansa en 3 minutas, y una de ellas, julio de 2021, aporta cerca de la mitad.
- **El aumento en la entrada no se distingue de la variación habitual.** Empieza antes de julio de 2018, cambia de signo según la especificación y desaparece en la minuta completa.
- Todo esto es asociación (D7). No se puede separar la salida de Soto de lo que coincidió con ella: el formato nuevo de abril de 2021, la renovación de tres codirectores entre febrero y abril de 2021, el cambio de ministro de Hacienda en mayo de 2021 y el entorno de 2021. Ese periodo queda fuera de los placebos limpios porque su ventana contiene la salida.

## D27. Figuras para publicar: subpaquete `viz/`, tema, formatos y notebook

- **Arquitectura.** `viz.py` pasa a ser el subpaquete `src/banrep_minutas/viz/`: `style.py` (tema, encabezado, pie y contexto temporal), `data.py` (cargadores que solo leen `data/processed/` y `lexicons/`), `descriptive.py` (una función por figura, sin I/O, más una función de texto alternativo por figura), `export.py` (catálogo y exportador) y `exploratory.py` (los gráficos exploratorios de la Fase 4, sin cambios). Cada figura recibe DataFrames, `cfg` y un formato, y devuelve un `Figure`.
- **El pie va dentro de la figura.** El encabezado (título, subtítulo, nota de base) y el pie (fuente y descargo) los dibuja `style.new_figure`. Así lo que muestra el notebook es lo mismo que se exporta.
- **Dos formatos con diseño propio.** 16:9 y 4:5 no son recortes: cada función recibe el formato y cambia la disposición (paneles apilados, años de dos en dos, menos palabras en 4:5). Tamaños y resolución en `config.yaml` (`viz.formats`).
- **Un texto alternativo por PNG,** calculado con los mismos datos (medianas por formato o por periodo, palabras principales). Las figuras 5 y 6 muestran distinto número de elementos según el formato, por eso no hay un solo texto por figura.
- **Paleta.** Tres colores de la paleta categórica de referencia de la guía de visualización, validados para daltonismo con el script de la guía (todos los pares, modo claro). Color fijo por periodo. Como el aguamarina no llega a 3:1 de contraste, cada serie lleva etiqueta directa. Detalle en `docs/figuras.md`.
- **Conteos de términos en `data/processed/`.** Las figuras 5 y 6 necesitan conteos de palabras, que vienen de `data/interim/` (no versionado). `banrep-minutas terms` los deja en `data/processed/term_counts_core.csv` (1,4 MB; solo `minute_id, term, count`; las etiquetas se unen al cargar desde `metrics_by_minute.csv`). Se versiona, como las demás métricas derivadas, para que el notebook corra desde un clon.
- **Palabras funcionales.** `lexicons/stopwords_es.txt` (clases cerradas, RAE y ASALE 2009) es solo un filtro de presentación: el log-odds usa todas las palabras. No es un léxico de medición, así que no entra en el congelamiento de D24. spaCy no se usa aquí: no carga en este equipo (Control de aplicaciones de Windows bloquea sus DLL) y sus listas incluyen palabras de contenido.
- **Figura 4 pendiente.** Las densidades técnica, de cautela y de adversativos esperan a que los léxicos se revisen y congelen (D24). La función existe y lanza `NotImplementedError`.
- **Lenguaje.** Títulos y subtítulos descriptivos; los tests revisan que no digan "efecto" ni "causa". La figura 5 advierte en el subtítulo que los cambios de formato ocurren dentro del periodo de Soto.
- **Modelos para la tanda C.** Solo extracción de características con modelos preentrenados (embeddings, BERTopic, clasificación en cero disparos). Con unas 130 minutas no hay datos para entrenar o afinar una red sin sobreajustar.


## D28. Especificación principal congelada

> D27 es la decisión de las figuras de la otra sesión. El congelamiento queda en D28.

### Qué queda congelado

- **Modelo:** la regresión segmentada `base` de D25 (`analysis.SPECS`, `role="principal"`). Es MCO con tendencia previa, salto de nivel y cambio de pendiente en la entrada (2018-07-26) y en la salida (2021-08-27), efectos fijos de `format_regime` y `log(n_tokens)` del núcleo.
- **Texto:** el núcleo comparable sin boilerplate (`*_core_clean`, D21-D23).
- **Muestra:** una fila por reunión, sin duplicados ni errores de parseo, y sin las dos reuniones de transición (`in_base_sample`, D25).
- **Tres métricas:**

  | Métrica | Definición | Errores |
  |---|---|---|
  | MTLD por minuta | umbral 0,72; NaN con menos de 200 tokens | HAC, 2 rezagos |
  | MATTR por minuta | ventana de 100 | HAC, 2 rezagos |
  | TTR por segmento | bloques de 100 tokens del núcleo (D24) | agrupados por minuta |

- **Cantidades que se reportan:**
  - el cambio de nivel en la entrada (Soto − antes);
  - "durante − después" en la salida (Soto − después);
  - las pendientes por régimen, con intervalos del 95 %.
- **Fuera de la especificación principal:** la densidad técnica y los demás léxicos, hasta que se congelen (D24).
- **En el config:** `analysis.frozen_spec` registra la especificación. Cambiarla exige una decisión nueva y volver a correr todo.

### Etiquetas en las tablas

Cada CSV de `outputs/tables/` tiene una columna `role`:

- **`principal`:** solo la especificación anterior (`principal.csv` y las filas `base` de `its_estimates.csv`).
- **`robustez`:** las comprobaciones de la especificación principal:
  - las especificaciones de un solo formato;
  - el event study y el barrido de quiebres;
  - los placebos y la inferencia con pocas minutas;
  - las variantes con la reunión de transición, sin `provenance_risk` y con boilerplate;
  - los controles de D29.
- **`exploratorio`:**
  - la especificación sin efectos fijos de formato;
  - la tendencia propia después de la salida;
  - la minuta completa;
  - MATTR con ventanas distintas de 100;
  - MATTR(50) por segmento;
  - la novedad del formato.

### Regla de respaldo de la salida

- **La regla:** una métrica **respalda** la caída posterior a la salida si su salto local en la salida (D26) queda en el percentil 5 o menos (`analysis.support_percentile`) en dos nulos: el de fechas al azar (a) y el de cortes dentro del periodo posterior (d). Si cumple en uno solo, respalda **en parte**. Si no cumple en ninguno, **no** respalda.
- **Advertencia: esta regla se fijó después de ver los resultados de D26.** Resume esos resultados; no es una prueba registrada de antemano.

| Métrica | Durante − después (principal) | Percentil frente a fechas al azar | Percentil frente al periodo posterior | Respaldo |
|---|---|---|---|---|
| MTLD | +23,0 [14,1; 31,8] | 3,2 | 0,0 | **respalda** |
| MATTR | +0,037 [0,019; 0,055] | 32,2 | 16,2 | **no** |
| TTR por segmento | +0,047 [0,025; 0,069] | 11,2 | 0,0 | **en parte** |

- **Lectura:** en la especificación principal las tres métricas dan una diferencia durante − después con intervalo sobre cero. Pero solo **MTLD** es inusual frente a los placebos en los dos nulos, **TTR** lo es solo frente al periodo posterior y **MATTR** no lo es en ninguno.
- **Entrada:** en la especificación principal no se distingue de la tendencia previa. MTLD da +7,8 [−1,9; 17,5] y TTR +0,001 [−0,025; 0,027]. MATTR da +0,020 [0,001; 0,039], pero frente a los placebos queda en el percentil 90, lo habitual.

## D29. Controles de pandemia, inflación, tasa de política y ministro de Hacienda (robustez)

- **Carácter:** son robustez. La especificación principal (D28) no cambia. Cada control se agrega a la especificación `base`, primero de a uno y después en conjunto (`controls.py`, tabla `outputs/tables/controls.csv`).
- **Pandemia:** indicador de la emergencia sanitaria nacional, del 2020-03-12 (Resolución 385 de 2020) al 2022-06-30 (Resolución 666 de 2022, que la prorrogó por última vez). Las fuentes están en `config.yaml` → `controls.pandemic` y se verificaron en D30. El Decreto 417 (17 de marzo de 2020) declaró la emergencia económica, pero entre el 12 y el 17 de marzo no hubo reunión.
- **Inflación:** la anual del mes anterior a la reunión, que es la última publicada (el DANE publica el mes *m* a comienzos de *m* + 1).
  - Se reconstruye encadenando 12 variaciones mensuales del anexo público del DANE (`data/external/README.md`).
  - Comparada con la cifra "año corrido" de diciembre que publica el propio DANE, coincide en todos los años, con diferencias de 0,06 puntos o menos.
  - El archivo se bajó con una sola petición a una ruta permitida por el `robots.txt` del DANE.
- **Tasa de política:** **pendiente.** La serie solo está en banrep.gov.co, que bloquea los clientes automatizados (D10), así que el autor la descarga a mano. El código ya la lee (CSV `fecha,tasa`) y usa la tasa vigente el día anterior a cada reunión. Si el archivo falta, el control se omite y se anota en `controls_notes.txt`.
- **Ministro de Hacienda:** efectos fijos por ministro en funciones a la fecha de la reunión, según `board_events`. **No está identificado:**
  - Alberto Carrasquilla fue ministro en 25 de las 27 minutas de Soto de la muestra base, y en ninguna minuta de antes ni de después (`minister_overlap.csv`).
  - Su efecto fijo es casi colineal con el periodo de Soto, y la matriz de diseño tiene rango deficiente.
  - Un diseño así da una solución arbitraria (seudoinversa), así que la tabla **no reporta números** para ese conjunto ni para "todos los controles": `identified = False`. Se reporta en cambio el conjunto "pandemia + series macro (sin ministro)".
  - **Esto es un resultado en sí mismo:** el periodo de Soto casi coincide con el de un ministro de Hacienda. Sin más minutas, ambos no se pueden separar.

| Durante − después (MTLD) | Estimación [IC 95 %] |
|---|---|
| Principal (sin controles adicionales) | +23,0 [14,1; 31,8] |
| + pandemia | +21,2 [12,5; 30,0] |
| + inflación del mes previo | +18,2 [8,2; 28,1] |
| + pandemia e inflación | +18,3 [8,9; 27,7] |
| + ministro de Hacienda | no identificado |

- **Entrada:** con controles, MTLD sigue con un intervalo que incluye el cero (de +6,6 a +8,9). MATTR va de +0,018 a +0,026, con el límite inferior entre −0,002 y +0,007.
- **Salida:** las tres métricas mantienen la diferencia durante − después con intervalo sobre cero. La conclusión de D28 no cambia.

## D30. Verificación de las fechas de `board_events`

- **Método:** se revisaron con fuentes fechadas los 48 eventos desde 2012, que son los que usa el análisis. Los 8 anteriores no se revisaron, porque no hay corpus de 2007-2011.
  - Fuentes: decretos (Función Pública, compilaciones de decretos), autos del Consejo de Estado, comunicados del Ministerio de Hacienda y prensa fechada (El Tiempo, La República, Portafolio, Valora Analitik, El Heraldo, Infobae, Bloomberg Línea, entre otras).
  - No se consultó banrep.gov.co (D10). Wikipedia no cuenta como verificación.
- **Regla:** `verified: true` solo si una fuente consultada da el día. Cada evento revisado lleva un campo `checked` con el estado, el tipo de fecha (posesión, decreto, anuncio o salida), la fuente y la URL. Las fechas clave de 2021 y la salida de Soto se volvieron a comprobar directamente:
  - la posesión de Taboada y Villamizar (El Tiempo, 2021-02-24);
  - la de Jaramillo (Radio Nacional, 2021-04-05);
  - la de Restrepo (La República, 2021-05-18);
  - la renuncia de Soto del 2021-08-27 y el Decreto 1032 del 2021-09-01 (auto del Consejo de Estado del 2022-02-17).
- **Resultado: 36 de 48 eventos verificados.**
- **Dos fechas cambiaron, con su fuente:**
  - José Manuel Restrepo, entrada como ministro: de 2021-05-03 (designación) a **2021-05-18** (posesión). El Decreto 481 lo nombró el 13 de mayo, y del 4 al 13 de mayo el encargado fue Juan Alberto Londoño. Nada respalda la "posesión el 4 de mayo" del config.
  - Alberto Carrasquilla, entrada como codirector: de 2021-09-03 (anuncio) a **2021-09-01** (Decreto 1032).
  - Entre las fechas viejas y las nuevas no hubo reuniones, así que ningún resultado cambia. Se comprobó corriendo `analyze` otra vez.
- **Sin verificar (12), con la fecha original intacta:**

  | Fecha | Evento | Por qué |
  |---|---|---|
  | 2017-01-03 | José Darío Uribe, salida como gerente | solo se sabe que su sucesor se posesionó el 2017-01-04 |
  | 2017-01-31 | Carlos Gustavo Cano, salida | no se encontró el día; asistió a la reunión del 2017-01-27 |
  | 2017-02-28 | César Vallejo, salida | no se encontró; pudo seguir hasta la posesión de Ocampo (hacia el 2017-05-22) |
  | 2017-03-15 | Gerardo Hernández, entrada | solo el título de una página de banrep.gov.co, no consultada |
  | 2018-07-26 | **Carolina Soto, entrada** | Portafolio dice que se posesionó "ayer" y hay dos lecturas: 25 o 26 de julio. Su primera reunión es la del 2018-07-27 en ambos casos, así que el análisis no cambia |
  | 2019-09-09 | Juan Pablo Zárate, salida | solo el mes (anuncio del 9 de septiembre; salida prevista "a mediados de mes") |
  | 2020-02-01 | Arturo Galindo, entrada | solo el mes |
  | 2021-01-03 | Juan José Echavarría, salida como gerente | solo la posesión de su sucesor (2021-01-04) |
  | 2021-03-01 | Arturo Galindo, salida | "primeros días de marzo"; esperaba asistir a la reunión del 26 de febrero |
  | 2023-01-27 | Olga Lucía Acosta, entrada | solo el título de una página de banrep.gov.co, no consultada (decreto de nombramiento del 2023-01-26) |
  | 2024-12-04 | Diego Guevara, entrada como ministro | 4 de diciembre es la designación. Fue encargado desde una fecha de diciembre que no se encontró, y se posesionó el 2025-01-29. Se deja la fecha porque moverla cambiaría el ministro asignado a la reunión de diciembre de 2024 sin una fecha confirmada |
  | 2025-03-25 | Germán Ávila, entrada como ministro | se posesionó la semana del 24 de marzo; el día 25 solo aparece anunciado de antemano |

- **Fechas verificadas que conviene leer con cuidado:**
  - La salida de Alberto Carrasquilla como codirector (2022-11-24) es la fecha en que el Consejo de Estado anuló su nombramiento. El Decreto 2419 del 2022-12-09 aceptó su renuncia.
  - La entrada de José Antonio Ocampo como codirector (2017-02-28) es el decreto de nombramiento. Su posesión fue cerca del 2017-05-22.
  - Varias salidas toman la fecha de la posesión del sucesor (Echavarría y Tenjo en 2013, Maiguashca y Hernández en 2021).

## D31. Tabla cronológica de la salida y placebo con fechas verificadas

- **Tabla cronológica (`outputs/tables/chronology_exit.csv`, rol «descriptivo»):**
  - **Filas:** las últimas 6 minutas del periodo de Soto (2020-12-18 a 2021-07-30) y las primeras 6 posteriores (2021-09-30 a 2022-06-30). La del 2021-09-30 es la reunión de transición y está marcada (`transition`, fuera de la muestra base).
  - **Columnas:** fecha, formato, MTLD y MATTR del núcleo sin frases fijas, TTR medio por segmento de 100 palabras, ministro de Hacienda y codirectores en el cargo.
  - **Quién estaba en el cargo** sale de `board_events`. Si su situación en una reunión depende de una fecha con `verified: false` a 30 días o menos (`analysis.unverified_date_margin_days`), no se cuenta como cierta: va a la columna `unverified_dates_nearby` con esa fecha. Las fechas sin verificar se conocen al mes o a la semana (D30), así que una reunión más lejana no puede quedar del otro lado.
  - En esta ventana el único caso es la salida de Arturo Galindo (2021-03-01, sin verificar) frente a la reunión del 2021-03-26.
  - **Para qué sirve:** muestra qué cambió a la vez, minuta por minuta. No atribuye nada: el formato `elements_2021` empieza en abril de 2021, tres codirectores entran entre febrero y abril, y el ministro cambia en mayo.
- **Ministro y Soto casi coinciden:** Alberto Carrasquilla fue ministro en 25 de las 27 minutas de Soto de la muestra base y en ninguna otra (D29). Las 2 restantes, junio y julio de 2021, ya son de José Manuel Restrepo, y él sigue en las 6 posteriores. Por eso la salida de Soto no se separa del cambio de ministro con estos datos.
- **Placebo (b) con fechas verificadas:**
  - Cada fila del nulo b en `placebo_draws.csv` tiene `dates_verified`: «sí» si todos los cambios de ese corte tienen fecha verificada, «no» si ninguno, «parcial» si algunos. Los cambios sin verificar llevan «[fecha sin verificar]» en la nota.
  - El nulo **b'** repite b quitando los eventos sin verificar. Un corte sobrevive si cae en él al menos un cambio verificado. Quedan 17 cortes (antes 21), y 11 limpios, es decir, sin una fecha de Soto en la ventana (antes 15).
  - **El percentil de Soto no cambia en lo que importa:**

    | Métrica | Salto | b (15 cortes) | b' (11 cortes) |
    |---|---|---|---|
    | MTLD | salida | 0 | 0 |
    | MTLD | entrada | 0 | 0 |
    | MATTR | salida | 13,3 | 9,1 |
    | MATTR | entrada | 86,7 | 81,8 |
    | TTR por segmento | salida | 0 | 0 |
    | TTR por segmento | entrada | 80 | 81,8 |

  - Con 11 cortes, el menor p bilateral posible es 1/12 ≈ 0,083, así que este nulo no puede dar evidencia fuerte por sí solo. La regla de respaldo de D28 usa los nulos a y d, y no cambia.

## D32. Tratamiento de la pandemia: léxico, control continuo, robustez léxica y ventanas

Todo lo de esta decisión es **robustez**. La especificación principal congelada en D28 no cambia.

### Léxico de pandemia (`lexicons/pandemic_terms.csv`)

- **Cómo se armó:** se definió de antemano, antes de correr cualquier estimación con él y sin mirar qué palabras mueven los resultados. Hay 35 términos en cuatro categorías, cada uno con su fuente:
  - **enfermedad:** pandemia, covid, coronavirus, sars, virus (nombre que dio la OMS el 2020-02-11);
  - **epidemiología:** epidemia, epidemiológica/o, contagio(s), rebrote(s), variante delta, ómicron;
  - **medida sanitaria:** emergencia sanitaria, crisis sanitaria, medidas sanitarias, restricciones sanitarias (Resolución 385 de 2020); confinamiento, cuarentena, aislamiento, reapertura (Decreto 457 de 2020); distanciamiento;
  - **vacunación:** vacuna(s), vacunación, vacunados, inmunización (Decreto 109 de 2021).
- **Excluidas a propósito, porque también tienen sentido económico:** "reactivación", "cierre(s)", "emergencia" sola y "salud". La figura 13 lo confirma después: "reactivación" ya distingue al periodo 2018-2021 antes de la pandemia.
- **Columnas:** `n_minutes_core` y `n_minutes_full` se llenan con `banrep-minutas pandemic` después de fijar los términos y son informativas. `note` marca dos casos para revisar:
  - "contagio" tiene un uso no sanitario en la minuta del 2026-07-31 (contagio de la inflación);
  - "aislamiento" solo aparece en sentido sanitario.
- **`reviewed = no` en todas las filas:** queda pendiente tu revisión. El hash del léxico está en `pandemic_by_minute.csv`.
- **Cuánto pesa:** 26 minutas mencionan algún término en el núcleo. La proporción máxima es 2,6 por cada 100 tokens (2020-08-31, un núcleo de 77 tokens); en el resto queda por debajo de 1,2.

### Resultados (`outputs/tables/controls.csv` y `pandemic_lexical.csv`)

Diferencia durante − después en la salida (intervalo del 95 %):

| Variante | MTLD | MATTR | TTR por segmento |
|---|---|---|---|
| Principal (D28) | 23,0 [14,1; 31,8] | 0,037 [0,019; 0,055] | 0,047 [0,025; 0,069] |
| Pandemia, calendario hasta 2020-12-31 | 23,7 [15,3; 32,1] | 0,037 [0,020; 0,054] | 0,047 [0,025; 0,070] |
| Pandemia, calendario hasta 2021-12-31 | 16,0 [6,6; 25,4] | 0,017 [−0,003; 0,037] | 0,021 [−0,008; 0,050] |
| Pandemia, calendario hasta 2022-06-30 (D29) | 21,2 [12,5; 30,0] | 0,028 [0,009; 0,047] | 0,038 [0,010; 0,066] |
| Proporción de términos de pandemia | 18,7 [7,9; 29,5] | 0,027 [0,004; 0,049] | 0,038 [0,015; 0,062] |
| Calendario hasta 2022-06 + proporción | 19,6 [9,5; 29,7] | 0,025 [0,003; 0,048] | 0,037 [0,010; 0,064] |
| Métricas sin los términos de pandemia | 22,3 [13,7; 30,9] | 0,036 [0,018; 0,054] | 0,046 [0,023; 0,068] |

Cambio de nivel en la entrada:

| Variante | MTLD | MATTR | TTR por segmento |
|---|---|---|---|
| Principal (D28) | 7,8 [−1,9; 17,5] | 0,020 [0,001; 0,039] | 0,001 [−0,025; 0,027] |
| Calendario hasta 2020-12-31 | 6,0 [−2,5; 14,5] | 0,019 [0,001; 0,037] | −0,001 [−0,028; 0,026] |
| Calendario hasta 2021-12-31 | 10,9 [−0,2; 21,9] | 0,029 [0,011; 0,048] | 0,012 [−0,013; 0,037] |
| Calendario hasta 2022-06-30 | 8,9 [−1,3; 19,2] | 0,026 [0,007; 0,044] | 0,006 [−0,020; 0,032] |
| Proporción de términos | **11,4 [1,4; 21,3]** | 0,030 [0,016; 0,044] | 0,008 [−0,016; 0,032] |
| Calendario hasta 2022-06 + proporción | **10,8 [0,8; 20,8]** | 0,031 [0,016; 0,046] | 0,009 [−0,016; 0,033] |
| Métricas sin los términos de pandemia | 8,9 [−0,4; 18,1] | 0,021 [0,003; 0,039] | 0,002 [−0,024; 0,027] |

### Qué cambia y qué no

- **Quitar los términos de pandemia no cambia nada:** las seis cifras se mueven menos de una décima de su intervalo. Son muy pocos tokens.
- **La caída de MTLD en la salida resiste todas las variantes:** entre 16 y 24 puntos, siempre con intervalo sobre cero.
- **Fin de la ventana en diciembre de 2021: con MATTR y TTR por segmento, la salida deja de distinguirse de cero.**
  - La causa es mecánica. Con ese fin, el indicador vale 1 en 15 de las 27 minutas base de Soto (todas desde marzo de 2020) y en solo 2 posteriores (octubre y diciembre de 2021).
  - El indicador casi reproduce el final del periodo de Soto, igual que el ministro (D29), y se queda con parte del contraste.
  - Con fin en diciembre de 2020 no toca ninguna minuta posterior, y nada cambia. Con fin en junio de 2022 toca 5 posteriores, y las tres medidas mantienen la salida.
- **Entrada:** con la proporción de términos, el salto de MTLD pasa a tener un intervalo sobre cero (11,4 [1,4; 21,3]). Hay dos razones para no leerlo como un cambio de conclusión:
  - Es un control que sale del mismo texto que se mide (§4.3 de la metodología).
  - El aumento empieza antes de julio de 2018 (D26), y el salto local de la entrada sigue sin ser inusual frente a los placebos.
- **Lo que se decidió:** la conclusión de D28 se mantiene. La sensibilidad a la ventana se reporta como advertencia para MATTR y TTR. Ninguna variante de pandemia entra en la especificación principal, ni en los conjuntos combinados de controles.

### Fechas de la ventana

- **Inicio:** 2020-03-12, Resolución 385 de 2020 (D29).
- **Fin principal:** 2022-06-30, Resolución 666 de 2022 (D29).
- **2020-12-31 y 2021-12-31:** cortes de calendario, no fines legales. La emergencia seguía vigente en las dos fechas:
  - la Resolución 2230 del 2020-11-27 la prorrogó hasta el 2021-02-28 (https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=149758);
  - la Resolución 1913 del 2021-11-25, hasta el 2022-02-28 (https://www.minsalud.gov.co/Normatividad_Nuevo/Resoluci%C3%B3n%20No.%201913%20de%202021.pdf).
- Están en `config.yaml`, en `controls.pandemic.end_alternatives`.

### Figuras

- **Series (figuras 1 a 3):** la ventana de la pandemia aparece rayada a 45° en todos los paneles, como textura y no como color, para no confundirse con el periodo 2018-2021. Va con su barra y su etiqueta en la franja de contexto, y el subtítulo dice qué marca el rayado.
- **Figura 5, palabras distintivas:** los términos de una palabra del léxico de pandemia salen con barra rayada y texto gris, y siguen en el gráfico. Solo "pandemia" llega al top.
- **Figura 13, nueva:** repite "antes frente al periodo 2018-2021" solo con las minutas del periodo anteriores al 2020-03-12 (61 frente a 12 minutas).
  - Las palabras que más distinguen el periodo siguen siendo de formato y de coyuntura: "directores", "destacaron", "liquidez", "preocupación", "financiamiento".
  - Lo que separa a la figura 5 de la 13 no viene del vocabulario de la pandemia.

## D33. Qué texto de las minutas se publica

Revisa la aplicación de D6 tras la auditoría previa a la publicación (`docs/auditoria_publicacion.md`).

- **Conteos de palabras (`data/processed/term_counts_core.csv`):** se mantienen. Son conteos por minuta y no permiten reconstruir el texto.
- **Fixtures con texto real:** se mantienen, recortados al mínimo que necesitan los tests.
  - **Cuáles son:** `listing_page0.html`, `minute_page.html`, `minute_2013.html`, `minute_2015.html`, `minute_2019.html`, `minute_2021.html`, `minute_2025.html` y `minute_2025_07.html`.
  - **Cómo se recortaron:** con un minimizador que quita bloques y nodos de texto y acorta los que quedan a su primera oración o a sus primeras 10 palabras. Cada cambio se conservó solo si seguían pasando los tests que leen ese fixture.
  - **Qué se protegió:** el texto que buscan las aserciones negativas, como el menú lateral de 2019 con "Codirectora" y "Quiénes somos", o los enlaces `documento-trabajo` del listado. Sin él, esos tests pasarían sin probar nada.
  - **Cuánto quedó:**

    | Fixture | Texto visible después del recorte |
    |---|---|
    | `minute_2013.html` | unos 3.500 caracteres (el test exige 47 párrafos) |
    | `minute_2015.html` | unos 4.000 caracteres (párrafos partidos con `<br><br>`) |
    | El resto | menos de 1.100 caracteres cada uno |

  - Cada fixture lleva en el encabezado la URL de origen (la copia `id_` de Wayback o la página del listado) y la fecha de captura.
- **`docs/revision_nucleos.md`:** sale del seguimiento de git y entra en `.gitignore`. `banrep-minutas review-core` lo sigue generando en la copia local.
  - El resultado de la revisión se anota en `docs/revision_nucleos_resultado.md`, que se versiona: slug, reunión, régimen, «¿corte correcto?» y nota, sin texto original.
  - Como no hubo push, el archivo también se quitó de la historia local con `git filter-repo`. Antes se hizo una copia completa del repo fuera de él.
- **Lo que no cambia:** las versiones anteriores de los fixtures (sin recortar) siguen en la historia. La decisión solo pedía quitar de la historia `revision_nucleos.md`.

## D34. Figuras 14 a 28: origen de la diferencia de MTLD, estructura y contenido

Catálogo y limitaciones de cada figura en `docs/figuras.md`; método en `metodologia.md` §2.10.

- **Tablas nuevas en `data/processed/`:** varias figuras necesitan el orden de los tokens (curvas de vocabulario, MTLD sin una palabra, n-gramas, longitud de cada oración, expresiones de posición), y el notebook solo puede leer `data/processed/`. `banrep-minutas textstats` las calcula una vez desde `data/interim/sentences.parquet`. Antes de escribir, comprueba que su secuencia de tokens reproduce `mtld_core_clean`.
- **Qué se publica (D33):** son conteos y resúmenes que no permiten reconstruir el texto. Los bigramas y trigramas se agregan por periodo, no por minuta, y solo se guardan los que aparecen al menos 5 veces en el corpus (250 KB). La versión por minuta pesaba 2,5 MB.
- **Ejercicio de reemplazo para MTLD (figura 17):** se quita cada una de las 30 palabras más repetidas y se recalcula MTLD, en vez de descomponer la diferencia. MTLD no es aditivo, así que no existe una descomposición exacta. El ejercicio responde una pregunta concreta: cuánto cambia la diferencia sin esa palabra. Las contribuciones no se suman y así lo dicen la figura y la documentación.
- **Comparación a igual número de palabras (figura 15):** las minutas de cada periodo se unen en 200 órdenes aleatorios (semilla `random_seed`) y se corta cada orden en el mismo número de palabras: el 75 % del periodo más chico. Si se cortara en el 100 %, el periodo más chico no tendría variación entre órdenes y su intervalo sería un punto.
- **Léxico de posiciones (figura 24):** `lexicons/position_expressions.csv`, 65 expresiones en seis categorías, construido mirando los contextos del corpus ("por mayoría decidió", "cinco directores votaron", "uno de los miembros"). Lleva la columna `reviewed` en "no" para que el autor lo revise, y la figura dice que es preliminar. El conteo es sin tildes y no cruza oraciones. Se excluyó "un grupo minoritario" porque contiene "grupo minoritario" y se contaría dos veces.
- **Palabras de la figura 23:** las seis pedidas más seis elegidas por su papel en la discusión de política (criterio en `docs/figuras.md`). Van en `viz.words_over_time`, no en el código.
- **Figura 22:** "después" incluye la minuta de transición, así que "ausente después" es la lectura más estricta. La figura dice cuántas minutas sostienen cada lado (3 frente a 40) y cuántas palabras aparecen una sola vez.
- **Palabras funcionales:** se agregan "hacia" y "mediante" a `lexicons/stopwords_es.txt` (preposiciones de la lista de la RAE que faltaban). Es solo un filtro de presentación, ahora también de las figuras 21 y 22.
- **Grupo 4 (figuras 26 a 28):** queda pendiente por el entorno, no por diseño.
  - spaCy 3.8 importa en el Python global, pero no tiene el modelo `es_core_news_sm`. PyTorch, UMAP y BERTopic no están instalados, y la `.venv` sigue bloqueada por el Control de aplicaciones de Windows.
  - Instalar modelos y PyTorch es un cambio de entorno que no se hace sin el autor.
  - Las figuras 26 y 27 se harán junto con las 10 y 11 de la tanda C.
- **Fechas:** las figuras solo marcan el periodo 2018-2021 (entrada y salida de `board_events`) y la ventana de pandemia, que es verificada. La salida está verificada (D30). La entrada está verificada al mes y a la primera reunión (27 de julio de 2018), que es lo que usa la asignación de periodos por reunión. No se dibuja ningún otro evento de la Junta.
- **Previsualización en el notebook:** `viz.show` baja a 90 dpi para que el notebook con 21 figuras no pase de unos 2,6 MB. Los PNG exportados no cambian de resolución.

## D35. Palabras funcionales y la caída de MTLD en la salida

### Antecedente

- **La descomposición de la diferencia de MTLD (figura 17, D34) se hizo después de ver los resultados.** Quitar "de" cierra 6,1 de los 7,5 puntos de la diferencia de medias entre el periodo 2018-2021 y el posterior. Por eso ese hallazgo es exploratorio: elegir la palabra mirando el resultado no es una prueba.

### Variantes de robustez, definidas antes de calcularlas

Las definiciones de esta sección se escribieron antes de correr cualquiera de estas variantes. La especificación principal (D28) no cambia: las tres variantes son robustez.

- **(a) MTLD sin "de":** se quita el token "de" del núcleo sin frases fijas de cada minuta y se recalcula MTLD con los mismos parámetros (umbral 0,72, mínimo 200 tokens tras quitarlo). Control de longitud: el número de tokens que queda.
- **(b) MTLD solo con palabras de contenido:** se quitan todas las palabras de `lexicons/stopwords_es.txt` y se recalcula MTLD con los mismos parámetros. spaCy no tiene modelo en este entorno (D34), así que se usa la lista y no etiquetas gramaticales. Una minuta con menos de 200 palabras de contenido queda en NaN, igual que en D23.
- **(c) "de" como covariable:** la frecuencia de "de" por cada 1.000 tokens del núcleo entra como control en la regresión segmentada de D25, con MTLD sin modificar como resultado.
- **Qué se estima para cada variante:**
  - la regresión segmentada `base` de D25 (cambio de nivel en la entrada y diferencia durante − después en la salida);
  - el salto local de D26 frente a tres nulos: (1) fechas al azar, (2) otros cambios de la Junta con fecha verificada (D31) y (3) cambios de formato.
- **Qué se reporta:** cuánto queda de la diferencia de la salida frente a la principal (23,0) y si cambia la entrada. No se fija de antemano un umbral de "sobrevive": se reportan la estimación, el intervalo y los percentiles.

### Resultados

Tablas: `outputs/tables/function_words_regression.csv`, `function_words_placebo.csv` y `function_words_format_check.csv`. Comando: `banrep-minutas function-words`, que también corre dentro de `analyze --batch 2`.

**Regresión segmentada (especificación `base`, intervalos del 95 %):**

| Variante | Entrada (Soto − antes) | Salida (Soto − después) | Minutas de Soto |
|---|---|---|---|
| Principal (D28) | 7,8 [−1,9; 17,5] | 23,0 [14,1; 31,8] | 24 |
| (a) sin «de» | 21,5 [9,4; 33,7] | 20,3 [5,6; 35,0] | 24 |
| (b) solo palabras de contenido | 105,5 [38,3; 172,6] | 76,7 [35,6; 117,7] | 9 |
| (c) «de» por 1.000 como covariable | 7,0 [−1,4; 15,5] | 15,7 [7,0; 24,5] | 24 |

(b) tiene otra escala: su MTLD promedio es 256 antes, 285 en el periodo 2018-2021 y 327 después. Además, solo 9 de las 24 minutas del periodo pasan el mínimo de 200 palabras de contenido.

**Salto local de la salida, percentil en cada nulo:**

| Variante | a. fechas al azar | b'. cambios de la Junta verificados | c. cambios de formato | d. periodo posterior | Regla de D28 |
|---|---|---|---|---|---|
| Principal | 3,2 | 0 (p mínimo 0,083) | 0 (2 cortes) | 0 | respalda |
| (a) sin «de» | 18,8 | 0 | 50 | 6,8 | **no** |
| (b) solo contenido | 9,2 | 0 (7 cortes) | sin cortes | 21,6 | **no** |
| (c) «de» como covariable | 18,6 | 0 | 0 | 6,8 | **no** |

### Qué cambia

- **El nivel de la salida sigue:** las tres variantes dan una diferencia durante − después positiva, con intervalo sobre cero. Sin «de» queda el 88 % (20,3 de 23,0), y con «de» como covariable, el 68 % (15,7).
- **La salida deja de ser inusual frente a los placebos.** Con (a) y (c), el salto local de la salida pasa del percentil 3 al 19 frente a fechas al azar, y del 0 al 7 frente al periodo posterior. Con la regla de D28, **MTLD deja de respaldar la caída de la salida en las tres variantes.**
  - La diferencia de nivel existe, pero un salto así es común en otros momentos una vez que se quita «de» o se controla por su frecuencia.
- **Diferencia bruta y regresión:** la figura 17 mide la diferencia bruta de promedios (7,5 puntos), y ahí «de» explica la mayor parte. La regresión con tendencia previa y efectos fijos de formato da una diferencia mayor (23,0), y quitar «de» le resta poco.
  - Lo que «de» sí explica es por qué la caída parecía inusual.
- **(b), solo palabras de contenido:** en la regresión la salida también es positiva, pero en promedios simples el periodo posterior tiene **más** variedad de palabras de contenido que el periodo 2018-2021 (327 frente a 285). Con solo 9 minutas del periodo, esta variante es frágil.
- **Entrada:** sin «de», el salto pasa a 21,5 [9,4; 33,7], con intervalo sobre cero. Frente a los placebos, sin embargo, queda en el percentil 89 de fechas al azar y en el 100 del periodo posterior: es un salto grande pero común. Con «de» como covariable, la entrada no cambia (7,0, con intervalo que incluye el cero).

### ¿Las 3 minutas de 2021 del periodo ya tienen el patrón del formato nuevo?

Minutas de abril, junio y julio de 2021, comparadas con el resto del periodo 2018-2021 y con las posteriores (ambas en `elements_2021`, sin la reunión de transición):

| Grupo | Minutas | «de» por 1.000 | Palabras funcionales (%) | Palabras por oración | MTLD |
|---|---|---|---|---|---|
| Periodo 2018-2021, formatos anteriores | 24 | 95,0 (76–130) | 49,3 | 29,2 (21–39) | 65,0 |
| Periodo 2018-2021, formato de 2021 | 3 | 93,9 (88–98) | 50,2 | 34,9 (33–37) | 74,2 |
| Después, formato de 2021 | 39 | 102,2 (72–130) | 50,6 | 35,8 (28–46) | 58,7 |

- **En parte:**
  - **Longitud de oración:** las 3 ya tienen la del formato nuevo (34,9 frente a 35,8 después y 29,2 antes en el periodo).
  - **Frecuencia de «de»:** todavía no tienen la de las minutas posteriores (93,9 frente a 102,2); siguen en el nivel del resto del periodo.
  - **MTLD:** es el más alto de los tres grupos.
- **Lectura:** la longitud de oración cambia con la plantilla de abril de 2021. El aumento de «de» llega después, con las minutas posteriores a la salida. Con 3 minutas no se puede separar si viene de la plantilla, de la redacción o de la composición de la Junta.

## D36. Figura 29: conteo de votos por minuta

- **Pregunta:** ¿dice la minuta cuántos directores votaron por cada opción? Se responde con sí o no por minuta, y aparte se marca si menciona unanimidad.
- **Criterio:** está en `lexicons/vote_count_patterns.csv`, con `reviewed = no`; el detalle está en `docs/figuras.md`, figura 29. `banrep-minutas votes` escribe `data/processed/vote_counts_by_minute.csv`, que solo tiene marcas y nombres de patrones, sin texto (D33).
- **Base:** el texto completo sin la lista de asistentes, no el núcleo. La razón es que en 4 de las 5 minutas del periodo 2018-2021 con conteo, la oración del voto quedó clasificada como contexto. Es la única figura con otra base, y su pie lo dice.
- **Verificación a mano:** muestra de 10 minutas (semilla 42, estratificada por periodo y por detección). Acierta en las 10. La tabla está en `docs/figuras.md`.
- **Resultado:** el conteo aparece en 23 % de las minutas antes, 19 % en el periodo 2018-2021 y 79 % después. El 4 % de la figura 24 es en parte un artefacto de contar solo el núcleo. Lo que es real es que el periodo tiene pocas minutas con conteo porque casi todas sus decisiones fueron unánimes (19 de 27).
- **Figura 24:** su subtítulo dice ahora que el recuento de expresiones como "algunos miembros" o "la mayoría" también refleja el cambio de plantilla en cómo se reporta el voto, y no solo el matiz del debate.
- **Corrección durante la construcción:** el primer patrón escribía `directores?`, que no reconoce "director" en singular. Se cambió a `director(?:es|as?)?` antes de la verificación final. Los totales no cambiaron.

## D37. Entorno de modelos de lenguaje y figuras 26 a 28

- **Entorno:** un entorno virtual aparte, fuera del proyecto: `%LOCALAPPDATA%\banrep-nlp-env`, con Python 3.12.10 (`py -3.12`).
  - Tiene instalado `.[nlp]` en modo editable (torch 2.15 CPU, spaCy 3.8.18, sentence-transformers 6.3, BERTopic 0.17, UMAP 0.6) y el modelo `es_core_news_md` 3.8.
  - Los imports de torch, spacy y sentence_transformers funcionan, y el modelo de spaCy etiqueta en español. El Control de aplicaciones de Windows no bloqueó ninguna DLL en esa ruta, así que no hizo falta el plan alternativo en Kaggle o Colab.
  - **Un tropiezo:** la descarga del modelo de embeddings falló al primer intento por una asignación de memoria del cliente `hf-xet`. Con `HF_HUB_DISABLE_XET=1` funcionó.
  - **Para repetir:**

    ```powershell
    py -3.12 -m venv $env:LOCALAPPDATA\banrep-nlp-env
    & $env:LOCALAPPDATA\banrep-nlp-env\Scripts\python.exe -m pip install -e ".[nlp]"
    & $env:LOCALAPPDATA\banrep-nlp-env\Scripts\python.exe -m spacy download es_core_news_md
    $env:HF_HUB_DISABLE_XET = "1"; $env:PYTHONHASHSEED = "42"
    & $env:LOCALAPPDATA\banrep-nlp-env\Scripts\python.exe -m banrep_minutas.cli nlp-tables
    ```

- **Separación:**
  - `banrep-minutas nlp-tables` corre en ese entorno y escribe cuatro tablas en `data/processed/`: coordenadas UMAP por párrafo con su tópico, palabras de cada tópico, peso de cada tópico por minuta y categorías gramaticales por minuta. Solo tienen números y vocabulario, sin oraciones (D33).
  - Las figuras y el notebook leen esas tablas con el Python habitual, sin PyTorch.
- **Embeddings:** modelo `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`. Reemplaza al marcador de posición del config, que nunca se validó.
  - El vector de un párrafo es el promedio de los vectores de sus oraciones. Así, el límite de 128 subpalabras del modelo se aplica por oración y no corta los párrafos largos.
  - Se usan 785 párrafos del núcleo sin frases fijas, con al menos 15 tokens.
- **Figura 26:** UMAP en 2 dimensiones (15 vecinos, distancia coseno, semilla `random_seed`).
- **Figura 27, tópicos:** BERTopic sobre los mismos vectores, con UMAP de 5 dimensiones y semilla fija.
  - **Ajuste después de ver la primera corrida, porque así se hizo:**
    - Con HDBSCAN (tamaño mínimo 15), un solo tópico juntaba 652 de los 785 párrafos.
    - Además, BERTopic usa por defecto `language="english"`, que borra las tildes antes de contar palabras ("inflacin").
    - Se pasó a k-means con 10 grupos (semilla fija), `language="multilingual"` y c-TF-IDF con `reduce_frequent_words`.
  - Los tópicos son exploratorios: no entran en ninguna estimación.
  - **Sensibilidad a k** (`banrep-minutas nlp-topics-k`, `outputs/tables/topics_k_sensitivity.csv` y `topics_k_agreement.csv`): k = 6, 10 y 15 sobre los mismos vectores y con la misma semilla.
    - **Parecido con k = 10:** índice de Rand ajustado de 0,67 con k = 6 y de 0,63 con k = 15. Las particiones se parecen, pero no son la misma.
    - **Estable con los tres k:** el tópico de inflación básica ("promedio, inflación, básica, meta"), cerca de 11 % de los párrafos del periodo y 1 % después. Los párrafos de la decisión ("decidió, intervención"), 10 % en el periodo y 1 % después. La frase de plantilla "dependerán, decisiones, futuras", 4,5 % en el periodo y 14 a 18 % después. Y el tópico de "incremento, inflación, precios", que domina después (28 a 46 %).
    - **Cambia con k:**
      - Con k = 6, los dos tópicos de crecimiento se juntan en uno (31 % del periodo y 5 % después).
      - Con k = 15 aparece un tópico de "incertidumbre, pandemia, riesgo" que pesa más en el periodo (13,5 %) que antes (4,0 %) o después (7,7 %), y uno pequeño de inversión extranjera directa (11 párrafos, casi todos del periodo).
    - **Lectura:** la figura sostiene lo grueso (tópicos de plantilla y de decisión, inflación después), no el detalle de los tópicos más chicos. El subtítulo la marca como exploratoria.
- **Figura 28:** porcentaje de cada categoría gramatical (spaCy `es_core_news_md`, sin puntuación) por minuta, promedio por periodo.
- **Lo que muestran, en lenguaje descriptivo:**
  - **Figura 26:** los párrafos del periodo 2018-2021 se reparten por casi todo el mapa, mientras que los posteriores se concentran en una zona.
  - **Figura 27:** en 2018-2021 pesan algo más los tópicos de crecimiento e inversión y de inflación básica (5 a 7 puntos). Después pesan más los de inflación y precios y los de "decisiones futuras". El año 2026 tiene pocas minutas.
  - **Figura 28:** las categorías gramaticales cambian uno o dos puntos. En el periodo hay algo menos de preposiciones (19,8 % frente a 21,0 % y 21,1 %) y algo más de adjetivos, coherente con la menor frecuencia de «de» (D35).

## D38. El voto y el núcleo comparable: auditoría y núcleo v2

### Auditoría

`outputs/tables/core_v2_vote_audit.csv` responde, por minuta, si las oraciones que reportan la decisión o el voto caen dentro del núcleo (v1, D21). Se cuentan como tales las que tienen un conteo de votos (D36), "vot*", "unanim*", "por mayoría" o "mayoritari*". Las cifras van sin las minutas de transición.

| Grupo | Minutas con la decisión o el voto en el bloque de contexto (fuera del núcleo) | Minutas con conteo de votos que lo tienen dentro del núcleo |
|---|---|---|
| Antes (2012-2018) | 0 de 61 | 14 de 14 |
| Periodo 2018-2021 | **5 de 27** | **2 de 5** |
| Después (2021-2026) | 1 de 39 | 28 de 31 |
| Formato `long_2012` | 0 de 19 | sin conteos |
| Formato `standard_2014` | 0 de 48 | 14 de 14 |
| Formato `short_2019` | 0 de 11 | sin conteos |
| Formato `mixed_2020` | 2 de 7 | 1 de 3 |
| Formato `elements_2021` | 4 de 42 (3 del periodo y 1 después) | 29 de 33 |

- **La exclusión es sistemática, pero está concentrada:**
  - Entre diciembre de 2020 y julio de 2021, en 5 de las 6 minutas del periodo (2020-12-18, 2021-01-29, 2021-04-30, 2021-06-28 y 2021-07-30), la oración de la decisión o del voto quedó en el bloque de contexto.
  - Antes de diciembre de 2020 no pasa nunca, y después de la salida, solo una vez (2023-10-31).
  - Es un efecto de cómo el parser corta la plantilla de transición. No pasa en todo el corpus.
- **Las 3 minutas posteriores sin conteo en el núcleo** (marzo, junio y julio de 2026) lo tienen en el lead. Su núcleo sí narra el voto de cada grupo, pero sin el número.

### Núcleo v2

- **Definición:** v2 = v1 más las oraciones del bloque de contexto (no frases fijas) que reportan la decisión o el voto, con el mismo criterio de la auditoría.
  - El lead queda fuera, como en v1: es un resumen que solo tienen algunos formatos y repite lo que el núcleo ya dice.
  - v2 agrega una oración a 7 minutas: 6 del final del periodo 2018-2021 (incluida la de transición, 2021-09-30) y 2023-10-31.
- **Código y tablas:**
  - El código está en `core_v2.py` y el comando es `banrep-minutas core-v2`.
  - Tablas por minuta: `data/processed/core_v2_by_minute.csv` y `segments_core_v2.csv`, solo con números.
  - Comparación: `outputs/tables/core_v2_regression.csv` y `core_v2_placebo.csv`.
- **v1 sigue siendo la base.** La especificación congelada (D28), las figuras y el resumen siguen con v1 hasta que el autor decida. v2 se reporta al lado.

### v1 y v2 lado a lado

Regresión segmentada `base` (D25/D28), intervalos del 95 %:

| Medida | Entrada v1 | Entrada v2 | Salida v1 | Salida v2 |
|---|---|---|---|---|
| MTLD (principal) | 7,8 [−1,9; 17,5] | 7,7 [−2,1; 17,4] | 23,0 [14,1; 31,8] | 21,1 [12,4; 29,7] |
| MATTR (principal) | 0,020 [0,001; 0,039] | 0,020 [0,001; 0,039] | 0,037 [0,019; 0,055] | 0,037 [0,019; 0,054] |
| TTR por segmento (principal) | 0,001 [−0,025; 0,027] | 0,001 [−0,025; 0,027] | 0,047 [0,025; 0,069] | 0,042 [0,014; 0,070] |
| D35 (a) sin «de» | 21,5 [9,4; 33,7] | 21,7 [9,6; 33,7] | 20,3 [5,6; 35,0] | 18,4 [5,9; 30,9] |
| D35 (b) solo contenido | 105,5 [38,3; 172,6] | 106,8 [39,6; 174,0] | 76,7 [35,6; 117,7] | 71,4 [30,0; 112,8] |
| D35 (c) «de» como covariable | 7,0 [−1,4; 15,5] | 6,8 [−1,6; 15,3] | 15,7 [7,0; 24,5] | 13,9 [5,1; 22,6] |

Salto local de la salida, percentil en cada nulo (a: fechas al azar; b': cambios de la Junta verificados; c: cambios de formato; d: periodo posterior) y regla de D28:

| Medida | v1: a / b' / c / d | Regla v1 | v2: a / b' / c / d | Regla v2 |
|---|---|---|---|---|
| MTLD | 3,2 / 0 / 0 / 0 | respalda | 3,2 / 0 / 0 / 0 | respalda |
| MATTR | 32,2 / 9,1 / 100 / 16,2 | no | 32,2 / 9,1 / 100 / 16,2 | no |
| TTR por segmento | 11,2 / 0 / 0 / 0 | en parte | 14,8 / 0 / 0 / 6,4 | **no** |
| D35 (a) | 18,8 / 0 / 50 / 6,8 | no | 23,2 / 9,1 / 50 / 13,4 | no |
| D35 (b) | 9,2 / 0 / — / 21,6 | no | 13,6 / 0 / — / 26,6 | no |
| D35 (c) | 18,6 / 0 / 0 / 6,8 | no | 32,6 / 36,4 / 50 / 27,6 | no |

### Qué cambia con v2

- **Entrada:** no cambia en ninguna medida.
- **Salida, especificación principal:** baja algo en MTLD (de 23,0 a 21,1) y en TTR por segmento (de 0,047 a 0,042). Las dos siguen con intervalo sobre cero. MATTR no cambia.
- **Respaldo de los placebos:**
  - MTLD sigue respaldando la caída (percentiles 3,2 y 0).
  - TTR por segmento pasa de "en parte" a "no", porque frente al periodo posterior sube del percentil 0 al 6,4.
- **Variantes de D35:** siguen sin respaldo, y con v2 la salida queda aún menos inusual. Con «de» como covariable, el salto de la salida pasa del percentil 18,6 al 32,6 frente a fechas al azar.
- **Lectura:** incluir el voto quita a las últimas minutas de Soto parte de su ventaja de variedad, pero no cambia la conclusión de D35. La diferencia de nivel en la salida sigue en todas las versiones. Que el salto sea inusual sigue dependiendo de medir MTLD con «de», en v1 y en v2.

## D39. El núcleo v2 pasa a ser el principal

- **Decisión:** el núcleo comparable principal pasa a ser la v2 de D38: el núcleo de D21 más las oraciones del bloque de contexto que reportan la decisión o el voto. La v1 queda como robustez.
- **Razón, de definición:**
  - El núcleo se definió como "la discusión y la decisión de política" (D21).
  - La auditoría de D38 mostró que la v1 recortaba la decisión y el voto en 5 de las 6 minutas de diciembre de 2020 a julio de 2021. Lo hacía porque el parser dejaba esas oraciones en el bloque de contexto en los formatos de transición.
  - La v2 corrige eso y no cambia nada fuera de esas minutas, salvo una de 2023.
- **La decisión no se toma por sus efectos sobre los resultados.** Se toma por lo que el núcleo debe contener.
  - Los efectos ya se conocían por D38: la salida de MTLD baja algo y conserva su respaldo, y TTR por segmento pierde el "en parte". Habrían justificado tanto quedarse con la v1 como pasar a la v2.
  - Cualquiera que sea el resultado de recalcular todo con la v2, se reporta tal como salga, con la v1 al lado.
- **Qué no cambia:**
  - La especificación congelada de D28 (regresión segmentada `base`, efectos fijos de formato, `log(n_tokens)`, tendencia previa, MTLD, MATTR y TTR por segmento) y la regla de respaldo siguen iguales. Solo cambia el texto sobre el que se miden.
  - El lead sigue fuera del núcleo.
- **Implementación:**
  - `core.version` en `config/config.yaml`.
  - La versión se aplica en un solo punto, al leer `sentences.parquet` (`core_version.read_sentences`), así que todo el pipeline (métricas, segmentos, conteos de términos, tablas de texto, pandemia, palabras funcionales y modelos de lenguaje) usa la misma definición.
  - La v1 se recalcula en `data/processed/core_v1/`.
  - Las tablas de resultados de `outputs/tables/` llevan las dos versiones, con la columna `core_version` (versión del núcleo: `v2` o `v1`). En las filas de la v1, el rol "principal" pasa a "robustez".
- **Resultado del recálculo** (`banrep-minutas rebuild`; las filas de la v1 reproducen exactamente las cifras anteriores):
  - **Entrada:** no cambia. MTLD da 7,7 [−2,1; 17,4] con la v2 y 7,8 con la v1.
  - **Salida en la especificación principal:**
    - MTLD: 21,1 [12,4; 29,7] con la v2 y 23,0 con la v1. Respalda en las dos (percentiles 3,2 y 0).
    - MATTR: no cambia.
    - TTR por segmento: 0,042 [0,014; 0,070] con la v2 y 0,047 con la v1. Pasa de "en parte" a "no".
  - **Pandemia (D32):** MTLD queda entre 14,3 y 21,9 con todas las variantes y siempre sobre cero. TTR por segmento queda con el límite inferior en torno a cero con varios controles.
  - **D35:** el nivel sigue (18,4 sin «de» y 13,9 con «de» como covariable), y el salto sigue sin ser inusual (percentiles 23 y 33).
  - **Event study:** el contraste tardío − previo de la salida pasa de −14,5 [−27,8; −1,2] a −12,5 [−25,8; 0,7].
  - **Ninguna conclusión del resumen cambia.**
- **Figuras:** se regeneraron sobre la v2. Cambian las cifras de las figuras 15, 17, 22, 24, 25, 27 y 28. El 4 % de votación de la figura 24 pasa a 15 %, porque la v2 incluye la oración del voto. `docs/figuras.md` lo dice.
- **D38:** las tablas `core_v2_*` quedan como estaban: son la comparación hecha antes de esta decisión.

## D40. Las figuras giran en torno al periodo de Soto; la pandemia es una capa secundaria

- **Decisión:** el rótulo de las figuras, el notebook, el README y los documentos vuelve a nombrar a Soto: "Periodo de Carolina Soto en la Junta (jul-2018 a ago-2021)", con "Antes de Soto (2012-2018)" y "Después de Soto (2021-2026)". Sustituye a "Periodo 2018-2021 de la Junta" (D31).
- **Razón:** el periodo de Soto es el objeto de estudio. Nombrarlo dice qué se compara; no atribuye el texto a una persona.
- **La cautela se conserva en el texto:**
  - Los subtítulos siguen siendo descriptivos, sin lenguaje causal, y los tests lo comprueban ("efecto", "causa", "provocó", "gracias a").
  - El notebook, el README y el resumen repiten que las minutas son textos colectivos de la Junta y que se reportan asociaciones.
  - La figura 30 muestra, junto al periodo, lo que coincide con la salida: el formato nuevo, tres codirectores nuevos y un ministro de Hacienda nuevo.
- **Qué no cambia:** las cifras, las tablas de resultados, la especificación congelada de D28 y el núcleo v2 de D39. Esto es jerarquía visual, rótulos y una figura nueva.
- **Gramática visual** (`viz/style.py`, detalle en `docs/figuras.md`):
  - **Eje principal:** los tres periodos con color fijo. El de Soto es el naranja saturado y los otros dos van atenuados; la paleta pasa el validador de la guía de visualización con todos los pares. En las series, una banda naranja con bordes en la entrada y la salida; la serie va en un gris pizarra que no es color de periodo.
  - **Capa secundaria:** la pandemia, del 2020-03-12 al 2022-06-30 (fin legal por la Resolución 666 de 2022, la misma ventana de D29 y D32). Nunca usa un color de periodo: es un rayado tenue en las series y en las barras, y un marcador hueco para las minutas o los párrafos de la ventana.
  - **Leyenda compacta** bajo el subtítulo, con las dos capas.
- **Figura 13:** pasa a ser "Soto antes de la pandemia frente al periodo anterior a Soto": las 12 minutas del periodo de Soto anteriores a la emergencia (jul-2018 a feb-2020; la última es de enero de 2020) frente a las 61 anteriores, con el número de minutas en el título del panel. El método es el de la figura 5; la comparación ya excluía las minutas de la pandemia.
- **Figura 30 (nueva):** línea de tiempo con el periodo de Soto, la ventana de la pandemia, los formatos, el número de minutas por tramo y los cambios de la Junta de 2021. Solo se dibujan los cambios con `verified: true`; quedan fuera la salida de Echavarría como gerente y la de Galindo como codirector. Es la primera figura del notebook.
- **Tablas publicadas:** `banrep-minutas label-tables` (`period_columns.py`) agrega dos columnas a las tablas que se pueden ubicar en el tiempo:
  - `soto_period`: antes, soto o después;
  - `pandemic_window`: sí o no; para una fila que es un periodo entero, no o en parte.
  - Las filas se ubican por `minute_id`, por `meeting_date` o `cut_date`, o por una columna de periodo. Edita los CSV como texto y conserva cada celda carácter por carácter; se verificó en las 16 tablas que ninguna cifra cambió.
  - Las tablas cuyas filas son estimaciones de la entrada o de la salida (regresión, placebos, robustez) quedan como estaban.
  - `rebuild` lo corre al final.
- **Dónde no se pudo separar la pandemia:** en las figuras 15, 16 y 28 la tabla de origen junta cada periodo entero, y la 17 compara dos periodos completos. Esas figuras muestran los periodos por color; las 15, 16 y 28 dicen en el subtítulo que la pandemia no se separa.
- **Documentos históricos:** las entradas anteriores de este archivo y `docs/auditoria_publicacion.md` conservan el rótulo de su momento (D31).

## D41. Entorno único, figuras 7 a 9 y marca de léxico preliminar

- **Entorno único (reemplaza la separación de D37).** Un solo entorno con **Python 3.12** corre tests, lint, `make audit`, figuras, notebook y `nlp-tables`.
  - **Razón:** con dos entornos, el notebook se había ejecutado con 3.14 y las tablas de modelos de lenguaje con 3.12. Un entorno evita esa deriva y es lo que un lector del repo puede reproducir. Python 3.12 porque PyTorch todavía no tiene ruedas estables para versiones más nuevas.
  - **Cómo:** `requires-python = ">=3.12,<3.13"` y ruff con `py312` en `pyproject.toml`. `make install` instala `.[dev,notebook,nlp]` y el modelo `es_core_news_md`. Todos los objetivos del `Makefile` llaman `$(PY) -m …`, con `PY ?= python`, así que corren en el entorno activo o en el que se pase.
  - **`make doctor`** (`scripts/doctor.py`, solo biblioteca estándar) comprueba Python 3.12, que `banrep_minutas` esté instalado en modo editable desde este repo, que el comando `banrep-minutas` sea del mismo entorno, cada extra y el modelo de spaCy. `--skip-nlp` deja fuera PyTorch.
  - **CI:** solo Python 3.12. Instala `.[dev,notebook]` y corre `doctor --skip-nlp`, lint, `audit` y tests. No instala PyTorch: las figuras y el notebook leen las tablas de `nlp-tables`, no las rehacen.
  - **Localmente** el entorno es `%LOCALAPPDATA%\banrep-nlp-env` (el de D37, que ya tenía los cuatro extras). La `.venv` con Python 3.11 de la carpeta del proyecto queda en desuso; no se borró.
- **Figuras 7 a 9 (tanda B, `viz/results.py`).** Núcleo v2 como principal (D39).
  - **7:** promedio por minuta de MTLD, MATTR y TTR por bloque en cada periodo, con intervalo del 95 % por remuestreo de minutas (`analysis.bootstrap_reps`, semilla `random_seed`) y un rombo con la v1. Promedios simples, sin ajuste.
  - **8:** dibuja `outputs/tables/event_study.csv`. Los puntos en otro formato que la reunión de referencia van tenues; los de la pandemia, huecos.
  - **9:** dibuja `placebo_draws.csv` (500 fechas al azar y los cortes b' verificados) con el corte real y su percentil de `placebo_summary.csv`.
  - Ninguna estimación nueva: la 7 resume las métricas publicadas y la 8 y la 9 dibujan tablas que ya existían.
- **Léxico preliminar.** Ningún léxico de `lexicons/` está revisado. Cada `FigureSpec` declara los léxicos que dibuja; mientras alguno tenga una fila con `reviewed = no`, `render` añade al subtítulo "Léxico preliminar, sin revisión manual: …". La marca se calcula del CSV, así que desaparece sola al revisarlo.
  - **Figuras marcadas:** 5, 13, 21 y 22 (pandemia), 24 (posiciones) y 29 (votos). Se quitaron de las figuras 24 y 29 las menciones fijas equivalentes, para no repetirlas.
  - **Figura 4:** sigue pendiente. El notebook llama `viz.show_or_notice`, que muestra "pendiente de revisión de léxicos" en lugar de fallar.
  - **Dependencia indirecta:** el núcleo v2 usa los patrones de votos para elegir oraciones (D38). Las figuras del núcleo v2 no llevan la marca por eso; se documenta en `docs/figuras.md` y en el README.

