"""Ayudantes de la ronda 2 (CP-015, CP-136, CP-139, CP-140): reporte de efectividad y alta/baja de prospectos TST."""
import re
from playwright.sync_api import Page, expect
from . import config as C
from .helpers_grupoC import (RUTA_PROSPECTOS, UA_ESCRITORIO, asegurar_producto, asegurar_referencia, buscar_en_listado,  # noqa: F401
                             buscar_y_filas, crear_prospecto, eliminar_prospecto, listado)

RUTA_EFECTIVIDAD = "/SistemaWeb/GestionClientes/Reporte/GestionClientes/Efectividad"
SERV, REF = "TST Servicio 001", "TST Referencia 001"


def preparar_prerrequisitos(page: Page):
    """Servicio y referencia de prueba (precondición común de los casos que crean prospectos)."""
    asegurar_producto(page, SERV)
    asegurar_referencia(page, REF)


def filtrar_efectividad(page: Page) -> dict:
    """Reportes > Efectividad: fecha 'Hoy', primer vendedor real, 'Filtrar'. Devuelve el desglose (Asignados, Pendientes, …)."""
    page.goto(C.URL + RUTA_EFECTIVIDAD)
    page.wait_for_load_state("load")
    page.wait_for_timeout(2000)
    page.locator("#FiltroFechas").click()
    page.locator(".daterangepicker:visible li").filter(has_text=re.compile(r"^\s*Hoy\s*$")).first.click()
    page.locator("#slVendedores").select_option(index=1)
    page.get_by_role("button", name="Filtrar").click()
    page.wait_for_timeout(2500)
    return leer_desglose(page)


def leer_desglose(page: Page) -> dict:
    txt = page.locator("body").inner_text()
    out = {}
    for clave in ("Asignados", "Vendidos", "Cotizados", "Pendientes", "Rechazados"):
        m = re.search(clave + r"\s+(\d+)", txt)
        out[clave] = int(m.group(1)) if m else None
    return out


def filas_tabla_reporte(page: Page, texto: str):
    return page.locator("#tblReportes tbody tr").filter(has_text=texto)


def eliminar_resultados_busqueda(page: Page, termino: str, tope: int = 5) -> int:
    """Elimina todos los prospectos que devuelve la búsqueda `termino` (solo datos TST creados por la prueba).
    Se usa cuando el nombre guardado se renderiza mal (p. ej. XSS) y ya no se puede localizar por su texto visible."""
    n = 0
    for _ in range(tope):
        listado(page, RUTA_PROSPECTOS)
        buscar_en_listado(page, termino)
        page.wait_for_timeout(1500)
        filas = page.locator("table tbody tr:not(:has(td.dataTables_empty))")
        if filas.count() == 0:
            break
        filas.first.locator("a[data-original-title='Eliminar']").click()
        dlg = page.locator(".bootstrap-dialog:visible")
        expect(dlg).to_contain_text("Eliminar registro")
        dlg.get_by_role("button", name="Eliminar").last.click()
        page.wait_for_timeout(2000)
        n += 1
    return n


def limpiar_busqueda(page: Page):
    """Botón 'Limpiar' (escoba) junto al cuadro de búsqueda del listado."""
    caja = page.get_by_placeholder("Buscar...").first
    caja.locator("xpath=following-sibling::div[contains(@class,'input-group-btn')]//button[2]").click()
    page.wait_for_timeout(1500)
