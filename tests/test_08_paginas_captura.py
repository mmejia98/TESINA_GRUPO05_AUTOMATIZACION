"""Script 08 - Paginas de captura (M-03). CP-085..CP-094, CP-097, CP-158, CP-159.
Manuales (no aqui): CP-095, CP-096, CP-098."""
import re
import pytest, allure
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import login, notificacion
from lib.helpers_grupoC import *  # noqa: F401,F403  (incluye el fixture browser_context_args)

P1 = "TST-Pagina-001"


@pytest.fixture
def sesion(page, ev):
    login(page, *C.CUENTA_1)
    return page


def test_CP_085_crear_pagina_valida(sesion, ev):
    page = sesion
    eliminar_pagina(page, P1)
    listado_paginas(page)
    n = total_registros(page)
    ev.paso("listado inicial")
    abrir_dialogo_nueva_pagina(page)
    page.locator("#nombre").fill(P1)
    ev.paso("nombre escrito")
    page.locator("#btnAgrgarP").click()
    exito = notificacion(page)
    expect(exito).to_be_visible(timeout=20000)
    ev.paso("notificacion")
    texto = exito.inner_text()
    assert re.search(r"(?i)exitos|creada|felicidades|agregad", texto), f"Mensaje de exito no reconocido: {texto!r}"
    page.wait_for_url(re.compile(r"PlantillasxCliente/(Editar|Ver)"), timeout=30000)
    ev.paso("redireccion al editor")
    listado_paginas(page)
    assert total_registros(page) == n + 1, "El total de paginas no paso de N a N+1"
    buscar_pagina(page, P1)
    expect(fila_con(page, P1).first).to_be_visible()
    ev.paso("fila nueva en el listado")


def test_CP_086_nombre_vacio(sesion, ev):
    page = sesion
    listado_paginas(page)
    n = total_registros(page)
    abrir_dialogo_nueva_pagina(page)
    page.locator("#btnAgrgarP").click()
    expect(page.get_by_text("Este campo es obligatorio.").first).to_be_visible()
    ev.paso("mensaje de campo obligatorio")
    page.keyboard.press("Escape")
    listado_paginas(page)
    assert total_registros(page) == n


def test_CP_087_nombre_duplicado(sesion, ev):
    page = sesion
    asegurar_pagina(page, P1)
    abrir_dialogo_nueva_pagina_desde_listado(page)
    page.locator("#nombre").fill(P1)
    page.locator("#btnAgrgarP").click()
    expect(page.get_by_text("El nombre de la página ya existe, debe utilizar otro")).to_be_visible()
    ev.paso("mensaje de duplicado")
    listado_paginas(page)
    buscar_pagina(page, P1)
    assert page.locator("#tblPaginasxCliente tbody td", has_text=re.compile(f"^{P1}$")).count() == 1


def test_CP_088_descargar_plantilla_deshabilitado(sesion, ev):
    page = sesion
    asegurar_pagina(page, P1)
    listado_paginas(page)
    buscar_pagina(page, P1)
    ev.paso("fila de la pagina")
    boton = fila_con(page, P1).first.locator("a[data-original-title='Descargar plantilla']")
    assert "disabled" in (boton.get_attribute("class") or ""), "El boton Descargar plantilla no esta deshabilitado"
    ev.paso("boton deshabilitado")


TITULO = "TST Pagina de prueba 001 para validar la publicacion"
DESC_LARGA = "TST descripcion de prueba con mas de cincuenta caracteres para validar la ruta reservada"


def test_CP_089_publicar_sin_descripcion(sesion, ev):
    page = sesion
    asegurar_pagina(page, P1)
    ir_a_publicar(page, P1)
    page.locator("#title").fill(TITULO)
    page.locator("#keywords").fill("g5, prueba")
    page.locator("#description").fill("")
    elegir_publicar_en(page, "Solo en subdominio")
    ev.paso("formulario sin descripcion")
    page.locator("#btnAgregar").click()
    page.wait_for_timeout(1500)
    ev.paso("mensaje bajo Descripcion")
    assert "/Seo/Publicar/" in page.url, "La pantalla de publicacion no permanece abierta"
    msg = page.locator("#errdescription").inner_text().strip()
    assert msg == "Este campo es obligatorio.", f"Mensaje obtenido en Descripcion: {msg!r} (esperado 'Este campo es obligatorio.')"


