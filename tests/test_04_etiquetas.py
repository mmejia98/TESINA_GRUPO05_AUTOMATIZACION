"""Script 04 - Email marketing: Etiquetas (M-02). Casos: CP-030, 031, 034, 035, 036.
(CP-032 y CP-033 se ejecutan manualmente: comportamiento por confirmar.)"""
import re
import pytest
from playwright.sync_api import expect
from lib.helpers import notificacion
from lib.helpers_grupoB import (RUTA_ETIQ, buscar, etiqueta_agregar, etiqueta_eliminar_todas,
                                filas, ir, modal_visible, msg_obligatorio)


def test_CP_030_agregar_etiqueta_valida(page, ev, cuenta1):
    nombre = "TST-Etiqueta-001"
    etiqueta_eliminar_todas(page, nombre)
    try:
        etiqueta_agregar(page, nombre)
        ev.paso("etiqueta agregada")
        expect(page.locator("#etiqueta")).to_have_value("")
        buscar(page, nombre)
        expect(filas(page, nombre)).to_have_count(1)
        ev.paso("fila nueva en la tabla")
    finally:
        etiqueta_eliminar_todas(page, nombre)


def test_CP_031_rechazar_nombre_vacio(page, ev, cuenta1):
    ir(page, RUTA_ETIQ)
    total = page.locator(r"text=/de un total de \d+ registros/").first.inner_text()
    page.click("#btnAgregarv2")
    expect(msg_obligatorio(page)).to_be_visible()
    ev.paso("mensaje de campo obligatorio")
    page.click("a.refresh")
    page.wait_for_timeout(1500)
    assert page.locator(r"text=/de un total de \d+ registros/").first.inner_text() == total


def test_CP_034_editar_etiqueta(page, ev, cuenta1):
    viejo, nuevo = "TST-Etiqueta-001", "Etiqueta 2026-A"
    etiqueta_eliminar_todas(page, viejo)
    etiqueta_eliminar_todas(page, nuevo)
    try:
        etiqueta_agregar(page, viejo)
        buscar(page, viejo)
        filas(page, viejo).first.locator("button.btn-warning").click()
        expect(modal_visible(page)).to_contain_text("Editar Etiqueta")
        ev.paso("modal Editar Etiqueta")
        page.fill("#etiquetaEditar", nuevo)
        page.click("#btnEditar")
        page.wait_for_timeout(2000)
        ev.paso("tras editar")
        buscar(page, nuevo)
        expect(filas(page, nuevo)).to_have_count(1)
        buscar(page, viejo)
        expect(filas(page, viejo)).to_have_count(0)
        ev.paso("etiqueta anterior ya no existe")
    finally:
        etiqueta_eliminar_todas(page, viejo)
        etiqueta_eliminar_todas(page, nuevo)


def test_CP_035_eliminar_etiqueta_confirmando(page, ev, cuenta1):
    nombre = "TST-Etiqueta-Borrar"
    etiqueta_eliminar_todas(page, nombre)
    etiqueta_agregar(page, nombre)
    buscar(page, nombre)
    filas(page, nombre).first.locator("button.btn-danger").click()
    expect(modal_visible(page)).to_contain_text("Eliminar registro")
    expect(modal_visible(page)).to_contain_text("Seguro que desea eliminar")
    ev.paso("modal de confirmacion")
    page.click("#btnEliminar")
    expect(notificacion(page, "eliminada")).to_contain_text("Etiqueta eliminada exitosamente")
    ev.paso("notificacion de eliminacion")
    page.wait_for_timeout(1500)
    buscar(page, nombre)
    expect(filas(page, nombre)).to_have_count(0)


def test_CP_036_cancelar_eliminacion(page, ev, cuenta1):
    nombre = "TST-Etiqueta-Cancelar"
    etiqueta_eliminar_todas(page, nombre)
    etiqueta_agregar(page, nombre)
    try:
        buscar(page, nombre)
        filas(page, nombre).first.locator("button.btn-danger").click()
        expect(modal_visible(page)).to_contain_text("Eliminar registro")
        ev.paso("modal abierto")
        modal_visible(page).locator("button.close").click()
        page.wait_for_timeout(800)
        buscar(page, nombre)
        expect(filas(page, nombre)).to_have_count(1)
        ev.paso("la etiqueta permanece")
    finally:
        etiqueta_eliminar_todas(page, nombre)
