# Resultado de la revisión manual del núcleo

Este archivo se versiona y no contiene texto de las minutas (D33). La revisión se hace sobre `docs/revision_nucleos.md`. Ese archivo lo genera `banrep-minutas review-core` en tu copia local y no se versiona, porque trae el texto completo de las 10 minutas.

**Cómo llenarlo:**

1. Corre `banrep-minutas review-core` para generar `docs/revision_nucleos.md`.
2. Para cada minuta, revisa que el núcleo tenga toda la deliberación de la Junta y nada de contexto macroeconómico, lead o lista de asistentes.
3. Anota aquí el resultado:
   - **¿Corte correcto?:** `sí`, `no` o `parcial`.
   - **Nota:** qué falla, descrito sin copiar el texto. Por ejemplo, "el párrafo 4, de deliberación, quedó fuera" o "entra el primer párrafo del contexto".

**Muestra:** semilla `42` (D23), con al menos 2 minutas por régimen de formato, al menos una reunión de 2019-2021 y al menos una sin encabezados.

| Slug | Reunión | Régimen de tratamiento | Régimen de formato | ¿Corte correcto? | Nota |
|---|---|---|---|---|---|
| `minutas-junio-2012` | 2012-06-29 | antes | `long_2012` |  |  |
| `minutas-04-2014` | 2014-04-25 | antes | `long_2012` |  |  |
| `minutas-11-2016` | 2016-11-25 | antes | `standard_2014` |  |  |
| `minutas-12-2017` | 2017-12-14 | antes | `standard_2014` |  |  |
| `minutas-reunion-junta-directiva-del-banco-republica-diciembre-20-2019` | 2019-12-20 | periodo 2018-2021 | `short_2019` |  |  |
| `minutas-reunion-junta-directiva-del-banco-republica-abril-30-2020` | 2020-04-30 | periodo 2018-2021 | `short_2019` |  |  |
| `minutas-reunion-junta-directiva-del-banco-republica-septiembre-25-2020` | 2020-09-25 | periodo 2018-2021 | `mixed_2020` |  |  |
| `minutas-reunion-junta-directiva-del-banco-republica-del-18-diciembre-2020` | 2020-12-18 | periodo 2018-2021 | `mixed_2020` |  |  |
| `minutas-reunion-junta-directiva-del-banco-republica-del-30-julio-2021` | 2021-07-30 | periodo 2018-2021 | `elements_2021` |  |  |
| `minutas-banrep-abril-2024` | 2024-04-30 | después | `elements_2021` |  |  |
