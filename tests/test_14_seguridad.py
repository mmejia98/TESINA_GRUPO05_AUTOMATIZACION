"""Script 14 - Verificaciones complementarias de seguridad (no destructivas, caja negra).
Casos: CP-018..CP-021, CP-082..CP-084, CP-139, CP-140."""
import re
import pytest
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import login, notificacion
from lib.helpers_grupoD import (AJAX, eliminar_etiquetas_por_nombre, listar_etiquetas, sufijo)

URLS_RESTRINGIDAS = [
    "/SistemaWeb",
    "/SistemaWeb/GestionClientes/Prospectos",
    "/SistemaWeb/EmailMarketing/EtiquetasV2/",
    "/SistemaWeb/EmailMarketing/ListasSuscriptores/",
    "/SistemaWeb/GestionClientes/Reporte/GestionClientes/Efectividad/",
]


@pytest.mark.espera_5xx
@pytest.mark.parametrize("ruta", URLS_RESTRINGIDAS, ids=lambda r: "CP-018" + re.sub(r"[^A-Za-z]+", "-", r))
def test_CP_018_url_restringida_sin_sesion(page, ev, ruta):
    # primera respuesta sin seguir redirecciones (equivale a la pestana Red)
    r = page.context.request.get(C.URL + ruta.rstrip("/"), max_redirects=0)   # URL canonica (con "/" final hay un 301 previo)
    primera = (r.status, r.headers.get("location", ""))
    page.goto(C.URL + ruta)
    page.wait_for_load_state("load")
    ev.paso("url final sin sesion")
    assert primera[0] == 302 and "/Acceso" in primera[1], \
        f"Primera respuesta HTTP {primera[0]} (esperado 302 a /Acceso); URL final {page.url}"
    assert "/Acceso" in page.url
    expect(page.get_by_placeholder("Contraseña")).to_be_visible()


@pytest.mark.espera_5xx
def test_CP_019_ajax_sin_sesion_401(page, ev):
    r = page.context.request.get(C.URL + "/SistemaWeb/EmailMarketing/EtiquetasV2?draw=1&start=0&length=10",
                                 headers=AJAX, max_redirects=0)
    cuerpo = r.text()
    assert r.status == 401, f"Esperado HTTP 401; obtenido {r.status}"
    assert '"nombre"' not in cuerpo and '"data"' not in cuerpo


@pytest.mark.parametrize("intento,usuario,clave", [
    ("A", "' OR '1'='1", "' OR '1'='1"),
    ("B", "'; DROP TABLE x;--", "TST-Clave-Incorrecta-001"),
], ids=["CP-020-intento-A", "CP-020-intento-B"])
def test_CP_020_inyeccion_sql_login(page, ev, intento, usuario, clave):
    cuerpos = []
    page.on("response", lambda r: cuerpos.append(r) if "/Acceso" in r.url and r.request.method == "POST" else None)
    page.goto(f"{C.URL}/Acceso")
    page.get_by_placeholder("Nombre de usuario Ó Correo electrónico").fill(usuario)
    page.get_by_placeholder("Contraseña").fill(clave)
    page.get_by_role("button", name=re.compile("INGRESAR", re.I)).click()
    expect(notificacion(page, "Error")).to_contain_text("Verifique su usuario y/o contraseña")
    ev.paso(f"intento {intento}")
    assert "/Acceso" in page.url
    assert cuerpos, "No se observo la respuesta POST Acceso"
    texto = cuerpos[-1].text().lower()
    for pista in ("sqlstate", "syntax error", "mysql", "exception", "stack trace"):
        assert pista not in texto, f"La respuesta expone informacion tecnica: {pista}"


def test_CP_021_clave_enmascarada(page, ev):
    respuestas = []
    page.on("response", lambda r: respuestas.append(r))
    page.goto(f"{C.URL}/Acceso")
    assert page.get_by_placeholder("Contraseña").get_attribute("type") == "password"
    page.get_by_placeholder("Nombre de usuario Ó Correo electrónico").fill(C.CUENTA_1[0])
    page.get_by_placeholder("Contraseña").fill(C.CUENTA_1[1])
    ev.paso("clave enmascarada")
    page.get_by_role("button", name=re.compile("INGRESAR", re.I)).click()
    page.wait_for_url(lambda u: "/Acceso" not in u, timeout=20000)
    page.wait_for_load_state("load")
    ev.paso("pantalla interna")
    clave = C.CUENTA_1[1]
    apariciones = []
    for r in respuestas:
        if not r.url.startswith(C.URL):
            continue
        try:
            t = r.text()
        except Exception:
            continue
        if clave in t:
            apariciones.append(r.url)
    assert not apariciones, f"La clave aparece en respuestas: {apariciones}"
    assert clave not in page.content()


