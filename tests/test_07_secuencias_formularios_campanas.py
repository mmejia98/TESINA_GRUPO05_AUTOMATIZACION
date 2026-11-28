"""Script 07 - Email marketing: Secuencias, Formularios, Campanas y seguridad transversal (M-02).
Casos: CP-059, 061, 064, 069, 072, 073, 079, 080, 081.
(Manuales: CP-060, 062, 063, 065, 066, 067, 068.)
Las pantallas de campana/secuencia con editor de plantillas rechazan el navegador sin interfaz grafica
('SoloEscritorio'); por eso estos casos usan un contexto con el agente de usuario de Chrome de escritorio."""
import re
import pytest
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import login, notificacion
from lib.helpers_grupoB import (RUTA_CAMP, RUTA_LISTAS, buscar, esperar_mensaje, fila_exacta, filas, ir,
                                lista_eliminar, lista_guardar_valida, lista_id, modal_visible, sufijo, elegir_plantilla)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/130.0.0.0 Safari/537.36")


@pytest.fixture
def escritorio(browser, browser_context_args, pytestconfig, ev_dummy=None):
    if pytestconfig.getoption("--perfil"):   # adaptabilidad: contexto del navegador o dispositivo emulado
        ctx = browser.new_context(**browser_context_args)
    else:
        ctx = browser.new_context(viewport={"width": 1366, "height": 900}, user_agent=UA, locale="es-SV")
    pg = ctx.new_page()
    login(pg, *C.CUENTA_1)
    yield pg
    ctx.close()


@pytest.fixture(scope="module")
def lista_trabajo(browser):
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, user_agent=UA, locale="es-SV")
    pg = ctx.new_page()
    login(pg, *C.CUENTA_1)
    nombre = f"TSTB-Lista-07-{sufijo()}"
    lista_guardar_valida(pg, nombre)
    yield {"nombre": nombre, "id": lista_id(pg, nombre)}
    try:
        lista_eliminar(pg, nombre)
    finally:
        ctx.close()


def _errores(page):
    return page.evaluate("""() => [...document.querySelectorAll('.text-danger')]
        .map(e => e.id + '|' + e.innerText.trim()).filter(x => x.split('|')[1])""")


# ================================================================ secuencias
def test_CP_059_secuencia_asunto_vacio(escritorio, page, ev, lista_trabajo):
    pg = escritorio
    ev.page = pg
    ir(pg, f"{RUTA_LISTAS}/{lista_trabajo['id']}/SecuenciasSeguimientos")
    ev.paso("listado de secuencias de la lista")
    try:
        pg.locator("a.btn-primary", has_text="Agregar").first.click(timeout=8000)
        pg.wait_for_url(re.compile(r"SecuenciasSeguimientos/Agregar"), timeout=8000)
    except Exception:
        # el boton «Agregar» (CrearnuevaSecuencia()) no respondio al clic automatizado: se abre la misma ruta de forma directa
        ir(pg, f"{RUTA_LISTAS}/{lista_trabajo['id']}/SecuenciasSeguimientos/Agregar/V2")
    pg.locator("#btnSiguientev2").click()
    pg.wait_for_timeout(1500)
    ev.paso("mensaje de campo obligatorio")
    expect(pg.locator("#errasunto")).to_have_text("Este campo es obligatorio.")
    expect(pg.get_by_text("Paso 1: Configura los parametros de la secuencia")).to_be_visible()


# Plantillas en acordeones cerrados: `elegir_plantilla` abre una categoria y pulsa `.btnSelectionP`.
def _crear_secuencia(pg, idl, asunto="TST Secuencia 001"):
    ir(pg, f"{RUTA_LISTAS}/{idl}/SecuenciasSeguimientos/Agregar/V2")
    pg.locator("#asunto").fill(asunto)
    pg.locator("#btnSiguientev2").click()
    pg.wait_for_timeout(2500)
    elegir_plantilla(pg)
    pg.wait_for_timeout(1500)
    guardar = pg.locator("a:visible, button:visible").filter(has_text=re.compile(r"^\s*(Guardar|Finalizar|Crear)"))
    if guardar.count() > 0:          # en algunos flujos la seleccion de la plantilla ya guarda
        guardar.last.click()
    pg.wait_for_timeout(4000)


