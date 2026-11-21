"""Script 02 - Usuarios, roles y permisos (M-01). Casos: CP-008..CP-015."""
import re
import pytest, allure
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import login, notificacion, cerrar_sesion
from lib.helpers_grupoA import (ir_usuarios, buscar_usuario, fila_usuario, crear_usuario, eliminar_usuario)

GESTION = "SysWebGestionClientes"
U1 = "g5.usuario001@example.com"
CLAVE_U1 = "TST-Clave-Usuario-001"
PERMISOS_U1 = {GESTION: ["SysWebGClientesProspectos", "SysWebGClientesClientes"]}


@pytest.fixture
def usuario001(page, ev):
    """Precondicion de CP-009/010/011: dueno con sesion y usuario 001 existente; limpieza al final."""
    login(page, *C.CUENTA_1)
    eliminar_usuario(page, U1)
    crear_usuario(page, "TST Usuario Prueba 001", U1, CLAVE_U1, submenus=PERMISOS_U1,
                  pagina_inicio="Gestor de prospectos")
    expect(notificacion(page, "Realizado")).to_contain_text("Usuario agregado exitosamente a la cuenta")
    page.wait_for_url(re.compile(r"/Usuarios$"), timeout=15000)
    yield page
    try:
        eliminar_usuario(page, U1)
    except Exception:
        pass


def test_CP_008_crear_usuario(page, ev):
    login(page, *C.CUENTA_1)
    eliminar_usuario(page, U1)
    try:
        crear_usuario(page, "TST Usuario Prueba 001", U1, CLAVE_U1, submenus=PERMISOS_U1,
                      pagina_inicio="Gestor de prospectos")
        ev.paso("formulario guardado")
        expect(notificacion(page, "Realizado")).to_contain_text("Usuario agregado exitosamente a la cuenta")
        ev.paso("notificacion de usuario agregado")
        page.wait_for_url(re.compile(r"/Usuarios$"), timeout=15000)
        buscar_usuario(page, "g5.usuario001")
        fila = fila_usuario(page, U1)
        expect(fila).to_have_count(1)
        expect(fila).to_contain_text("TST Usuario Prueba 001")
        expect(fila).to_contain_text("Otro")
        ev.paso("fila en el listado de usuarios")
    finally:
        eliminar_usuario(page, U1)


def test_CP_009_correo_duplicado(usuario001, ev):
    page = usuario001
    crear_usuario(page, "TST Usuario Duplicado 002", U1, "TST-Clave-Usuario-002",
                  submenus={GESTION: ["SysWebGClientesProspectos"]}, pagina_inicio="Gestor de prospectos")
    ev.paso("intento de correo duplicado")
    expect(page.get_by_text("El correo electronico ya se ha tomado.")).to_be_visible()
    ev.paso("mensaje de correo ya tomado")
    ir_usuarios(page)
    buscar_usuario(page, U1)
    expect(fila_usuario(page, U1)).to_have_count(1)
    ev.paso("listado con una sola fila")


def test_CP_010_editar_nombre(usuario001, ev):
    page = usuario001
    ir_usuarios(page)
    buscar_usuario(page, "g5.usuario001")
    ev.paso("usuario localizado")
    fila_usuario(page, U1).locator("a[data-original-title='Editar']").click()
    page.wait_for_url(re.compile(r"/Usuarios/Editar/"))
    page.locator("input[name=nombre_completo]").fill("TST Usuario Prueba 001 Editado")
    ev.paso("nombre editado")
    page.locator("#btnAgregar").click()   # en la pantalla de edicion el boton se llama 'Editar' (la matriz dice 'Guardar')
    expect(notificacion(page, "Realizado")).to_contain_text("Usuario modificado exitosamente")
    ev.paso("notificacion de modificacion")
    page.wait_for_url(re.compile(r"/Usuarios$"), timeout=15000)
    buscar_usuario(page, "g5.usuario001")
    fila = fila_usuario(page, U1)
    expect(fila).to_have_count(1)
    expect(fila).to_contain_text("TST Usuario Prueba 001 Editado")
    ev.paso("listado con nombre editado")