# ---------------------------------------------------------------- etiquetas (buscador y XSS)
def _hay_boton(page, nombre):
    return page.locator(f"button[data-original-title='{nombre}']").first


def _filas(page):
    return page.locator("#tblEtiquetas tbody tr:has(td:not(.dataTables_empty))")


def test_CP_082_inyeccion_sql_buscador_etiquetas(page, ev):
    login(page, *C.CUENTA_1)
    page.goto(f"{C.URL}/SistemaWeb/EmailMarketing/EtiquetasV2/")
    page.wait_for_load_state("load")
    eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-SQL")
    page.locator("#etiqueta").fill("TST-Etiqueta-SQL-001")
    page.locator("#btnAgregarv2").click()
    page.wait_for_timeout(1500)
    buscador = page.locator("input[type=search]").first
    try:
        buscador.fill("TST-Etiqueta-SQL")
        _hay_boton(page, "Buscar").click()
        page.wait_for_timeout(1500)
        expect(page.locator("#tblEtiquetas")).to_contain_text("TST-Etiqueta-SQL-001")
        _hay_boton(page, "Limpiar").click()
        page.wait_for_timeout(1000)
        for texto in ("' OR '1'='1", "'; DROP TABLE x;--"):
            buscador.fill(texto)
            _hay_boton(page, "Buscar").click()
            page.wait_for_timeout(1500)
            ev.paso("busqueda " + texto[:8])
            assert _filas(page).count() == 0, f"La cadena SQL devolvio {_filas(page).count()} filas"
            expect(page.locator(".ui-pnotify:visible")).to_have_count(0)
            _hay_boton(page, "Limpiar").click()
            page.wait_for_timeout(1000)
        buscador.fill("TST-Etiqueta-SQL")
        _hay_boton(page, "Buscar").click()
        page.wait_for_timeout(1500)
        ev.paso("busqueda de control")
        expect(page.locator("#tblEtiquetas")).to_contain_text("TST-Etiqueta-SQL-001")
    finally:
        eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-SQL")


@pytest.mark.parametrize("nombre", ["<script>alert('G5')</script>", "\"><img src=x onerror=alert('G5')>"],
                         ids=["CP-083-script", "CP-083-img-onerror"])
def test_CP_083_xss_nombre_etiqueta(page, ev, nombre):
    alertas = []
    page.on("dialog", lambda d: (alertas.append(d.message), d.dismiss()))
    login(page, *C.CUENTA_1)
    page.goto(f"{C.URL}/SistemaWeb/EmailMarketing/EtiquetasV2/")
    page.wait_for_load_state("load")
    page.evaluate("v => { document.querySelector('#etiqueta').value = v; }", nombre)   # pegado, sin filtro de teclado
    ev.paso("nombre pegado en el campo")
    page.locator("#btnAgregarv2").click()
    page.wait_for_timeout(2000)
    page.reload()
    page.wait_for_load_state("load")
    page.wait_for_timeout(1500)
    ev.paso("tabla tras recargar")
    try:
        assert not alertas, f"Se ejecuto script: {alertas}"
        assert page.locator("#tblEtiquetas script, #tblEtiquetas img[src='x']").count() == 0
    finally:
        for fila in listar_etiquetas(page)["data"]:
            if "alert(" in fila["nombre"] or "<script" in fila["nombre"] or "onerror" in fila["nombre"]:
                from lib.helpers_grupoD import eliminar_etiqueta
                eliminar_etiqueta(page, fila["id"])


# ---------------------------------------------------------------- listas (XSS)
@pytest.mark.parametrize("nombre", ["<script>alert('G5')</script>", "\"><img src=x onerror=alert('G5')>"],
                         ids=["CP-084-script", "CP-084-img-onerror"])
