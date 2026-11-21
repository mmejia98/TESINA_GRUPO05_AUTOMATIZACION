"""Script 10 - CRM: clientes (M-04). CP-119..CP-123, CP-125..CP-127, CP-138.
Manual: CP-124 (venta sin producto)."""
import re
import pytest, allure
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import login
from lib.helpers_grupoC import *  # noqa: F401,F403
from lib.helpers_limpieza import limpieza_exacta

SERV = "TST Servicio 001"
REF = "TST Referencia 001"


@pytest.fixture
def sesion(page, ev):
    login(page, *C.CUENTA_1)
    return page


@pytest.fixture(autouse=True)
def _limpieza(request):
    """Cada caso borra, antes y después, los prospectos/clientes TST con los nombres exactos que usa (repetibilidad)."""
    yield from limpieza_exacta(request)


@pytest.fixture
def base(sesion):
    asegurar_producto(sesion, SERV)
    asegurar_referencia(sesion, REF)
    return sesion


def _filas_cliente(page, texto):
    listado(page, RUTA_CLIENTES)
    return buscar_y_filas(page, texto)


# REVISAR: selector del calendario de '¿Cliente desde?' sin verificar (td.today).
def elegir_hoy(f, selector_input="input[name='fecha_creacion']"):
    """«¿Cliente desde?» es un bootstrap-datetimepicker montado en `#fechaCreacion` (input-group) con el campo readonly:
    se abre con el icono de calendario y «hoy» es `td.day.today`. Respaldo: fijar la fecha por la API del componente."""
    try:
        f.locator("#fechaCreacion .input-group-addon").first.click(timeout=8000)
        f.locator(".bootstrap-datetimepicker-widget td.day.today").first.click(timeout=8000)
    except Exception:
        f.evaluate("() => { const dp = jQuery('#fechaCreacion').data('DateTimePicker'); if (dp) dp.date(moment()); }")
    pausa(f, 300)
    assert f.locator(selector_input).input_value().strip(), "No se pudo fijar la fecha «Cliente desde»"


def abrir_form_cliente(page):
    listado(page, RUTA_CLIENTES)
    with page.context.expect_page() as nueva:
        page.locator("#iconoAgregar, a.btnAgregar").first.click()
    f = nueva.value
    f.wait_for_load_state("load")
    f.wait_for_selector("#frmAgregar", timeout=20000)
    pausa(f, 1500)
    return f


def completar_form_cliente(f, contacto, telefono, con_fecha=True, producto=None, cantidad="1", precio=None, referencia=REF):
    if contacto:
        f.locator("input[name='contacto']").fill(contacto)
    if telefono:
        f.locator("input[name='telefono-in']").fill(telefono)
        f.locator("input[name='telefono-in']").blur()
    if con_fecha:
        elegir_hoy(f)
    if referencia:
        seleccionar_selectpicker(f, "#referencias_id", referencia)
    elegir_vendedor(f)
    if producto:
        try:
            f.locator("#chProductoSSi").check(timeout=5000)
        except Exception:                      # radio con estilo personalizado: se pulsa su etiqueta o por JavaScript
            f.evaluate("() => { const r = document.querySelector('#chProductoSSi'); r.checked = true; jQuery(r).trigger('click'); jQuery(r).trigger('change'); }")
        pausa(f, 500)
        agregar_producto_a_form(f, producto, cantidad, precio)


def alta_cliente(page, contacto, telefono, **kw):
    f = abrir_form_cliente(page)
    completar_form_cliente(f, contacto, telefono, **kw)
    f.locator("#btnAgregar").click()
    try:
        txt = esperar_notificacion(f, "ingresado exitosamente|exitosamente", timeout=20000)
    except Exception:
        txt = pnotify_textos(f)
    pausa(f, 3500)
    if not f.is_closed():
        f.close()
    return txt


def asegurar_cliente(page, contacto, telefono, **kw):
    if _filas_cliente(page, contacto).count() == 0:
        alta_cliente(page, contacto, telefono, **kw)


def _ficha(page, filas):
    with page.context.expect_page() as nueva:
        filas.first.locator("a[data-original-title='Información completa']").click()
    f = nueva.value
    f.wait_for_load_state("load")
    pausa(f, 2500)
    return f


def _historial_compras(f) -> str:
    try:
        f.get_by_text(re.compile("Historial de compras", re.I)).first.click()
        pausa(f, 1500)
    except Exception:
        pass
    return f.locator("body").inner_text()


