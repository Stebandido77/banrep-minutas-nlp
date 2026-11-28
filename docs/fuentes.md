# Fuentes

## Minutas

- Listado oficial: https://banrep.gov.co/es/minutas
  - Paginación `?page=N`, páginas 0 a 19 aproximadamente, 12 entradas por página.
  - Filtro por año de 2007 hasta hoy.
  - Versión en inglés: `/en/minutes`.
- Patrón de URL de cada minuta: `https://www.banrep.gov.co/es/noticias/junta-directiva/minutas-banrep-[mes]-[año]`
  - El mes del slug no siempre coincide con la fecha de publicación (ejemplo: la minuta de septiembre de 2026 se publicó el 5 de octubre de 2026).
- Publicación: entre 1 y 3 días hábiles después de cada reunión (en 2019-2023, casi siempre 1 o 2; D18). La página de cada minuta trae la fecha en el campo "Fecha de publicación": `<span content>` en 2019-2021, `<time>` desde 2022 y a veces solo texto ("Martes, 06 mayo 2025"). Las de 2014-2018 no la traen.
- Los documentos de trabajo revisados en las reuniones aparecen en el mismo listado. Hay que filtrarlos: no son minutas.
- Algunas rutas `.../print/pdf/node/<id>` aparecen en buscadores. Revisar en la Fase 1 si las minutas antiguas solo existen como PDF.
- Estructura del listado (verificada el 2026-11-05): tabla Drupal `table.cols-2`. Cada fila tiene `td.views-field-field-date-format > time[datetime]` (fecha de publicación) y `td.views-field-title > a` (título y enlace). El paginador es `nav.pager` con `a[rel=next]`, 20 páginas (`?page=0..19`). Hay un filtro por año (`<select>` con valores 2007 a 2026).
- Las minutas recientes están en `/es/noticias/junta-directiva/minutas-banrep-<mes>-<año>`. Los documentos de trabajo están en `/es/junta-directiva/documento-trabajo-revisado-junta-<mes>-<año>`.
- **Acceso:** el sitio usa un gestor de bots (Radware/perfdrive) que redirige los requests automatizados a un captcha. Ver `docs/decisiones.md`, D10.

## Copias en el Internet Archive (2012-2026)

- `banrep-minutas wayback` descarga las minutas desde copias del Wayback Machine, sin contactar banrep.gov.co (D16). El índice está en `data/raw/wayback_index.json` y el detalle por URL en `data/raw/wayback_report.json`.
- Patrones de URL de minuta archivados, según la época:
  - `/es/noticias/junta-directiva/minutas-<mes>-<año>` (minutas de 2012-2014 migradas al sitio nuevo; casi todas las copias son de agosto de 2024).
  - `/es/minutas-<MM>-<año>` (2014-2019; sitio Drupal 7, cuerpo en `.field-name-body`).
  - `/es/minutas-reunion-junta-directiva-[del-]banco-republica-...` (2019-2022). El cuerpo está en `div.body.field` dentro del nodo; `<main>` también contiene un menú lateral con los nombres de los miembros de la Junta (D18).
  - `/es/noticias/minutas-banrep-<dd>-<mm>-<año>` y `/es/noticias/minutas-banrep-<mes>-<año>` (2023 en adelante).
- Una misma minuta puede aparecer con dos URL (por ejemplo, `minutas-12-2014` y `junta-directiva/minutas-diciembre-2014`). El reporte las marca como `possible_duplicates` por fecha de reunión. La deduplicación final se hace en la Fase 2.
- Desde 2024, el sitio inserta el script de Radware en todas sus páginas. Por eso una copia con ese script no se descarta por eso solo; se descarta cuando además le falta el cuerpo de la minuta.

## Brecha: minutas de 2007 a 2011

**Estado: sin fuente. No se rellena ni se estima.** El corpus de este periodo queda vacío hasta que haya una fuente verificable.

```
año     2007 2008 2009 2010 2011 | 2012 ... 2026
fuente   --   --   --   --   --  | Wayback (D16)
```

