# Headroom

Widget de escritorio para Windows que muestra cuánto espacio queda en el disco, qué carpetas lo ocupan y cuál crece más.

- Muestra las 5 carpetas que más ocupan. La que más crece sale siempre, en ámbar.
- El crecimiento aparece cuando hay escaneos con al menos 5 días de diferencia.
- «Días para llenarse» aparece tras 7 días de lecturas del espacio libre.

## Uso

```sh
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\pythonw -m headroom
```

- El espacio libre se actualiza cada minuto.
- Un clic en una carpeta la abre en el Explorador. Si la casilla junta varias, sale una lista para elegir.
- Con [Nexus](https://github.com/LimbersMay/Nexus) instalado, una línea avisa de los archivos que va a eliminar. Un clic muestra cuáles son, y otro abre la carpeta para rescatarlos.
- Se mueve arrastrándolo y recuerda la posición.
- Se cierra con la × que aparece al pasar el ratón.

### Abrirlo al iniciar sesión

```sh
pwsh -ExecutionPolicy Bypass -File scripts\abrir-al-iniciar.ps1
```

Crea un acceso directo en la carpeta Inicio. Con `-Quitar`, lo borra.

### Escaneo diario

Necesita [WizTree](https://diskanalyzer.com/) instalado en Archivos de programa. Solo es gratis para uso personal.

```sh
pwsh -ExecutionPolicy Bypass -File scripts\instalar-tareas.ps1
```

Crea dos tareas programadas: una con permisos de administrador que solo ejecuta WizTree, y otra sin permisos que la lanza y guarda el resumen. Windows pide confirmación una vez.

El escaneo se hace la primera vez que inicias sesión o desbloqueas el equipo cada día.

Para escanear en el momento: `.venv\Scripts\python -m headroom recolectar`. El resultado queda en `recolector.log`.

### Datos

La posición, el historial, los logs y la configuración están en `%LOCALAPPDATA%\Headroom`. La configuración (`config.json`) es opcional y su formato está en [la arquitectura](docs/arquitectura.md#configuración).

## Pruebas

```sh
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

## Archivos

| Ruta | Qué hace |
| --- | --- |
| `headroom/__main__.py` | Arranque: crea las piezas y las conecta |
| `headroom/recolector.py` | Un escaneo: pedirlo, resumirlo y guardarlo |
| `headroom/config.py` | Lee y valida la configuración |
| `headroom/calculos.py` | Cálculos, sin tocar disco ni ventana |
| `headroom/servicios/` | Lo externo: disco, WizTree, historial, Nexus y log |
| `headroom/widget/` | La ventana (pywebview, motor de Edge) y la página que dibuja |
| `scripts/` | Instalación de las tareas programadas y del arranque automático |
| `tests/` | Pruebas |
| `docs/arquitectura.md` | Cómo está pensado y por qué |
| `docs/design/` | Rondas de diseño: Rainmeter y las tres propuestas en HTML (se eligió «Mosaico») y los avisos de Nexus (se eligió «Línea») |