def test_CP_119_alta_con_producto(base, ev):
    page = base
    f = abrir_form_cliente(page)
    completar_form_cliente(f, "TST Cliente 201", "7123 4201", producto=SERV, cantidad="1", precio="100")
    ruta_captura = ev.carpeta / "01_formulario.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_formulario", attachment_type=allure.attachment_type.PNG)
    f.locator("#btnAgregar").click()
    txt = esperar_notificacion(f, "exitosamente")
    ruta_captura = ev.carpeta / "02_notificacion.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 02_notificacion", attachment_type=allure.attachment_type.PNG)
    pausa(f, 3500)
    if not f.is_closed():
        f.close()
    assert "El cliente ha sigo ingresado exitosamente!" in txt, f"Texto obtenido: {txt!r} (esperado con errata literal)"
    filas = _filas_cliente(page, "TST Cliente 201")
    assert filas.count() == 1
    ficha = _ficha(page, filas)
    cuerpo = _historial_compras(ficha)
    ruta_captura = ev.carpeta / "03_historial-de-compras.png"
    ficha.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 03_historial-de-compras", attachment_type=allure.attachment_type.PNG)
    assert "TST Servicio 001" in cuerpo
    ficha.close()


def test_CP_120_sin_nombre(base, ev):
    page = base
    f = abrir_form_cliente(page)
    completar_form_cliente(f, "", "7123 4202")
    f.locator("#btnAgregar").click()
    pausa(f, 2000)
    ruta_captura = ev.carpeta / "01_validacion.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_validacion", attachment_type=allure.attachment_type.PNG)
    msg = f.locator("#errcontacto").inner_text().strip()
    textos = pnotify_textos(f)
    f.close()
    assert msg == "Este campo es obligatorio.", f"Mensaje: {msg!r}"
    assert "exitosamente" not in textos


def test_CP_121_sin_cliente_desde(base, ev):
    page = base
    f = abrir_form_cliente(page)
    completar_form_cliente(f, "TST Cliente 203", "7123 4203", con_fecha=False)
    f.locator("#btnAgregar").click()
    pausa(f, 2000)
    ruta_captura = ev.carpeta / "01_validacion.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_validacion", attachment_type=allure.attachment_type.PNG)
    msg = f.locator("#errfecha_creacion").inner_text().strip()
    f.close()
    assert msg == "Este campo es obligatorio.", f"Mensaje: {msg!r}"
    assert _filas_cliente(page, "TST Cliente 203").count() == 0


def test_CP_122_telefono_repetido(base, ev):
    page = base
    asegurar_cliente(page, "TST Cliente 204", "7123 4204")
    f = abrir_form_cliente(page)
    f.locator("input[name='contacto']").fill("TST Cliente 204B")
    f.locator("input[name='telefono-in']").fill("7123 4204")
    f.locator("input[name='telefono-in']").press("Tab")
    dlg = f.locator(".bootstrap-dialog:visible")
    expect(dlg).to_contain_text("Coincidencia de Datos", timeout=15000)
    ruta_captura = ev.carpeta / "01_coincidencia-de-datos.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_coincidencia-de-datos", attachment_type=allure.attachment_type.PNG)
    dlg.get_by_role("button", name=re.compile("Eliminar Mensaje", re.I)).click()
    elegir_hoy(f)
    seleccionar_selectpicker(f, "#referencias_id", REF)
    elegir_vendedor(f)
    f.locator("#btnAgregar").click()
    esperar_notificacion(f, "exitosamente")
    pausa(f, 3500)
    if not f.is_closed():
        f.close()
    filas = _filas_cliente(page, "TST Cliente 204")
    ev.paso("dos filas")
    assert filas.count() == 2


def test_CP_123_editar_cliente(base, ev):
    page = base
    asegurar_cliente(page, "TST Cliente 205", "7123 4205")
    filas = _filas_cliente(page, "TST Cliente 205")
    with page.context.expect_page() as nueva:
        filas.first.locator("a[data-original-title='Editar información']").click()
    e = nueva.value
    e.wait_for_load_state("load")
    pausa(e, 2000)
    e.locator("input[name='contacto']").fill("TST Cliente 205 Editado")
    e.locator("#btnEditar:visible, #btnAgregar:visible").first.click()   # en la edición el botón se llama «Editar» (la matriz dice «guardar»)
    txt = esperar_notificacion(e, "exitosamente")
    pausa(e, 3500)
    if not e.is_closed():
        e.close()
    assert "El cliente ha sigo editado exitosamente!" in txt, f"Texto obtenido: {txt!r} (esperado con errata literal)"
    assert _filas_cliente(page, "TST Cliente 205 Editado").count() == 1
    ev.paso("fila editada")


def _agregar_venta(page, filas, producto, cantidad, precio):
    with page.context.expect_page() as nueva:
        filas.first.locator("a[data-original-title='Agregar Venta Nueva']").click()
    v = nueva.value
    v.wait_for_load_state("load")
    v.wait_for_selector("#frmAgregar", timeout=20000)
    v.wait_for_timeout(1500)
    agregar_producto_a_form(v, producto, cantidad, precio)
    return v


