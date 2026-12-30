"""Lee y valida la configuración. Sin archivo, valen los valores por defecto."""
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

CARPETA_DATOS = Path(os.environ["LOCALAPPDATA"]) / "Headroom"
NIVELES_MAXIMOS = 5  # Los que guarda el historial


class ConfigInvalida(Exception):
    pass


@dataclass(frozen=True)
class Grupo:
    nombre: str
    rutas: tuple[PureWindowsPath, ...]


@dataclass(frozen=True)
class Config:
    unidad: str = "C:"
    grupos: tuple[Grupo, ...] = ()


def cargar(archivo: Path) -> Config:
    try:
        # utf-8-sig: el Bloc de notas puede añadir una marca al principio
        datos = json.loads(archivo.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as error:
        raise ConfigInvalida(f"No se pudo leer {archivo}: {error}") from error

    try:
        return _validar(datos)
    except ConfigInvalida as error:
        raise ConfigInvalida(f"{archivo}: {error}") from error


def _validar(datos) -> Config:
    _comprobar_claves(datos, {"unidad", "grupos"}, "la configuración")

    unidad = datos.get("unidad", Config.unidad)
    if not isinstance(unidad, str) or not re.fullmatch(r"[A-Za-z]:", unidad):
        raise ConfigInvalida(f'"unidad" debe ser una letra y dos puntos, como "C:", no {unidad!r}')
    unidad = unidad.upper()

    grupos = datos.get("grupos", [])
    if not isinstance(grupos, list):
        raise ConfigInvalida('"grupos" debe ser una lista')
    grupos = tuple(_validar_grupo(grupo, unidad) for grupo in grupos)

    # PureWindowsPath compara sin distinguir mayúsculas, igual que Windows
    _sin_repetir([grupo.nombre.casefold() for grupo in grupos], "El nombre de grupo")
    _sin_repetir([ruta for grupo in grupos for ruta in grupo.rutas], "La ruta")
    return Config(unidad, grupos)


def _validar_grupo(datos, unidad) -> Grupo:
    _comprobar_claves(datos, {"nombre", "rutas"}, "un grupo")

    nombre, rutas = datos.get("nombre"), datos.get("rutas")
    if not isinstance(nombre, str) or not nombre.strip():
        raise ConfigInvalida('cada grupo necesita un "nombre"')
    if not isinstance(rutas, list) or not rutas or not all(isinstance(ruta, str) for ruta in rutas):
        raise ConfigInvalida(f'el grupo "{nombre}" necesita una lista de "rutas"')
    return Grupo(nombre.strip(), tuple(_validar_ruta(ruta, unidad) for ruta in rutas))


def _validar_ruta(texto, unidad) -> PureWindowsPath:
    ruta = PureWindowsPath(texto)
    if not ruta.is_absolute() or ruta.drive.upper() != unidad or ".." in ruta.parts:
        raise ConfigInvalida(f'la ruta "{texto}" debe ser completa y estar en {unidad}')

    niveles = len(ruta.parts) - 1
    if not 1 <= niveles <= NIVELES_MAXIMOS:
        raise ConfigInvalida(f'la ruta "{texto}" debe tener entre 1 y {NIVELES_MAXIMOS} niveles, y tiene {niveles}')
    return ruta


def _comprobar_claves(datos, validas, donde):
    if not isinstance(datos, dict):
        raise ConfigInvalida(f"{donde} debe ser un objeto entre llaves")
    # Una clave mal escrita se ignoraría sin avisar
    desconocidas = sorted(set(datos) - validas)
    if desconocidas:
        raise ConfigInvalida(f"{donde} tiene claves desconocidas: {', '.join(desconocidas)}")


def _sin_repetir(valores, que):
    vistos = set()
    for valor in valores:
        if valor in vistos:
            raise ConfigInvalida(f'{que} "{valor}" está repetido')
        vistos.add(valor)