def test_CP_011_usuario_desactivado_no_ingresa(usuario001, ev, browser):
    page = usuario001
    ir_usuarios(page)
    buscar_usuario(page, "g5.usuario001")
    fila_usuario(page, U1).locator("a[data-original-title='Desactivar']").click()
    dlg = page.locator(".modal.in, .modal.show, .bootstrap-dialog").filter(has_text="Desactivar usuario").last
    ev.paso("ventana desactivar usuario")
    dlg.get_by_role("button", name="Desactivar").click()
    page.wait_for_timeout(1500)
    buscar_usuario(page, "g5.usuario001")
    expect(fila_usuario(page, U1).locator("a[data-original-title='Activar']")).to_have_count(1)
    ev.paso("la fila ofrece Activar")
    ctx = browser.new_context()
    try:
        p2 = ctx.new_page()
        p2.goto(f"{C.URL}/Acceso")
        p2.get_by_placeholder("Nombre de usuario Ó Correo electrónico").fill(U1)
        p2.get_by_placeholder("Contraseña").fill(CLAVE_U1)
        p2.get_by_role("button", name=re.compile("INGRESAR", re.I)).click()
        p2.wait_for_timeout(5000)
        ruta_captura = ev.carpeta / "99_usuario_desactivado.png"
        p2.screenshot(path=str(ruta_captura))
        with open(ruta_captura, "rb") as f:
            allure.attach(f.read(), name=f"Captura 99_usuario_desactivado", attachment_type=allure.attachment_type.PNG)
        assert "/Acceso" in p2.url, f"El usuario desactivado inicio sesion (URL final: {p2.url})"
        expect(notificacion(p2, "Error")).to_contain_text(re.compile("cancelada|suspendida"))
    finally:
        ctx.close()


# ------------------------------------------------------------------ roles y permisos
ESTA = {"prospectos": "GestionClientes/Prospectos", "calendario": "GestionClientes/Calendario",
        "clientes": "GestionClientes/Clientes", "oportunidades": "GestionClientes/Oportunidades",
        "productos": "GestionClientes/Productos", "referencias": "GestionClientes/Referencias"}


def _opciones_menu(page):
    return {k: page.locator(f"a[href*='SistemaWeb/{v}']").count() > 0 for k, v in ESTA.items()}


@pytest.fixture
def dueno(page, ev):
    login(page, *C.CUENTA_1)
    return page


def _sesion_usuario(browser, correo, clave):
    ctx = browser.new_context(viewport={"width": 1366, "height": 800})
    p = ctx.new_page()
    login(p, correo, clave)
    return ctx, p


def test_CP_012_menu_solo_gestion_prospectos(dueno, ev, browser):
    page = dueno
    eliminar_usuario(page, C.CRM_1)
    crear_usuario(page, "TST Usuario Restringido 1", C.CRM_1, C.CLAVE_CRM, modulos_todo=[GESTION],
                  pagina_inicio="Gestor de prospectos")
    expect(notificacion(page, "Realizado")).to_contain_text("Usuario agregado exitosamente a la cuenta")
    ctx = None
    try:
        page.wait_for_url(re.compile(r"/Usuarios$"), timeout=15000)
        buscar_usuario(page, C.CRM_1)
        expect(fila_usuario(page, C.CRM_1)).to_contain_text("Otro")
        ev.paso("cargo Otro en el listado")
        ctx, p2 = _sesion_usuario(browser, C.CRM_1, C.CLAVE_CRM)
        assert "GestionClientes/Prospectos" in p2.url, f"Inicio inesperado: {p2.url}"
        ruta_captura = ev.carpeta / "50_menu_usuario_restringido.png"
        p2.screenshot(path=str(ruta_captura))
        with open(ruta_captura, "rb") as f:
            allure.attach(f.read(), name=f"Captura 50_menu_usuario_restringido", attachment_type=allure.attachment_type.PNG)
        op = _opciones_menu(p2)
        assert all(op.values()), f"Opciones de Gestion de prospectos faltantes: {op}"
        assert p2.locator("a[href*='SistemaWeb/EmailMarketing']").count() == 0, "Aparece Email Marketing"
        assert p2.locator("a[href*='SistemaWeb/GestionClientes/Reporte']").count() == 0, "Aparece Reportes"
    finally:
        if ctx:
            ctx.close()
        eliminar_usuario(page, C.CRM_1)


