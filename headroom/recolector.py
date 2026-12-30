"""Un escaneo: pedirlo, resumirlo y guardarlo."""
import logging
from dataclasses import replace
from datetime import datetime, timezone

from headroom.calculos import a_gb, resumir
from headroom.servicios.disco import leer_espacio

logger = logging.getLogger("headroom.recolector")


def hay_escaneo_de_hoy(unidad, historial) -> bool:
    ultimo = historial.ultimo_escaneo(unidad)
    # El día es el del usuario, no el de UTC
    return ultimo is not None and ultimo.astimezone().date() == datetime.now().date()


def recolectar(config, escaner, historial, leer=leer_espacio):
    escaneo = escaner.escanear(config.unidad)

    rutas = [str(ruta) for grupo in config.grupos for ruta in grupo.rutas]
    carpetas, ausentes = resumir(escaneo.carpetas, rutas)
    for ruta in ausentes:
        logger.warning("La carpeta %s está en la configuración, pero no en el disco", ruta)

    historial.guardar_escaneo(replace(escaneo, carpetas=carpetas))
    historial.guardar_lectura(config.unidad, leer(config.unidad), datetime.now(timezone.utc))
    logger.info("Escaneo de %s guardado: %.1f GB, %d carpetas", escaneo.unidad, a_gb(escaneo.asignado), len(carpetas))
