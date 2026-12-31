"""La ventana sin bordes pegada al escritorio de Windows."""
import ctypes
import json
import threading
from ctypes import wintypes
from pathlib import Path

import webview

PAGINA = Path(__file__).parent / "web" / "index.html"
TITULO = "Headroom"
ANCHO, ALTO, MARGEN = 360, 430, 24

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.FindWindowW.restype = wintypes.HWND
u32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
u32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
u32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
u32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
u32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
u32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
u32.MonitorFromRect.restype = wintypes.HMONITOR
u32.MonitorFromRect.argtypes = [ctypes.POINTER(wintypes.RECT), wintypes.DWORD]
u32.GetDpiForWindow.argtypes = [wintypes.HWND]
dwm = ctypes.WinDLL("dwmapi")
dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

AL_CAMBIAR_VENTANA = ctypes.WINFUNCTYPE(
    None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG, wintypes.DWORD, wintypes.DWORD
)
u32.SetWinEventHook.restype = wintypes.HANDLE
u32.SetWinEventHook.argtypes = [
    wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, AL_CAMBIAR_VENTANA, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD
]

GWL_EXSTYLE, GWLP_HWNDPARENT = -20, -8
WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = 0x80, 0x40000, 0x08000000
HWND_BOTTOM = 1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_FRAMECHANGED = 0x1, 0x2, 0x10, 0x20
EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_MINIMIZEEND = 0x3, 0x17


def posicion_inicial(archivo, ancho, alto, margen):
    """La última posición si sigue dentro de una pantalla; si no, abajo a la derecha."""
    try:
        x, y = json.loads(archivo.read_text())
        if u32.MonitorFromRect(ctypes.byref(wintypes.RECT(x, y, x + ancho, y + alto)), 0):
            return x, y
    except (OSError, ValueError, TypeError):
        pass
    util = wintypes.RECT()
    u32.SystemParametersInfoW(0x30, 0, ctypes.byref(util), 0)  # SPI_GETWORKAREA
    return util.right - ancho - margen, util.bottom - alto - margen


def pegar_al_escritorio(hwnd, archivo_posicion):
    # El escritorio como dueño: queda detrás de las ventanas y Win+D no lo oculta.
    u32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, u32.FindWindowW("Progman", None))
    estilo = u32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
    estilo = (estilo | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW
    u32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, estilo)
    redondeado = ctypes.c_int(2)
    dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(redondeado), 4)
    # pywebview descuenta el marco aunque no lo haya, así que el tamaño se fija aquí.
    ancho, alto, margen = (v * u32.GetDpiForWindow(hwnd) // 96 for v in (ANCHO, ALTO, MARGEN))
    x, y = posicion_inicial(archivo_posicion, ancho, alto, margen)
    u32.SetWindowPos(hwnd, HWND_BOTTOM, x, y, ancho, alto, SWP_NOACTIVATE | SWP_FRAMECHANGED)


def mantener_al_fondo(hwnd):
    """Al volver de Win+D, Windows deja el widget encima de otras ventanas: se baja otra vez."""
    @AL_CAMBIAR_VENTANA
    def bajar(*_):
        u32.SetWindowPos(hwnd, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)

    for evento in (EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_MINIMIZEEND):
        u32.SetWinEventHook(evento, evento, None, bajar, 0, 0, 0)
    mensaje = wintypes.MSG()
    while u32.GetMessageW(ctypes.byref(mensaje), None, 0, 0) > 0:
        pass


def abrir(api, archivo_posicion):
    """Abre el widget y no vuelve hasta que se cierra."""
    ventana = webview.create_window(
        TITULO, str(PAGINA), js_api=api, width=ANCHO, height=ALTO,
        frameless=True, easy_drag=True, resizable=False, focus=False, background_color="#0d1a1c",
    )

    def al_mostrar():
        hwnd = ventana.native.Handle.ToInt64()
        pegar_al_escritorio(hwnd, archivo_posicion)
        threading.Thread(target=mantener_al_fondo, args=(hwnd,), daemon=True).start()

    # Al soltarlo y no al cerrar: Windows puede apagarse sin avisar, y si falta un monitor
    # el widget sale en otro sitio sin que se pierda el elegido.
    def guardar_posicion():
        r = wintypes.RECT()
        if u32.GetWindowRect(ventana.native.Handle.ToInt64(), ctypes.byref(r)):
            archivo_posicion.write_text(json.dumps([r.left, r.top]))

    ventana.events.shown += al_mostrar
    ventana.expose(guardar_posicion)
    webview.start()
