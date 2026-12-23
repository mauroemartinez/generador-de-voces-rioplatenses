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

[Escuchalas](#escuchalas) · [En simple](#en-simple) · [Cómo funciona](#cómo-funciona) · [Instalación](#instalación) · [Uso](#uso) · [Para scripts y agentes de IA](#para-scripts-y-agentes-de-ia) · [Problemas](#problemas-que-encontramos) · [Límites](#límites) · [Agradecimientos](#agradecimientos)

![El modelo dice la hierba si se le describe el acento y la sherba si se le muestra](docs/preview-es.svg)

## En simple

Los modelos de voz abiertos hablan español, pero por lo general con acento de España o neutro. Pedirles «acento porteño» no alcanza: dicen «vos» y siguen pronunciando la «ll» de Madrid.

Este programa les muestra unos diez segundos de una persona argentina hablando. Con eso:

1. **Genera** cualquier texto con esa voz y ese acento.
2. **Mide** si el acento salió bien, mirando los sonidos y no las palabras.
3. **Revisa** que el audio diga lo que pedía el guion.
4. **Compara** cada toma con la voz original, para detectar las que se alejaron de ella.

Podés usar hablantes de un corpus abierto o **tu propia voz**, grabada con el celular.

## Cómo funciona

| Paso | Herramienta | Qué hace |
|---|---|---|
| Referencia | [OpenSLR 61](https://www.openslr.org/61/) o tu grabación | Da la voz y el acento |
| Generar | [Qwen3-TTS 1.7B](https://github.com/QwenLM/Qwen3-TTS) | Escucha la referencia y dice el texto nuevo |
| Medir | [wav2vec2 de fonemas](https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft) y librosa | Lista los sonidos y calcula tono y ritmo |
| Revisar | [Whisper large-v3-turbo](https://github.com/SYSTRAN/faster-whisper) | Transcribe y compara con el guion |
| Comparar | El codificador de hablante de Qwen3-TTS | Dice cuánto se parece cada toma a la referencia |

### Qué probamos

| Método | «La yerba» | Resultado |
|---|---|---|
| Describir la voz | `laʎeɾβa` | Acento de España |
| Mostrar un hablante argentino | `laʃeɾβa` | Acento rioplatense en los 8 hablantes probados |
| Promediar la identidad de dos hablantes | `laʎeɾβa` en 2 de 4 mezclas | El acento se pierde: viaja en la grabación |

El programa implementa el segundo método, el que funcionó.

### Escuchalas

En la [página del proyecto](https://mauroemartinez.github.io/generador-de-voces-rioplatenses/) están las cinco con su reproductor.

| Voz | Muestra | Hablante del corpus | `sh` | `y` |
|---|---|---|---|---|
| Victoria | [victoria.mp3](docs/muestras/victoria.mp3) | `arf_08784` | 2 | 0 |
| Julieta | [julieta.mp3](docs/muestras/julieta.mp3) | `arf_06136` | 2 | 0 |
| Clara | [clara.mp3](docs/muestras/clara.mp3) | `arf_03349` | 3 | 0 |
| Nicolás | [nicolas.mp3](docs/muestras/nicolas.mp3) | `arm_07049` | 2 | 0 |
| Santiago | [santiago.mp3](docs/muestras/santiago.mp3) | `arm_02484` | 2 | 0 |

`sh` cuenta las veces que el reconocedor oyó el sonido rioplatense de «ya», «llegó» o «yerba». `y` cuenta el sonido de «hierba». Lo repetís con `python voces.py medir docs/muestras`.

Son voces sintéticas. Los nombres son inventados: el corpus es anónimo. Nadie grabó estas frases.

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
python voces.py medir ejemplo                  # acento, tono y ritmo
python voces.py revisar ejemplos/lote.json     # ¿dice lo que pedía el guion?
python voces.py parecido ejemplos/lote.json    # ¿suena a la misma persona?
```

`medir` muestra una línea por audio. Esta es la de una de las muestras:

```
clara                6.9 s  226 Hz  variación 2.4  6.0 síl/s  sh 3  y 0  daledʒaʒeɣulaɾre…laʃeɾva…
```

`sh` cuenta los sonidos rioplatenses e `y` los de «hierba». Una frase con «ll» o «y» tiene que dar `sh` mayor que cero. Al final va lo que oyó el reconocedor: ahí está «la sherba».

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

En una notebook, `$env:OMP_NUM_THREADS = 4` rindió más que usar todos los núcleos. En Windows, la pantalla queda prendida mientras genera, para que la PC no se suspenda.

## Para scripts y agentes de IA

El programa está pensado para que lo maneje otro programa, sin leer el código:

- **`--json`** en cada orden: un objeto por línea por la salida, y los avisos aparte.
- **Códigos de salida fijos:** 0 si anduvo, 1 si algo no pasó el control, 2 si el pedido estaba mal, 3 si falló por algo inesperado.
- **`validar`** revisa un lote en menos de un segundo, sin cargar modelos.
- **[`lote.schema.json`](lote.schema.json)** describe el lote para editores y validadores.
- **`datos/salida/registro.jsonl`** guarda con qué texto, voz y semilla se hizo cada toma.

Cada campo, los tiempos de espera y qué hacer ante cada error están en la [referencia](docs/reference.md), en inglés.

## Problemas que encontramos

- **El control automático decía que estaba todo bien.** Un transcriptor escribe «yerba» aunque suene «hierba». Por eso se miden los sonidos.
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

- Tarda entre 4 y 30 segundos por cada segundo de audio, según [el modo](#los-dos-modos). Sirve para videos y demos, no para conversar en vivo.
- Los números ayudan a descartar. La última palabra es de alguien que escuche.
- El parecido de la voz se probó en 29 tomas cortas de siete voces y no se contrastó con pruebas de escucha. Tomalo como una guía para ordenar las semillas.
- No hay control directo de la emoción.
- Si publicás audio hecho con hablantes de OpenSLR 61, sumá los [agradecimientos](#agradecimientos). Con tu propia grabación no aplica.

## Pruebas

```powershell
pip install -r requirements-dev.txt
pytest -q
```

Corren en segundos y no necesitan los modelos ni PyTorch: la generación se prueba con un modelo de mentira que devuelve tomas armadas a mano. GitHub las corre en cada cambio, en Windows y en Linux.

## Estructura

```
voces.py               el programa completo
lote.schema.json       el formato del lote
ejemplos/lote.json     dos frases para probar
tests/                 pruebas que corren sin modelos
docs/reference.md      referencia para scripts y agentes de IA
docs/muestras/         cinco voces para escuchar, CC BY-SA 4.0
docs/index.html        la página del proyecto, con en.html en inglés
requirements.txt       dependencias con versión fija
datos/                 modelos y audios, no se sube
```

## Agradecimientos

A las personas voluntarias de Buenos Aires que grabaron el corpus, y a quienes lo publicaron.

- **Corpus:** [Crowdsourced high-quality Argentinian Spanish speech data set, OpenSLR 61](https://www.openslr.org/61/). Copyright 2018, 2019 Google, Inc. Licencia [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Artículo:** Guevara-Rukoz et al., [Crowdsourcing Latin American Spanish for Low-Resource Text-to-Speech](https://www.aclweb.org/anthology/2020.lrec-1.801), LREC 2020.
- **Cambios:** las muestras son frases nuevas, sintetizadas con Qwen3-TTS a partir de esas grabaciones, con el volumen ajustado. La de Nicolás está un 8 % más lenta.

Los autores del corpus no participan de este proyecto ni lo avalan.

Si usás una de estas voces, copiá esto junto a tu publicación:

> Voz sintetizada a partir de OpenSLR 61, © 2018, 2019 Google, Inc., CC BY-SA 4.0. https://www.openslr.org/61/ · https://creativecommons.org/licenses/by-sa/4.0/

## Licencia

El código está bajo [Apache 2.0](LICENSE). Los audios de `docs/muestras/`, bajo [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Los modelos y las grabaciones se bajan de su origen y tienen sus propias licencias.
