"""Arranque: crea las piezas y las conecta."""
import argparse
import ctypes
import logging

from headroom.config import CARPETA_DATOS, ConfigInvalida, cargar
from headroom.recolector import hay_escaneo_de_hoy, recolectar
from headroom.servicios.escaner import ErrorEscaneo, EscanerWizTree
from headroom.servicios.historial import Historial
from headroom.servicios.instancia import es_la_primera
from headroom.servicios.registro import iniciar_registro

logger = logging.getLogger("headroom")


def avisar(mensaje):
    # Con pythonw no hay consola: sin este aviso, el widget no se abriría y no se sabría por qué.
    ctypes.windll.user32.MessageBoxW(None, mensaje, "Headroom", 0x10)  # MB_ICONERROR


def abrir_widget(config, historial):
    # Se importa aquí para que el recolector no tenga que cargar la ventana.
    from headroom.servicios.nexus import leer_nexus
    from headroom.widget import ventana
    from headroom.widget.api import Api

    ventana.abrir(Api(config, historial, leer_nexus=leer_nexus), CARPETA_DATOS / "posicion.json")


def hacer_escaneo(config, historial, una_vez_al_dia):
    if una_vez_al_dia and hay_escaneo_de_hoy(config.unidad, historial):
        return
    recolectar(config, EscanerWizTree(CARPETA_DATOS / "escaneo.csv"), historial)


def main(argumentos=None):
    parser = argparse.ArgumentParser(prog="headroom", description="Cuánto espacio queda en el disco y qué lo ocupa")
    parser.add_argument("modo", nargs="?", default="widget", choices=["widget", "recolectar"])
    parser.add_argument("--una-vez-al-dia", action="store_true", help="no repite el escaneo si ya hay uno de hoy")
    opciones = parser.parse_args(argumentos)
    modo = opciones.modo

    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
    ruta_log = CARPETA_DATOS / ("widget.log" if modo == "widget" else "recolector.log")
    iniciar_registro(ruta_log)

    try:
        config = cargar(CARPETA_DATOS / "config.json")
        historial = Historial(CARPETA_DATOS / "historial.db")
        if modo == "widget":
            if es_la_primera(CARPETA_DATOS):
                abrir_widget(config, historial)
            else:
                logger.info("El widget ya estaba abierto")
        else:
            hacer_escaneo(config, historial, opciones.una_vez_al_dia)
        return 0
    except (ConfigInvalida, ErrorEscaneo) as error:
        logger.error("%s", error)
        mensaje = str(error)
    except Exception:
        logger.exception("Error inesperado en el modo %s", modo)
        mensaje = f"Headroom se cerró por un error. Los detalles están en {ruta_log}"

    # El recolector corre solo cada día: una ventana de error interrumpiría sin que nadie la esperara.
    if modo == "widget":
        avisar(mensaje)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
