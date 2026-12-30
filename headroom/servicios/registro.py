"""Log en archivo. Sin consola, es el único sitio donde ver un error."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def iniciar_registro(archivo: Path):
    logger = logging.getLogger("headroom")
    logger.setLevel(logging.INFO)
    manejador = RotatingFileHandler(archivo, maxBytes=1024 * 1024, backupCount=3, encoding="utf-8")
    manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(manejador)
