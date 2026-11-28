# Auditoría previa a la publicación

Revisión del 2026-11-14 sobre lo versionado: 121 archivos de `git ls-files`, más el historial completo (`git log -p --all`) para las búsquedas de datos sensibles. La rama `main` va 12 commits por delante de `origin/main` y **no se hizo push**. La revisión fue de solo lectura, salvo las correcciones del final.

## 1. Rutas locales, correos, tokens, cookies y sesiones

| Búsqueda | Resultado |
|---|---|
| Rutas absolutas (`C:\Users`, `C:/Users`, `/home/…`) y el nombre de usuario local | **Nada** en lo versionado ni en el historial. La ruta absoluta que iba a quedar en `outputs/tables/controls_notes.txt` se quitó antes del commit `aaf0f0a` (hash tras la reescritura de D33) |
| Correos | **Nada** en los archivos. Los 13 commits usan el correo `noreply` de GitHub como autor y como committer |
| Tokens y claves (`api_key`, `secret`, `token=`, `bearer`, `password`, prefijos `ghp_`, `sk-`, `AKIA`) | **Nada.** La única coincidencia es una imagen PNG en base64 dentro del notebook, que es un falso positivo |
| Cookies e identificadores de sesión (`Set-Cookie`, `Cookie:`, `PHPSESSID`, `JSESSIONID`, `_abck`, `bm_sz`, `rbzid`, `__cf_bm`, `incap_ses`) | **Nada** |
| Notebook | Sin rutas locales. Los metadatos solo traen el kernel `python3` y la versión de Python |

El nombre del autor aparece en `LICENSE` y en `pyproject.toml`, como corresponde a un repo público.

## 2. Archivos de datos y fixtures versionados

**`data/`:**

- `data/raw/.gitkeep`, `data/interim/.gitkeep`, `data/processed/.gitkeep`.
- `data/external/README.md`. Los archivos del DANE y de la tasa de política no se versionan (D29).
- `data/processed/`, solo tablas derivadas y sin texto de las minutas:
  - `metrics_by_minute.csv` (D6);
  - `metrics_columns.csv`, `metrics_length_correlations.csv` y `metrics_report.md` (D23);
  - `technical_lexicon_sensitivity.csv`, `segments_core.csv`, `paragraph_metrics.csv` y `segment_contrasts.csv` (D24);
  - `term_counts_core.csv` (D27).

**No hay corpus crudo ni intermedio.** `data/raw/*` y `data/interim/*` están en `.gitignore`, y lo único versionado ahí son los `.gitkeep`.

**`tests/fixtures/`, 16 archivos:**

- 7 copias reales recortadas: el listado y seis minutas. Conservan el texto de la minuta, sin scripts, estilos ni atributos de seguimiento.
- 8 sintéticos.
- 1 respuesta real del gestor de bots.
- Su origen y cómo se recortaron están en `tests/fixtures/README.md`.

**Para tu decisión** (no lo corregí, porque son decisiones ya registradas y no es seguro cambiarlas sin ti):

- **D6 dice "solo `metrics_by_minute.csv`".** D23, D24 y D27 ampliaron la lista, siempre con tablas derivadas. Si quieres que D6 sea literal, hay que sacar las demás del repo.
- **`term_counts_core.csv` (1,4 MB)** trae el conteo de cada palabra por minuta. No permite reconstruir el texto, pero sí el vocabulario completo de cada minuta.
- **`docs/revision_nucleos.md`** incluye el texto completo de 10 minutas públicas, para la revisión manual (D23). Las 6 minutas de `tests/fixtures/` también llevan su texto. D23 lo justifica así: D6 excluye el corpus completo, no los extractos para revisión. Conviene confirmarlo frente a los términos de uso del sitio antes de publicar.

## 3. `tests/fixtures/bot_challenge.html`

**Sin identificadores ni cookies.**

- El único valor de sesión, `__uzdbm_1`, está como `"REDACTED"` desde el primer commit que lo agregó (`e486a31`). El historial no tiene otra versión del archivo.
- `__uzdbm_7` es el dominio (`banrep.gov.co`).
- El cargador `stormcaster.js` se quitó.
- No hay cabeceras HTTP, cookies ni direcciones IP.

Los dos fixtures sintéticos con el script de Radware (`wayback_good_2026_radware.html` y `wayback_radware_no_body.html`) usan el mismo valor redactado.

## 4. Fechas de `board_events` sin verificar

12 de los 48 eventos desde 2012 siguen en `verified: false` (D30). Los 8 eventos de 2007-2010 tampoco están verificados, pero no hay minutas de esos años.

