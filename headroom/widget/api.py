"""Lo que la página puede pedir a Python."""
import logging

import webview

from headroom.calculos import a_gb
from headroom.servicios.disco import leer_espacio

logger = logging.getLogger("headroom.api")


class Api:
    # pywebview publica los atributos sin guion bajo: los internos lo llevan.
    def __init__(self, unidad, leer=leer_espacio):
        self._unidad = unidad
        self._leer = leer
        self._fallando = False

    def estado(self):
        """El espacio en GB, o None si no se pudo leer."""
        try:
            espacio = self._leer(self._unidad)
        except OSError as error:
            # Se pide cada minuto: solo se anota el primer fallo seguido
            if not self._fallando:
                logger.error("No se pudo leer el espacio de %s: %s", self._unidad, error)
            self._fallando = True
            return None
        self._fallando = False
        return {"unidad": self._unidad, "total": a_gb(espacio.total), "libre": a_gb(espacio.libre)}

    def cerrar(self):
        webview.windows[0].destroy()
