"""Evita que el widget se abra dos veces."""
import ctypes
from ctypes import wintypes
from pathlib import Path

ERROR_ALREADY_EXISTS = 183

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateMutexW.restype = wintypes.HANDLE
k32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]


def es_la_primera(carpeta_datos: Path) -> bool:
    """Windows libera la marca al terminar el proceso, aunque se cierre por un error."""
    # El nombre no admite más barras invertidas que la de "Local"
    nombre = "Local\\Headroom " + str(carpeta_datos).casefold().replace("\\", "/")
    # La marca no se cierra a propósito: tiene que durar lo mismo que el proceso
    return bool(k32.CreateMutexW(None, False, nombre)) and ctypes.get_last_error() != ERROR_ALREADY_EXISTS