| Fecha | Evento |
|---|---|
| 2017-01-03 | José Darío Uribe, salida como gerente |
| 2017-01-31 | Carlos Gustavo Cano, salida como codirector |
| 2017-02-28 | César Vallejo, salida como codirector |
| 2017-03-15 | Gerardo Hernández, entrada como codirector |
| 2018-07-26 | Carolina Soto, entrada como codirectora (la primera reunión es la del 2018-07-27 con cualquier lectura de la fuente) |
| 2019-09-09 | Juan Pablo Zárate, salida como codirector |
| 2020-02-01 | Arturo Galindo, entrada como codirector |
| 2021-01-03 | Juan José Echavarría, salida como gerente |
| 2021-03-01 | Arturo Galindo, salida como codirector |
| 2023-01-27 | Olga Lucía Acosta, entrada como codirectora |
| 2024-12-04 | Diego Guevara, entrada como ministro de Hacienda |
| 2025-03-25 | Germán Ávila, entrada como ministro de Hacienda |

**Dónde se aclara:**

- Ya estaba en D30 (`docs/decisiones.md`).
- **Antes de esta revisión no estaba ni en el README ni en `docs/fuentes.md`.** `fuentes.md` todavía decía "fechas por verificar" y "falta verificarla". Se corrigió (ver §6).
- D31 explica cómo se usan en los análisis: el placebo b' usa solo las fechas verificadas, y la tabla cronológica aparta a quien depende de una fecha sin verificar cercana a la reunión.

## 5. Redacción: periodo de la Junta, no efecto de una persona

| Lugar | Antes | Estado |
|---|---|---|
| README, pregunta | "¿cambió … cuando Carolina Soto fue codirectora?" | **Corregido:** "en el periodo 2018-2021 de la Junta (…los años en que Carolina Soto fue codirectora)", más una frase que dice que el análisis compara periodos y no mide el efecto de una persona |
| README, hipótesis | "durante el periodo de Carolina Soto … después de su salida" | **Corregido:** "en el periodo 2018-2021 de la Junta … y disminuyeron después" |
| README, estado | "esqueleto (Fase 0)", desactualizado | **Corregido:** fases 1 a 5 en curso, con enlace a `docs/resumen_resultados.md` |
| README, advertencias | ya hablaba de asociación | Se agregaron el ministro y el formato a los cambios simultáneos, y la nota sobre las fechas sin verificar |
| Títulos de las figuras 1, 2, 3, 5 y 6 | No mencionan a ninguna persona | Sin cambios |
| Leyendas, paneles y subtítulos de las figuras | "Antes de Soto / Durante Soto / Después de Soto", franja "Carolina Soto en la Junta", "periodo de Soto" | **Corregido:** "Antes (2012-2018) / Periodo 2018-2021 de la Junta / Después (2021-2026)". Las etiquetas salen de `viz.period_labels` en `config.yaml` |
| Figuras exploratorias | "Soto: entra / sale" | **Corregido:** "periodo 2018-2021: inicio / fin" |
| `docs/figuras.md` | "periodo de Soto" | **Corregido** |

**Lo que se dejó como está:**

- `docs/resumen_resultados.md`, `docs/decisiones.md` y las tablas siguen usando "Soto" para fechar los cortes: "al llegar Soto", "salida", `focal_member`. Es la definición de las fechas, y la conclusión dice expresamente que el resultado no se atribuye a una persona.
- Cambiar ese vocabulario técnico en todo el repo no es una corrección segura, así que lo dejo a tu criterio.

## 6. Qué se corrigió

- **`README.md`:** la pregunta, la hipótesis y el estado. Se agregó la nota sobre las fechas sin verificar.
- **`docs/fuentes.md`:** la sección de composición de la Junta queda actualizada con lo verificado y lo pendiente.
- **Figuras:** `viz.period_labels`, la franja de contexto (`viz/style.py`), los subtítulos y los textos alternativos de la figura 5 (`viz/descriptive.py`), las anotaciones exploratorias y `docs/figuras.md`.

## 7. Qué queda pendiente antes de un push

- **Datos publicados:** decidir sobre `term_counts_core.csv`, `docs/revision_nucleos.md` y los fixtures con texto real (§2).
- **Términos de uso:** revisar los del sitio del Banco de la República frente a esos extractos.
- **Las 12 fechas sin verificar.**
- **El push en sí:** se hace solo cuando lo pidas.

## 8. Decisión posterior (D33, 2026-11-14)

- **`term_counts_core.csv`:** se mantiene.
- **Fixtures con texto real:** se recortaron al mínimo que piden los tests. Cada uno lleva en el encabezado la URL de origen y la fecha de captura.
- **`docs/revision_nucleos.md`:** salió del seguimiento de git y de la historia local, y está en `.gitignore`. El resultado de la revisión va en `docs/revision_nucleos_resultado.md`, sin texto original.

## 9. Preparación del primer push (2026-11-28)

Revisión y cambios para dejar el repo listo para publicar. **No se hizo push ni se tocó `origin`**, salvo una consulta de solo lectura (`git ls-remote`). Antes de empezar se guardó un respaldo nuevo: un `git bundle` con todas las ramas y una copia completa de la carpeta, fuera del repo.

### Entorno (D41)