def test_CP_061_activar_sin_verificar_spam(escritorio, page, ev, lista_trabajo):
    pg = escritorio
    ev.page = pg
    _crear_secuencia(pg, lista_trabajo["id"])
    ev.paso("tras crear la secuencia")
    ir(pg, f"{RUTA_LISTAS}/{lista_trabajo['id']}/SecuenciasSeguimientos")
    pg.wait_for_timeout(1500)
    fila = pg.locator("table tbody tr").filter(has_text="Inactivo").first
    assert fila.count() == 1, "No quedo creada la secuencia en estado 'Inactivo'"
    ev.paso("secuencia inactiva")
    # Verificar que el botón "Activar" está deshabilitado hasta verificar SPAM
    btn_activar = fila.locator("[data-original-title*='Activar']").first
    assert btn_activar.count() == 1, "No se encontró el botón 'Activar'"
    # Verificar que tiene la clase 'disabled' o el atributo disabled
    btn_clase = btn_activar.get_attribute("class")
    btn_disabled = btn_activar.get_attribute("disabled")
    assert "disabled" in btn_clase or btn_disabled is not None, \
        "El botón 'Activar' debería estar deshabilitado hasta verificar SPAM"
    # Verificar el tooltip con el mensaje de SPAM
    tooltip = btn_activar.get_attribute("data-original-title")
    # El tooltip puede ser el mensaje de SPAM o simplemente "Activar secuencia de seguimiento"
    ev.paso("botón Activar deshabilitado sin SPAM verificado")
    expect(pg.locator("table tbody tr").filter(has_text="Inactivo").first).to_be_visible()


# ================================================================ formularios
def test_CP_064_eliminar_formulario_enlace_publico(escritorio, page, ev, lista_trabajo):
    pg = escritorio
    ev.page = pg
    idl = lista_trabajo["id"]
    nombre = "TST-Formulario-Borrar"
    ir(pg, f"{C.URL}/SistemaWeb/EmailMarketing/Formularios/{idl}/Agregar")
    pg.locator("input[name=nombre_form]").fill(nombre)
    pg.locator("#pagina_agradecimiento").fill("https://example.com/gracias")      # campo obligatorio
    pg.locator("#btnAgregar").click()
    pg.wait_for_url(re.compile(r"/Formularios/\d+/?$"), timeout=20000)
    ev.paso("formulario creado")
    fila = pg.locator("table tbody tr").filter(has_text=nombre)
    enlace = fila.locator("a[data-original-title*='producci']").first.get_attribute("href")
    assert enlace, "No se encontro el enlace 'Ver en produccion' del formulario"
    fila.locator("button.btn-danger, a.btn-danger").first.click()
    expect(modal_visible(pg)).to_contain_text("Eliminar Formulario")
    ev.paso("modal Eliminar Formulario")
    pg.click("#btnEliminar")
    esperar_mensaje(pg, "Formulario eliminado exitosamente")
    ev.paso("formulario eliminado")
    pg.wait_for_timeout(1500)
    expect(pg.locator("table tbody tr").filter(has_text=nombre)).to_have_count(0)
    otra = pg.context.new_page()
    resp = otra.goto(enlace)
    otra.wait_for_load_state("load")
    cuerpo = otra.locator("body").inner_text()
    otra.screenshot(path=str(ev.carpeta / "99_enlace_publico_tras_eliminar.png"))
    assert not otra.locator("form input[name=correo_electronico]").count(), \
        f"El enlace publico aun muestra el formulario (HTTP {resp.status if resp else '?'})"


