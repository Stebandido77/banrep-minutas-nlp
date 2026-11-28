# Resumen de resultados

Estado al 2026-11-15. Base: el **núcleo comparable v2** de cada minuta (D39): la discusión, la decisión de política y el voto, sin frases fijas. La especificación principal es la congelada en D28. Cada tabla de `outputs/tables/` trae la versión v1 del núcleo al lado (columna `core_version`, la versión del núcleo).

Este resumen describe asociaciones en el texto de las minutas. No dice qué causó qué. El objeto de estudio es el periodo de Carolina Soto en la Junta (jul-2018 a ago-2021), con la pandemia como capa secundaria (D40). Las minutas son textos colectivos, y la conclusión no se atribuye a una persona.

## Conclusión

- **Entrada (julio de 2018):** la variedad léxica sube, pero el salto no se distingue de la tendencia que ya traía.
  - El cambio de nivel de MTLD es positivo en la mayoría de las especificaciones, con intervalo que incluye el cero en la principal (7,7 [−2,1; 17,4]). MATTR da un cambio pequeño y TTR por segmento, ninguno.
  - El aumento empieza antes de julio de 2018, y frente a fechas al azar el salto es común. Depende de la especificación.
- **Salida (agosto de 2021):** después de la salida el núcleo es menos variado, y la caída es de un escalón.
  - La diferencia es positiva y con intervalo sobre cero en las tres medidas de la especificación principal. En MTLD es 21,1 [12,4; 29,7].
  - **Solo MTLD la hace inusual frente a los placebos**, y eso no resiste quitar «de» ni controlar por su frecuencia (D35). Con la regla de D28, MTLD respalda la caída; MATTR y TTR por segmento, no.
  - La diferencia de MTLD se explica en gran parte por la frecuencia de «de» y por el formato.
  - MTLD resiste todas las variantes de pandemia. MATTR y TTR por segmento no resisten la ventana de pandemia hasta diciembre de 2021.
  - La salida coincide con un formato nuevo, tres codirectores nuevos y un ministro de Hacienda nuevo, y dentro de un mismo formato se apoya en 3 minutas.
- **v1 frente a v2:** la conclusión no se mueve. Con la v2:
  - **Entrada:** no cambia.
  - **Salida:** baja algo, de 23,0 a 21,1 en MTLD y de 0,047 a 0,042 en TTR por segmento.
  - **Respaldo de los placebos:** TTR por segmento pierde el "en parte" que tenía con la v1, y MTLD lo mantiene.

## Cuántas minutas sostienen cada comparación

| Comparación | Minutas | Comentario |
|---|---|---|
| Antes de Soto, periodo de Soto y después de Soto (muestra base) | 61, 27 y 39 | Sin las 2 minutas de transición. MTLD necesita 200 palabras de núcleo: quedan 24 del periodo |
| Entrada dentro de un mismo formato (`standard_2014`) | 42 antes frente a 6 del periodo | La única comparación de la entrada sin cambio de formato |
| Salida dentro de un mismo formato (`elements_2021`) | 3 del periodo (abril, junio y julio de 2021) frente a 39 después | Sin la de julio, la diferencia de MTLD baja de 19,6 a 11,0 (v2) |
| Placebo con otros cambios de la Junta, solo fechas verificadas | 11 cortes | El p mínimo posible es 0,083 |
| Placebo con cambios de formato | 2 cortes | Solo ilustrativo |

## Especificación principal (D28): v2 y v1

Regresión segmentada con tendencia previa, efectos fijos de formato y control de longitud. Intervalos del 95 %.

| Medida | Entrada v2 | Entrada v1 | Salida v2 | Salida v1 | Respaldo de la salida v2 / v1 |
|---|---|---|---|---|---|
| MTLD | 7,7 [−2,1; 17,4] | 7,8 [−1,9; 17,5] | 21,1 [12,4; 29,7] | 23,0 [14,1; 31,8] | respalda / respalda |
| MATTR | 0,020 [0,001; 0,039] | 0,020 [0,001; 0,039] | 0,037 [0,019; 0,054] | 0,037 [0,019; 0,055] | no / no |
| TTR por segmento | 0,001 [−0,025; 0,027] | 0,001 [−0,025; 0,027] | 0,042 [0,014; 0,070] | 0,047 [0,025; 0,069] | **no** / en parte |

