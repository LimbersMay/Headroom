"""Cálculos sin disco ni ventana: reciben datos y devuelven datos."""
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from itertools import combinations
from statistics import median

MINIMO_GUARDADO = 50 * 1024**2
MOSTRADAS = 5  # Las que caben en el diseño «Mosaico»
DIAS_TENDENCIA = 14
DIAS_MINIMOS = 7
ATRASO = timedelta(days=2)

# Los nombres reales en disco no son los que enseña el Explorador
NOMBRES = {
    "$recycle.bin": "Papelera", "program files": "Programas", "program files (x86)": "Programas (x86)",
    "downloads": "Descargas", "desktop": "Escritorio", "pictures": "Imágenes", "music": "Música",
}


@dataclass(frozen=True)
class Carpeta:
    nombre: str
    asignado: int
    cambio: int | None = None
    rutas: tuple[tuple[str, int], ...] = ()  # Las que suma, de mayor a menor, con lo que aporta cada una


def a_gb(tamano: int) -> float:
    """De bytes a GB como los cuenta el Explorador de Windows (1 GB = 1024³ bytes)."""
    return tamano / 1024**3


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


def agrupar(carpetas: dict[str, int], grupos) -> dict[tuple, Carpeta]:
    """Las carpetas que compiten por un lugar, con una clave que las identifica entre escaneos."""
    tamanos = {ruta.casefold(): asignado for ruta, asignado in carpetas.items()}
    originales = {ruta.casefold(): ruta for ruta in carpetas}
    de_grupo = {str(ruta).casefold(): grupo.nombre for grupo in grupos for ruta in grupo.rutas}

    # Cada ruta que compite, con la clave y el nombre bajo los que suma
    duenas = {ruta: (("grupo", nombre.casefold()), nombre) for ruta, nombre in de_grupo.items() if ruta in tamanos}
    for original in carpetas:
        ruta = original.casefold()
        relativa = _relativa(original.split("\\"))
        if relativa and not any(superior in de_grupo for superior in (ruta, *_superiores(ruta))):
            nombre = relativa[-1]
            duenas[ruta] = (("carpeta", *(parte.casefold() for parte in relativa)),
                            NOMBRES.get(nombre.casefold(), nombre))

    # Si una está dentro de otra, su tamaño cuenta solo en la de dentro
    propios = {ruta: tamanos[ruta] for ruta in duenas}
    for ruta in duenas:
        superior = next((s for s in _superiores(ruta) if s in duenas), None)
        if superior:
            propios[superior] -= tamanos[ruta]

    juntas = {}
    for ruta, (clave, nombre) in duenas.items():
        juntas.setdefault(clave, (nombre, []))[1].append((originales[ruta], propios[ruta]))
    return {
        clave: Carpeta(nombre, sum(propio for _, propio in rutas),
                       rutas=tuple(sorted(rutas, key=lambda ruta: ruta[1], reverse=True)))
        for clave, (nombre, rutas) in juntas.items()
    }


def _relativa(partes):
    """Lo que identifica a una carpeta que compite, sin el perfil; None si no compite.

    Así, Descargas de dos perfiles tiene la misma identidad y se suma en una.
    """
    match [parte.casefold() for parte in partes[1:]]:
        case ["users"] | ["users", _] | ["users", _, "documents"]:
            return None  # Contenedores: compite lo que tienen dentro
        case [_]:
            return ["", partes[1]]
        case ["users", _, _]:
            return ["perfil", partes[3]]
        case ["users", _, "documents", _]:
            return ["documentos", partes[4]]
    return None


def _superiores(ruta):
    while "\\" in ruta:
        ruta = ruta.rpartition("\\")[0]
        yield ruta


def elegir(actuales: dict[tuple, Carpeta], anteriores: dict[tuple, Carpeta] | None) -> list[Carpeta]:
    """Las mayores, de más a menos. La que más crece entra siempre, aunque sea en el último lugar."""
    todas = []
    for clave, carpeta in actuales.items():
        cambio = None
        if anteriores is not None:
            # Si no estaba, ocupaba menos de lo que se guarda: contarla desde cero apenas cambia el resultado
            cambio = carpeta.asignado - (anteriores[clave].asignado if clave in anteriores else 0)
        todas.append(replace(carpeta, cambio=cambio))
    todas.sort(key=lambda carpeta: carpeta.asignado, reverse=True)

    elegidas = todas[:MOSTRADAS]
    crece = la_que_mas_crece(todas)
    if crece and crece not in elegidas:
        elegidas[-1] = crece
    return elegidas


def la_que_mas_crece(carpetas: list[Carpeta]) -> Carpeta | None:
    crecen = [carpeta for carpeta in carpetas if carpeta.cambio and carpeta.cambio >= MINIMO_GUARDADO]
    return max(crecen, key=lambda carpeta: carpeta.cambio, default=None)


def fecha_para_comparar(fechas: list[datetime]) -> datetime | None:
    """El escaneo más cercano a 7 días antes del último, si hay alguno entre 5 y 10."""
    semana = timedelta(days=7)
    validas = [fecha for fecha in fechas if timedelta(days=5) <= fechas[-1] - fecha <= timedelta(days=10)]
    return min(validas, key=lambda fecha: abs(fechas[-1] - fecha - semana), default=None)


def agrupar_por_dias(por_irse, hoy: date) -> list[tuple[int, list]]:
    """Lo que se va, por los días que faltan. Lo atrasado se irá en la próxima ejecución, igual que lo de hoy.

    En cada grupo va primero lo que se borra sin papelera, para que no se pierda entre muchos, y luego lo más grande.
    """
    grupos = {}
    for elemento in por_irse:
        grupos.setdefault(max((elemento.fecha - hoy).days, 0), []).append(elemento)
    for elementos in grupos.values():
        elementos.sort(key=lambda elemento: (not elemento.definitivo, -(elemento.tamano or 0)))
    return sorted(grupos.items())


def dias_para_llenarse(lecturas: list[tuple[datetime, int]], libre: int) -> float | None:
    """Días al ritmo actual; infinito si el espacio no baja y None si faltan días de lecturas."""
    por_dia = {}
    for fecha, valor in lecturas:
        por_dia.setdefault(fecha.astimezone().date().toordinal(), []).append(valor)
    if len(por_dia) < DIAS_MINIMOS:
        return None

    puntos = [(dia, median(valores)) for dia, valores in por_dia.items()]
    # Theil-Sen: una limpieza puntual cambia pocas pendientes, y la mediana la ignora
    pendiente = median((y2 - y1) / (x2 - x1) for (x1, y1), (x2, y2) in combinations(puntos, 2))
    return libre / -pendiente if pendiente < 0 else float("inf")
