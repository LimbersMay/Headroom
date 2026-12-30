# Headroom

Widget de escritorio para Windows que muestra cuánto espacio queda en el disco, qué carpetas lo ocupan y cuál crece más.

**Estado: prototipo.** Los datos de `datos.js` son inventados; todavía no lee el disco.

## Uso

```sh
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\pythonw widget.py
```

- Se mueve arrastrándolo y recuerda la posición al cerrarlo.
- Se cierra con la × que aparece al pasar el ratón.

## Pendiente

1. Abrirse solo al iniciar Windows.
2. Espacio libre real (no necesita WizTree).
3. Carpetas más grandes y su crecimiento: una tarea programada exporta con `WizTree64.exe` a CSV, con `/exportmaxdepth` para que no ocupe tanto, y un script lo resume en `datos.js`. WizTree solo es gratis para uso personal.
4. Probar que se arrastra bien con el ratón.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `index.html` | El diseño (HTML y CSS) |
| `datos.js` | Los datos que se muestran |
| `widget.py` | La ventana sin bordes pegada al escritorio (pywebview, motor de Edge) |
| `docs/design/` | Rondas de diseño: Rainmeter y las tres propuestas en HTML. Se eligió «Mosaico» |
