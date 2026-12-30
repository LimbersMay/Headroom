"""Cálculos sin disco ni ventana: reciben datos y devuelven datos."""


def a_gb(tamano: int) -> float:
    """De bytes a GB como los cuenta el Explorador de Windows (1 GB = 1024³ bytes)."""
    return tamano / 1024**3


MINIMO_GUARDADO = 50 * 1024**2


def resumir(carpetas: dict[str, int], rutas_fijas: list[str]) -> tuple[dict[str, int], list[str]]:
    """Las carpetas que merece la pena guardar, y las rutas fijas que no aparecen.

    Una ruta fija se guarda aunque sea pequeña: si no, un grupo parecería haber desaparecido.
    """
    fijas = {ruta.casefold(): ruta for ruta in rutas_fijas}
    resumen = {}
    for ruta, asignado in carpetas.items():
        es_fija = fijas.pop(ruta.casefold(), None) is not None
        if es_fija or asignado >= MINIMO_GUARDADO:
            resumen[ruta] = asignado
    return resumen, list(fijas.values())