def test_CP_125_venta_dos_unidades(base, ev):
    page = base
    asegurar_cliente(page, "TST Cliente 208", "7123 4208")
    filas = _filas_cliente(page, "TST Cliente 208")
    v = _agregar_venta(page, filas, SERV, "2", "100")
    assert v.locator("input.nmTT").input_value().replace(",", "").startswith("200")
    ruta_captura = ev.carpeta / "01_venta.png"
    v.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_venta", attachment_type=allure.attachment_type.PNG)
    v.locator("#btnAgregar").click()
    txt = esperar_notificacion(v, "Venta agregada")
    v.wait_for_timeout(3500)
    if not v.is_closed():
        v.close()
    assert "Venta agregada exitosamente!" in txt, txt
    ficha = _ficha(page, _filas_cliente(page, "TST Cliente 208"))
    cuerpo = _historial_compras(ficha)
    ruta_captura = ev.carpeta / "02_historial.png"
    ficha.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 02_historial", attachment_type=allure.attachment_type.PNG)
    ficha.close()
    assert "TST Servicio 001" in cuerpo and "200" in cuerpo


# REVISAR: texto del boton de confirmacion del dialogo de eliminacion sin verificar.
def _eliminar_cliente(page, filas):
    filas.first.locator("a[data-original-title='Eliminar cliente']").click()
    dlg = page.locator(".bootstrap-dialog:visible")
    expect(dlg).to_contain_text("eliminación de este cliente")
    dlg.get_by_role("button", name=re.compile("Eliminar|Si|Sí|Confirmar|Proceder", re.I)).last.click()


def test_CP_126_eliminar_con_compras(base, ev):
    page = base
    if _filas_cliente(page, "TST Cliente 209").count() == 0:
        alta_cliente(page, "TST Cliente 209", "7123 4209", producto=SERV, cantidad="1", precio="100")
    _eliminar_cliente(page, _filas_cliente(page, "TST Cliente 209"))
    txt = esperar_notificacion(page, "eliminado")
    ev.paso("notificacion")
    assert "Cliente eliminado exitosamente." in txt, txt
    page.wait_for_timeout(1500)
    assert _filas_cliente(page, "TST Cliente 209").count() == 0
    buscar_global_cliente(page, "TST Cliente 209")
    ev.paso("busqueda global")
    assert "TST Cliente 209" not in page.locator(".bootstrap-dialog:visible").inner_text()


def test_CP_127_eliminar_sin_compras(base, ev):
    page = base
    asegurar_cliente(page, "TST Cliente 210", "7123 4210")
    _eliminar_cliente(page, _filas_cliente(page, "TST Cliente 210"))
    txt = esperar_notificacion(page, "no se pudo eliminar|eliminado")
    ev.paso("notificacion")
    assert "El cliente no se pudo eliminar." in txt, txt
    page.wait_for_timeout(1000)
    assert _filas_cliente(page, "TST Cliente 210").count() == 1


# REVISAR: boton 'Buscar' del popup de busqueda global y tabla de resultados sin verificar.
def buscar_global_cliente(page, texto, por="Nombre cliente"):
    page.locator("a.btn-global, button.btn-global").first.click()
    dlg = page.locator(".bootstrap-dialog:visible")
    expect(dlg).to_be_visible()
    dlg.get_by_text(por, exact=True).first.click()
    dlg.locator("#nombre").fill(texto)
    dlg.get_by_role("button", name=re.compile("^Buscar", re.I)).last.click()
    page.wait_for_timeout(2500)
    return dlg


def test_CP_138_busqueda_global_sqli(base, ev):
    page = base
    asegurar_cliente(page, "TST Cliente 211", "7123 4211")
    listado(page, RUTA_CLIENTES)
    respuestas = []
    page.on("response", lambda r: respuestas.append(r.status) if "BusquedaGlobal" in r.url else None)
    dlg = buscar_global_cliente(page, "' OR '1'='1")
    ev.paso("inyeccion SQL")
    cuerpo = dlg.inner_text()
    assert not re.search(r"(?i)sql|syntax|exception|stack", cuerpo), f"Mensaje tecnico visible: {cuerpo[:200]!r}"
    assert all(s < 500 for s in respuestas), f"Respuestas de error: {respuestas}"
    assert dlg.locator("table tbody tr:not(:has(td.dataTables_empty))").count() == 0, "La inyeccion devolvio filas"
    dlg.locator("#nombre").fill("TST Cliente 211")
    dlg.get_by_role("button", name=re.compile("^Buscar", re.I)).last.click()
    page.wait_for_timeout(2500)
    ev.paso("busqueda legitima")
    assert dlg.locator("table tbody tr:not(:has(td.dataTables_empty))").filter(has_text="TST Cliente 211").count() == 1