def test_CP_090_ruta_reservada_inicio(sesion, ev):
    page = sesion
    asegurar_pagina(page, P1)
    ir_a_publicar(page, P1)
    page.locator("#title").fill(TITULO)
    page.locator("#description").fill(DESC_LARGA)
    page.locator("#keywords").fill("g5, prueba")
    page.locator("#btnEditarUrl").click()
    page.locator("#txtUrl").fill("inicio")
    elegir_publicar_en(page, "Solo en subdominio")
    ev.paso("ruta inicio escrita")
    page.locator("#btnAgregar").click()
    page.wait_for_timeout(2500)
    ev.paso("mensaje obtenido")
    textos = " ".join(page.locator(".ui-pnotify, .text-danger").all_inner_texts())
    assert re.search(r"(?i)no puede ser usado en paginas de captura", textos), f"No aparece el mensaje de ruta reservada. Mensajes: {textos!r}"
    listado_paginas(page)
    buscar_pagina(page, P1)
    boton = fila_con(page, P1).first.locator("a[data-original-title='Descargar plantilla']")
    assert "disabled" in (boton.get_attribute("class") or ""), "La pagina quedo publicada"


def _fila_exacta(page, nombre):
    return page.locator("#tblPaginasxCliente tbody tr").filter(
        has=page.locator("td", has_text=re.compile(f"^{re.escape(nombre)}$")))


def test_CP_091_clonar_pagina(sesion, ev):
    page = sesion
    asegurar_pagina(page, P1)
    eliminar_pagina(page, P1 + "_clon")
    listado_paginas(page)
    n = total_registros(page)
    buscar_pagina(page, P1)
    _fila_exacta(page, P1).first.locator("a[id^='btnClonar']").click()
    exito = notificacion(page, "Felicidades")
    expect(exito).to_be_visible(timeout=20000)
    ev.paso("notificacion de clonado")
    assert "Página clonada exitosamente" in exito.inner_text(), exito.inner_text()
    listado_paginas(page)
    assert total_registros(page) == n + 1
    buscar_pagina(page, P1 + "_clon")
    expect(_fila_exacta(page, P1 + "_clon").first).to_be_visible()
    ev.paso("copia en el listado")
    boton = _fila_exacta(page, P1 + "_clon").first.locator("a[data-original-title='Descargar plantilla']")
    assert "disabled" in (boton.get_attribute("class") or ""), "La copia no esta sin publicar"
    eliminar_pagina(page, P1 + "_clon")


def test_CP_092_eliminar_pagina_individual(sesion, ev):
    page = sesion
    asegurar_pagina(page, "TST-Pagina-DEL-001")
    listado_paginas(page)
    buscar_pagina(page, "TST-Pagina-DEL-001")
    _fila_exacta(page, "TST-Pagina-DEL-001").first.locator("button[id^='btnEliminar']").click()
    dlg = page.locator(".bootstrap-dialog:visible")
    expect(dlg).to_contain_text("Eliminar Campaña")
    ev.paso("modal de eliminacion")
    dlg.get_by_role("button", name="Eliminar").last.click()
    exito = notificacion(page, "Realizado")
    expect(exito).to_be_visible(timeout=20000)
    ev.paso("notificacion")
    assert "Página eliminada exitosamente" in exito.inner_text(), exito.inner_text()
    listado_paginas(page)
    buscar_pagina(page, "TST-Pagina-DEL-001")
    assert _fila_exacta(page, "TST-Pagina-DEL-001").count() == 0
    ev.paso("busqueda sin resultados")