- **Qué falta:** todas las minutas publicadas entre 2007 (cuando la Junta empezó a publicarlas) y 2011, incluido el texto, la fecha de reunión y la asistencia. También falta el listado oficial de esos años, así que no se sabe cuántas son.
- **Qué se intentó (2026-11-05):**
  - `scrape` contra banrep.gov.co: bloqueado por el captcha de Radware (D10).
  - Índice CDX del Wayback Machine con los prefijos `banrep.gov.co/es/minuta`, `/es/noticias/minuta` y `/es/noticias/junta-directiva/`: la minuta más antigua es de 2012. La copia más antigua del listado `/es/minutas` es de 2013, y las páginas archivadas del listado con `?page=N` tienen otro diseño y no traen las entradas antiguas. Las consultas a otros prefijos del sitio anterior a 2014 (`banrep.gov.co/minuta`, `banrep.gov.co/junta`) devolvieron respuestas vacías o con error; las de `banrep.gov.co/docum/Lectura_finanzas` y `/sites/default/files/publicaciones/archivos/min` no devolvieron nada.
  - Repositorio institucional (`repositorio.banrep.gov.co`): la única búsqueda devolvió documentos que citan las minutas, no las minutas. Ver D16 sobre la consulta a su API.
- **Opciones:**
  1. **Derecho de petición** al Banco de la República pidiendo las minutas de 2007-2011 (o el corpus completo) en formato digital.
  2. **`banrep-minutas ingest <carpeta>`** con archivos guardados a mano desde un navegador (D14), registrando la URL de origen en el nombre o en la página.
- Mientras la brecha siga abierta, todo análisis cubre 2012 en adelante y lo dice. Esto afecta los placebos de cambios de la Junta en 2007-2011 (D13), que no se pueden evaluar con texto.

## Composición de la Junta

Las entradas y salidas desde 2007 están en `config/config.yaml` (`board_events`), cada una con su fuente, su confianza (D13) y el campo `verified`. La verificación (D30) usó decretos, autos del Consejo de Estado y prensa con fecha. No se usaron Wikipedia ni banrep.gov.co como única fuente.

- **Verificadas:** 36 de los 48 eventos desde 2012. Entre ellas, la salida de Carolina Soto (renuncia del 2021-08-27) y los cambios de febrero a mayo de 2021.
- **Sin verificar (`verified: false`), con la fecha original intacta:** salidas de José Darío Uribe (2017-01-03), Carlos Gustavo Cano (2017-01-31) y César Vallejo (2017-02-28); entrada de Gerardo Hernández (2017-03-15); **entrada de Carolina Soto (2018-07-26)**, cuya primera reunión es la del 2018-07-27 con cualquier lectura de la fuente; salida de Juan Pablo Zárate (2019-09-09); entrada y salida de Arturo Galindo (2020-02-01 y 2021-03-01); salida de Juan José Echavarría como gerente (2021-01-03); entrada de Olga Lucía Acosta (2023-01-27); entradas de Diego Guevara (2024-12-04) y Germán Ávila (2025-03-25) como ministros. El motivo de cada una está en D30.
- **Antes de 2012:** los 8 eventos de 2007-2010 no se revisaron, porque no hay minutas de ese periodo en el corpus.
- **Cómo se usan:** el placebo con otros cambios de la Junta se repite solo con fechas verificadas (D31), y la tabla cronológica de la salida aparta a quien depende de una fecha sin verificar cercana a la reunión.

Fuentes de las dos fechas de Carolina Soto:

- Posesión: Portafolio, 2018-07-26 (https://www.portafolio.co/economia/carolina-soto-se-estrena-hoy-en-el-banrepublica-519480).
- Renuncia: Valora Analitik, 2021-08-27 (https://www.valoraanalitik.com/?p=138313), y auto del Consejo de Estado del 2022-02-17 (https://www.consejodeestado.gov.co/wp-content/uploads/2022/ExminCarras2.pdf).