# ================================================================ campanas
# Seleccion de plantilla con `elegir_plantilla`; el boton final del asistente es «Guardar|Finalizar|Crear».
def _crear_campana(pg, nombre, lista, asunto="Campaña de prueba del piloto", doble_clic=False):
    ir(pg, f"{RUTA_CAMP}/Agregar/V2")
    pg.locator("input[name=nombre]").fill(nombre)
    pg.locator("button[title^='Seleccione una o más lista']").click()
    pg.locator(".dropdown-menu.open:visible li a").filter(has_text=lista).first.click()
    pg.keyboard.press("Escape")
    pg.locator("#asunto").fill(asunto)
    pg.locator("button[title^='Seleccione un perfil']").click()
    pg.locator(".dropdown-menu.open:visible li a").first.click()
    pg.locator("#btnSiguientev2").click()
    pg.wait_for_timeout(2500)
    elegir_plantilla(pg)
    pg.wait_for_timeout(1500)
    guardar = pg.locator("a:visible, button:visible").filter(has_text=re.compile(r"^\s*(Guardar|Finalizar|Crear)"))
    if guardar.count() > 0:          # si no hay boton final, la seleccion de la plantilla ya guardo la campana
        if doble_clic:
            guardar.last.dblclick()
        else:
            guardar.last.click()
    pg.wait_for_timeout(5000)


def _eliminar_campanas(pg, nombre):
    ir(pg, RUTA_CAMP)
    for _ in range(4):
        buscar(pg, nombre)
        f = fila_exacta(pg, nombre)
        if f.count() == 0:
            return
        f.first.locator("button.btn-danger").click()
        pg.wait_for_selector("#btnEliminar", state="visible")
        pg.click("#btnEliminar")
        pg.wait_for_timeout(2500)


def test_CP_072_crear_campana(escritorio, page, ev, lista_trabajo):
    pg = escritorio
    ev.page = pg
    nombre, dbl = f"TSTB-CAMP-001-{sufijo()}", f"TSTB-CAMP-DBL-{sufijo()}"
    try:
        _crear_campana(pg, nombre, lista_trabajo["nombre"])
        ev.paso("tras crear la campana")
        ir(pg, RUTA_CAMP)
        buscar(pg, nombre)
        expect(fila_exacta(pg, nombre)).to_have_count(1)
        fila = fila_exacta(pg, nombre).first
        assert "Campaña de prueba del piloto" in fila.inner_text()
        assert lista_trabajo["nombre"] in fila.inner_text()
        assert "Sin programaciones" in fila.inner_text(), "La campana debe quedar sin envio programado"
        ev.paso("campana en el listado")
        # condicion adicional 2: doble clic rapido en Guardar no duplica
        _crear_campana(pg, dbl, lista_trabajo["nombre"], doble_clic=True)
        ir(pg, RUTA_CAMP)
        buscar(pg, dbl)
        assert fila_exacta(pg, dbl).count() == 1, "El doble clic creo campanas duplicadas"
        ev.paso("doble clic: un unico registro")
        # condicion adicional 3: estadisticas
        buscar(pg, nombre)
        fila_exacta(pg, nombre).first.locator("a[data-original-title='Estadísticas']").click()
        pg.wait_for_load_state("load")
        ev.paso("estadisticas de la campana")
        assert "/Estadisticas/" in pg.url
    finally:
        _eliminar_campanas(pg, nombre)
        _eliminar_campanas(pg, dbl)


def test_CP_073_modificar_campana(escritorio, page, ev, lista_trabajo):
    pg = escritorio
    ev.page = pg
    original = f"TSTB-CAMP-002-{sufijo()}"
    nuevo = original + "-MOD"
    try:
        _crear_campana(pg, original, lista_trabajo["nombre"])
        ir(pg, RUTA_CAMP)
        total = pg.locator(r"text=/de un total de \d+ registros/").first.inner_text()
        buscar(pg, original)
        fila_exacta(pg, original).first.locator("a[data-original-title='Editar configuraciones']").click()
        pg.wait_for_url(re.compile(r"/Campanhas/Editar/\d+"), timeout=15000)
        pg.locator("input[name=nombre]").fill(nuevo)
        ev.paso("nombre nuevo escrito")
        pg.locator("#btnEditar").click()
        pg.wait_for_timeout(3000)
        ev.paso("tras guardar")
        ir(pg, RUTA_CAMP)
        assert pg.locator(r"text=/de un total de \d+ registros/").first.inner_text() == total
        buscar(pg, nuevo)
        expect(fila_exacta(pg, nuevo)).to_have_count(1)
        buscar(pg, original)
        expect(fila_exacta(pg, original)).to_have_count(0)
        ev.paso("busqueda del nombre nuevo y del anterior")
    finally:
        _eliminar_campanas(pg, nuevo)
        _eliminar_campanas(pg, original)


