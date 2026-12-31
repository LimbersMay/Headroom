# Arquitectura de Headroom

Decidida el 2026-12-30. Describe el diseño completo; lo que ya existe está marcado en [Orden de construcción](#orden-de-construcción).

## Qué tiene que responder el widget

1. Cuánto espacio queda, en vivo.
2. Qué carpetas lo ocupan.
3. Cuáles crecen más.
4. Cuándo se llenará el disco, si sigue así.

## Vista general

Dos procesos que no se hablan entre sí. Solo comparten una base de datos.

```
Recolector (la primera vez que se usa el equipo cada día)
  └─ pide el escaneo a WizTree → CSV → resumen → historial.db
                                                      │
Widget (siempre abierto)                              ▼
  └─ espacio libre en vivo ──────────────→ cálculos → pantalla
```

Si el recolector falla, el widget sigue mostrando el espacio libre y el último escaneo bueno. Si el widget está cerrado, el historial se sigue llenando.

## Estructura

```
headroom/
  __main__.py        Arranque: "widget" o "recolectar". Crea las piezas y las conecta
  config.py          Lee y valida la configuración
  calculos.py        Grupos, crecimiento, tendencia y "Otros". No toca disco ni ventana
  recolector.py      Los pasos de un escaneo
  servicios/
    disco.py         Espacio libre y total
    escaner.py       Escaner (interfaz) y EscanerWizTree
    historial.py     Lectura y escritura en SQLite
    instancia.py     Evita abrir el widget dos veces
    nexus.py         Lee el resumen de Nexus, si existe
    registro.py      Log
  widget/
    ventana.py       La ventana pegada al escritorio (el widget.py actual)
    api.py           Lo que la página puede pedir a Python
    web/             index.html, estilos y script
scripts/
  instalar-tareas.ps1   Crea las dos tareas programadas
  abrir-al-iniciar.ps1  Abre el widget al iniciar sesión
tests/
```

Reglas:

- `calculos.py` recibe datos y devuelve datos. Ahí va todo lo que se puede equivocar en silencio, y por eso es lo más probado.
- La página solo dibuja lo que devuelve `api.py`. No calcula.
- Solo `escaner.py` sabe que existe WizTree.
- Una interfaz se crea cuando hay dos implementaciones o un motivo claro para cambiarla. Hoy, solo la del escáner.

## Datos

Todo va en `%LOCALAPPDATA%\Headroom`, fuera del repo y con rutas absolutas: una tarea programada no arranca en la carpeta del proyecto.

| Archivo | Contenido |
| --- | --- |
| `config.json` | Grupos con nombre y umbrales. Opcional; lo edita el usuario |
| `historial.db` | Lecturas y escaneos. Lo escribe el programa |
| `posicion.json` | Dónde está el widget |
| `widget.log`, `recolector.log` | Log rotativo, uno por proceso: Windows no deja rotar un archivo que otro proceso tiene abierto |

### Historial (SQLite)

| Tabla | Columnas |
| --- | --- |
| `espacio` | fecha, unidad, libre, total |
| `escaneo` | id, fecha, unidad, asignado |
| `carpeta` | escaneo, ruta, asignado |

- Tamaños en bytes y fechas en UTC. Se convierten al mostrarlos.
- La versión del esquema se guarda en `PRAGMA user_version`, para poder migrarlo.
- Modo WAL, porque el widget lee mientras el recolector escribe.
- Se guardan las carpetas de 50 MB o más, hasta 5 niveles, y siempre las de los grupos configurados. Son unos 80 KB por escaneo, cerca de 30 MB al año, así que al principio no se borra nada.

Se guardan carpetas, no grupos. Así se puede cambiar la configuración sin perder el historial.

### Configuración

```json
{
  "unidad": "C:",
  "grupos": [
    { "nombre": "Proyectos", "rutas": ["C:\\Users\\ana\\Documents\\Trabajo", "C:\\Users\\luis\\Proyectos"] },
    { "nombre": "Sistema", "rutas": ["C:\\Windows", "C:\\Program Files", "C:\\Program Files (x86)", "C:\\ProgramData"] }
  ]
}
```

- Los grupos son opcionales. Sirven para juntar carpetas distintas bajo un nombre, **no** para elegir qué se muestra: compiten como las demás.
- Un grupo suma varias rutas, también de perfiles distintos.
- Si una ruta está dentro de otra de un grupo distinto, cuenta solo en la más específica. Nada se suma dos veces.
- Las rutas de un grupo pueden tener 5 niveles como máximo. Una más profunda da error al arrancar.

## Cálculos

**Tamaño.** Siempre el espacio *asignado*, no el tamaño del archivo. En el disco medido, los tamaños suman 709 GB en una unidad de 638; el asignado, 628.

**Qué carpetas se muestran.** Se elige de nuevo con cada escaneo; no hay lista fija. Si una carpeta se vacía, otra ocupa su lugar.

1. Compiten las carpetas que están justo dentro de `C:\`, de cada perfil de usuario y de sus Documentos. Esos contenedores no compiten: `C:\Users` sería siempre la mayor y no diría nada.
2. La misma carpeta en varios perfiles (AppData, Descargas) se suma en una.
3. Las que forman parte de un grupo configurado compiten juntas, como el grupo.
4. Se muestran las 5 mayores, las que caben en el diseño «Mosaico». Si la que más crece no está entre ellas, ocupa el quinto lugar. Un crecimiento de menos de 50 MB no cuenta.

Una carpeta que entra trae su crecimiento, porque el historial guarda también las que no se muestran.

**Otros.** Espacio usado menos la suma de las 5 mostradas. Incluye lo que el escáner no ve.

**Crecimiento.** El último escaneo contra el más cercano a 7 días antes. Si no hay ninguno entre 5 y 10 días, no se muestra. Una carpeta que no estaba en el anterior cuenta desde cero: ocupaba menos de 50 MB.

**Días para llenarse.** Sale de las lecturas de espacio libre, no de sumar carpetas: mover archivos o mandarlos a la papelera hace crecer una carpeta sin gastar disco. En dos días medidos, Documentos y Descargas crecieron 29 GB y el espacio libre bajó 5.

- Se usa una lectura por día (la mediana) de los últimos 14 días.
- La pendiente es la mediana de las pendientes entre cada par de días (Theil-Sen), que aguanta mejor una limpieza puntual que una recta normal.
- Con menos de 7 días de lecturas no se muestra. Si el espacio no baja, se muestra «estable».

## Recolector

1. Lanza la tarea con permisos y espera el CSV, con un tiempo límite.
2. Comprueba que el CSV está completo. El anterior se borra antes de empezar, así que no se pueden confundir.
3. Borra el CSV.
4. Guarda el resumen en una sola transacción.

Si algo falla, no guarda nada, lo escribe en el log y termina con error.

### Permisos

WizTree necesita permisos de administrador para leer el índice del disco; sin ellos recorre carpeta por carpeta y es mucho más lento.

- Una tarea programada **con** permisos ejecuta solo `WizTree64.exe`, con argumentos fijos y sin horario.
- Otra tarea **sin** permisos ejecuta el recolector, que lanza la primera. Arranca al iniciar sesión y al desbloquear (abrir la tapa no cuenta como inicio de sesión), y con `--una-vez-al-dia` sale sin hacer nada si ya hay un escaneo de hoy. Si el escaneo falla, se reintenta en el siguiente desbloqueo.

Las crea `scripts/instalar-tareas.ps1`. La tarea escanea siempre `C:`; con otra unidad en la configuración, el recolector da error.

Nuestro código nunca corre como administrador. Está en una carpeta que cualquier programa del usuario puede modificar, y ejecutarlo con permisos sería una puerta abierta.

## Widget

- Cada minuto lee el espacio libre y el historial, así que un escaneo nuevo aparece solo.
- Guarda una lectura de espacio libre cada hora.
- Un clic abre la carpeta, o una lista si la casilla junta varias. Python solo abre rutas que se están mostrando: abrir un archivo lo ejecutaría.
- Guarda su posición al soltarlo tras arrastrarlo, no al cerrarse: Windows puede apagarse sin avisar, y sin un monitor sale en otro sitio sin perder el elegido.
- Se abre con un acceso directo en la carpeta Inicio, que se puede desactivar desde el Administrador de tareas. Si ya está abierto, el segundo se cierra.

| Situación | Qué muestra |
| --- | --- |
| Sin escaneos | Espacio libre y un aviso de que falta el primer escaneo |
| Último escaneo de más de 2 días | Los datos, con la fecha destacada |
| Pocos días de historial | Sin crecimiento ni días para llenarse |

## Avisos de Nexus

Nexus ordena archivos y elimina los que caducan. Al terminar cada ejecución publica `%LOCALAPPDATA%\Nexus\status.json`; su formato está en el README de Nexus. Headroom lo lee cada minuto y nunca lo escribe.

- **Es opcional.** Sin ese archivo, el widget queda como si la función no existiera.
- **Si no se entiende**, o la `version` es otra, la línea no se muestra y se anota una vez en el log. Es mejor no decir nada que anunciar un borrado equivocado.
- Los archivos que ya no están en su sitio no salen: se rescataron después de la última ejecución.
- Dice «desde mañana» porque Nexus solo elimina cuando se ejecuta. Lo atrasado sale como «en la próxima ejecución».
- El coral marca lo que se borra sin papelera y los errores. El ámbar ya significa «crece».
- Un clic abre la carpeta que contiene el archivo, nunca el archivo, y solo si la ruta se está mostrando.
- Los dos programas tienen que ejecutarse con la misma cuenta de Windows, porque `%LOCALAPPDATA%` es distinta en cada una.

## Qué viene de Nexus

| Se toma | Se cambia |
| --- | --- |
| Las piezas externas se crean en el arranque y se pasan a quien las usa | El historial va aparte de la configuración |
| Log rotativo: sin consola, es el único sitio donde ver un error | Rutas absolutas en lugar de `data/...` |
| Un fallo en una parte no detiene el resto | Un solo paquete, sin módulos sueltos en la raíz |
| Pruebas con carpetas temporales reales | Sin interfaces de una sola implementación |

## Comprobado con WizTree 4.34 (2026-12-30)

- Un proceso sin permisos puede lanzar la tarea que sí los tiene, sin que Windows pregunte.
- WizTree exporta solo carpetas (`/exportfiles=0`) y con profundidad máxima (`/exportmaxdepth=5`). El CSV pesa 8 MB; con archivos, 1 GB.
- WizTree termina solo.
- Un escaneo completo, con 5,8 millones de archivos, tarda unos 20 segundos.

## Orden de construcción

1. **Hecho (2026-12-30). Base:** estructura, configuración, log, pruebas y espacio libre real.
2. **Hecho (2026-12-30). Historial:** el recolector y la base de datos.
3. **Hecho (2026-12-30). Pantalla:** elección de carpetas, crecimiento, tendencia y los estados sin datos.
4. **Hecho (2026-12-30). Inicio con Windows.**
5. **Hecho (2026-12-30). Avisos de Nexus.**

## Fuera de alcance por ahora

- Varias unidades. Las tablas ya guardan la unidad, pero el diseño muestra una.
- Borrar o mover archivos. Headroom solo informa.
- Compilar a `.exe`.
