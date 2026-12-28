# Generador de voces rioplatenses

<p>
  <a href="README.md"><img src="https://raw.githubusercontent.com/mauroemartinez/mauroemartinez/main/assets/lang/en.svg" alt="English" height="30"></a>
  <a href="README.es.md"><img src="https://raw.githubusercontent.com/mauroemartinez/mauroemartinez/main/assets/lang/es-active.svg" alt="Español" height="30"></a>
</p>

**Voces argentinas que dicen «sherba» y no «hierba», generadas en una PC común.**
Por [GlobalAIze](https://www.globalaize.com). Sin pagar por minuto y sin mandar tus textos a ningún servicio.

[![tests](https://github.com/mauroemartinez/generador-de-voces-rioplatenses/actions/workflows/ci.yml/badge.svg)](https://github.com/mauroemartinez/generador-de-voces-rioplatenses/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3572A5?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-2.14-ee4c2c?logo=pytorch&logoColor=white)
[![licencia: Apache 2.0](https://img.shields.io/badge/licencia-Apache%202.0-blue.svg)](LICENSE)

[Escuchalas](#escuchalas) · [En simple](#en-simple) · [Cómo funciona](#cómo-funciona) · [Instalación](#instalación) · [Uso](#uso) · [Cómo está hecho](#cómo-está-hecho) · [Para scripts y agentes de IA](#para-scripts-y-agentes-de-ia) · [Problemas](#problemas-que-encontramos) · [Límites](#límites) · [Agradecimientos](#agradecimientos)

![El modelo dice la hierba si se le describe el acento y la sherba si se le muestra](docs/preview-es.svg)

## En simple

Los modelos de voz abiertos hablan español, pero por lo general con acento de España o neutro. Pedirles «acento porteño» no alcanza: dicen «vos» y siguen pronunciando la «ll» de Madrid.

Este programa les muestra unos diez segundos de una persona argentina hablando. Con eso:

1. **Genera** cualquier texto con esa voz y ese acento.
2. **Mide** el acento palabra por palabra: busca en el audio cada «ll» y cada «y» del texto y dice si ahí sonó rioplatense.
3. **Revisa** que el audio diga lo que pedía el guion.
4. **Compara** cada toma con la voz original, para detectar las que se alejaron de ella.

Podés usar hablantes de un corpus abierto o **tu propia voz**, grabada con el celular.

## Cómo funciona

| Paso | Herramienta | Qué hace |
|---|---|---|
| Referencia | [OpenSLR 61](https://www.openslr.org/61/) o tu grabación | Da la voz y el acento |
| Generar | [Qwen3-TTS 1.7B](https://github.com/QwenLM/Qwen3-TTS) | Escucha la referencia y dice el texto nuevo |
| Medir | [wav2vec2 de fonemas](https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft) y librosa | Lista los sonidos, los ubica en el texto y calcula tono y ritmo |
| Revisar | [Whisper large-v3-turbo](https://github.com/SYSTRAN/faster-whisper) | Transcribe y compara con el guion |
| Comparar | El codificador de hablante de Qwen3-TTS | Dice cuánto se parece cada toma a la referencia |

### Qué probamos

| Método | «La yerba» | Resultado |
|---|---|---|
| Describir la voz | `laʎeɾβa` | Acento de España |
| Mostrar un hablante argentino | `laʃeɾβa` | Acento rioplatense en los 8 hablantes probados |
| Promediar la identidad de dos hablantes | `laʎeɾβa` en 2 de 4 mezclas | El acento se pierde: viaja en la grabación |
| Copiar sólo el timbre de un hablante argentino | `lajerba` | El acento se pierde: viaja en la forma de hablar. [Se puede escuchar](#la-misma-voz-con-y-sin-el-acento) |

El programa implementa el segundo método, el que funcionó.

### Escuchalas

En la [página del proyecto](https://mauroemartinez.github.io/generador-de-voces-rioplatenses/) están las cinco con su reproductor.

| Voz | Muestra | Hablante del corpus | Acento |
|---|---|---|---|
| Victoria | [victoria.mp3](docs/muestras/victoria.mp3) | `arf_08784` | 2 de 2 |
| Julieta | [julieta.mp3](docs/muestras/julieta.mp3) | `arf_06136` | 2 de 2 |
| Clara | [clara.mp3](docs/muestras/clara.mp3) | `arf_03349` | 1 de 3 |
| Nicolás | [nicolas.mp3](docs/muestras/nicolas.mp3) | `arm_07049` | 2 de 2 |
| Santiago | [santiago.mp3](docs/muestras/santiago.mp3) | `arm_02484` | 2 de 2 |

«Acento» dice en cuántas de las palabras con «ll» o «y» de la frase el reconocedor oyó el sonido rioplatense: «ya», «llegó» y «yerba». Lo repetís así: En «ya» y «llegó», de Clara, oyó una `ʒ`: así suena la variante sonora rioplatense, pero también la «y» de otros países. `medir` la marca como dudosa y no la suma.

```powershell
python voces.py medir docs/muestras/clara.mp3 --texto "¡Dale! Ya llegó la respuesta y por suerte nadie se olvidó de la yerba. ¿Querés que comparemos avión y barco?"
```

Las otras cuatro muestras dicen «Mientras vos preparabas el mate, el agente ya había pedido el packing list. Por suerte, esta vez nadie se olvidó de la yerba.»

Son voces sintéticas. Los nombres son inventados: el corpus es anónimo. Nadie grabó estas frases.

### La misma voz, con y sin el acento

Para ver de dónde sale el acento, generamos la misma frase con la misma voz de dos maneras: copiando sólo el timbre de la grabación (`solo_timbre`) y copiando también la forma de hablar. La frase es «¿Vos querés que lleve la yerba?». En la [página del proyecto](https://mauroemartinez.github.io/generador-de-voces-rioplatenses/) se escuchan una al lado de la otra.

| Voz | Qué copia | Audio | Lo que oyó el reconocedor | Acento | El transcriptor escribió |
|---|---|---|---|---|---|
| Victoria | Sólo el timbre | [victoria-timbre.mp3](docs/comparacion/victoria-timbre.mp3) | `boːskerʲeskʌjevʲiɭajerva` | 0 de 2 | hierba |
| Victoria | También la forma de hablar | [victoria-completa.mp3](docs/comparacion/victoria-completa.mp3) | `bokedekeʃevileaʃerba` | 2 de 2 | yerba |
| Santiago | Sólo el timbre | [santiago-timbre.mp3](docs/comparacion/santiago-timbre.mp3) | `boskerʲeskijebʲilajerba` | 0 de 2 | hierba |
| Santiago | También la forma de hablar | [santiago-completa.mp3](docs/comparacion/santiago-completa.mp3) | `bohkiɾikiʃebilaʃerva` | 2 de 2 | yerba |
| Clara | Sólo el timbre | [clara-timbre.mp3](docs/comparacion/clara-timbre.mp3) | `boskireeskedʲevilaʑerva` | 0 de 2 | hierba |
| Clara | También la forma de hablar | [clara-completa.mp3](docs/comparacion/clara-completa.mp3) | `buhkerikisɵvilaserba` | 2 de 2 | yerba |
| Nicolás | Sólo el timbre | [nicolas-timbre.mp3](docs/comparacion/nicolas-timbre.mp3) | `bɔkeɾekejevɪlaerba` | 0 de 2 | hierba |
| Nicolás | También la forma de hablar | [nicolas-completa.mp3](docs/comparacion/nicolas-completa.mp3) | `bokeɾɪkisevileserva` | 2 de 2 | yerba |

En las cuatro voces, el transcriptor escribió «hierba» cuando el modelo copió sólo el timbre y «yerba» cuando copió también la forma de hablar. El control por palabra dice lo mismo: 0 de 8 contra 8 de 8. No fue así desde el principio: hasta la versión 0.2.0, las tomas con acento de Clara y Nicolás daban 0 de 2. Fallaba el control, no el acento, y [así lo descubrimos](#probamos-el-control-con-personas-de-verdad). Una palabra fallada sigue siendo un motivo para escuchar la toma, no un veredicto.

Los números salen de estos mismos audios:

```powershell
python voces.py medir docs/comparacion --texto "¿Vos querés que lleve la yerba?"
python voces.py revisar docs/comparacion "¿Vos querés que lleve la yerba?"
```

Para generarlos de nuevo en tu equipo, `python voces.py generar ejemplos/comparacion.json`.

### Probamos el control con personas de verdad

Un control que nadie controló no dice mucho. Le pasamos grabaciones de personas de las que se sabe cómo hablan: 44 argentinas, que tendrían que dar «sherba», y 71 de Colombia y Perú, que tendrían que dar «hierba».

![Con el criterio anterior, el control daba por rioplatenses el 70 % de los sitios argentinos y el 65 % de los colombianos. Con el nuevo, el 81 % y el 0 %](docs/calibracion-es.svg)

El control que teníamos no separaba a un argentino de un colombiano. Contaba como rioplatense la «y» fuerte de Colombia, que el reconocedor anota como `ʒ`, y como error el «sh» argentino que a veces anota como `s`. Cambiamos qué sonidos cuentan. Como el criterio nuevo salió de mirar esos datos, escribimos cuándo lo íbamos a dar por bueno y lo probamos con otras 213 grabaciones. Son las del gráfico.

```powershell
python experimentos/calibracion.py resumen --tanda 2    # rehace las cuentas, sin modelos
```

Las alternativas, lo que cuesta y lo que todavía no sabemos están en [las decisiones del proyecto](docs/decisiones.md).

## Instalación

Hacen falta Python 3.12, unos 6 GB de RAM libres y 8 GB de disco. No hace falta placa de video. Probado en Windows 10 y 11.

```powershell
git clone https://github.com/mauroemartinez/generador-de-voces-rioplatenses.git
cd generador-de-voces-rioplatenses
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install torch==2.14.1 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
```

Sin placa NVIDIA, cambiá `cu126` por `cpu` en la dirección de PyTorch: la descarga es mucho más chica.

## Uso

```powershell
python voces.py bajar                          # modelos, una sola vez
python voces.py hablantes                      # 44 referencias argentinas
python voces.py validar ejemplos/lote.json     # revisa el lote en un segundo
python voces.py generar ejemplos/lote.json     # audios en datos/salida/
python voces.py medir ejemplos/lote.json       # acento palabra por palabra, tono y ritmo
python voces.py revisar ejemplos/lote.json     # ¿dice lo que pedía el guion?
python voces.py parecido ejemplos/lote.json    # ¿suena a la misma persona?
```

`medir` muestra una línea por audio. Estas son dos tomas de [la comparación](#la-misma-voz-con-y-sin-el-acento):

```
victoria-completa    1.5 s  221 Hz  variación 2.7  6.8 síl/s  sh 2  y 0  acento 2 de 2  bokedekeʃevileaʃerba
victoria-timbre      1.8 s  232 Hz  variación 2.3  4.5 síl/s  sh 0  y 0  acento 0 de 2 (lleve «j», yerba «j»)  boːskerʲeskʌjevʲiɭajerva
```

`acento 2 de 2` dice que las dos palabras con «ll» o «y» sonaron rioplatenses. Cuando una falla, `medir` la nombra y muestra qué se oyó ahí: una «j» es el sonido de «hierba», y una `ʒ` va marcada como dudosa. Un «sh» que está en otra palabra, como el de «shopping», no suma. Al final va lo que oyó el reconocedor.

`sh` e `y` son las cuentas de todo el audio, sin mirar el texto. Son lo único que hay cuando se mide una carpeta sin lote. Para un audio suelto, el texto se pasa con `--texto`. Con `--minimo 1`, `medir` sale con 1 si en alguna toma falló una palabra.

`revisar` da un porcentaje: cuánto de lo transcripto coincide con el guion. `parecido` da un número de -1 a 1, para decidir qué volver a escuchar. En nuestras pruebas, 23 de 29 tomas dieron entre 0,40 y 0,87 contra su propia referencia, y las comparadas con otro hablante, entre 0,13 y 0,35. El número también se mueve con la frase y su entonación, así que conviene comparar semillas de la misma frase: la que da mucho menos que sus hermanas merece una segunda escucha.

Cada orden tiene su ayuda: `python voces.py generar --help`.

### Con tu propia voz

Grabá entre 10 y 15 segundos en un lugar callado, hablando normal. Que tenga palabras con «ll» e «y», y alguna pregunta.

```powershell
python voces.py agregar mivoz grabacion.m4a "Exactamente lo que dijiste en la grabación."
python voces.py listar                         # las voces que ya podés usar
```

Tu grabación y los audios quedan en `datos/`, que Git ignora. Para usar otra carpeta, definí `VOCES_DATOS`. Para tener los modelos aparte, `VOCES_MODELOS`. **Si la voz es de otra persona, pedile permiso.**

### El lote

Un archivo JSON con las voces y las frases. `semilla` es opcional: cambiarla da otra toma del mismo texto.

```json
{
  "voces": {"narradora": "arf_09799", "yo": "mivoz"},
  "tareas": [
    {"voz": "narradora", "archivo": "demo/hola", "texto": "Ya llegó la respuesta."},
    {"voz": "yo", "archivo": "demo/yerba", "texto": "¿Vos querés que lleve la yerba?", "semilla": 7}
  ]
}
```

`validar` avisa antes de generar si hay una voz mal escrita, un campo que falta o dos frases que irían al mismo archivo. El formato completo está en [`lote.schema.json`](lote.schema.json).

Lo hecho no se repite. Si cambiás el texto de una frase que ya tiene audio, `generar` avisa y no la pisa. Con `--rehacer` la actualiza.

### En otro idioma

El modelo también habla inglés, chino y otros idiomas. Sumá `idioma` a la frase:

```json
{"voz": "yo", "archivo": "demo/poema", "texto": "床前明月光，疑是地上霜。", "idioma": "Chinese", "solo_timbre": true}
```

La referencia contagia su acento. Con `solo_timbre`, el programa copia el color de la voz y no la forma de hablar: en chino pasó de sonidos equivocados a un verso bien dicho. En inglés el acento argentino siguió. Lo arregló una segunda referencia de la misma persona, grabada en inglés.

### Los dos modos

El modelo viene en `bfloat16`, un formato de números que algunos procesadores resuelven solos y otros tienen que emular, mucho más lento. `generar` mira el procesador y elige:

| Modo | Para qué procesador | Cómo trabaja | Medido |
|---|---|---|---|
| `directo` | Con `bfloat16` propio, como un Ryzen 5 7600 | Usa el modelo tal como viene | 4 s por segundo de audio |
| `bloques` | Sin él, como un i7-1365U de notebook | Convierte cada bloque del modelo justo antes de usarlo, sin duplicar la memoria | 16 s por segundo de audio en el caso medio, entre 9 y 28, en 90 tomas |

Para elegirlo a mano, definí `VOCES_MODO`:

```powershell
$env:VOCES_MODO = "bloques"
```

Cada toma tiene un costo fijo, así que las frases muy cortas rinden menos: en ocho tomas de entre 1,4 y 3,7 segundos, cada una tardó entre 39 y 68 segundos, y 87 la que necesitó una segunda semilla. `generar` anota en `datos/salida/registro.jsonl` cuánto tardó cada toma (`computo_s`) y cuánta memoria llegó a ocupar el programa (`memoria_mb`), para comparar con tu equipo. En esa notebook, de 16 GB, el programa llegó a ocupar 5,7 GB en una corrida de dos tomas y 6,0 GB en una de ocho.

En una notebook, `$env:OMP_NUM_THREADS = 4` rindió más que usar todos los núcleos. En Windows, la pantalla queda prendida mientras genera, para que la PC no se suspenda.

## Cómo está hecho

- **El acento se mide en los sonidos y se ubica por palabra.** `acento_por_palabra` escribe los sonidos que tendría que tener el texto, los empareja en orden con los que oyó el reconocedor y mira qué quedó frente a cada «ll» y cada «y». Así un «sh» de «shopping» no pasa por acento, y cuando algo falla se sabe en qué palabra.
- **El control se probó con personas.** 115 personas de tres países, con la regla escrita antes de mirar la segunda tanda. Una prueba automática avisa si un cambio lo empeora. Está en [las decisiones](docs/decisiones.md).
- **Un modelo de 1.700 millones de parámetros en una notebook sin placa de video.** El modelo viene en `bfloat16`. En un procesador que no lo resuelve solo, cada cuenta se emula y tarda muchísimo, y pasar todo a `float32` duplica la memoria. `_por_bloques` deja las capas grandes como vienen y convierte de a 256 filas, justo antes de usarlas, sobre un espacio que se reutiliza.
- **Baja lo justo.** El corpus pesa 1,8 GB. `hablantes` lee el índice del archivo comprimido y pide por rangos sólo tres o cuatro frases de cada persona.
- **Elige la referencia por lo que dice.** De cada hablante se queda con las frases que más palabras con «y», «ll» y voseo tienen, porque el modelo copia el acento que escucha.
- **Se da cuenta cuando una toma salió mal.** Si el modelo no cierra la frase o corta la última palabra, `generar` prueba hasta cuatro semillas y se queda con la que mejor termina.
- **Se puede repetir.** Los modelos y las bibliotecas tienen la versión fijada. En el mismo equipo, la misma tarea da el mismo audio byte por byte. Cada toma queda anotada con su texto, voz, semilla, tiempo y memoria.
- **Se prueba sin modelos.** Más de 90 pruebas corren en segundos con un modelo y un reconocedor de mentira, en Windows y en Linux.

## Para scripts y agentes de IA

El programa está pensado para que lo maneje otro programa, sin leer el código:

- **`--json`** en cada orden: un objeto por línea por la salida, y los avisos aparte.
- **Códigos de salida fijos:** 0 si anduvo, 1 si algo no pasó el control, 2 si el pedido estaba mal, 3 si falló por algo inesperado.
- **`validar`** revisa un lote en menos de un segundo, sin cargar modelos.
- **[`lote.schema.json`](lote.schema.json)** describe el lote para editores y validadores.
- **`datos/salida/registro.jsonl`** guarda con qué texto, voz y semilla se hizo cada toma, cuánto tardó y cuánta memoria usó.

Cada campo, los tiempos de espera y qué hacer ante cada error están en la [referencia](docs/reference.md), en inglés.

## Problemas que encontramos

- **El control automático decía que estaba todo bien.** Un transcriptor escribe palabras y no dice cómo sonaron: puede poner «yerba» aunque suene «hierba». Por eso se miden los sonidos.
- **Alcanzaba con un «sh» en cualquier parte del audio.** Una frase con «shopping» pasaba el control aunque «llegó» sonara como en España. Ahora `medir` ubica cada «ll» y cada «y» del texto y dice qué se oyó ahí.
- **El control confundía a un colombiano con un argentino.** Daba por rioplatenses el 65 % de las «ll» y las «y» colombianas. Lo vimos al [probarlo con personas de verdad](#probamos-el-control-con-personas-de-verdad), y cambiamos qué sonidos cuentan.
- **Copiar sólo el timbre no alcanza.** Con `solo_timbre` la voz conserva su color y pierde el acento: dice «hierba». Sirve para que una voz hable otro idioma, no para el español rioplatense.
- **El modelo a veces no corta y sigue balbuceando.** El programa limita la duración y prueba otra semilla, hasta cuatro veces.
- **Varias oraciones juntas salen pegadas.** Conviene generar una por archivo, probar varias semillas y unirlas con una pausa.
- **Algunas frases cortaban de golpe la última palabra, o arrancaban con un pedazo de otra.** `agregar` deja medio segundo de silencio al final de la grabación. Si igual una frase termina cortada, `generar` prueba otra semilla y se queda con la que mejor termina.
- **Dos frases de la misma voz sonaban a personas distintas.** El modelo a veces se aleja del timbre. `parecido` compara cada toma con la grabación de referencia, y así se elige la semilla que más se le parece.
- **Cambiábamos un texto y quedaba el audio viejo.** Ahora el programa anota con qué texto, voz y semilla hizo cada toma, y avisa cuando ya no coinciden.
- **Una persona que dice «sho» salió diciendo «hierba».** El tramo elegido no tenía palabras con «ll» ni «y». Con otro tramo de la misma persona se arregló.
- **El ruido de fondo también se copia.** Conviene grabar en un lugar callado.
- **La referencia contagia el ánimo.** Un audio sorprendido hace que todo suene sorprendido.
- **Las marcas y siglas** conviene escribirlas como suenan, y los números, con letras.

## Límites

- Tarda entre 4 y 30 segundos por cada segundo de audio, según [el modo](#los-dos-modos), y más en las frases muy cortas. Sirve para videos y demos, no para conversar en vivo.
- Los números ayudan a descartar. La última palabra es de alguien que escuche.
- El control por palabra depende del reconocedor de sonidos. Se le escapa cerca de un 20 % de las «ll» y las «y» de personas argentinas, y no se probó con acentos de España, México ni Chile. Entre el WAV y el MP3 de una misma toma también cambió algún sonido.
- El parecido de la voz se probó en 29 tomas cortas de siete voces y no se contrastó con pruebas de escucha. Tomalo como una guía para ordenar las semillas.
- No hay control directo de la emoción.
- Si publicás audio hecho con hablantes de OpenSLR 61, sumá los [agradecimientos](#agradecimientos). Con tu propia grabación no aplica.

## Pruebas

```powershell
pip install -r requirements-dev.txt
pytest -q
```

Corren en segundos y no necesitan los modelos ni PyTorch: la generación se prueba con un modelo de mentira que devuelve tomas armadas a mano, y la medición, con un reconocedor de mentira. GitHub las corre en cada cambio, en Windows y en Linux.

## Estructura

```
voces.py                   el programa completo
lote.schema.json           el formato del lote
ejemplos/lote.json         dos frases para probar
ejemplos/comparacion.json  la misma frase con y sin el acento
experimentos/              la prueba del control con personas de verdad
tests/                     pruebas que corren sin modelos
docs/reference.md          referencia para scripts y agentes de IA
docs/decisiones.md         por qué cada cosa es como es
docs/muestras/             cinco voces para escuchar, CC BY-SA 4.0
docs/comparacion/          las ocho tomas de la comparación, CC BY-SA 4.0
docs/index.html            la página del proyecto, con en.html en inglés
requirements.txt           dependencias con versión fija
datos/                     modelos y audios, no se sube
```

## Agradecimientos

A las personas voluntarias de Buenos Aires que grabaron el corpus, y a quienes lo publicaron.

- **Corpus:** [Crowdsourced high-quality Argentinian Spanish speech data set, OpenSLR 61](https://www.openslr.org/61/). Copyright 2018, 2019 Google, Inc. Licencia [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Para probar el control:** los corpus hermanos de [Colombia, OpenSLR 72](https://www.openslr.org/72/), y [Perú, OpenSLR 73](https://www.openslr.org/73/), con la misma licencia. Las tablas de `experimentos/` traen frases de los tres corpus y van bajo CC BY-SA 4.0.
- **Artículo:** Guevara-Rukoz et al., [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://www.aclweb.org/anthology/2020.lrec-1.801), LREC 2020.
- **Cambios:** las muestras y las tomas de la comparación son frases nuevas, sintetizadas con Qwen3-TTS a partir de esas grabaciones, con el volumen ajustado. La muestra de Nicolás está un 8 % más lenta. A las tomas de la comparación se les recortó el silencio de las puntas.

Los autores del corpus no participan de este proyecto ni lo avalan.

Si usás una de estas voces, copiá esto junto a tu publicación:

> Voz sintetizada a partir de OpenSLR 61, © 2018, 2019 Google, Inc., CC BY-SA 4.0. https://www.openslr.org/61/ · https://creativecommons.org/licenses/by-sa/4.0/

## Licencia

El código está bajo [Apache 2.0](LICENSE). Los audios de `docs/muestras/` y `docs/comparacion/` y las tablas de `experimentos/`, bajo [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Los modelos y las grabaciones se bajan de su origen y tienen sus propias licencias.