def test_CP_093_eliminar_varias(sesion, ev):
    page = sesion
    for nombre in ("TST-Pagina-DEL-001", "TST-Pagina-DEL-002", "TST-Pagina-KEEP-001"):
        asegurar_pagina(page, nombre)
    listado_paginas(page)
    n = total_registros(page)
    buscar_pagina(page, "TST-Pagina-")
    celda = lambda nom: _fila_exacta(page, nom).first.locator("td").nth(1)
    celda("TST-Pagina-DEL-001").click()
    expect(page.locator("#btnEliminarSeleccionados")).to_be_visible()
    ev.paso("boton Eliminar seleccionados visible")
    celda("TST-Pagina-DEL-001").click()
    expect(page.locator("#btnEliminarSeleccionados")).to_be_hidden()
    celda("TST-Pagina-DEL-001").click()
    celda("TST-Pagina-DEL-002").click()
    ev.paso("dos filas seleccionadas")
    page.locator("#btnEliminarSeleccionados").click()
    dlg = page.locator(".bootstrap-dialog:visible")
    expect(dlg).to_contain_text("Eliminar registro")
    dlg.get_by_role("button", name="Eliminar").last.click()
    exito = notificacion(page, "Felicidades")
    expect(exito).to_be_visible(timeout=20000)
    assert "Páginas eliminadas exitosamente" in exito.inner_text(), exito.inner_text()
    listado_paginas(page)
    assert total_registros(page) == n - 2
    buscar_pagina(page, "TST-Pagina-")
    nombres = page.locator("#tblPaginasxCliente tbody td.sorting_1").all_inner_texts()
    assert "TST-Pagina-KEEP-001" in nombres, nombres
    assert "TST-Pagina-DEL-001" not in nombres and "TST-Pagina-DEL-002" not in nombres, nombres
    ev.paso("solo queda KEEP")
    eliminar_pagina(page, "TST-Pagina-KEEP-001")


@pytest.mark.espera_5xx
def test_CP_094_dominio_agregar_deshabilitado(sesion, ev):
    page = sesion
    listado_paginas(page)
    resp = []
    page.on("response", lambda r: resp.append(r.status) if "DominiosYSubDominiosCA" in r.url and r.request.resource_type == "document" else None)
    page.locator("a.btnDominios").first.click()
    page.wait_for_load_state("load")
    page.wait_for_timeout(2000)
    ev.paso("pantalla de dominios de carga automatica")
    assert not resp or resp[-1] < 500, f"La pantalla 'Dominios y subdominios de carga automatica' responde HTTP {resp[-1]}"
    page.locator("a:has-text('Agregar'), button:has-text('Agregar')").first.click()
    page.wait_for_load_state("load")
    ev.paso("formulario de dominio")
    agregar = page.locator("#btnAgregar, button:has-text('Agregar'):visible").last
    assert agregar.is_disabled() or "disabled" in (agregar.get_attribute("class") or ""), "Agregar no inicia deshabilitado"
    page.locator("input[type=text]:visible").first.fill("g5.prueba001.example.com")
    ev.paso("dominio escrito sin verificar")
    assert agregar.is_disabled() or "disabled" in (agregar.get_attribute("class") or ""), "Agregar se habilito sin Verificar"


def test_CP_097_nombre_con_html(sesion, ev):
    page = sesion
    nombre = 'TST-<b>"Hola"</b>'
    listado_paginas(page)
    abrir_dialogo_nueva_pagina(page)
    page.locator("#nombre").fill(nombre)
    page.locator("#btnAgrgarP").click()
    page.wait_for_url(re.compile(r"PlantillasxCliente/(Editar|Ver)"), timeout=30000)
    listado_paginas(page)
    buscar_pagina(page, "TST-")
    celdas = page.locator("#tblPaginasxCliente tbody td.sorting_1").all_inner_texts()
    ev.paso("nombre en el listado")
    assert nombre in celdas, f"El nombre no se muestra como texto literal: {celdas}"
    assert page.locator("#tblPaginasxCliente tbody td.sorting_1 b").count() == 0, "Se interpreto la etiqueta <b>"
    # limpieza
    fila = page.locator("#tblPaginasxCliente tbody tr").filter(has=page.locator("td.sorting_1", has_text="Hola"))
    fila.first.locator("button[id^='btnEliminar']").click()
    page.locator(".bootstrap-dialog:visible").get_by_role("button", name="Eliminar").last.click()
    page.wait_for_timeout(1500)


# ---------------------------------------------------------------- CP-158 / CP-159: visitante en la vista previa temporal
PCAP = "TST-Pagina-CAP-001"


