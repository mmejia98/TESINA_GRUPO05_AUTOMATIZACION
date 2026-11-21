"""Script 09 - CRM: prospectos y seguimientos (M-04). CP-099..CP-116, CP-118.
Manual: CP-117 (venta con inventario insuficiente), CP-169/170."""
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
    """Precondicion comun: servicio y referencia de prueba creados por la interfaz."""
    asegurar_producto(sesion, SERV)
    asegurar_referencia(sesion, REF)
    return sesion


def _filas_prospecto(page, texto):
    listado(page, RUTA_PROSPECTOS)
    return buscar_y_filas(page, texto)


def _intentar_alta(page, contacto, telefono, correo=None, **kw):
    f = abrir_form_prospecto(page)
    completar_form_prospecto(f, contacto, telefono, correo, **kw)
    guardar_form(f)
    pausa(f, 2500)
    return f


def _abrir_en_pestana(page, locator_enlace):
    with page.context.expect_page() as nueva:
        locator_enlace.click()
    p = nueva.value
    p.wait_for_load_state("load")
    p.wait_for_timeout(2000)
    return p


# ---------------------------------------------------------------- CP-099
def test_CP_099_buscar_cliente_correo_vacio(sesion, ev):
    page = sesion
    listado(page, RUTA_PROSPECTOS)
    page.locator("#iconoAgregar, a.btnAgregar").first.click()
    expect(page.get_by_role("button", name="Buscar cliente")).to_be_visible()
    ev.paso("popup buscar cliente")
    page.get_by_role("button", name="Buscar cliente").click()
    page.wait_for_timeout(800)
    ev.paso("mensaje de campo obligatorio")
    assert page.locator("#errcorreo_electronico").inner_text().strip() == "Este campo es obligatorio."
    expect(page.get_by_role("button", name="Buscar cliente")).to_be_visible()


# ---------------------------------------------------------------- altas negativas
# REVISAR: selectores del formulario de alta (#errcontacto, popup 'Agregar como nuevo', dialogo de productos) sin verificar contra la sandbox; confirmar tras la corrida.
def test_CP_100_alta_sin_nombre(base, ev):
    page = base
    f = _intentar_alta(page, "", "7123 4002")
    ruta_captura = ev.carpeta / "01_mensaje-bajo-nombre.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_mensaje-bajo-nombre", attachment_type=allure.attachment_type.PNG)
    msg = f.locator("#errcontacto").inner_text().strip()
    f.close()
    assert msg == "Este campo es obligatorio.", f"Mensaje bajo Nombre del contacto: {msg!r}"
    assert _filas_prospecto(page, "TST Prospecto 002").count() == 0


def test_CP_101_telefono_invalido(base, ev):
    page = base
    f = _intentar_alta(page, "TST Prospecto 003", "123")
    ruta_captura = ev.carpeta / "01_mensaje-telefono.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_mensaje-telefono", attachment_type=allure.attachment_type.PNG)
    textos = f.locator("#errtelefono").inner_text() + " " + pnotify_textos(f)
    f.close()
    assert re.search(r"El n.mero de tel.fono no es v.lido", textos, re.I), textos
    assert _filas_prospecto(page, "TST Prospecto 003").count() == 0


def test_CP_102_correo_invalido(base, ev):
    page = base
    f = _intentar_alta(page, "TST Prospecto 004", "7123 4004", "abc")
    ruta_captura = ev.carpeta / "01_mensaje-correo.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_mensaje-correo", attachment_type=allure.attachment_type.PNG)
    textos = f.locator("#errcorreo_electronico").inner_text() + " " + pnotify_textos(f)
    f.close()
    assert "El correo electronico no es un correo válido." in textos, textos
    assert _filas_prospecto(page, "TST Prospecto 004").count() == 0


