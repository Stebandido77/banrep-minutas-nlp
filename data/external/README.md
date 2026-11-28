# Series externas para los controles de robustez (D29)

Los archivos de esta carpeta no se versionan: se descargan de su fuente oficial. Solo se versiona este README. Las rutas están en `config/config.yaml`, sección `external`. Si falta un archivo, `banrep-minutas analyze` omite ese control y lo anota en `outputs/tables/controls_notes.txt`.

## 1. Inflación: anexo de variaciones del IPC (DANE)

- **Archivo:** `data/external/dane/anex-IPC-Variacion-oct2026.xlsx`
- **Fuente:** DANE, Índice de Precios al Consumidor, anexo de variaciones porcentuales de 2003 a 2026.
- **URL pública:** `https://www.dane.gov.co/files/operaciones/IPC/oct2026/anex-IPC-Variacion-oct2026.xlsx`
- **Cómo se obtuvo:** se descargó de forma automática el 2026-11-14. `robots.txt` del DANE permite `/files/`, y se usó una sola petición con el User-Agent del proyecto.
- **Contenido:** variaciones **mensuales** por año y la fila "En año corrido". La inflación anual se reconstruye encadenando 12 variaciones mensuales. El código la compara con la cifra "En año corrido" de diciembre, que equivale a la anual. En esta descarga coincide en todos los años, con diferencias de 0,06 puntos o menos.
- **Para actualizar:** cambia `oct2026` por el mes más reciente en la URL y en `external.dane_ipc_annex`.

## 2. Tasa de política monetaria (Banco de la República): descarga manual

banrep.gov.co bloquea los clientes automatizados con un gestor de bots (D10), y el proyecto no lo evade. Esta serie la descargas tú desde el navegador:

1. Entra a la serie histórica de la tasa de política monetaria del Banco de la República. Está en el catálogo de estadísticas (Suameca): <https://suameca.banrep.gov.co/estadisticas-economicas/informacionSerie/59/tasas_interes_politica_monetaria>. También aparece en "Series estadísticas históricas", en la sección de tasas de interés.
2. Descarga la serie **diaria** completa en Excel o CSV, desde 2012 o antes.
3. Guárdala como `data/external/banrep/tasa_politica_monetaria.csv` con dos columnas:

   ```
   fecha,tasa
   2012-01-02,4.75
   2012-01-03,4.75
   ```

   - `fecha` en formato `AAAA-MM-DD`.
   - `tasa` en porcentaje.
   - Se acepta `;` como separador y coma decimal (`2012-01-02;4,75`), que es como exporta Excel en español.
   - Con `,` como separador, la coma decimal tiene que ir entre comillas. Si no, el lector falla en vez de leer mal.
4. Corre `banrep-minutas analyze --batch 2`. El control usa la tasa vigente el día anterior a cada reunión, es decir, antes de la decisión.

## 3. Pandemia y ministro de Hacienda

No necesitan archivos externos:

- **Pandemia:** las fechas de inicio y fin están en `config.yaml` (`controls.pandemic`), con su fuente.
- **Ministro de Hacienda:** sale de `board_events`, según quién ocupaba el cargo en la fecha de cada reunión.
