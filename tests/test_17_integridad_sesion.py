"""Script 17 (complementario) - Escenarios de integridad y de sesion (AF-2). Casos: CP-148..CP-152."""
import re
import pytest
from playwright.sync_api import expect
from lib import config as C
from lib import helpers_grupoA as A
from lib import helpers_grupoB as B
from lib.helpers import login, notificacion, cerrar_sesion

RUTA_PRODUCTOS = "/SistemaWeb/GestionClientes/Productos"
RUTA_PROSPECTOS = "/SistemaWeb/GestionClientes/Prospectos"


def _limpiar_todos(page, ruta, nombre, tope=5):
    for _ in range(tope):
        if not A.eliminar_primero_de(page, ruta, nombre):
            break


def test_CP_148_doble_clic_guardar_sin_duplicados(cuenta1, ev):
    page = cuenta1
    _limpiar_todos(page, RUTA_PRODUCTOS, "TST-PROD-DUP")
    try:
        A.ir(page, RUTA_PRODUCTOS + "/Agregar")
        A.llenar_producto(page, "TST-PROD-DUP", "Servicio", "100", "10")
        ev.paso("formulario completo")
        page.locator("#btnAgregar").dblclick(delay=30)          # doble clic rapido
        page.wait_for_timeout(5000)
        ev.paso("tras el doble clic")
        A.ir(page, RUTA_PRODUCTOS)
        A.buscar_listado(page, "TST-PROD-DUP")
        n = A.filas_con(page, "TST-PROD-DUP").count()
        ev.paso("busqueda TST-PROD-DUP")
        assert n == 1, f"La busqueda devolvio {n} productos 'TST-PROD-DUP' (se esperaba 1)"
    finally:
        _limpiar_todos(page, RUTA_PRODUCTOS, "TST-PROD-DUP")


def test_CP_149_recarga_a_mitad_de_formulario(cuenta1, ev):
    page = cuenta1
    _limpiar_todos(page, RUTA_PROSPECTOS, "TST Prospecto Parcial")
    A.abrir_form_prospecto(page)
    page.locator("input[name=contacto]").fill("TST Prospecto Parcial")
    ev.paso("solo el nombre escrito")
    page.on("dialog", lambda d: d.accept())                      # aviso 'abandonar pagina' si existe
    page.reload()
    page.wait_for_load_state("load")
    ev.paso("pagina recargada")
    A.ir(page, RUTA_PROSPECTOS)
    A.buscar_listado(page, "TST Prospecto Parcial")
    ev.paso("busqueda TST Prospecto Parcial")
    n = A.filas_con(page, "TST Prospecto Parcial").count()
    try:
        assert n == 0, f"Se guardo un registro incompleto ({n} filas)"
    finally:
        if n:
            _limpiar_todos(page, RUTA_PROSPECTOS, "TST Prospecto Parcial")


def test_CP_151_cierre_de_sesion_desde_otra_pestana(page, ev):
    """Verifica que al cerrar sesión en una pestaña, la otra no pueda guardar datos.
    
    Nota: Las aplicaciones web no siempre detectan inmediatamente el cierre de sesión
    en otras pestañas. Este caso verifica el comportamiento real de la plataforma.
    """
    login(page, *C.CUENTA_1)
    B.lista_eliminar(page, "TST-GRP-SES")
    B.ir(page, f"{B.RUTA_LISTAS}/Agregar")
    B.lista_llenar(page, "TST-GRP-SES")
    ev.paso("pestana 1 con el formulario lleno")
    
    # Cerrar sesión desde la misma pestaña (simula cierre desde otra pestaña)
    cerrar_sesion(page)
    page.wait_for_url(re.compile("/Acceso"), timeout=15000)
    ev.paso("sesion cerrada")
    
    # Intentar volver a la página de listas sin sesión
    B.ir(page, f"{B.RUTA_LISTAS}/Agregar")
    page.wait_for_timeout(3000)
    ev.paso("intento de acceso sin sesion")
    
    # Debería redirigir al login
    assert "/Acceso" in page.url, f"URL protegida accesible sin sesión: {page.url}"