**Regla de respaldo (D28):** el salto local de la salida debe quedar en el percentil 5 o menos frente a fechas al azar y frente a cortes del periodo posterior.

| Medida | Percentiles v2 | Percentiles v1 |
|---|---|---|
| MTLD | 3,2 y 0 | 3,2 y 0 |
| MATTR | 32,2 y 16,2 | 32,2 y 16,2 |
| TTR por segmento | 14,8 y 6,4 | 11,2 y 0 |

**Frente a otros cambios de la Junta con fechas verificadas (D31):** la salida queda en el percentil 0 con MTLD en las dos versiones. Con 11 cortes, el p mínimo es 0,083, así que este placebo no da evidencia fuerte por sí solo.

## Salida: qué se sostiene

| Pregunta | v2 (principal) | v1 | Se sostiene |
|---|---|---|---|
| ¿Es un escalón o una caída gradual? | Escalón: el nivel baja de una vez y la pendiente posterior es positiva (+2,1 puntos de MTLD por año) | igual | **Sí** |
| ¿Se mantiene con otras decisiones razonables (minuta de transición, frases fijas, copias de procedencia dudosa)? | MTLD entre 20,8 y 21,1 | entre 22,7 y 23,0 | **Sí** |
| ¿Se mantiene con la pandemia (D32)? | MTLD entre 14,3 y 21,9 con las tres ventanas, la proporción de términos y el texto sin esos términos, siempre con intervalo sobre cero. MATTR y TTR pierden la salida con la ventana hasta diciembre de 2021, y TTR queda con el límite inferior en torno a cero con varios controles | MTLD entre 16,0 y 23,7 | **MTLD sí; MATTR y TTR no del todo** |
| ¿Se mantiene con inflación? | MTLD 16,5 [6,8; 26,1] | 18,2 [8,2; 28,1] | **Sí** |
| ¿Y controlando por el ministro de Hacienda? | No se puede estimar: Alberto Carrasquilla fue ministro en 25 de las 27 minutas del periodo y en ninguna otra | igual | **No identificado** |
| ¿Sobrevive sin «de» o sin palabras funcionales (D35)? | El nivel sí: 18,4 sin «de», 13,9 con «de» como covariable y positivo solo con palabras de contenido (9 minutas del periodo). Pero el salto deja de ser inusual: percentiles 23 y 33 frente a fechas al azar | 20,3 y 15,7; percentil 19 | **El nivel sí, el respaldo de los placebos no** |
| ¿Cuántas minutas la sostienen? | 3 del mismo formato. Sin la de julio de 2021, baja de 19,6 a 11,0 | de 21,7 a 12,7 | **Advertencia** |
| ¿Las 3 minutas de 2021 ya tienen el patrón del formato nuevo? | En parte: la longitud de oración, sí (33,8 palabras frente a 35,8 después); la frecuencia de «de», no (93,9 frente a 102,2 por cada 1.000) | 34,9 frente a 35,8 | **En parte** |
| ¿Cambia cómo se reporta el voto? | Sí. 79 % de las minutas posteriores dicen cuántos directores votaron por cada opción, frente a 19 % en el periodo y 23 % antes. En el periodo, 19 de 27 decisiones fueron unánimes (figura 29) | igual (texto completo) | **Cambio de plantilla** |
| ¿Coincide con otros cambios? | Formato nuevo desde abril de 2021, tres codirectores nuevos entre febrero y abril y un ministro nuevo en mayo | igual | **No se puede separar** |
| ¿El event study muestra la caída? | Las ventanas posteriores quedan 11 a 13 puntos de MTLD por debajo de las previas, con intervalos que tocan el cero | 12 a 14 puntos; el contraste tardío excluía el cero | **Débil** |

## Entrada: qué se sostiene

