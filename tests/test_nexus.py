import json
import logging
from datetime import date, datetime, timedelta, timezone

import pytest

from headroom.calculos import agrupar_por_dias
from headroom.config import Config
from headroom.servicios.disco import Espacio
from headroom.servicios.historial import Historial
from headroom.servicios.nexus import ErrorNexus, PorIrse, leer_nexus
from headroom.widget.api import Api

GB = 1024**3
HOY = date.today()


def elemento(ruta, dias=1, accion="trash", tamano=GB):
    return {"zone": "Descargas", "rule": "PDF", "name": ruta.name, "path": str(ruta), "action": accion,
            "removalDate": str(HOY + timedelta(days=dias)), "sizeInBytes": tamano}


def resumen(*elementos, **cambios):
    return {"version": 1, "finishedAt": "2026-12-30T15:12:04.512000Z", "moved": 14, "errors": 0,
            "logPath": r"C:\Nexus\data\nexus.log", "expiring": list(elementos), **cambios}


@pytest.fixture
def archivo(tmp_path):
    return tmp_path / "status.json"


@pytest.fixture
def crear(tmp_path):
    def crear(nombre):
        ruta = tmp_path / "Descargas" / nombre
        ruta.parent.mkdir(exist_ok=True)
        ruta.write_text("x")
        return ruta
    return crear


@pytest.fixture
def api(tmp_path, archivo):
    api = Api(Config(), Historial(tmp_path / "historial.db"), lambda _: Espacio(100 * GB, 25 * GB),
              abrir=lambda ruta: api.abiertas.append(ruta), leer_nexus=lambda: leer_nexus(archivo))
    api.abiertas = []
    return api


def pedir(api):
    estado = api.estado()
    json.dumps(estado, allow_nan=False)
    return estado


# --- Leer el archivo ---

def test_sin_nexus_no_hay_resumen(archivo):
    assert leer_nexus(archivo) is None


def test_lee_el_resumen(archivo, crear):
    ruta = crear("a.pdf")
    archivo.write_text(json.dumps(resumen(elemento(ruta, accion="delete", tamano=None), campoNuevo=1)), encoding="utf-8")

    nexus = leer_nexus(archivo)

    assert nexus.terminado == datetime(2026, 12, 30, 15, 12, 4, 512000, timezone.utc)
    assert (nexus.movidos, nexus.errores, nexus.registro) == (14, 0, r"C:\Nexus\data\nexus.log")
    assert nexus.por_irse == (PorIrse("a.pdf", str(ruta), HOY + timedelta(days=1), None, definitivo=True),)


@pytest.mark.parametrize("texto", [
    "{ roto", "[]", "{}", json.dumps(resumen(version=2)), json.dumps(resumen(moved="14")),
    json.dumps(resumen(finishedAt="ayer")), json.dumps(resumen({"name": "a.pdf"})), json.dumps(resumen(expiring=None)),
])
def test_un_resumen_que_no_se_entiende_da_error(archivo, texto):
    archivo.write_text(texto, encoding="utf-8")
    with pytest.raises(ErrorNexus):
        leer_nexus(archivo)


# --- Agrupar ---

def test_agrupa_por_dias_y_junta_lo_atrasado_con_lo_de_hoy():
    def irse(nombre, dias):
        return PorIrse(nombre, nombre, HOY + timedelta(days=dias), GB, False)

    grupos = agrupar_por_dias([irse("c", 3), irse("a", -2), irse("b", 0), irse("d", 3)], HOY)

    assert [(dias, [x.nombre for x in lista]) for dias, lista in grupos] == [(0, ["a", "b"]), (3, ["c", "d"])]


def test_en_cada_fecha_va_primero_lo_que_no_se_puede_recuperar_y_luego_lo_mas_grande():
    def irse(nombre, tamano, definitivo=False, dias=0):
        return PorIrse(nombre, nombre, HOY + timedelta(days=dias), tamano, definitivo)

    [(_, lista)] = agrupar_por_dias([irse("chico", 1), irse("sin tamaño", None), irse("grande", 9, dias=-1),
                                     irse("borrado", 1, True)], HOY)

    assert [x.nombre for x in lista] == ["borrado", "grande", "chico", "sin tamaño"]


# --- Lo que llega a la página ---

def test_sin_nexus_el_widget_queda_como_antes(api):
    assert "nexus" not in pedir(api)


def test_muestra_lo_que_se_va(api, archivo, crear):
    a, b, c = crear("a.pdf"), crear("b.zip"), crear("c.txt")
    archivo.write_text(json.dumps(resumen(elemento(a), elemento(b, accion="delete", tamano=None), elemento(c, dias=3))))

    assert pedir(api)["nexus"] == {
        "terminado": "2026-12-30T15:12:04.512000+00:00", "movidos": 14, "errores": 0,
        "registro": r"C:\Nexus\data\nexus.log",
        "grupos": [
            {"dias": 1, "fecha": str(HOY + timedelta(days=1)), "gb": 1, "archivos": [
                {"nombre": "b.zip", "ruta": str(b), "gb": None, "definitivo": True},
                {"nombre": "a.pdf", "ruta": str(a), "gb": 1, "definitivo": False}]},
            {"dias": 3, "fecha": str(HOY + timedelta(days=3)), "gb": 1, "archivos": [
                {"nombre": "c.txt", "ruta": str(c), "gb": 1, "definitivo": False}]},
        ],
    }


def test_lo_que_ya_no_esta_en_su_sitio_desaparece_de_la_lista(api, archivo, crear):
    a, b = crear("a.pdf"), crear("b.pdf")
    archivo.write_text(json.dumps(resumen(elemento(a), elemento(b))))
    a.unlink()

    assert [x["nombre"] for x in pedir(api)["nexus"]["grupos"][0]["archivos"]] == ["b.pdf"]


def test_un_resumen_roto_no_afecta_al_resto_y_se_anota_una_vez(api, archivo, caplog):
    archivo.write_text("{ roto")
    with caplog.at_level(logging.ERROR):
        for _ in range(2):
            estado = pedir(api)
            assert estado["libre"] == 25 and "nexus" not in estado
    assert len(caplog.records) == 1
    assert "Nexus" in caplog.text


# --- Abrir ---

def test_muestra_la_carpeta_y_nunca_abre_el_archivo(api, archivo, crear, tmp_path):
    ruta = crear("instalar.exe")
    registro = tmp_path / "nexus.log"
    archivo.write_text(json.dumps(resumen(elemento(ruta), logPath=str(registro))))

    assert "lista" in api.mostrar(str(ruta))  # Todavía no se ha mostrado nada
    pedir(api)
    assert api.mostrar(str(ruta)) is None
    assert api.mostrar(str(registro)) is None
    assert "lista" in api.mostrar(str(ruta.parent))
    assert api.abiertas == [str(ruta.parent), str(tmp_path)]


def test_no_abre_un_archivo_que_se_hace_pasar_por_carpeta(api, archivo, crear):
    programa = crear("programa.exe")
    archivo.write_text(json.dumps(resumen(logPath=str(programa / "nexus.log"))))
    pedir(api)

    assert "ya no existe" in api.mostrar(str(programa / "nexus.log"))
    assert api.abiertas == []