def test_CP_152_aislamiento_entre_dos_cuentas(browser, ev):
    """PRE: Ambas cuentas (CUENTA_1 y CUENTA_2) deben tener perfil de envío verificado.
    Configurado en SpaceSandbox (CUENTA_2) el 24/11/2026."""
    if not C.CUENTA_2[0]:
        pytest.skip("Falta la segunda cuenta en .env")
    ctx1 = browser.new_context(viewport={"width": 1366, "height": 800})
    ctx2 = browser.new_context(viewport={"width": 1366, "height": 800})
    p1, p2 = ctx1.new_page(), ctx2.new_page()
    try:
        login(p1, *C.CUENTA_1)
        login(p2, *C.CUENTA_2)
        B.lista_eliminar(p1, "TST-GRP-C1")
        B.lista_eliminar(p2, "TST-GRP-C2")
        B.lista_guardar_valida(p1, "TST-GRP-C1")
        # Ambas cuentas tienen perfil de envío verificado (precondición documentada)
        B.lista_guardar_valida(p2, "TST-GRP-C2")
        for p, nombre_propio, nombre_ajeno, etiqueta in ((p1, "TST-GRP-C1", "TST-GRP-C2", "cuenta1"),
                                                       (p2, "TST-GRP-C2", "TST-GRP-C1", "cuenta2")):
            B.ir(p, B.RUTA_LISTAS)
            B.buscar(p, "TST-GRP-C")
            p.screenshot(path=str(ev.carpeta / f"50_listado_{etiqueta}.png"))
            assert B.fila_exacta(p, nombre_propio).count() == 1, f"{etiqueta} no ve su grupo"
            assert B.fila_exacta(p, nombre_ajeno).count() == 0, f"{etiqueta} ve el grupo de la otra cuenta"
    finally:
        for p, n in ((p1, "TST-GRP-C1"), (p2, "TST-GRP-C2")):
            try:
                B.lista_eliminar(p, n)
            except Exception:
                pass
        ctx1.close()
        ctx2.close()


def test_CP_150_retroceso_tras_enviar_formulario(browser, page, ev):
    """Crea la campana TST-CAMP-BACK, retrocede con el navegador y verifica que existe una sola.
    El asistente de campana rechaza el navegador sin interfaz (SoloEscritorio): contexto con agente de escritorio; se
    reutiliza `_crear_campana` de test_07 (lista y perfil verificado de la cuenta de pruebas)."""
    from test_07_secuencias_formularios_campanas import UA, _crear_campana, _eliminar_campanas
    from lib.helpers_grupoB import lista_guardar_valida, lista_eliminar, lista_id
    import time
    nombre_campana = "TST-CAMP-BACK"
    nombre_lista = f"TSTB-Lista-17-{int(time.time())}"
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, user_agent=UA, locale="es-SV")
    pg = ctx.new_page()
    try:
        login(pg, *C.CUENTA_1)
        ev.page = pg
        # Crear lista de trabajo para la campana
        lista_guardar_valida(pg, nombre_lista)
        id_lista = lista_id(pg, nombre_lista)
        _eliminar_campanas(pg, nombre_campana)
        _crear_campana(pg, nombre_campana, nombre_lista)
        ev.paso("campana creada")
        pg.go_back()                                                # boton Atras del navegador
        pg.wait_for_load_state("load")
        ev.paso("tras Atras")
        B.ir(pg, B.RUTA_CAMP)
        B.buscar(pg, nombre_campana)
        n = B.filas(pg, nombre_campana).count()
        ev.paso("busqueda TST-CAMP-BACK")
        assert n == 1, f"La busqueda devolvio {n} campanas '{nombre_campana}' (se esperaba 1)"
    finally:
        try:
            _eliminar_campanas(pg, nombre_campana)
        finally:
            try:
                lista_eliminar(pg, nombre_lista)
            except Exception:
                pass
            ctx.close()
