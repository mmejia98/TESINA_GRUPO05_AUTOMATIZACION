"""Script 17 (complementario) - Escenarios de integridad y de sesion (AF-2). Casos: CP-148..CP-152."""
import re
import pytest, allure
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
    login(page, *C.CUENTA_1)
    B.lista_eliminar(page, "TST-GRP-SES")
    B.ir(page, f"{B.RUTA_LISTAS}/Agregar")
    B.lista_llenar(page, "TST-GRP-SES")
    ev.paso("pestana 1 con el formulario lleno")
    pestana2 = page.context.new_page()
    pestana2.goto(f"{C.URL}/SistemaWeb")
    pestana2.wait_for_load_state("load")
    cerrar_sesion(pestana2)
    pestana2.wait_for_url(re.compile("/Acceso"), timeout=15000)
    ev.paso("sesion cerrada en pestana 2")
    page.bring_to_front()
    page.wait_for_timeout(2000)
    if "/Acceso" not in page.url and page.locator("#btnAgregar").count():
        page.locator("#btnAgregar").click()
        page.wait_for_timeout(5000)
    ev.paso("pestana 1 tras Guardar")
    pide_login = "/Acceso" in page.url or page.get_by_placeholder("Contraseña").count() > 0
    ctx_error = page.locator(".ui-pnotify:visible").all_inner_texts()
    try:
        assert pide_login, f"No solicita iniciar sesion; URL={page.url}; avisos={ctx_error}"
    finally:
        login(page, *C.CUENTA_1)
        B.ir(page, B.RUTA_LISTAS)
        B.buscar(page, "TST-GRP-SES")
        ev.paso("busqueda TST-GRP-SES tras iniciar sesion")
        guardada = B.fila_exacta(page, "TST-GRP-SES").count()
        if guardada:
            B.lista_eliminar(page, "TST-GRP-SES")
    assert guardada == 0, "El grupo se guardo sin sesion activa"


def test_CP_152_aislamiento_entre_dos_cuentas(browser, ev):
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
        # la cuenta 2 no tiene perfil de envio verificado: se intenta crear la lista sin perfil
        B.ir(p2, f"{B.RUTA_LISTAS}/Agregar")
        B.lista_llenar(p2, "TST-GRP-C2", perfil=False)
        p2.click("#btnAgregar")
        try:
            p2.wait_for_url(lambda u: u.rstrip("/").endswith("/ListasSuscriptores"), timeout=15000)
        except Exception:
            ruta_captura = ev.carpeta / "60_cuenta2_no_puede_crear_lista.png"
            p2.screenshot(path=str(ruta_captura))
            with open(ruta_captura, "rb") as f:
                allure.attach(f.read(), name=f"Captura 60_cuenta2_no_puede_crear_lista", attachment_type=allure.attachment_type.PNG)
            textos = p2.locator(".text-danger:visible, .ui-pnotify:visible").all_inner_texts()
            pytest.skip(f"BLOQUEADO: la cuenta 2 no puede crear listas sin perfil de envio verificado ({textos})")
        for p, nombre_propio, nombre_ajeno, etiqueta in ((p1, "TST-GRP-C1", "TST-GRP-C2", "cuenta1"),
                                                       (p2, "TST-GRP-C2", "TST-GRP-C1", "cuenta2")):
            B.ir(p, B.RUTA_LISTAS)
            B.buscar(p, "TST-GRP-C")
            ruta_captura = ev.carpeta / f"50_listado_{etiqueta}.png"
            p.screenshot(path=str(ruta_captura))
            with open(ruta_captura, "rb") as f:
                allure.attach(f.read(), name=f"50_listado_{etiqueta}", attachment_type=allure.attachment_type.PNG)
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
    reutiliza `_crear_campana` de test_07 (lista «Normal» y perfil verificado «Misael» de la cuenta de pruebas)."""
    from test_07_secuencias_formularios_campanas import UA, _crear_campana, _eliminar_campanas
    nombre = "TST-CAMP-BACK"
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, user_agent=UA, locale="es-SV")
    pg = ctx.new_page()
    try:
        login(pg, *C.CUENTA_1)
        ev.page = pg
        _eliminar_campanas(pg, nombre)
        _crear_campana(pg, nombre, "Normal")
        ev.paso("campana creada")
        pg.go_back()                                                # boton Atras del navegador
        pg.wait_for_load_state("load")
        ev.paso("tras Atras")
        B.ir(pg, B.RUTA_CAMP)
        B.buscar(pg, nombre)
        n = B.filas(pg, nombre).count()
        ev.paso("busqueda TST-CAMP-BACK")
        assert n == 1, f"La busqueda devolvio {n} campanas '{nombre}' (se esperaba 1)"
    finally:
        try:
            _eliminar_campanas(pg, nombre)
        finally:
            ctx.close()
