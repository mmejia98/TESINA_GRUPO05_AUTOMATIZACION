"""Script 12 - MTK y Ventas (M-05) y reporte de efectividad.
Casos: CP-142..CP-145 y CP-136. Nunca se pulsa 'Si, confirmo la generacion' (no consume saldo)."""
import re
import pytest
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import login
from lib.helpers_grupoD import RUTA_MTK, elegir_tipo_habilitado, llenar_campos_obligatorios


def test_CP_142_listado_titulo_botones_columnas(page, ev):
    login(page, *C.CUENTA_1)
    page.goto(C.URL + RUTA_MTK)
    page.wait_for_load_state("load")
    ev.paso("listado MTK y Ventas")
    expect(page.get_by_text("Elementos de Marketing y Ventas").first).to_be_visible()
    for tip in ("Configuraciones Generales", "Generar contenido", "Actualizar registros"):
        boton = page.locator(f"[data-original-title='{tip}']:visible").first
        expect(boton).to_be_visible()
        boton.hover()
        page.wait_for_timeout(300)
        expect(page.locator(".tooltip:visible").filter(has_text=tip).first).to_be_visible()
    ev.paso("tooltips de la cabecera")
    cab = [t.strip() for t in page.locator("#tblIAMktYVentas thead th").all_inner_texts()]
    assert cab == ["Nombre", "Tipo", "Contenido generado", "Fecha"], cab


def _abrir_generar(page):
    login(page, *C.CUENTA_1)
    page.goto(C.URL + RUTA_MTK)
    page.wait_for_load_state("load")
    page.locator("a.btn:has-text('Generar'), button:has-text('Generar')").filter(visible=True).first.click()
    page.wait_for_url(re.compile("Generar"), timeout=15000)
    page.wait_for_load_state("load")


def test_CP_143_nombre_vacio(page, ev):
    _abrir_generar(page)
    ev.paso("formulario Generar")
    elegir_tipo_habilitado(page)
    llenar_campos_obligatorios(page)
    page.locator("#btnAgregarV2").click()
    page.wait_for_timeout(1000)
    ev.paso("nombre vacio")
    expect(page.locator("label.error, #erridentificador").filter(has_text="Este campo es obligatorio").first).to_be_visible()
    assert page.locator(".modal.in:visible").count() == 0


def _saldo(page) -> str:
    dlg = page.locator(".modal.in:visible")
    expect(dlg).to_contain_text("Confirmas la Generación de Contenido")
    return re.search(r"Saldo de generaciones actual:\s*(\d+)", dlg.inner_text()).group(1)


def test_CP_144_cerrar_dialogo_no_consume(page, ev):
    login(page, *C.CUENTA_1)
    page.goto(C.URL + RUTA_MTK)
    page.wait_for_load_state("load")
    page.wait_for_timeout(1500)
    total_antes = page.locator("#tblIAMktYVentas_info").inner_text()
    page.locator("a.btn:has-text('Generar'), button:has-text('Generar')").filter(visible=True).first.click()
    page.wait_for_url(re.compile("Generar"), timeout=15000)
    page.wait_for_load_state("load")
    page.locator("input[name=identificador]").fill("TST-Contenido-001")
    elegir_tipo_habilitado(page)
    llenar_campos_obligatorios(page)
    ev.paso("formulario lleno")
    page.locator("#btnAgregarV2").click()
    s1 = _saldo(page)
    ev.paso(f"dialogo saldo {s1}")
    page.locator(".modal.in:visible .bootstrap-dialog-close-button, .modal.in:visible button.close, .modal.in:visible .close").first.click()
    expect(page.locator(".modal.in:visible")).to_have_count(0)
    page.locator("#btnAgregarV2").click()
    s2 = _saldo(page)
    ev.paso(f"dialogo saldo {s2} (segunda apertura)")
    page.locator(".modal.in:visible .bootstrap-dialog-close-button, .modal.in:visible button.close, .modal.in:visible .close").first.click()
    assert s1 == s2, f"El saldo cambio entre aperturas: {s1} -> {s2}"
    page.locator("#btnCancelar").click()
    page.wait_for_url(re.compile("MarketingYVentas/?$"), timeout=15000)
    page.wait_for_timeout(2000)
    ev.paso("listado tras regresar")
    assert page.locator("#tblIAMktYVentas_info").inner_text() == total_antes, "El listado cambio de total"


@pytest.mark.espera_5xx
def test_CP_145_url_sin_sesion(page, ev):
    r = page.context.request.get(C.URL + RUTA_MTK, max_redirects=0)
    page.goto(C.URL + RUTA_MTK)
    page.wait_for_load_state("load")
    ev.paso("URL sin sesion")
    assert "/Acceso" in page.url, f"Sin sesion no redirige a /Acceso: HTTP {r.status}, URL final {page.url}"


# ---------------------------------------------------------------- CP-136 (Reportes > Efectividad) - ronda 2
from lib.helpers_grupoC import browser_context_args  # noqa: E402,F401  (agente de escritorio: la plataforma rechaza el navegador sin pantalla)
from lib.helpers_ronda2 import (filtrar_efectividad, filas_tabla_reporte, preparar_prerrequisitos,  # noqa: E402
                                crear_prospecto, eliminar_prospecto)


def test_CP_136_efectividad_asignados_n_mas_1(page, ev):
    login(page, *C.CUENTA_1)
    # Obtener el nombre del usuario actual dinámicamente
    from lib.helpers import nombre_usuario_actual
    nombre_vendedor = nombre_usuario_actual(page)
    preparar_prerrequisitos(page)
    eliminar_prospecto(page, "TST Prospecto 601")                 # precondición: no existe
    try:
        antes = filtrar_efectividad(page)
        ev.paso(f"reporte antes: asignados {antes['Asignados']} pendientes {antes['Pendientes']}")
        # Crear prospecto asignado al usuario actual
        txt = crear_prospecto(page, "TST Prospecto 601", "7123 4601", asignado=nombre_vendedor)
        assert "ingresado exitosamente" in txt, txt
        page.wait_for_timeout(2000)
        despues = filtrar_efectividad(page)
        ev.paso(f"reporte despues: asignados {despues['Asignados']} pendientes {despues['Pendientes']}")
        assert despues["Asignados"] == antes["Asignados"] + 1, f"Asignados {antes['Asignados']} -> {despues['Asignados']}"
        assert despues["Pendientes"] == antes["Pendientes"] + 1, f"Pendientes {antes['Pendientes']} -> {despues['Pendientes']}"
        expect(filas_tabla_reporte(page, "TST Prospecto 601")).to_have_count(1)
        ev.paso("fila del prospecto en la tabla del reporte")
    finally:
        try:
            eliminar_prospecto(page, "TST Prospecto 601")
        except Exception:
            pass