def test_CP_084_xss_nombre_lista(page, ev, nombre):
    from lib import helpers_grupoB as B
    alertas = []
    page.on("dialog", lambda d: (alertas.append(d.message), d.dismiss()))
    login(page, *C.CUENTA_1)
    B.ir(page, f"{B.RUTA_LISTAS}/Agregar")
    B.lista_llenar(page, nombre)
    ev.paso("formulario con nombre malicioso")
    page.click("#btnAgregar")
    page.wait_for_timeout(4000)
    ev.paso("resultado de guardar")
    B.ir(page, B.RUTA_LISTAS)
    page.wait_for_timeout(1500)
    ev.paso("listado de listas")
    try:
        assert not alertas, f"Se ejecuto script: {alertas}"
        assert page.locator("table tbody script, table tbody img[src='x']").count() == 0
    finally:
        # limpieza: solo listas cuyo nombre contiene la cadena de prueba
        B.ir(page, B.RUTA_LISTAS)
        B.buscar(page, "alert")
        for _ in range(4):
            f = page.locator("table tbody tr").filter(has=page.locator("td:first-child", has_text="alert("))
            if f.count() == 0:
                break
            f.first.locator("button.btn-danger").click()
            page.wait_for_selector("#btnEliminar", state="visible")
            page.click("#btnEliminar")
            page.wait_for_timeout(2500)
            B.buscar(page, "alert")


# ---------------------------------------------------------------- CP-139 y CP-140 (Prospectos) - ronda 2
from lib.helpers_grupoC import browser_context_args  # noqa: E402,F401
from lib.helpers_ronda2 import (buscar_en_listado, buscar_y_filas, crear_prospecto, eliminar_prospecto, listado,  # noqa: E402
                                preparar_prerrequisitos, RUTA_PROSPECTOS, limpiar_busqueda, eliminar_resultados_busqueda)


def test_CP_139_inyeccion_sql_buscador_prospectos(page, ev):
    login(page, *C.CUENTA_1)
    preparar_prerrequisitos(page)
    eliminar_prospecto(page, "TST Prospecto SQL")
    try:
        assert "ingresado exitosamente" in crear_prospecto(page, "TST Prospecto SQL", "7000-0003")
        listado(page, RUTA_PROSPECTOS)
        buscar_en_listado(page, "' OR '1'='1")
        page.wait_for_timeout(1500)
        ev.paso("busqueda con cadena SQL")
        filas = page.locator("table tbody tr:not(:has(td.dataTables_empty))")
        assert filas.count() == 0, f"La cadena SQL devolvio {filas.count()} filas (esperado 0)"
        assert page.locator(".ui-pnotify").filter(has_text=re.compile("error", re.I)).count() == 0, "Aparecio una notificacion de error"
        assert "500" not in page.title() and "Error" not in page.title()
        limpiar_busqueda(page)
        control = buscar_y_filas(page, "TST Prospecto SQL")
        ev.paso("busqueda de control")
        assert control.count() == 1, f"La busqueda de control devolvio {control.count()} filas (esperado 1)"
    finally:
        try:
            eliminar_prospecto(page, "TST Prospecto SQL")
        except Exception:
            pass


PAYLOADS_XSS = [("<script>alert('G5')</script>", "7000-0004"), ("\"><img src=x onerror=alert('G5')>", "7000-0005")]


@pytest.mark.parametrize("payload,telefono", PAYLOADS_XSS, ids=["CP-140-script", "CP-140-img-onerror"])
def test_xss_nombre_prospecto(page, ev, payload, telefono):
    alertas = []
    page.context.on("dialog", lambda d: (alertas.append(d.message), d.dismiss()))
    login(page, *C.CUENTA_1)
    preparar_prerrequisitos(page)
    try:
        txt = crear_prospecto(page, payload, telefono)
        listado(page, RUTA_PROSPECTOS)
        page.wait_for_timeout(2000)
        ev.paso("listado tras guardar el nombre con codigo")
        assert alertas == [], f"Se ejecuto codigo del nombre (alertas del navegador: {alertas})"
        rechazado = "ingresado exitosamente" not in txt
        if not rechazado:                     # guardado: debe verse como texto, sin interpretarse
            filas = buscar_y_filas(page, payload)
            ev.paso("el nombre aparece como texto")
            assert filas.count() >= 1, "El nombre guardado no aparece como texto en el listado"
        else:                                 # rechazado: debe haber mensaje
            assert txt.strip(), "No se guardo y tampoco hubo mensaje"
    finally:
        try:
            eliminar_resultados_busqueda(page, "alert('G5')")   # el nombre guardado puede renderizarse mal; se borra por búsqueda
        except Exception:
            pass