def test_CP_103_nombre_300_caracteres(base, ev):
    page = base
    eliminar_prospecto(page, "TST-AAAA")      # restos de corridas anteriores (nombre propio de este caso)
    try:
        largo = "TST-" + "A" * 296
        assert len(largo) == 300
        f = _intentar_alta(page, largo, "7123 4005")
        ruta_captura = ev.carpeta / "01_resultado-guardado.png"
        f.screenshot(path=str(ruta_captura))
        with open(ruta_captura, "rb") as f:
            allure.attach(f.read(), name=f"Captura 01_resultado-guardado", attachment_type=allure.attachment_type.PNG)
        err = f.locator("#errcontacto").inner_text().strip()
        textos = pnotify_textos(f) + " " + err
        ok = "ingresado exitosamente" in textos
        rechazo = bool(err) or "error" in textos.lower()
        assert ok or rechazo, f"Salida no observable: {textos!r}"
        assert not re.search(r"(?i)sql|exception|stack|trace", textos), f"Mensaje tecnico visible: {textos!r}"
        pausa(f, 2500)
        if not f.is_closed():
            f.close()
        filas = _filas_prospecto(page, "TST-AAAA")
        ev.paso("listado")
        if ok:
            assert filas.count() >= 1, "El prospecto no aparece en el listado"
            # El listado acorta los textos largos al mostrarlos: el valor guardado se lee del formulario de edición.
            e = _abrir_en_pestana(page, filas.first.locator("a[data-original-title='Editar información']"))
            guardado = e.locator("input[name='contacto']").input_value()
            e.close()
            assert guardado == largo, f"El nombre se guardó con {len(guardado)} caracteres en vez de {len(largo)} (se truncó sin avisar)"
        else:
            assert filas.count() == 0
    finally:
        # el sistema trunca el nombre a 255 caracteres: se elimina por el prefijo propio de este caso (el unico que lo crea)
        eliminar_prospecto(page, "TST-AAAA")


# ---------------------------------------------------------------- alta exitosa
def test_CP_104_alta_exitosa(base, ev):
    page = base
    f = abrir_form_prospecto(page)
    completar_form_prospecto(f, "TST Prospecto 006", "7123 4006", "g5.prueba006@example.com")
    ruta_captura = ev.carpeta / "01_formulario-completo.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_formulario-completo", attachment_type=allure.attachment_type.PNG)
    guardar_form(f)
    txt = esperar_notificacion(f, "ingresado exitosamente")
    ruta_captura = ev.carpeta / "02_notificacion.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 02_notificacion", attachment_type=allure.attachment_type.PNG)
    pausa(f, 3500)
    if not f.is_closed():
        f.close()
    assert "¡El prospecto ha sido ingresado exitosamente!" in txt, txt
    filas = _filas_prospecto(page, "TST Prospecto 006")
    ev.paso("fila en el listado")
    assert filas.count() == 1
    t = " ".join(filas.first.locator("td").all_text_contents())   # text_content: incluye celdas que el diseño responsivo oculta
    assert re.sub(r"\D", "", t).count("71234006") >= 1, t
    assert "g5.prueba006@example.com" in t, t
    # El estado no aparece como texto: la fila Pendiente se pinta de amarillo (clase 'warning' de la tabla)
    assert "warning" in (filas.first.get_attribute("class") or ""), "La fila no está en estado Pendiente (fila amarilla)"