- Un solo entorno con Python 3.12 corre todo. `make doctor` (`scripts/doctor.py`) comprueba la versión, la instalación editable desde este repo, el comando `banrep-minutas`, los cuatro extras y el modelo `es_core_news_md`.
- Resultado en el entorno local: doctor completo; `ruff check` y `ruff format --check` sin hallazgos; `make audit` sin rutas locales; 350 tests en verde; `banrep-minutas figures` escribe 52 PNG (26 figuras en dos formatos); el notebook corre de arriba abajo sin errores con el kernel de Python 3.12.
- En esta máquina no hay GNU Make: se corrieron las recetas del `Makefile` con el mismo intérprete.
- CI queda en Python 3.12 con doctor (sin el extra `nlp`), lint, audit y tests.

### Figuras y léxicos

- Figuras 7, 8 y 9 hechas (`viz/results.py`, docs/figuras.md, tanda B).
- La figura 4 sigue pendiente de revisión de léxicos. El notebook muestra un aviso en su lugar.
- Los seis léxicos y patrones siguen con `reviewed = no`: técnico, cautela, adversativos, pandemia, posiciones y votos. Las figuras 5, 13, 21, 22, 24 y 29 llevan "Léxico preliminar" en el subtítulo. La tabla está en el README y en `docs/figuras.md`.

### Metadatos

- `CITATION.cff` nuevo, con autor y usuario de GitHub, sin correo. `LICENSE` (MIT) y `.gitignore` sin cambios. `pyproject.toml` con `requires-python` 3.12, palabras clave y URL del repositorio.
- **Búsquedas sobre los 186 archivos versionados:** ninguna ruta absoluta ni nombre de usuario local (solo aparecen los patrones genéricos que describen el detector en `hygiene.py` y en este documento); ningún correo; ningún token, clave ni cookie.
- **Autor y committer** de todos los commits: el correo `noreply` de GitHub.
- `tests/fixtures/bot_challenge.html` tenía la fecha de captura pero no la URL de origen en el encabezado; se agregó. Ahora los 16 fixtures HTML llevan "Source" y "Captured", o la marca "SYNTHETIC".

### Historia limpia: rama `main-limpia`

Se creó a partir del árbol final de `main` (mismo árbol, verificado por hash), con siete commits temáticos en español, en este orden:

1. Estructura y configuración.
2. Adquisición: scraping, ingesta y Wayback.
3. Parser, auditoría del corpus y preprocesamiento.
4. Métricas léxicas y tablas derivadas.
5. Análisis: regresión segmentada, estudio de eventos y placebos.
6. Figuras y notebook.
7. Documentación.

**Verificación en esa rama:**

| Comprobación | Resultado |
|---|---|
| Tests, lint y `make audit` en el último commit (worktree aparte, con el código de la rama) | 350 tests en verde, sin hallazgos de lint, sin rutas locales |
| `docs/revision_nucleos.md` en algún objeto | **No**: ni por nombre ni por el blob del archivo local |
| Fixtures recortados y con fuente y fecha de captura | Sí, en los seis commits que los contienen (aparecen en el segundo). Ninguno pasa de 10 KB |
| Rutas absolutas o correos personales | Ninguno, en ninguno de los siete commits |

La rama `main` anterior se conserva, con toda su historia.

### El remoto no está vacío

`git ls-remote origin` muestra `refs/heads/main` en `e486a31` ("Implement Phase 1 scraping with fixture-based tests", 2026-11-04, 38 archivos). Ese commit no tiene rutas locales, correos personales ni `revision_nucleos.md`. Es ancestro de `main`, pero **no** de `main-limpia`, así que `git push -u origin main-limpia:main` será rechazado.

Hay dos salidas, y la decisión es del autor:

- **Reemplazar la historia remota** (recomendado: el remoto solo tiene ese commit inicial):

  ```bash
  git push --force-with-lease=main:e486a31 -u origin main-limpia:main
  ```

  El `--force-with-lease` fijado a `e486a31` falla si alguien cambió el remoto desde la última consulta. GitHub puede seguir sirviendo `e486a31` por su hash durante un tiempo, pero no tiene nada sensible.

- **Conservar `e486a31`:** vaciar antes el repo en GitHub, o rehacer `main-limpia` sobre ese commit. En ese caso la historia empieza con un mensaje en inglés.

### Para la página del repo en GitHub

- **Descripción:** "Variedad léxica de las minutas de la Junta Directiva del Banco de la República (2012-2026): pipeline reproducible, métricas MTLD/MATTR y figuras descriptivas. Análisis personal."
- **Temas:** `nlp`, `spanish-nlp`, `central-bank`, `monetary-policy`, `colombia`, `lexical-diversity`, `text-as-data`, `computational-social-science`, `python`, `reproducible-research`.

### Qué sigue pendiente (no impide el push)

- Revisión manual de los seis léxicos y de los cortes del núcleo.
- Las 12 fechas de la Junta sin verificar.
- El control de tasa de política, que necesita una descarga manual.

