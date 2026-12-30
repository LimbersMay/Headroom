"""Lo que la página puede pedir a Python."""
import logging
import sqlite3
from datetime import datetime, timedelta, timezone

import webview

from headroom.calculos import a_gb
from headroom.servicios.disco import leer_espacio

logger = logging.getLogger("headroom.api")

ENTRE_LECTURAS = timedelta(hours=1)


class Api:
    # pywebview publica los atributos sin guion bajo: los internos lo llevan.
    def __init__(self, unidad, historial, leer=leer_espacio):
        self._unidad = unidad
        self._historial = historial
        self._leer = leer
        self._fallos = set()

    def estado(self):
        """El espacio en GB, o None si no se pudo leer."""
        try:
            espacio = self._leer(self._unidad)
        except OSError as error:
            self._anotar_fallo("leer el espacio", error)
            return None
        self._fallos.discard("leer el espacio")
        self._guardar(espacio)
        return {"unidad": self._unidad, "total": a_gb(espacio.total), "libre": a_gb(espacio.libre)}

    def _guardar(self, espacio):
        # Sin historial, el espacio libre se sigue mostrando
        try:
            self._historial.guardar_lectura(self._unidad, espacio, datetime.now(timezone.utc), ENTRE_LECTURAS)
        except sqlite3.Error as error:
            self._anotar_fallo("guardar la lectura", error)
        else:
            self._fallos.discard("guardar la lectura")

    def _anotar_fallo(self, accion, error):
        # Se intenta cada minuto: solo se anota el primer fallo seguido
        if accion not in self._fallos:
            logger.error("No se pudo %s de %s: %s", accion, self._unidad, error)
        self._fallos.add(accion)

    def cerrar(self):
        webview.windows[0].destroy()