def test_CP_105_correo_duplicado(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 007", "7123 4007", "g5.dup007@example.com")
    f = abrir_form_prospecto(page)
    f.locator("input[name='contacto']").fill("TST Prospecto 007B")
    f.locator("input[name='telefono-in']").fill("7123 4107")
    f.locator("input[name='correo_electronico']").fill("g5.dup007@example.com")
    f.locator("input[name='correo_electronico']").press("Tab")
    dlg = f.locator(".bootstrap-dialog:visible")
    expect(dlg).to_contain_text("Coincidencia de Datos", timeout=15000)
    ruta_captura = ev.carpeta / "01_coincidencia-de-datos.png"
    f.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_coincidencia-de-datos", attachment_type=allure.attachment_type.PNG)
    assert "TST Prospecto 007" in dlg.inner_text()
    dlg.get_by_role("button", name=re.compile("Eliminar Mensaje", re.I)).click()
    agregar_producto_a_form(f, SERV)
    seleccionar_selectpicker(f, "#referencias_id", REF)
    elegir_vendedor(f)
    guardar_form(f)
    txt = esperar_notificacion(f, "ingresado exitosamente")
    pausa(f, 3500)
    if not f.is_closed():
        f.close()
    assert "¡El prospecto ha sido ingresado exitosamente!" in txt
    filas = _filas_prospecto(page, "g5.dup007@example.com")
    ev.paso("dos filas con el mismo correo")
    assert filas.count() == 2


def test_CP_106_doble_clic_guardar(base, ev):
    page = base
    f = abrir_form_prospecto(page)
    completar_form_prospecto(f, "TST Prospecto 008", "7123 4008")
    f.locator("#btnAgregar").dblclick(delay=100)
    pausa(f, 5000)
    if not f.is_closed():
        f.close()
    filas = _filas_prospecto(page, "TST Prospecto 008")
    ev.paso("filas del prospecto")
    assert filas.count() == 1, f"Se crearon {filas.count()} registros"


# ---------------------------------------------------------------- editar / filtrar / rechazar / eliminar
def test_CP_107_editar_prospecto(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 009", "7123 4009")
    filas = _filas_prospecto(page, "TST Prospecto 009")
    e = _abrir_en_pestana(page, filas.first.locator("a[data-original-title='Editar información']"))
    e.locator("input[name='contacto']").fill("TST Prospecto 009 Editado")
    e.locator("#btnEditar:visible, #btnAgregar:visible").first.click()   # en la edición el botón se llama «Editar» (la matriz dice «guardar»)
    txt = esperar_notificacion(e, "exitosamente")
    ruta_captura = ev.carpeta / "01_notificacion.png"
    e.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_notificacion", attachment_type=allure.attachment_type.PNG)
    pausa(e, 3500)
    if not e.is_closed():
        e.close()
    assert "El prospecto ha sigo ingresado exitosamente!" in txt, f"Texto obtenido: {txt!r} (esperado con errata literal de la matriz)"
    assert _filas_prospecto(page, "TST Prospecto 009 Editado").count() == 1
    ev.paso("fila editada")
    anteriores = buscar_y_filas(page, "TST Prospecto 009").all_inner_texts()
    assert not any(re.search(r"TST Prospecto 009(?! Editado)", t) for t in anteriores)


def test_CP_108_filtrar_busqueda(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 010A", "7123 4010")
    asegurar_prospecto(page, "TST Prospecto 010B", "7123 4011")
    listado(page, RUTA_PROSPECTOS)
    ev.paso("listado completo")
    filas = buscar_y_filas(page, "TST Prospecto 010A")
    ev.paso("busqueda de 010A")
    assert filas.count() == 1
    assert "010B" not in page.locator("table tbody").inner_text()


def test_CP_109_no_vendido(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 011", "7123 4012")
    filas = _filas_prospecto(page, "TST Prospecto 011")
    filas.first.locator("a[data-original-title='No Vendido']").click()
    dlg = page.locator(".bootstrap-dialog:visible")
    expect(dlg).to_contain_text("Rechazar Prospecto")
    dlg.locator("textarea").fill("TST Rechazo por precio 011")
    dlg.get_by_role("button", name="Rechazar").last.click()
    txt = esperar_notificacion(page, "rechazado")
    ev.paso("notificacion")
    assert "Prospecto rechazado exitosamente" in txt, txt
    page.wait_for_timeout(1500)
    fila = _filas_prospecto(page, "TST Prospecto 011").first
    ev.paso("fila rechazada")
    assert fila.locator("a[data-original-title='No Vendido']").count() == 0
    # La plataforma marca el rechazo con la fila roja (clase `danger`), el comentario de rechazo y la accion «Reactivar prospecto»
    texto = " ".join(fila.locator("td").all_text_contents())
    assert "danger" in (fila.get_attribute("class") or "") or re.search("Rechazad|Cancelad|Comentario de Rechazo", texto, re.I), texto
    assert fila.locator("a[data-original-title='Reactivar prospecto']").count() == 1, "Falta la accion 'Reactivar prospecto'"


def _eliminar_fila(page, filas):
    filas.first.locator("a[data-original-title='Eliminar']").click()
    dlg = page.locator(".bootstrap-dialog:visible")
    expect(dlg).to_contain_text("Eliminar registro")
    return dlg


def test_CP_110_eliminar_sin_seguimientos(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 012", "7123 4013")
    dlg = _eliminar_fila(page, _filas_prospecto(page, "TST Prospecto 012"))
    ev.paso("modal de eliminar")
    dlg.get_by_role("button", name="Eliminar").last.click()
    txt = esperar_notificacion(page, "eliminado")
    assert "Prospecto eliminado exitosamente" in txt, txt
    page.wait_for_timeout(1500)
    assert _filas_prospecto(page, "TST Prospecto 012").count() == 0
    ev.paso("busqueda sin resultados")


# REVISAR: selectores #slEstado/#slTipo/#comentario y enlace 'Agregar' de la pantalla de seguimientos sin verificar.
def agregar_seguimiento(s, estado, tipo, comentario, guardar=True):
    """En la pestana de seguimientos: 'Agregar' > estado / tipo / comentario > guardar."""
    s.locator("a.lMP").first.click()
    s.wait_for_selector("#slEstado", state="attached", timeout=20000)
    s.wait_for_timeout(800)
    if estado:
        seleccionar_selectpicker(s, "#slEstado", estado)
    if tipo and s.locator("#slTipo").is_visible():      # con el estado «Cotizado» el tipo no se muestra
        s.wait_for_timeout(400)
        seleccionar_selectpicker(s, "#slTipo", tipo)
    if comentario is not None:
        escribir_comentario(s, comentario)
    if guardar:
        s.locator("#btnAgregar").click()


def _abrir_seguimientos(page, contacto):
    filas = _filas_prospecto(page, contacto)
    return _abrir_en_pestana(page, filas.first.locator("a[data-original-title='Seguimiento']"))


# REVISAR: dialogo 'Busqueda global' (opcion 'Nombre cliente' y boton Buscar) sin verificar.
def test_CP_111_eliminar_con_cotizacion(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 013", "7123 4014")
    s = _abrir_seguimientos(page, "TST Prospecto 013")
    agregar_seguimiento(s, "Cotizado", "Llamada", "TST Cotización 013")
    s.wait_for_timeout(3500)
    if not s.is_closed():
        s.close()
    filas = _filas_prospecto(page, "TST Prospecto 013")
    ev.paso("prospecto con cotizacion")
    dlg = _eliminar_fila(page, filas)
    dlg.get_by_role("button", name="Eliminar").last.click()
    txt = esperar_notificacion(page, "eliminado")
    assert "Prospecto eliminado exitosamente" in txt, txt
    page.wait_for_timeout(1500)
    assert _filas_prospecto(page, "TST Prospecto 013").count() == 0
    page.get_by_text(re.compile("B.squeda global", re.I)).first.click()
    dlg = page.locator(".bootstrap-dialog:visible")
    dlg.get_by_text("Nombre cliente").first.click()
    dlg.locator("input[type=text]:visible").first.fill("TST Prospecto 013")
    dlg.get_by_role("button", name=re.compile("Buscar", re.I)).last.click()
    page.wait_for_timeout(2000)
    ev.paso("busqueda global sin resultados")
    assert "TST Prospecto 013" not in dlg.inner_text()


def test_CP_112_cancelar_eliminacion(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 014", "7123 4015")
    dlg = _eliminar_fila(page, _filas_prospecto(page, "TST Prospecto 014"))
    ev.paso("modal abierto")
    dlg.locator("button.close, .bootstrap-dialog-close-button").first.click()
    page.reload()
    assert _filas_prospecto(page, "TST Prospecto 014").count() == 1
    ev.paso("el registro se conserva")


# ---------------------------------------------------------------- seguimientos
@pytest.mark.parametrize("cp,pnum,estado,tipo,coment,campo", [
    ("CP-113", "101", "Pendiente", "Llamada", "", "#errcomentario"),
    ("CP-114", "102", None, None, "TST Seguimiento sin estado 102", "#errestado"),
    ("CP-115", "103", "Pendiente", None, "TST Seguimiento sin tipo 103", "#errtipo"),
], ids=["CP-113-comentario-vacio", "CP-114-sin-estado", "CP-115-sin-tipo"])
def test_seguimiento_rechazado(base, ev, cp, pnum, estado, tipo, coment, campo):
    page = base
    contacto = f"TST Prospecto {pnum}"
    asegurar_prospecto(page, contacto, f"7123 4{pnum}")
    s = _abrir_seguimientos(page, contacto)
    agregar_seguimiento(s, estado, tipo, coment)
    s.wait_for_timeout(2000)
    ruta_captura = ev.carpeta / "01_validacion.png"
    s.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_validacion", attachment_type=allure.attachment_type.PNG)
    msg = s.locator(campo).first.inner_text().strip()
    s.close()
    assert msg == "Este campo es obligatorio.", f"Mensaje en {campo}: {msg!r}"


def test_CP_116_seguimiento_pendiente_llamada(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 104", "7123 4104")
    s = _abrir_seguimientos(page, "TST Prospecto 104")
    agregar_seguimiento(s, "Pendiente", "Llamada", "TST Seguimiento 104")
    txt = esperar_notificacion(s, "seguimiento del prospecto")
    s.wait_for_timeout(3000)
    ruta_captura = ev.carpeta / "01_historial.png"
    s.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_historial", attachment_type=allure.attachment_type.PNG)
    cuerpo = s.locator("body").inner_text()
    s.close()
    assert "El seguimiento del prospecto ha sido ingresado exitosamente!" in txt, txt
    assert "TST Seguimiento 104" in cuerpo


# El enlace de edicion del seguimiento se localiza por «Editar» en su titulo o por el icono de lapiz.
def test_CP_118_editar_seguimiento(base, ev):
    page = base
    asegurar_prospecto(page, "TST Prospecto 106", "7123 4105")
    s = _abrir_seguimientos(page, "TST Prospecto 106")
    if "TST Seguimiento 106" not in s.locator("body").inner_text():
        agregar_seguimiento(s, "Pendiente", "Llamada", "TST Seguimiento 106")
        s.wait_for_timeout(3500)
        s.reload()
        s.wait_for_timeout(2000)
    fila = s.locator("table tbody tr").filter(has_text="TST Seguimiento 106").first
    fila.locator("a[data-original-title*='Editar'], a[title*='Editar'], a:has(.fa-pencil), a:has(.fa-edit)").first.click()
    s.wait_for_selector("iframe.wysihtml5-sandbox", timeout=20000)
    escribir_comentario(s, "TST Seguimiento 106 editado")
    s.locator("button:has-text('Guardar'):visible").first.click()
    txt = esperar_notificacion(s, "editado exitosamente")
    s.wait_for_timeout(3000)
    ruta_captura = ev.carpeta / "01_tabla.png"
    s.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_tabla", attachment_type=allure.attachment_type.PNG)
    cuerpo = s.locator("body").inner_text()
    s.close()
    assert "El seguimiento del prospecto ha sido editado exitosamente!" in txt, txt
    assert "TST Seguimiento 106 editado" in cuerpo
