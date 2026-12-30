import logging
import os

import pytest

from headroom.calculos import a_gb
from headroom.servicios.disco import Espacio, leer_espacio
from headroom.widget.api import Api


def test_a_gb_cuenta_como_windows():
    assert a_gb(1024**3) == 1
    assert a_gb(684738695168) == pytest.approx(637.7, abs=0.05)


def test_lee_el_disco_real():
    espacio = leer_espacio(os.environ["SystemDrive"])
    assert 0 < espacio.libre < espacio.total


def test_estado_en_gb():
    api = Api("C:", leer=lambda unidad: Espacio(total=100 * 1024**3, libre=25 * 1024**3))
    assert api.estado() == {"unidad": "C:", "total": 100, "libre": 25}


def test_si_el_disco_falla_avisa_una_vez_y_se_recupera(caplog):
    respuestas = [OSError("sin acceso"), OSError("sin acceso"), Espacio(1024**3, 0), OSError("sin acceso")]

    def leer(_):
        respuesta = respuestas.pop(0)
        if isinstance(respuesta, OSError):
            raise respuesta
        return respuesta

    api = Api("C:", leer)
    with caplog.at_level(logging.ERROR):
        assert api.estado() is None
        assert api.estado() is None
        assert len(caplog.records) == 1
        assert api.estado()["total"] == 1
        assert api.estado() is None
        assert len(caplog.records) == 2