def test_CP_013_permiso_retirado(dueno, ev, browser):
    page = dueno
    eliminar_usuario(page, C.CRM_2)
    crear_usuario(page, "TST Usuario Restringido 2", C.CRM_2, C.CLAVE_CRM,
                  submenus={GESTION: ["SysWebGClientesProspectos", "Calendario", "SysWebGClientesClientes"]},
                  pagina_inicio="Gestor de prospectos")
    expect(notificacion(page, "Realizado")).to_contain_text("Usuario agregado exitosamente a la cuenta")
    ctx = None
    try:
        ctx, p2 = _sesion_usuario(browser, C.CRM_2, C.CLAVE_CRM)
        antes = _opciones_menu(p2)
        ruta_captura = ev.carpeta / "50_menu_antes.png"
        p2.screenshot(path=str(ruta_captura))
        with open(ruta_captura, "rb") as f:
            allure.attach(f.read(), name=f"Captura 50_menu_antes", attachment_type=allure.attachment_type.PNG)
        assert antes["prospectos"] and antes["calendario"] and antes["clientes"], f"Menu inicial: {antes}"
        cerrar_sesion(p2)
        p2.wait_for_url(re.compile("/Acceso"))
        ir_usuarios(page)
        buscar_usuario(page, C.CRM_2)
        fila_usuario(page, C.CRM_2).locator("a[data-original-title='Editar']").click()
        page.wait_for_url(re.compile(r"/Usuarios/Editar/"))
        page.locator("a[href='#SysWebGestionClientes']").click()
        page.wait_for_timeout(500)
        chk = page.locator("input.check-todos-submenu[value='Calendario']")
        chk.locator("xpath=ancestor::div[contains(@class,'panel-heading')][1]").locator("button.btn-danger").click()
        ev.paso("Calendario desmarcado")
        page.locator("#btnAgregar").click()
        expect(notificacion(page, "Realizado")).to_contain_text("Usuario modificado exitosamente")
        ev.paso("notificacion de modificacion")
        login(p2, C.CRM_2, C.CLAVE_CRM)
        despues = _opciones_menu(p2)
        ruta_captura = ev.carpeta / "51_menu_despues.png"
        p2.screenshot(path=str(ruta_captura))
        with open(ruta_captura, "rb") as f:
            allure.attach(f.read(), name=f"Captura 51_menu_despues", attachment_type=allure.attachment_type.PNG)
        assert despues["prospectos"] and despues["clientes"], f"Menu final: {despues}"
        assert not despues["calendario"], f"Calendario sigue visible: {despues}"
    finally:
        if ctx:
            ctx.close()
        eliminar_usuario(page, C.CRM_2)


