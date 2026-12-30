import logging
import os
import sqlite3

import pytest

from headroom.calculos import a_gb
from headroom.servicios.disco import Espacio, leer_espacio
from headroom.widget.api import ENTRE_LECTURAS, Api


class HistorialFalso:
    def __init__(self, error=None):
        self.lecturas, self.error = [], error

    def guardar_lectura(self, unidad, espacio, fecha, cada):
        if self.error:
            raise self.error
        self.lecturas.append((unidad, espacio, cada))


def test_a_gb_cuenta_como_windows():
    assert a_gb(1024**3) == 1
    assert a_gb(684738695168) == pytest.approx(637.7, abs=0.05)


def test_lee_el_disco_real():
    espacio = leer_espacio(os.environ["SystemDrive"])
    assert 0 < espacio.libre < espacio.total


def test_estado_en_gb_y_en_el_historial():
    espacio = Espacio(total=100 * 1024**3, libre=25 * 1024**3)
    historial = HistorialFalso()

    assert Api("C:", historial, lambda _: espacio).estado() == {"unidad": "C:", "total": 100, "libre": 25}
    assert historial.lecturas == [("C:", espacio, ENTRE_LECTURAS)]


def test_sin_historial_se_sigue_viendo_el_espacio(caplog):
    api = Api("C:", HistorialFalso(sqlite3.OperationalError("bloqueado")), lambda _: Espacio(1024**3, 0))
    with caplog.at_level(logging.ERROR):
        assert api.estado()["total"] == 1
        assert api.estado()["total"] == 1
    assert len(caplog.records) == 1


def test_si_el_disco_falla_avisa_una_vez_y_se_recupera(caplog):
    respuestas = [OSError("sin acceso"), OSError("sin acceso"), Espacio(1024**3, 0), OSError("sin acceso")]

    def leer(_):
        respuesta = respuestas.pop(0)
        if isinstance(respuesta, OSError):
            raise respuesta
        return respuesta

    api = Api("C:", HistorialFalso(), leer)
    with caplog.at_level(logging.ERROR):
        assert api.estado() is None
        assert api.estado() is None
        assert len(caplog.records) == 1
        assert api.estado()["total"] == 1
        assert api.estado() is None
        assert len(caplog.records) == 2
