"""Script 01 - Acceso e inicio de sesion (M-01). Casos: CP-001..CP-007."""
import re
import pytest
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import login, notificacion, cerrar_sesion

CAMPOS = ("Nombre de usuario Ó Correo electrónico", "Contraseña")


def _enviar(page, usuario, clave):
    page.goto(f"{C.URL}/Acceso")
    page.get_by_placeholder(CAMPOS[0]).fill(usuario)
    page.get_by_placeholder(CAMPOS[1]).fill(clave)
    page.get_by_role("button", name=re.compile("INGRESAR", re.I)).click()


def test_CP_001_login_valido(page, ev):
    _enviar(page, *C.CUENTA_1)
    ev.paso("formulario enviado")
    expect(notificacion(page, "Bienvenido")).to_contain_text("Has ingresado tus datos correctos")
    ev.paso("notificacion de bienvenida")
    page.wait_for_url(re.compile(r"/SistemaWeb"), timeout=15000)
    expect(page.locator("a[href*='CerrarSesion']").first).to_be_attached()
    ev.paso("pantalla interna")


@pytest.mark.parametrize("cp,usuario,clave", [
    ("CP-002", C.CUENTA_1[0], "TST-Clave-Incorrecta-001"),
    ("CP-003", "noexiste_9999", "TST-Clave-Incorrecta-001"),
], ids=["CP-002-clave-incorrecta", "CP-003-usuario-inexistente"])
def test_login_rechazado(page, ev, cp, usuario, clave):
    _enviar(page, usuario, clave)
    expect(notificacion(page, "Error")).to_contain_text("Verifique su usuario y/o contraseña")
    ev.paso("mensaje de error generico")
    assert "/Acceso" in page.url
    expect(page.locator("a[href*='CerrarSesion']")).to_have_count(0)


def test_CP_004_campos_vacios(page, ev):
    _enviar(page, "", "")
    expect(page.locator("#errusername")).to_have_text(re.compile("Este campo es obligatorio"))
    expect(page.locator("#errpassword")).to_have_text(re.compile("Este campo es obligatorio"))
    ev.paso("mensajes de campo obligatorio")
    assert "/Acceso" in page.url


def test_CP_005_acceso_con_sesion_redirige(page, ev):
    login(page, *C.CUENTA_1)
    ev.paso("sesion iniciada")
    page.goto(f"{C.URL}/Acceso/")
    page.wait_for_load_state("load")
    ev.paso("abrir /Acceso con sesion")
    assert page.url.rstrip("/").endswith("/SistemaWeb")
    expect(page.get_by_placeholder(CAMPOS[1])).to_have_count(0)


@pytest.mark.espera_5xx
def test_CP_006_cerrar_sesion(page, ev):
    login(page, *C.CUENTA_1)
    ev.paso("sesion iniciada")
    cerrar_sesion(page)
    page.wait_for_url(re.compile(r"/Acceso"), timeout=15000)
    ev.paso("redirigido a Acceso")
    page.goto(f"{C.URL}/SistemaWeb/GestionClientes/Prospectos")
    page.wait_for_load_state("load")
    ev.paso("URL protegida sin sesion")
    assert "/Acceso" in page.url, f"Sin sesion, la URL protegida no redirige a /Acceso (quedo en {page.url})"
    ev.paso("URL protegida redirige a Acceso")


def test_CP_007_cambiar_clave_actual_incorrecta(page, ev):
    login(page, *C.CUENTA_1)
    from lib.helpers_grupoA import id_perfil
    pid = id_perfil(page)
    page.goto(f"{C.URL}/SistemaWeb/Perfil/{pid}")
    page.wait_for_load_state("load")
    page.wait_for_timeout(1500)
    # Buscar el enlace/botón "Cambiar Contraseña" con selector más flexible
    btn = page.locator("a:has-text('Cambiar Contraseña'), button:has-text('Cambiar Contraseña'), a:has-text('Cambiar'), button:has-text('Contraseña')").first
    btn.click()
    ev.paso("ventana cambiar contrasena")
    campos = page.locator(".modal.in input[type=password], .modal.show input[type=password]")
    expect(campos.first).to_be_visible()
    campos.nth(0).fill("TST-Actual-Incorrecta-01")
    campos.nth(1).fill("TST-Nueva-Prueba-01")
    campos.nth(2).fill("TST-Nueva-Prueba-01")
    ev.paso("datos escritos")
    page.locator(".modal.in, .modal.show").get_by_role("button", name=re.compile("^Cambiar$")).click()
    expect(page.get_by_text("La contraseña ingresada no es su actual contraseña")).to_be_visible()
    ev.paso("mensaje de clave actual incorrecta")
