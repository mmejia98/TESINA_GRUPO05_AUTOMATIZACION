"""Script 03 - Email marketing: Perfiles de correo (M-02). Casos: CP-022..CP-028 (sin CP-029, manual).
Desviacion documentada: la cuenta solo tiene el perfil verificado 'Misael de Sume Clientes'; crear otro
enviaria un correo real de verificacion (motivo por el que CP-029 es manual), por eso CP-027 y CP-028 se
ejecutan sobre ese perfil existente en lugar de 'TST Remitente Editar' / 'TST Remitente Asociado'."""
import re
import pytest
from playwright.sync_api import expect
from lib.helpers_grupoB import RUTA_PERFILES, ir, modal_visible, perfil_llenar, PERFIL

AGREGAR = f"{RUTA_PERFILES}/Agregar"


def _n_perfiles(page):
    ir(page, RUTA_PERFILES)
    return page.locator("table tbody tr td:first-child").filter(has_not_text="Ningún").count()


def test_CP_022_modal_previo_abre_formulario(page, ev, cuenta1):
    ir(page, RUTA_PERFILES)
    page.locator("a.crearP:visible").last.click()
    expect(modal_visible(page)).to_be_visible()
    ev.paso("modal previo con dos casillas")
    page.check("#ch1")
    page.check("#ch2")
    ev.paso("casillas marcadas")
    page.get_by_role("button", name=re.compile("Crear Per")).click()
    page.wait_for_url(re.compile(r"/Perfiles/Agregar/?$"), timeout=15000)
    expect(page.get_by_text("Crear nuevo perfíl de envío de correos")).to_be_visible()
    ev.paso("formulario de alta")


@pytest.mark.parametrize("cp,remitente,correo,campo,mensaje", [
    ("CP-023", "", "g5.prueba001@example.com", "#errremitente", "Este campo es obligatorio."),
    ("CP-024", "TST Remitente 001", "prueba@gmail.com", "#errcorreo_electronico",
     "El correo electrónico no puede ser de un proveedor gratuito"),
    ("CP-025", "TST Remitente 001", "x@gmail.com.ar", "#errcorreo_electronico",
     "El correo electrónico no puede ser de un proveedor gratuito"),
    ("CP-026", "TST Remitente 001", "abc", "#errcorreo_electronico",
     "El correo electronico no es un correo válido."),
], ids=["CP-023-remitente-vacio", "CP-024-gmail", "CP-025-gmail-com-ar", "CP-026-formato-invalido"])
def test_perfil_validaciones(page, ev, cuenta1, cp, remitente, correo, campo, mensaje):
    antes = _n_perfiles(page)
    ir(page, AGREGAR)
    perfil_llenar(page, remitente, correo)
    ev.paso("datos escritos")
    page.click("#btnAgregar")
    page.wait_for_timeout(2500)
    ev.paso("respuesta al guardar")
    expect(page.locator(campo)).to_contain_text(mensaje)
    assert page.url.rstrip("/").endswith("/Agregar"), "La pantalla debia permanecer en el alta"
    assert _n_perfiles(page) == antes, "No debia crearse ninguna fila nueva"


def _editar_primer_perfil(page):
    ir(page, RUTA_PERFILES)
    page.locator("a.editar").first.click()
    page.wait_for_url(re.compile(r"/Perfiles/Editar/\d+"), timeout=15000)


def test_CP_027_correo_remitente_solo_lectura(page, ev, cuenta1):
    _editar_primer_perfil(page)
    campo = page.locator("input[name=correo_electronico]")
    original = campo.input_value()
    ev.paso("editar perfil")
    solo_lectura = campo.evaluate("e => e.readOnly || e.disabled")
    try:
        campo.fill("otro@empresa.com", timeout=3000)
    except Exception:
        pass
    ev.paso("intento de escribir otro correo")
    assert campo.input_value() == original, f"El correo cambio de {original} a {campo.input_value()}"
    assert solo_lectura, "El campo 'Correo de remitente' no es de solo lectura"


def test_CP_028_no_eliminar_perfil_asociado(page, ev, cuenta1):
    ir(page, RUTA_PERFILES)
    fila = page.locator("table tbody tr").filter(has_text=PERFIL).first
    boton = fila.locator("button.btn-danger, a.btn-danger").first
    tip = boton.get_attribute("data-original-title") or boton.get_attribute("title") or ""
    assert "No puedes eliminar este perfil" in tip, f"Tooltip inesperado: {tip!r}"
    boton.hover()
    page.wait_for_timeout(700)
    ev.paso("tooltip del boton Eliminar")
    boton.click()
    page.wait_for_timeout(800)
    assert page.locator(".modal.in:visible").count() == 0, "Se abrio un modal de eliminacion"
    expect(fila).to_have_count(1)
    ev.paso("la fila permanece")
