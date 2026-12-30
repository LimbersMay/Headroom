# Headroom

Widget de escritorio para Windows que muestra cuánto espacio queda en el disco, qué carpetas lo ocupan y cuál crece más.

**Estado: en uso, en construcción.** Falta que se abra solo al iniciar Windows.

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
- Se mueve arrastrándolo y recuerda la posición al cerrarlo.
- Se cierra con la × que aparece al pasar el ratón.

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

## Pendiente

1. Abrirse solo al iniciar Windows.
2. Probar que se arrastra bien con el ratón.

El detalle y el orden están en [docs/arquitectura.md](docs/arquitectura.md).

## Archivos

| Ruta | Qué hace |
| --- | --- |
| `headroom/__main__.py` | Arranque: crea las piezas y las conecta |
| `headroom/recolector.py` | Un escaneo: pedirlo, resumirlo y guardarlo |
| `headroom/config.py` | Lee y valida la configuración |
| `headroom/calculos.py` | Cálculos, sin tocar disco ni ventana |
| `headroom/servicios/` | Lo externo: disco, WizTree, historial y log |
| `headroom/widget/` | La ventana (pywebview, motor de Edge) y la página que dibuja |
| `scripts/` | Instalación de las tareas programadas |
| `tests/` | Pruebas |
| `docs/arquitectura.md` | Cómo está pensado y por qué |
| `docs/design/` | Rondas de diseño: Rainmeter y las tres propuestas en HTML. Se eligió «Mosaico» |
