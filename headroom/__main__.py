"""Arranque: crea las piezas y las conecta."""
import argparse
import ctypes
import logging

from headroom.config import CARPETA_DATOS, ConfigInvalida, cargar
from headroom.servicios.registro import iniciar_registro

logger = logging.getLogger("headroom")


def avisar(mensaje):
    # Con pythonw no hay consola: sin este aviso, el widget no se abriría y no se sabría por qué.
    ctypes.windll.user32.MessageBoxW(None, mensaje, "Headroom", 0x10)  # MB_ICONERROR


def abrir_widget(config):
    # Se importa aquí para que el recolector no tenga que cargar la ventana.
    from headroom.widget import ventana
    from headroom.widget.api import Api

    ventana.abrir(Api(config.unidad), CARPETA_DATOS / "posicion.json")


def main(argumentos=None):
    parser = argparse.ArgumentParser(prog="headroom", description="Cuánto espacio queda en el disco y qué lo ocupa")
    parser.add_argument("modo", nargs="?", default="widget", choices=["widget"])
    modo = parser.parse_args(argumentos).modo

    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
    ruta_log = CARPETA_DATOS / f"{modo}.log"
    iniciar_registro(ruta_log)

    try:
        config = cargar(CARPETA_DATOS / "config.json")
        abrir_widget(config)
    except ConfigInvalida as error:
        logger.error("Configuración: %s", error)
        avisar(str(error))
        return 1
    except Exception:
        logger.exception("El %s se cerró por un error", modo)
        avisar(f"Headroom se cerró por un error. Los detalles están en {ruta_log}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
