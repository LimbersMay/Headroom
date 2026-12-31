import json
import logging
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from headroom.config import Config
from headroom.servicios.disco import Espacio
from headroom.servicios.escaner import Escaneo
from headroom.servicios.historial import Historial
from headroom.widget.api import Api

GB = 1024**3
DIA = timedelta(days=1)
AHORA = datetime.now(timezone.utc).replace(microsecond=0)
ESPACIO = Espacio(total=100 * GB, libre=25 * GB)


@pytest.fixture
def historial(tmp_path):
    return Historial(tmp_path / "historial.db")


def escaneo(fecha, **gb):
    return Escaneo(fecha, "C:", 0, {f"C:\\{nombre}": valor * GB for nombre, valor in gb.items()})


def pedir(historial, espacio=ESPACIO):
    estado = Api(Config(), historial, lambda _: espacio).estado()
    json.dumps(estado, allow_nan=False)  # Tiene que poder llegar a la página
    return estado


def test_sin_escaneos_muestra_el_espacio_y_lo_avisa(historial):
    estado = pedir(historial)

    assert (estado["unidad"], estado["total"], estado["libre"]) == ("C:", 100, 25)
    assert "primer escaneo" in estado["aviso"]
    assert "dias" not in estado and "carpetas" not in estado
    assert len(historial.lecturas("C:", AHORA - DIA)) == 1


def test_con_un_solo_escaneo_no_hay_crecimiento(historial):
    historial.guardar_escaneo(escaneo(AHORA, Juegos=40, Fotos=10))
    estado = pedir(historial)

    assert estado["carpetas"] == [{"nombre": "Juegos", "gb": 40, "cambio": None, "crece": False,
                                   "rutas": [{"ruta": "C:\\Juegos", "gb": 40}]},
                                  {"nombre": "Fotos", "gb": 10, "cambio": None, "crece": False,
                                   "rutas": [{"ruta": "C:\\Fotos", "gb": 10}]}]
    assert estado["otros"] == 25
    assert estado["comparado"] is None and not estado["atrasado"]
    assert "aviso" not in estado


def test_crecimiento_y_escaneo_atrasado(historial):
    historial.guardar_escaneo(escaneo(AHORA - 9 * DIA, Juegos=40, Fotos=4))
    historial.guardar_escaneo(escaneo(AHORA - 3 * DIA, Juegos=39, Fotos=10))
    estado = pedir(historial)

    assert [(c["cambio"], c["crece"]) for c in estado["carpetas"]] == [(-1, False), (6, True)]
    assert estado["comparado"] == 6
    assert estado["atrasado"]


def test_tras_borrar_mucho_otros_no_es_negativo(historial):
    historial.guardar_escaneo(escaneo(AHORA, Juegos=40))
    assert pedir(historial, Espacio(100 * GB, 90 * GB))["otros"] == 0


@pytest.mark.parametrize("por_dia, esperado", [(1, {"dias": 25}), (0, {"estable": True})])
def test_tendencia(historial, por_dia, esperado):
    for dia in range(1, 11):
        historial.guardar_lectura("C:", Espacio(100 * GB, (25 + dia * por_dia) * GB), AHORA - dia * DIA)
    estado = pedir(historial)
    assert {clave: estado[clave] for clave in ("dias", "estable") if clave in estado} == esperado


def test_sin_historial_se_sigue_viendo_el_espacio(tmp_path, caplog):
    archivo = tmp_path / "historial.db"
    archivo.write_bytes(b"esto no es una base de datos" * 100)
    api = Api(Config(), Historial(archivo), lambda _: ESPACIO)

    with caplog.at_level(logging.ERROR):
        for _ in range(2):
            estado = api.estado()
            assert estado["libre"] == 25
            assert "historial" in estado["aviso"]
    assert len(caplog.records) == 1


def test_si_el_disco_falla_avisa_una_vez_y_se_recupera(historial, caplog):
    respuestas = [OSError("sin acceso"), OSError("sin acceso"), ESPACIO, OSError("sin acceso")]

    def leer(_):
        respuesta = respuestas.pop(0)
        if isinstance(respuesta, OSError):
            raise respuesta
        return respuesta

    api = Api(Config(), historial, leer)
    with caplog.at_level(logging.ERROR):
        assert api.estado() is None
        assert api.estado() is None
        assert len(caplog.records) == 1
        assert api.estado()["total"] == 100
        assert api.estado() is None
        assert len(caplog.records) == 2


# --- Abrir carpetas ---

def test_abre_solo_las_carpetas_que_muestra(historial):
    abiertas = []
    historial.guardar_escaneo(Escaneo(AHORA, "C:", 0, {"C:\\Juegos": 40 * GB, "C:\\$Recycle.Bin": GB}))
    api = Api(Config(), historial, lambda _: ESPACIO, abiertas.append)

    assert "lista" in api.abrir("C:\\Juegos")  # Todavía no se ha mostrado nada
    api.estado()
    assert api.abrir("C:\\Juegos") is None
    assert api.abrir("C:\\$Recycle.Bin") is None
    assert "lista" in api.abrir("C:\\Juegos\\instalar.exe")
    assert abiertas == ["C:\\Juegos", "shell:RecycleBinFolder"]


@pytest.mark.parametrize("error, mensaje", [(FileNotFoundError(), "ya no existe"), (PermissionError(), "no pudo abrir")])
def test_si_no_se_puede_abrir_dice_por_que(historial, error, mensaje):
    def abrir(_):
        raise error

    historial.guardar_escaneo(escaneo(AHORA, Juegos=40))
    api = Api(Config(), historial, lambda _: ESPACIO, abrir)
    api.estado()
    assert mensaje in api.abrir("C:\\Juegos")
