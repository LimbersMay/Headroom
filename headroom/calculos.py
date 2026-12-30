"""Cálculos sin disco ni ventana: reciben datos y devuelven datos."""


def a_gb(tamano: int) -> float:
    """De bytes a GB como los cuenta el Explorador de Windows (1 GB = 1024³ bytes)."""
    return tamano / 1024**3
