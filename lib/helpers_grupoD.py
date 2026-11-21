"""Ayudantes del grupo D (API, seguridad, MTK). Solo interfaz web / peticiones HTTP como las hace el navegador."""
import json
import re
import time
from playwright.sync_api import Page
from . import config as C

AJAX = {"X-Requested-With": "XMLHttpRequest"}


def sufijo() -> str:
    return time.strftime("%H%M%S")


def token_csrf(page: Page) -> str:
    return page.locator('meta[name="csrf-token"]').get_attribute("content")


def cabeceras_sesion(page: Page) -> dict:
    return {**AJAX, "X-CSRF-TOKEN": token_csrf(page)}


def api_get(page: Page, ruta: str, **kw):
    return page.context.request.get(C.URL + ruta, headers=cabeceras_sesion(page), **kw)


def api_post(page: Page, ruta: str, form: dict, **kw):
    return page.context.request.post(C.URL + ruta.rstrip("/"), headers=cabeceras_sesion(page), form=form, **kw)


def listar_etiquetas(page: Page, buscar: str = "") -> dict:
    ruta = "/SistemaWeb/EmailMarketing/EtiquetasV2/?draw=1&start=0&length=100"
    if buscar:
        # DataTables exige la definicion de columnas junto con el termino de busqueda
        ruta += ("&search%5Bvalue%5D=" + buscar + "&columns%5B0%5D%5Bdata%5D=id&columns%5B0%5D%5Bsearchable%5D=true"
                 "&columns%5B1%5D%5Bdata%5D=nombre&columns%5B1%5D%5Bsearchable%5D=true")
    r = api_get(page, ruta)
    assert r.status == 200, f"listado etiquetas HTTP {r.status}"
    return r.json()


def eliminar_etiqueta(page: Page, id_):
    api_post(page, "/SistemaWeb/EmailMarketing/Etiquetas/Eliminar/", {"idE": str(id_)})


def eliminar_etiquetas_por_nombre(page: Page, nombre_exacto_o_prefijo: str):
    for fila in listar_etiquetas(page, nombre_exacto_o_prefijo)["data"]:
        if fila["nombre"].startswith(nombre_exacto_o_prefijo):
            eliminar_etiqueta(page, fila["id"])


def tabla_filas_texto(page: Page, selector="table tbody tr") -> list[str]:
    return [t.strip() for t in page.locator(selector).all_inner_texts()]


# ---------------------------------------------------------------- MTK y Ventas
RUTA_MTK = "/SistemaWeb/InteligenciaArtificial/MarketingYVentas/"
RUTA_MTK_GENERAR = "/SistemaWeb/InteligenciaArtificial/MarketingYVentas/Generar"


def elegir_tipo_habilitado(page: Page) -> str:
    """Elige con clics reales el primer 'Tipo de elemento' que despliega campos (tipo incluido en el plan)."""
    n = page.locator("#segmento option").count()
    for i in range(n):
        page.locator("button[data-id='segmento']").click()
        item = page.locator(".bootstrap-select.open .dropdown-menu.inner li:not(.hidden) a").nth(i)
        texto = item.inner_text().strip()
        item.click()
        page.wait_for_timeout(1500)
        if page.locator("#camposDelSegmento").locator("input, textarea, select").count() > 0                 and page.locator("#btnAgregarV2").is_enabled():
            return texto
    raise AssertionError("Ningun tipo de elemento del plan despliega campos en el formulario")


def llenar_campos_obligatorios(page: Page, texto: str = "TST texto de prueba"):
    for campo in page.locator("#camposDelSegmento [required]").all():
        if campo.is_disabled():          # campo condicional (data-depende-de): no es obligatorio mientras su opción no esté activa
            continue
        tag =campo.evaluate("e => e.tagName.toLowerCase() + ':' + (e.type || '')")
        if tag.startswith("select"):
            campo.evaluate("e => { e.selectedIndex = Math.max(1, e.selectedIndex); $(e).selectpicker && $(e).selectpicker('refresh'); }")
        elif tag.endswith("checkbox"):
            campo.check(force=True)
        elif tag.endswith("hidden"):
            continue
        else:
            campo.fill(texto)
