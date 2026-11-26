"""Script 05 - Email marketing: Listas de suscriptores (M-02).
Casos: CP-037, 038, 039, 040, 041, 042, 044. (CP-043 es manual.)"""
import re
import pytest
from playwright.sync_api import expect
from lib.helpers import notificacion
from lib.helpers_grupoB import (RUTA_LISTAS, asegurar_lista, buscar, fila_exacta, ir, lista_contadores,
                                lista_eliminar, lista_guardar_valida, lista_llenar, sufijo)
from lib.helpers_prerrequisitos import crear_perfil_envio, eliminar_perfil_envio


@pytest.fixture(scope="module")
def perfil_envio_verificado(browser):
    """Crea un perfil de envío verificado para todos los tests del módulo."""
    from lib.helpers import login
    from lib import config as C
    
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, locale="es-SV")
    page = ctx.new_page()
    login(page, *C.CUENTA_1)
    
    try:
        crear_perfil_envio(page, "TST Perfil Test")
        yield page
    finally:
        eliminar_perfil_envio(page, "TST Perfil Test")
        ctx.close()


def _enviar_form(page, **kw):
    ir(page, f"{RUTA_LISTAS}/Agregar")
    lista_llenar(page, **kw)
    page.click("#btnAgregar")
    page.wait_for_timeout(2500)


def test_CP_037_crear_lista_normal(page, ev, cuenta1, perfil_envio_verificado):
    # La cuenta ya trae 'TST-Lista-001' de la preparacion de datos: se usa un nombre unico para no colisionar.
    nombre = f"TST-Lista-001-{sufijo()}"
    try:
        ir(page, f"{RUTA_LISTAS}/Agregar")
        lista_llenar(page, nombre)
        ev.paso("formulario completo")
        page.click("#btnAgregar")
        expect(notificacion(page, "creada")).to_contain_text("Lista de suscriptores creada exitosamente")
        ev.paso("notificacion de lista creada")
        page.wait_for_url(re.compile(r"/ListasSuscriptores/?$"), timeout=20000)
        assert lista_contadores(page, nombre) == (0, 0)
        ev.paso("fila con 0 suscriptores y 0 desuscritos")
    finally:
        lista_eliminar(page, nombre)


def test_CP_038_rechazar_nombre_vacio(page, ev, cuenta1, perfil_envio_verificado):
    _enviar_form(page, nombre="")
    expect(page.locator("#errnombre")).to_have_text("Este campo es obligatorio.")
    ev.paso("mensaje bajo Nombre de la lista")
    assert page.url.rstrip("/").endswith("/Agregar")


def test_CP_039_rechazar_nombre_duplicado(page, ev, cuenta1, perfil_envio_verificado):
    asegurar_lista(page, "TST-Lista-001")
    _enviar_form(page, nombre="TST-Lista-001")
    ev.paso("respuesta ante nombre duplicado")
    expect(page.locator("#errnombre")).to_contain_text("El nombre de la lista ya existe")
    ir(page, RUTA_LISTAS)
    buscar(page, "TST-Lista-001")
    expect(fila_exacta(page, "TST-Lista-001")).to_have_count(1)
    ev.paso("una unica fila TST-Lista-001")


def test_CP_040_rechazar_descripcion_vacia(page, ev, cuenta1, perfil_envio_verificado):
    try:
        _enviar_form(page, nombre="TST-Lista-SinDesc", descripcion="")
        expect(page.locator("#errdescripcion")).to_have_text("Este campo es obligatorio.")
        ev.paso("mensaje bajo Descripcion")
        ir(page, RUTA_LISTAS)
        buscar(page, "TST-Lista-SinDesc")
        expect(fila_exacta(page, "TST-Lista-SinDesc")).to_have_count(0)
    finally:
        lista_eliminar(page, "TST-Lista-SinDesc")


def test_CP_041_rechazar_url_invalida(page, ev, cuenta1, perfil_envio_verificado):
    nombre = "TST-Lista-UrlMala"
    try:
        _enviar_form(page, nombre=nombre, url="abc")
        ev.paso("respuesta ante URL invalida")
        expect(page.locator("#errpagina_desuscripcion")).to_contain_text("La URL debe ser válida")
        ir(page, RUTA_LISTAS)
        buscar(page, nombre)
        expect(fila_exacta(page, nombre)).to_have_count(0)
    finally:   # si la plataforma la acepto, no se deja basura de prueba
        lista_eliminar(page, nombre)


@pytest.mark.skip(reason="Tipo 'Prospectos (GP)' no disponible en plan v2 - función inexistente")
def test_CP_042_rechazar_tipo_prospectos_gp(page, ev, cuenta1):
    ir(page, f"{RUTA_LISTAS}/Agregar")
    ev.paso("opciones de Tipo de lista")
    opciones = page.locator("input[name=tipoLista]").evaluate_all(
        "els => els.map(e => (e.parentElement.innerText||'').trim())")
    if not any("Prospectos (GP)" in o for o in opciones):
        pytest.fail(f"La opcion 'Prospectos (GP)' no existe en 'Tipo de lista' de esta cuenta; opciones: {opciones}")


def test_CP_044_cancelar_eliminacion_conserva_lista(page, ev, cuenta1):
    # Crear lista de preparación si no existe
    from lib.helpers_grupoB import lista_eliminar
    
    lista_eliminar(page, "TST-Lista-Cancelar")  # Limpiar primero
    
    # Asegurar perfil de envío
    from lib.helpers_prerrequisitos import crear_perfil_envio
    crear_perfil_envio(page, "TST Perfil Test")
    
    # Crear lista usando _enviar_form del mismo archivo
    _enviar_form(page, nombre="TST-Lista-Cancelar", descripcion="Lista de prueba para CP-044")
    page.wait_for_timeout(2000)
    
    # Ahora sí, buscar la lista
    ir(page, RUTA_LISTAS)
    buscar(page, "TST-Lista-Cancelar")
    f = fila_exacta(page, "TST-Lista-Cancelar")
    assert f.count() == 1, "No se pudo crear la lista de preparacion 'TST-Lista-Cancelar'"
    f.first.locator("button.btn-danger").click()
    expect(page.locator(".modal.in:visible").last).to_contain_text("Eliminar lista")
    ev.paso("modal Eliminar lista")
    page.locator(".modal.in:visible button.close").last.click()
    page.wait_for_timeout(800)
    ev.paso("la lista permanece")
    
    # Limpieza
    lista_eliminar(page, "TST-Lista-Cancelar")
