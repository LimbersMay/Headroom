import os

import pytest

from headroom.calculos import a_gb
from headroom.servicios.disco import leer_espacio


def test_a_gb_cuenta_como_windows():
    assert a_gb(1024**3) == 1
    assert a_gb(684738695168) == pytest.approx(637.7, abs=0.05)


def test_lee_el_disco_real():
    espacio = leer_espacio(os.environ["SystemDrive"])
    assert 0 < espacio.libre < espacio.total
