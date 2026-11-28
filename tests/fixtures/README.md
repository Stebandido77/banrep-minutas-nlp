# Fixtures

Archivos de prueba para tests sin red.

| Archivo | Origen |
|---|---|
| `listing_page0.html` | Real: tabla y paginador de `banrep.gov.co/es/minutas?page=0` (2026-11-05), recortado. |
| `listing_last_page.html` | Sintético, con el mismo marcado: última página, entrada en PDF y fecha sin `<time>`. |
| `listing_empty.html` | Sintético: página posterior a la última. |
| `bot_challenge.html` | Real, sin identificadores de sesión: respuesta del gestor de bots (Radware). |
| `minute_page.html` | **Real, recortado:** copia de Wayback del 2024-08-05 de `/es/noticias/minutas-banrep-julio-2024`. Lead (`field-general-txt`), `<time>` de publicación y título sin fecha de reunión. Lo usan también los tests de `scrape` e `ingest`. |
| `minute_2013.html` | **Real, recortado:** copia del 2024-08-17 de `/es/noticias/junta-directiva/minutas-marzo-2013` (sitio migrado en 2024: encabezados h2/h3, bloques laterales con la misma clase de cuerpo). |
| `minute_2015.html` | **Real, recortado:** copia del 2018-07-08 de `/es/minutas-10-2015` (Drupal 7: toda la minuta en un `<p>` partido con `<br><br>`, encabezados en `<strong>`). |
| `minute_2019.html` | **Real, recortado:** copia del 2019-08-02 de la minuta del 26 de julio de 2019. Conserva a propósito el menú lateral con los nombres de los miembros de la Junta, que no deben leerse como asistentes. Publicación en `<span content>`. |
| `minute_2021.html` | **Real, recortado:** copia del 2021-08-03 de la minuta del 30 de julio de 2021 (sin lista de asistentes). |
| `minute_2025.html` | **Real, recortado:** copia del 2025-05-06 de `/es/noticias/minutas-banrep-abril-2025` (fecha de publicación en texto plano, sin `<time>`). |
| `minute_2025_07.html` | **Real, recortado:** copia del 2025-08-06 (`20250806003700`) de `/es/noticias/minutas-banrep-julio-2025`. Título y `<h1>` son un titular sin la palabra "minuta"; el filtro de título anterior la rechazaba como `not_a_minute_page` (D20). |
| `minute_pdf_only.html` | Sintético: minuta antigua que solo enlaza a un PDF. |
| `manual_saved_minute.html` | Sintético: minuta guardada a mano desde el navegador, con `<link rel="canonical">` (tests de `ingest`). |
| `wayback_good_2016.html` | Sintético, con el marcado de una copia cruda (`id_`) de 2016: Drupal 7, `.field-name-body`, sin `<time>`. Debe aceptarse. |
| `wayback_good_2026_radware.html` | Sintético, con el marcado de una copia de 2026: cuerpo en `<main>` y el script de Radware que el sitio inserta en todas las páginas. Debe aceptarse. |
| `wayback_radware_no_body.html` | Sintético: copia con el script de Radware y sin el cuerpo de la minuta. Debe rechazarse como `radware_challenge`. |


**Recorte mínimo (D33, 2026-11-14):** los fixtures reales se redujeron al mínimo que necesitan los tests. Un minimizador quitó bloques y nodos de texto y acortó los restantes, y conservó cada cambio solo si los tests que leen el fixture seguían pasando. El texto que buscan las aserciones negativas quedó protegido. Cada fixture dice en su encabezado la URL de origen y la fecha de captura. No sirven como copia de la minuta: para eso está el scraper.

**Cómo se recortaron los fixtures reales (2026-11-12):** a partir de la copia cruda de `data/raw/html/` se conservó el `<title>`, el `<h1>` y el nodo del artículo completo (el elemento con clase `node` que contiene el cuerpo). En `minute_2019.html` también se conservó el menú lateral de la Junta. Se quitaron `<head>` (salvo `charset` y `title`), scripts, estilos, imágenes, formularios, comentarios y todos los atributos salvo `class`, `href`, `datetime`, `content` y `property`. El texto de la minuta no se tocó: `parse_minute_html` da el mismo resultado sobre el fixture y sobre la copia completa.