| Pregunta | v2 (principal) | v1 | Se sostiene |
|---|---|---|---|
| ¿El núcleo de las primeras minutas del periodo es más variado? | Positivo en la mayoría de las especificaciones, con intervalo que incluye el cero en la principal. TTR por segmento, casi nulo | igual | **Depende de la especificación** |
| ¿Cambió algo justo en julio de 2018? | El aumento empieza antes: los quiebres más fuertes caen en 2017 y en el primer semestre de 2018 | igual | **No** |
| ¿Es inusual frente a otros momentos? | No frente a fechas al azar (percentil 17) | percentil 16 | **No** |
| ¿Cambia con la pandemia o sin «de»? | Con la proporción de términos de pandemia, 11,2 [1,2; 21,3]. Sin «de», 21,7 [9,6; 33,7], pero en el percentil 89 frente a fechas al azar. Las dos son lecturas frágiles (D32, D35) | 11,4 y 21,5 | **No cambia la conclusión** |
| ¿Dentro del mismo formato? | MTLD 9,9 con 6 minutas del periodo (aleatorización por bloques, p = 0,043, el mínimo posible) | igual | **Débil** |

## Minuta por minuta alrededor de la salida (v2)

Últimas 6 minutas del periodo y primeras 6 posteriores (`outputs/tables/chronology_exit.csv`, D31). Es una tabla descriptiva. Ministro y codirectores salen de las fechas verificadas de la Junta.

| Reunión | Periodo | Formato | MTLD | MATTR | TTR por segmento | Ministro de Hacienda |
|---|---|---|---|---|---|---|
| 2020-12-18 | Soto | mixed_2020 | 59,6 | 0,653 | 0,658 | Alberto Carrasquilla |
| 2021-01-29 | Soto | mixed_2020 | 64,7 | 0,666 | 0,665 | Alberto Carrasquilla |
| 2021-03-26 | Soto | mixed_2020 | 76,2 | 0,686 | 0,683 | Alberto Carrasquilla |
| 2021-04-30 | Soto | elements_2021 | 65,8 | 0,672 | 0,670 | Alberto Carrasquilla |
| 2021-06-28 | Soto | elements_2021 | 60,9 | 0,657 | 0,662 | José Manuel Restrepo |
| 2021-07-30 | Soto | elements_2021 | 90,3 | 0,716 | 0,708 | José Manuel Restrepo |
| 2021-09-30 | después (transición) | elements_2021 | 56,0 | 0,654 | 0,638 | José Manuel Restrepo |
| 2021-10-29 | después | elements_2021 | 69,1 | 0,681 | 0,673 | José Manuel Restrepo |
| 2021-12-17 | después | elements_2021 | 59,9 | 0,658 | 0,668 | José Manuel Restrepo |
| 2022-01-28 | después | elements_2021 | 49,9 | 0,652 | 0,652 | José Manuel Restrepo |
| 2022-03-31 | después | elements_2021 | 50,9 | 0,635 | 0,622 | José Manuel Restrepo |
| 2022-06-30 | después | elements_2021 | 53,3 | 0,655 | 0,651 | José Manuel Restrepo |

- **Codirectores:** la tabla completa los trae (`chronology_exit.csv`).
- **Qué cambia con la v2:** la v2 cambia las 5 minutas del periodo con la decisión o el voto en el contexto y la de transición. Por ejemplo, la de julio de 2021 pasa de 92,9 a 90,3 en MTLD, y la de abril, de 69,5 a 65,8.
- **La minuta de julio de 2021 sigue siendo la de MTLD más alto de la tabla.**
- **Limitación:** Soto y Carrasquilla como ministro coinciden en 25 de las 27 minutas del periodo. Con estos datos, la salida no se separa del cambio de ministro.

## Qué falta

- **Revisión manual:**
  - los cortes del núcleo, que se anotan en `docs/revision_nucleos_resultado.md`;
  - los léxicos de `lexicons/` (pandemia, posiciones, criterio de votos), columna `reviewed`.
- **Hasta congelar los léxicos** no hay resultados de términos técnicos, cautela ni adversativos.
- **Tasa de política:** el control necesita la descarga manual (`data/external/README.md`).
- **Fechas de la Junta:** 12 de 48 siguen sin verificar (D30).
- **Brecha de 2007-2011:** sin esas minutas, la comparación antes del periodo empieza en 2012.
