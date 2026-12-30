import logging
from datetime import datetime, timedelta, timezone
from pathlib import PureWindowsPath

import pytest

from headroom.calculos import MINIMO_GUARDADO, resumir
from headroom.config import Config, Grupo
from headroom.recolector import hay_escaneo_de_hoy, recolectar
from headroom.servicios.disco import Espacio
from headroom.servicios.escaner import ErrorEscaneo, Escaneo, Escaner


class EscanerFalso(Escaner):
    def __init__(self, carpetas):
        self.carpetas = carpetas

    def escanear(self, unidad):
        if self.carpetas is None:
            raise ErrorEscaneo("sin escaneo")
        return Escaneo(datetime.now(timezone.utc), unidad, 10**12, self.carpetas)


class HistorialFalso:
    def __init__(self):
        self.escaneos, self.lecturas = [], []

    def guardar_escaneo(self, escaneo):
        self.escaneos.append(escaneo)

    def guardar_lectura(self, unidad, espacio, fecha):
        self.lecturas.append((unidad, espacio))


def test_resumir_deja_las_grandes_y_las_configuradas():
    carpetas = {"C:\\Justa": MINIMO_GUARDADO, "C:\\Menor": MINIMO_GUARDADO - 1, "C:\\Fija": 1}

    resumen, ausentes = resumir(carpetas, ["c:\\FIJA", "C:\\No existe"])

    assert resumen == {"C:\\Justa": MINIMO_GUARDADO, "C:\\Fija": 1}
    assert ausentes == ["C:\\No existe"]


def test_guarda_el_escaneo_y_una_lectura(caplog):
    config = Config("C:", (Grupo("G", (PureWindowsPath("C:\\Fija"), PureWindowsPath("C:\\Borrada"))),))
    historial = HistorialFalso()

    with caplog.at_level(logging.WARNING):
        recolectar(config, EscanerFalso({"C:\\Fija": 1, "C:\\Otra": 1}), historial, leer=lambda _: Espacio(10, 5))

    assert historial.escaneos[0].carpetas == {"C:\\Fija": 1}
    assert historial.lecturas == [("C:", Espacio(10, 5))]
    assert "C:\\Borrada" in caplog.text


def test_si_el_escaneo_falla_no_guarda_nada():
    historial = HistorialFalso()
    with pytest.raises(ErrorEscaneo):
        recolectar(Config(), EscanerFalso(None), historial)
    assert not historial.escaneos and not historial.lecturas


@pytest.mark.parametrize("ultimo, esperado", [
    (None, False),
    (datetime.now().astimezone().replace(hour=0, minute=0, second=0), True),
    (datetime.now().astimezone().replace(hour=0, minute=0, second=0) - timedelta(seconds=1), False),
])
def test_el_escaneo_de_hoy_va_por_dia_local(ultimo, esperado):
    class Historial:
        def fechas_escaneos(self, unidad):
            return [ultimo.astimezone(timezone.utc)] if ultimo else []

    assert hay_escaneo_de_hoy("C:", Historial()) is esperado
