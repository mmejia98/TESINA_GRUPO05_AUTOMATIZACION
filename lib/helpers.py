"""Utilidades compartidas: evidencia secuencial, inicio de sesion, notificaciones PNotify."""
import re
from pathlib import Path

from playwright.sync_api import Page, expect

from . import config as C


class Evidencia:
    """Captura numerada por caso: evidencias/cicloN/CP-xxx/01_descripcion.jpg (JPEG q60 para que el Word pese poco)"""

    def __init__(self, page: Page, cp: str):
        self.page, self.cp, self.n = page, cp, 0
        self.carpeta: Path = C.EVIDENCIAS / cp
        self.carpeta.mkdir(parents=True, exist_ok=True)
        for viejo in list(self.carpeta.glob("*.png")) + list(self.carpeta.glob("*.jpg")):  # cada corrida reemplaza la anterior
            viejo.unlink()

    def paso(self, descripcion: str, final: bool = False):
        self.n += 1
        limpio = re.sub(r"[^a-zA-Z0-9]+", "-", descripcion).strip("-").lower()[:50]
        self.page.screenshot(path=str(self.carpeta / f"{self.n:02d}_{limpio}.jpg"), type="jpeg", quality=60)


def login(page: Page, usuario: str, clave: str, esperar_interna: bool = True):
    """Inicia sesion por la pantalla /Acceso exactamente como lo hace una persona."""
    page.goto(f"{C.URL}/Acceso")
    page.get_by_placeholder("Nombre de usuario Ó Correo electrónico").fill(usuario)
    page.get_by_placeholder("Contraseña").fill(clave)
    page.get_by_role("button", name=re.compile("INGRESAR", re.I)).click()
    if esperar_interna:
        page.wait_for_url(lambda u: "/Acceso" not in u, timeout=20000)
        page.wait_for_load_state("load")


def notificacion(page: Page, titulo: str | None = None):
    """Localiza una notificacion PNotify visible (clase .ui-pnotify)."""
    loc = page.locator(".ui-pnotify:visible")
    if titulo:
        loc = loc.filter(has_text=titulo)
    return loc.first


def abrir_menu_usuario(page: Page):
    """Pulsa la foto de perfil (esquina superior derecha) para desplegar Perfil / Cerrar Sesion.
    Cierra primero cualquier popover abierto (ej. popover de ayuda) que pueda interceptar el clic."""
    # Cerrar popovers webui-popover si están abiertos
    popover = page.locator(".webui-popover:visible")
    if popover.count() > 0:
        popover.first.locator(".close").click()
        page.wait_for_timeout(300)
    page.locator("a:has(+ .user-tools)").first.click()


def cerrar_sesion(page: Page):
    abrir_menu_usuario(page)
    page.locator(".user-tools a[href*='CerrarSesion']:visible, a[href*='CerrarSesion']:visible").first.click()


def nombre_usuario_actual(page: Page) -> str:
    """Obtiene el nombre completo del usuario actual desde la página de perfil."""
    from lib.helpers_grupoA import id_perfil
    pid = id_perfil(page)
    page.goto(f"{C.URL}/SistemaWeb/Perfil/{pid}")
    page.wait_for_load_state("load")
    page.wait_for_timeout(1500)
    # El nombre completo está en el campo nombre_completo
    nombre = page.locator("input[name=nombre_completo]").first.input_value()
    if not nombre:
        # Fallback: usar el nombre de usuario
        nombre = page.locator("input[name=username]").first.input_value()
    return nombre