def _abrir_vista_temporal(page):
    """Devuelve (pagina_del_visitante, contexto_privado) abriendo la URL de la vista previa temporal sin sesion."""
    listado_paginas(page)
    buscar_pagina(page, PCAP)
    with page.context.expect_page() as nueva:
        fila_con(page, PCAP).first.locator("a[data-original-title='Vista previa temporal']").click()
    url = nueva.value.url
    nueva.value.close()
    ctx = page.context.browser.new_context(user_agent=UA_ESCRITORIO)   # ventana privada, sin sesion
    visitante = ctx.new_page()
    resp = visitante.goto(url)
    visitante.wait_for_load_state("load")
    visitante.wait_for_timeout(2500)
    return visitante, ctx, resp


def _asegurar_pagina_con_formulario(page):
    if existe_pagina(page, PCAP):
        return
    listado_paginas(page)
    page.locator("a.btnAgregar").first.click()
    page.wait_for_load_state("load")
    page.get_by_text("Captura o Contacto", exact=True).click()
    page.wait_for_timeout(700)
    # la plantilla en blanco no trae formulario; se usa la primera con formulario de captura
    page.locator("#plantC .thumbnail").filter(has_text="Captura Página Completa").filter(has_not_text="con Video").first.locator(".btnSelectionP").click()
    page.locator("#nombre").fill(PCAP)
    page.locator("#btnAgrgarP").click()
    page.wait_for_url(re.compile(r"PlantillasxCliente/(Editar|Ver)"), timeout=40000)


def _formulario_visible(v):
    return v.locator("form input[type=email], form input[type=text], form input[name*='mail' i]").count() > 0


@pytest.mark.espera_5xx
def test_CP_158_visitante_envia_formulario(sesion, ev):
    page = sesion
    _asegurar_pagina_con_formulario(page)
    visitante, ctx, resp = _abrir_vista_temporal(page)
    ruta_captura = ev.carpeta / "01_vista-temporal-visitante.png"
    visitante.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_vista-temporal-visitante", attachment_type=allure.attachment_type.PNG)
    estado = resp.status if resp else None
    try:
        assert estado is not None and estado < 400 and _formulario_visible(visitante),             f"La vista previa temporal no muestra la pagina (HTTP {estado}); no se puede enviar el formulario"
        # (flujo completo, solo si la vista previa funciona)
        visitante.locator("form input[type=text]").first.fill("TST Visitante Peña 2")
        visitante.locator("form input[type=email], form input[name*='mail' i]").first.fill("tst.visitante.2@example.com")
        visitante.locator("form button[type=submit], form input[type=submit]").first.click()
        visitante.wait_for_timeout(3000)
        ruta_captura = ev.carpeta / "02_tras-enviar.png"
        visitante.screenshot(path=str(ruta_captura))
        with open(ruta_captura, "rb") as f:
            allure.attach(f.read(), name=f"Captura 02_tras-enviar", attachment_type=allure.attachment_type.PNG)
        listado(page, RUTA_PROSPECTOS)
        assert buscar_y_filas(page, "tst.visitante.2@example.com").count() == 1
    finally:
        ctx.close()


@pytest.mark.espera_5xx
def test_CP_159_visitante_formulario_invalido(sesion, ev):
    page = sesion
    _asegurar_pagina_con_formulario(page)
    visitante, ctx, resp = _abrir_vista_temporal(page)
    ruta_captura = ev.carpeta / "01_vista-temporal-visitante.png"
    visitante.screenshot(path=str(ruta_captura))
    with open(ruta_captura, "rb") as f:
        allure.attach(f.read(), name=f"Captura 01_vista-temporal-visitante", attachment_type=allure.attachment_type.PNG)
    estado = resp.status if resp else None
    try:
        assert estado is not None and estado < 400 and _formulario_visible(visitante),             f"La vista previa temporal no muestra la pagina (HTTP {estado}); no se puede validar el formulario"
        for nombre, correo in (("", ""), ("TST Invalido 2", "tst.invalido.2"), ("TST Invalido 2", "tst.invalido.2@")):
            visitante.reload()
            visitante.locator("form input[type=text]").first.fill(nombre)
            visitante.locator("form input[type=email], form input[name*='mail' i]").first.fill(correo)
            visitante.locator("form button[type=submit], form input[type=submit]").first.click()
            visitante.wait_for_timeout(2000)
        listado(page, RUTA_PROSPECTOS)
        assert buscar_y_filas(page, "TST Invalido 2").count() == 0
    finally:
        ctx.close()