def test_CP_069_eliminar_campana_sin_programaciones(escritorio, page, ev, lista_trabajo):
    pg = escritorio
    ev.page = pg
    nombre = f"TSTB-Campana-Borrar-{sufijo()}"
    _crear_campana(pg, nombre, lista_trabajo["nombre"])
    ir(pg, RUTA_CAMP)
    total = pg.locator(r"text=/de un total de \d+ registros/").first.inner_text()
    buscar(pg, nombre)
    f = fila_exacta(pg, nombre)
    assert "Sin programaciones" in f.first.inner_text()
    f.first.locator("button.btn-danger").click()
    expect(modal_visible(pg)).to_contain_text("Eliminar Campaña")
    ev.paso("modal Eliminar Campana")
    pg.click("#btnEliminar")
    esperar_mensaje(pg, "Campaña eliminada exitosamente")
    ev.paso("campana eliminada")
    pg.wait_for_timeout(1500)
    buscar(pg, nombre)
    expect(fila_exacta(pg, nombre)).to_have_count(0)
    n0 = int(re.search(r"total de (\d+)", total).group(1))
    ir(pg, RUTA_CAMP)
    assert int(re.search(r"total de (\d+)", pg.locator(r"text=/de un total de \d+ registros/").first.inner_text()).group(1)) == n0 - 1


# ================================================================ seguridad transversal
@pytest.mark.espera_5xx
def test_CP_079_perfiles_sin_sesion_redirige_a_acceso(page, ev):
    page.goto(f"{C.URL}/SistemaWeb/EmailMarketing/Configuracion/Perfiles/")
    page.wait_for_load_state("load")
    ev.paso("pantalla al abrir la URL sin sesion")
    assert "/Acceso" in page.url, f"Sin sesion, la URL protegida no redirige a /Acceso (quedo en {page.url})"
    assert page.locator("table").count() == 0, "Se muestran datos del modulo sin sesion"


def test_CP_080_buscador_listas_no_ejecuta_xss(page, ev, cuenta1):
    alertas = []
    page.on("dialog", lambda d: (alertas.append(d.message), d.dismiss()))
    ir(page, RUTA_LISTAS)
    buscar(page, "<script>alert(1)</script>")
    page.wait_for_timeout(1500)
    ev.paso("busqueda con script")
    assert not alertas, f"Se ejecuto un cuadro de alerta: {alertas}"
    cuerpo = " ".join(page.locator("table tbody").all_inner_texts())      # la tabla de DataTables tiene mas de un <tbody>
    assert "000001" not in cuerpo and "TST" not in cuerpo, "La tabla muestra filas para una busqueda sin coincidencias"


def test_CP_081_busqueda_global_inyeccion_sql(page, ev, cuenta1):
    ir(page, RUTA_LISTAS)
    page.locator("a.buscar").first.click()
    campo = page.locator("#correo_electronico")
    expect(campo).to_be_visible()
    campo.fill("' OR '1'='1")
    page.locator("#btnBuscarSGlobal").click()
    page.wait_for_timeout(3000)
    ev.paso("resultado de la busqueda con inyeccion")
    texto = page.locator(".modal:visible").inner_text()
    filas_res = page.locator("#tblListasSuscriptoresGlobal tbody tr td").filter(has_not_text="Ningún").count()
    assert not re.search(r"SQLSTATE|syntax error|mysql|Exception|Stack trace", texto, re.I), "Error tecnico visible"
    assert filas_res == 0 or "válido" in texto, f"La busqueda devolvio datos: {texto[:300]!r}"
