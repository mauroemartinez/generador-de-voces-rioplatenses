# Decisiones

Por qué el programa es como es: qué problema había, qué se probó, con qué datos se decidió y qué haría falta para cambiarlo. La más nueva va primero.

## 1. En una «ll» o una «y» cuentan ʃ, ɕ y s. La ʒ queda como dudosa

**28/12/2026. Vigente.** Reemplaza al criterio de la versión 0.2.0, que contaba ʃ, ʒ, ɕ y ʑ.

**Problema.** En la comparación publicada, dos de las cuatro voces con acento argentino daban 0 de 2. No se sabía si fallaba el acento o la forma de medirlo.

**Qué hicimos.** Pasamos el control por grabaciones de personas de verdad, de las que se sabe cómo hablan: argentinas, que tendrían que dar «sherba», y colombianas y peruanas, que tendrían que dar «hierba».

![Sitios contados como rioplatenses con cada criterio](calibracion-es.svg)

| | Sitios | Criterio anterior | Criterio nuevo |
|---|---|---|---|
| Argentina, primera tanda | 165 | 68 % | 80 % |
| Argentina, confirmación | 172 | 70 % | **81 %** |
| Colombia, primera tanda | 87 | 67 % | 0 % |
| Colombia, confirmación | 49 | 65 % | **0 %** |
| Perú, primera tanda | 85 | 13 % | 0 % |
| Perú, confirmación | 63 | 17 % | **0 %** |

Un «sitio» es una «ll» o una «y» consonante del texto.

**Qué descubrimos.** El control anterior no separaba a un argentino de un colombiano. El reconocedor anota como `ʒ` la «y» fuerte de Colombia, y eso contaba como acierto. Y a veces anota como `s` el «sh» argentino, y eso contaba como error.

**Alternativas.**

| Opción | Por qué no |
|---|---|
| Dejar el criterio anterior y avisar que falla | Daba por argentinas dos de cada tres «y» colombianas |
| Contar la `ʒ` como error | Algunas personas argentinas la usan: apareció en 41 de 337 sitios, contando la `ʑ`. Por eso se informa como dudosa |
| Cambiar de reconocedor | No hizo falta: los sonidos que anota alcanzan para separar los casos |

**Lo que cuesta.** Se escapa cerca de un 20 % de los sitios argentinos, y más de la mitad de esos quedan como dudosos. La muestra de Clara pasó de 3 de 3 a 1 de 3 por eso. Una palabra que no suma es un motivo para escuchar, no un veredicto.

**Lo que no sabemos.** El 0 % sale de 71 personas de dos países. Con más gente puede aparecer algún caso, y no se probó con España, México ni Chile. Las grabaciones son de personas leyendo, no de voces sintéticas.

**Qué la haría cambiar.** Un acento sin «sherba» que dé más de 5 %, o una prueba de escucha que contradiga al control.

**Cómo repetirlo.** `python experimentos/calibracion.py resumen --tanda 2` rehace las cuentas con los datos guardados, sin modelos. Con `frases` y `medir` se repite todo.

## 2. La regla se escribe antes de mirar los datos

**27/12/2026. Vigente.**

**Problema.** El criterio nuevo salió de mirar la primera tanda. Un criterio elegido así siempre queda bien en los datos de los que salió.

**Qué hicimos.** Antes de bajar la segunda tanda escribimos cuándo se daba por bueno: 70 % o más en Argentina, y 5 % o menos en Colombia y en Perú, cada uno por separado. Si no se cumplía, `medir` no se tocaba. La segunda tanda usa otras frases y, en Colombia y Perú, otras personas. En Argentina las personas se repiten, porque la primera ya las usaba a todas.

**Resultado.** Dio 81 %, 0 % y 0 %.

**Lo que cuesta.** Otra descarga y otros tres minutos de cómputo. La segunda tanda quedó más chica en Colombia y Perú, con 27 personas, porque no había más con tres frases útiles.

## 3. El acento se busca palabra por palabra

**23/12/2026. Vigente.** Versión 0.2.0.

**Problema.** Alcanzaba con un «sh» en cualquier parte del audio. Una frase con «shopping» pasaba aunque «llegó» sonara como en España.

**Decisión.** Escribir los sonidos que tendría que tener el texto, emparejarlos en orden con los que se oyeron y mirar qué quedó frente a cada «ll» y cada «y».

**Lo que cuesta.** Hace falta saber qué dice el audio, y sólo entiende la ortografía del español. Los números y las palabras extranjeras confunden el lugar de al lado.

## 4. Se miden sonidos, no palabras

**21/12/2026. Vigente.**

**Problema.** El control con un transcriptor decía que estaba todo bien. Un transcriptor escribe palabras y no dice cómo sonaron: puede poner «yerba» aunque suene «hierba».

**Decisión.** Usar un reconocedor de fonemas para el acento y dejar el transcriptor para comprobar que el audio diga lo que pide el guion.

## 5. El acento se muestra, no se describe

**21/12/2026. Vigente.**

**Problema.** Pedirle al modelo una «voz porteña» daba acento de España.

| Opción | Resultado |
|---|---|
| Describir la voz | Acento de España |
| Promediar dos hablantes | Perdió el acento en 2 de 4 mezclas |
| Copiar sólo el timbre | Con el criterio nuevo, 0 de 8 sitios en las cuatro voces de la comparación |
| **Mostrarle una grabación, con su forma de hablar** | Acento rioplatense en los 8 hablantes probados, y 8 de 8 sitios en la comparación |

**Lo que cuesta.** La referencia también contagia el ánimo y el ruido de fondo. Y si la voz es de otra persona, hace falta su permiso.

## 6. Dos modos de generar, según el procesador

**22/12/2026. Vigente.**

**Problema.** El modelo viene en `bfloat16`. En un procesador que no lo resuelve por hardware, cada cuenta se emula y tarda muchísimo.

| Opción | Por qué no |
|---|---|
| Pasar todo a `float32` | Duplica la memoria |
| **Convertir de a bloques, justo antes de usarlos** | Es la elegida para esos procesadores. Los demás usan el modelo como viene |

## Cómo se suma una decisión

Se anota cuando alguien podría preguntar «¿y por qué no lo hicieron de otra forma?». Lleva la fecha, el problema, las alternativas, los datos, lo que cuesta y qué la haría cambiar. Si una decisión nueva reemplaza a otra, la vieja no se borra: se marca como reemplazada.