def test_CP_014_sin_permiso_email_marketing(dueno, ev, browser):
    page = dueno
    eliminar_usuario(page, C.CRM_1)
    crear_usuario(page, "TST Usuario Restringido 1", C.CRM_1, C.CLAVE_CRM, modulos_todo=[GESTION],
                  pagina_inicio="Gestor de prospectos")
    expect(notificacion(page, "Realizado")).to_contain_text("Usuario agregado exitosamente a la cuenta")
    ctx = None
    try:
        ctx, p2 = _sesion_usuario(browser, C.CRM_1, C.CLAVE_CRM)
        p2.goto(f"{C.URL}/SistemaWeb/EmailMarketing/Configuracion/Perfiles/")
        p2.wait_for_load_state("load")
        ruta_captura = ev.carpeta / "50_url_perfiles_correo.png"
        p2.screenshot(path=str(ruta_captura))
        with open(ruta_captura, "rb") as f:
            allure.attach(f.read(), name=f"Captura 50_url_perfiles_correo", attachment_type=allure.attachment_type.PNG)
        (ev.carpeta / "url_final.txt").write_text(p2.url, encoding="utf-8")
        assert "EmailMarketing/Configuracion/Perfiles" not in p2.url or p2.get_by_text(
            re.compile("Todavía no tienes acceso")).count() > 0, f"Se mostro Email Marketing en {p2.url}"
        expect(p2.get_by_role("button", name=re.compile("^Crear$"))).to_have_count(0)
    finally:
        if ctx:
            ctx.close()
        eliminar_usuario(page, C.CRM_1)


# ---------------------------------------------------------------- CP-015 - ronda 2
from lib.helpers_grupoC import browser_context_args  # noqa: E402,F401  (agente de escritorio)
from lib.helpers_ronda2 import (UA_ESCRITORIO, buscar_y_filas, crear_prospecto, eliminar_prospecto,  # noqa: E402
                                listado, preparar_prerrequisitos, RUTA_PROSPECTOS)

P_RESTRINGIDO = "TST Prospecto Asignado Restringido"
P_DUENO = "TST Prospecto Asignado Dueno"


def test_CP_015_visibilidad_de_prospectos_por_usuario(page, ev, browser):
    login(page, *C.CUENTA_1)
    preparar_prerrequisitos(page)
    for n in (P_RESTRINGIDO, P_DUENO):
        eliminar_prospecto(page, n)
    eliminar_usuario(page, C.CRM_1)
    ctx = None
    try:
        crear_usuario(page, "TST Usuario Restringido 1", C.CRM_1, C.CLAVE_CRM, modulos_todo=[GESTION],
                      pagina_inicio="Gestor de prospectos")
        expect(notificacion(page, "Realizado")).to_contain_text("Usuario agregado exitosamente a la cuenta")
        ev.paso("usuario restringido creado")
        assert "ingresado exitosamente" in crear_prospecto(page, P_RESTRINGIDO, "7000-0001", asignado="TST Usuario Restringido 1")
        assert "ingresado exitosamente" in crear_prospecto(page, P_DUENO, "7000-0002")
        listado(page, RUTA_PROSPECTOS)
        filas_dueno = buscar_y_filas(page, "TST Prospecto Asignado")
        ev.paso("vista del dueno")
        n_dueno = filas_dueno.count()
        ctx = browser.new_context(user_agent=UA_ESCRITORIO, viewport={"width": 1366, "height": 900})
        p2 = ctx.new_page()
        login(p2, C.CRM_1, C.CLAVE_CRM)
        listado(p2, RUTA_PROSPECTOS)
        filas_u = buscar_y_filas(p2, "TST Prospecto Asignado")
        ruta_captura = ev.carpeta / "vista_usuario_restringido.png"
        p2.screenshot(path=str(ruta_captura))
        with open(ruta_captura, "rb") as f:
            allure.attach(f.read(), name=f"Captura vista_usuario_restringido", attachment_type=allure.attachment_type.PNG)
        n_u = filas_u.count()
        textos = [t.replace("\n", " ") for t in filas_u.all_inner_texts()]
        assert n_dueno == 2, f"El dueno ve {n_dueno} filas (esperado 2)"
        assert n_u == 1 and "Restringido" in textos[0], f"El usuario restringido ve {n_u} fila(s): {textos} (esperado solo 'Asignado Restringido')"
    finally:
        if ctx:
            ctx.close()
        for n in (P_RESTRINGIDO, P_DUENO):
            try:
                eliminar_prospecto(page, n)
            except Exception:
                pass
        try:
            eliminar_usuario(page, C.CRM_1)
        except Exception:
            pass
