"""Lo que la página puede pedir a Python."""
import logging
import math
import os
import sqlite3
from datetime import date, datetime, timedelta, timezone

import webview

from headroom import calculos
from headroom.calculos import a_gb
from headroom.servicios.disco import leer_espacio
from headroom.servicios.nexus import ErrorNexus

logger = logging.getLogger("headroom.api")

ENTRE_LECTURAS = timedelta(hours=1)
PAPELERA = "$recycle.bin"  # Su carpeta en disco enseña archivos con nombres internos


class Api:
    # pywebview publica los atributos sin guion bajo: los internos lo llevan.
    def __init__(self, config, historial, leer=leer_espacio, abrir=os.startfile, leer_nexus=lambda: None):
        self._config = config
        self._historial = historial
        self._leer = leer
        self._abrir = abrir
        self._leer_nexus = leer_nexus
        self._rutas = set()
        self._rutas_nexus = set()
        self._fallos = set()

    def estado(self):
        """Todo lo que se dibuja, en GB, o None si no se pudo leer el disco."""
        try:
            espacio = self._leer(self._config.unidad)
        except OSError as error:
            self._anotar_fallo("leer el espacio", error)
            return None
        self._fallos.discard("leer el espacio")

        estado = {"unidad": self._config.unidad, "total": a_gb(espacio.total), "libre": a_gb(espacio.libre)}
        estado |= self._nexus()
        # Sin historial, el espacio libre se sigue mostrando
        try:
            ahora = datetime.now(timezone.utc)
            self._historial.guardar_lectura(self._config.unidad, espacio, ahora, ENTRE_LECTURAS)
            estado |= self._tendencia(espacio, ahora) | self._carpetas(espacio, ahora)
        except sqlite3.Error as error:
            self._anotar_fallo("usar el historial", error)
            return estado | {"aviso": "No se pudo leer el historial. El detalle está en widget.log."}
        self._fallos.discard("usar el historial")
        return estado

    def _tendencia(self, espacio, ahora):
        desde = ahora - timedelta(days=calculos.DIAS_TENDENCIA)
        dias = calculos.dias_para_llenarse(self._historial.lecturas(self._config.unidad, desde), espacio.libre)
        if dias is None:
            return {}
        # JSON no tiene infinito
        return {"estable": True} if math.isinf(dias) else {"dias": math.floor(dias)}

    def _carpetas(self, espacio, ahora):
        unidad, grupos = self._config.unidad, self._config.grupos
        fechas = self._historial.fechas_escaneos(unidad)
        if not fechas:
            return {"aviso": "Falta el primer escaneo. Se hará al iniciar sesión o desbloquear el equipo."}

        actuales = calculos.agrupar(self._historial.leer_escaneo(unidad, fechas[-1]).carpetas, grupos)
        anterior = calculos.fecha_para_comparar(fechas)
        anteriores = anterior and calculos.agrupar(self._historial.leer_escaneo(unidad, anterior).carpetas, grupos)
        elegidas = calculos.elegir(actuales, anteriores)
        crece = calculos.la_que_mas_crece(elegidas)
        self._rutas = {ruta for carpeta in elegidas for ruta, _ in carpeta.rutas}
        otros = espacio.total - espacio.libre - sum(carpeta.asignado for carpeta in elegidas)
        return {
            "carpetas": [{
                "nombre": carpeta.nombre,
                "gb": a_gb(carpeta.asignado),
                "cambio": None if carpeta.cambio is None else a_gb(carpeta.cambio),
                "crece": carpeta is crece,
                "rutas": [{"ruta": ruta, "gb": a_gb(propio)} for ruta, propio in carpeta.rutas],
            } for carpeta in elegidas],
            # El espacio es de ahora y las carpetas del escaneo: tras borrar mucho, la resta puede ser negativa
            "otros": a_gb(max(otros, 0)),
            "escaneo": fechas[-1].isoformat(),
            "atrasado": ahora - fechas[-1] > calculos.ATRASO,
            "comparado": anterior and round((fechas[-1] - anterior) / timedelta(days=1)),
        }

    def _nexus(self):
        try:
            nexus = self._leer_nexus()
        except ErrorNexus as error:
            self._anotar_fallo("leer el resumen de Nexus", error)
            return {}
        self._fallos.discard("leer el resumen de Nexus")
        if nexus is None:
            return {}

        # El resumen es de la última ejecución: lo que se haya rescatado desde entonces ya no se va
        quedan = [elemento for elemento in nexus.por_irse if os.path.lexists(elemento.ruta)]
        self._rutas_nexus = {nexus.registro, *(elemento.ruta for elemento in quedan)}
        hoy = date.today()
        return {"nexus": {
            "terminado": nexus.terminado.isoformat(),
            "movidos": nexus.movidos,
            "errores": nexus.errores,
            "registro": nexus.registro,
            "grupos": [{
                "dias": dias,
                "fecha": (hoy + timedelta(days=dias)).isoformat(),
                "gb": a_gb(sum(elemento.tamano or 0 for elemento in elementos)),
                "archivos": [{
                    "nombre": elemento.nombre,
                    "ruta": elemento.ruta,
                    "gb": None if elemento.tamano is None else a_gb(elemento.tamano),
                    "definitivo": elemento.definitivo,
                } for elemento in elementos],
            } for dias, elementos in calculos.agrupar_por_dias(quedan, hoy)],
        }}

    def mostrar(self, ruta):
        """Abre la carpeta donde está un archivo de Nexus, nunca el archivo. Devuelve el motivo si no se pudo."""
        if ruta not in self._rutas_nexus:
            return "Ese archivo ya no está en la lista."
        carpeta = os.path.dirname(ruta)
        # La ruta viene de otro programa: si no fuera una carpeta, abrirla podría ejecutarla
        if not os.path.isdir(carpeta):
            return "La carpeta ya no existe."
        return self._abrir_carpeta(carpeta)

    def abrir(self, ruta):
        """Abre la carpeta en el Explorador. Devuelve el motivo si no se pudo."""
        # Abrir un archivo lo ejecutaría: solo valen las carpetas que se están mostrando
        if ruta not in self._rutas:
            return "Esa carpeta ya no está en la lista."
        return self._abrir_carpeta("shell:RecycleBinFolder" if ruta.casefold().endswith("\\" + PAPELERA) else ruta)

    def _abrir_carpeta(self, ruta):
        try:
            self._abrir(ruta)
        except FileNotFoundError:
            return "La carpeta ya no existe."
        except OSError as error:
            logger.error("No se pudo abrir %s: %s", ruta, error)
            return "Windows no pudo abrir la carpeta."
        return None

    def _anotar_fallo(self, accion, error):
        # Se intenta cada minuto: solo se anota el primer fallo seguido
        if accion not in self._fallos:
            logger.error("No se pudo %s: %s", accion, error)
        self._fallos.add(accion)

    def cerrar(self):
        webview.windows[0].destroy()
