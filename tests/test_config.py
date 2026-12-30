import json
from pathlib import PureWindowsPath

import pytest

from headroom.config import Config, ConfigInvalida, cargar


@pytest.fixture
def leer(tmp_path):
    def leer(datos, encoding="utf-8"):
        archivo = tmp_path / "config.json"
        archivo.write_text(datos if isinstance(datos, str) else json.dumps(datos), encoding=encoding)
        return cargar(archivo)
    return leer


def grupo(*rutas, nombre="Proyectos"):
    return {"nombre": nombre, "rutas": list(rutas)}


def test_sin_archivo_valen_los_valores_por_defecto(tmp_path):
    assert cargar(tmp_path / "no-existe.json") == Config("C:", ())


def test_lee_unidad_y_grupos(leer):
    config = leer({"unidad": "d:", "grupos": [grupo(r"D:\Trabajo", r"D:\Users\ana\Proyectos")]})

    assert config.unidad == "D:"
    assert config.grupos[0].nombre == "Proyectos"
    assert config.grupos[0].rutas == (PureWindowsPath(r"D:\Trabajo"), PureWindowsPath(r"D:\Users\ana\Proyectos"))


def test_acepta_la_marca_del_bloc_de_notas(leer):
    assert leer({"unidad": "D:"}, encoding="utf-8-sig").unidad == "D:"


def test_acepta_cinco_niveles(leer):
    assert leer({"grupos": [grupo(r"C:\1\2\3\4\5")]}).grupos


@pytest.mark.parametrize("datos, mensaje", [
    ("{ no es json", "No se pudo leer"),
    ([], "objeto"),
    ({"grupo": []}, "desconocidas: grupo"),
    ({"unidad": "C"}, "unidad"),
    ({"unidad": None}, "unidad"),
    ({"grupos": {}}, "lista"),
    ({"grupos": [{"rutas": [r"C:\a"]}]}, "nombre"),
    ({"grupos": [grupo()]}, "rutas"),
    ({"grupos": [{"nombre": "A", "rutas": r"C:\a"}]}, "rutas"),
    ({"grupos": [grupo("Documentos")]}, "completa"),
    ({"grupos": [grupo(r"D:\a")]}, "estar en C:"),
    ({"grupos": [grupo(r"C:\a\..\b")]}, "completa"),
    ({"grupos": [grupo("C:\\")]}, "niveles"),
    ({"grupos": [grupo(r"C:\1\2\3\4\5\6")]}, "tiene 6"),
    ({"grupos": [grupo(r"C:\a"), grupo(r"C:\b", nombre="PROYECTOS")]}, "repetido"),
    ({"grupos": [grupo(r"C:\a"), grupo(r"c:\A", nombre="Otro")]}, "repetido"),
])
def test_rechaza_una_configuracion_incorrecta(leer, datos, mensaje):
    with pytest.raises(ConfigInvalida, match=mensaje) as error:
        leer(datos)
    assert "config.json" in str(error.value)
