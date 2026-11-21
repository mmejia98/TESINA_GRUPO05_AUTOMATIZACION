"""Script 13 - Servicios (API) de acceso, etiquetas y listas (M-01/M-02).
Casos: CP-016, CP-017, CP-074..CP-078. Se consumen los mismos servicios que usa la interfaz,
con la sesion y el token CSRF de la pantalla (caja negra)."""
import re
import pytest
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import login
from lib.helpers_grupoD import (AJAX, api_get, api_post, listar_etiquetas, eliminar_etiqueta,
                                eliminar_etiquetas_por_nombre, token_csrf)


def _post_acceso(page, usuario, clave):
    page.goto(f"{C.URL}/Acceso")
    tok = token_csrf(page)
    return page.context.request.post(f"{C.URL}/Acceso", form={"username": usuario, "password": clave},
                                     headers={**AJAX, "X-CSRF-TOKEN": tok})


def test_CP_016_api_acceso_valido(page, ev):
    r = _post_acceso(page, *C.CUENTA_1)
    j = r.json()
    ev.paso("pantalla de acceso (token leido)")
    assert r.status == 200
    assert j["success"] is True and j["errMensajes"] in ("", [], None)
    assert "Has ingresado tus datos correctos" in j["mensaje"]
    r2 = page.context.request.get(f"{C.URL}/SistemaWeb", max_redirects=0)
    assert r2.status == 200, f"La cookie de sesion no abre /SistemaWeb (HTTP {r2.status})"


@pytest.mark.espera_5xx
def test_CP_017_api_acceso_invalido(page, ev):
    r = _post_acceso(page, C.CUENTA_1[0], "TST-Clave-Incorrecta-001")
    j = r.json()
    ev.paso("pantalla de acceso (token leido)")
    assert r.status == 200
    assert j["success"] is False and "Verifique su usuario y/o contraseña" in j["mensaje"]
    r2 = page.context.request.get(f"{C.URL}/SistemaWeb", max_redirects=0)
    assert r2.status == 302 and "/Acceso" in r2.headers.get("location", ""), \
        f"Esperado 302 a /Acceso; obtenido HTTP {r2.status}"


@pytest.fixture
def sesion_et(page, ev):
    login(page, *C.CUENTA_1)
    page.goto(f"{C.URL}/SistemaWeb/EmailMarketing/EtiquetasV2/")
    page.wait_for_load_state("load")
    return page


def test_CP_074_api_etiquetas_listado(sesion_et, ev):
    page = sesion_et
    eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-API-001")
    a = api_post(page, "/SistemaWeb/EmailMarketing/Etiquetas/Agregar/", {"etiqueta": "TST-Etiqueta-API-001"})
    assert a.status == 200 and a.json()["success"] is True
    try:
        r = api_get(page, "/SistemaWeb/EmailMarketing/EtiquetasV2/?draw=1&start=0&length=100")
        j = r.json()
        ev.paso("pantalla de etiquetas")
        assert r.status == 200 and j["draw"] == 1
        assert j["recordsTotal"] >= 1 and j["recordsFiltered"] >= 1
        assert {"id", "nombre", "acciones"} <= set(j["data"][0])
        assert "TST-Etiqueta-API-001" in [f["nombre"] for f in j["data"]]
    finally:
        eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-API-001")


def test_CP_075_api_etiquetas_agregar(sesion_et, ev):
    page = sesion_et
    eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-API-002")
    try:
        r = api_post(page, "/SistemaWeb/EmailMarketing/Etiquetas/Agregar/", {"etiqueta": "TST-Etiqueta-API-002"})
        j = r.json()
        assert r.status == 200 and j["success"] is True
        assert j["Etiqueta"]["nombre"] == "TST-Etiqueta-API-002" and isinstance(j["Etiqueta"]["id"], int)
        nombres = [f["nombre"] for f in listar_etiquetas(page)["data"]]
        ev.paso("pantalla de etiquetas")
        assert nombres.count("TST-Etiqueta-API-002") == 1
    finally:
        eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-API-002")


def test_CP_076_api_etiquetas_nombre_repetido(sesion_et, ev):
    page = sesion_et
    eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-API-003")
    try:
        r1 = api_post(page, "/SistemaWeb/EmailMarketing/Etiquetas/Agregar/", {"etiqueta": "TST-Etiqueta-API-003"})
        r2 = api_post(page, "/SistemaWeb/EmailMarketing/Etiquetas/Agregar/", {"etiqueta": "TST-Etiqueta-API-003"})
        j1, j2 = r1.json(), r2.json()
        assert r1.status == r2.status == 200 and j1["success"] is True and j2["success"] is True
        assert j1["Etiqueta"]["id"] != j2["Etiqueta"]["id"]
        filas = [f for f in listar_etiquetas(page, "TST-Etiqueta-API-003")["data"] if f["nombre"] == "TST-Etiqueta-API-003"]
        ev.paso("pantalla de etiquetas")
        assert len(filas) == 2
    finally:
        eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-API-003")


def test_CP_077_api_etiquetas_editar(sesion_et, ev):
    page = sesion_et
    eliminar_etiquetas_por_nombre(page, "TST-Etiqueta-API-004")
    a = api_post(page, "/SistemaWeb/EmailMarketing/Etiquetas/Agregar/", {"etiqueta": "TST-Etiqueta-API-004"}).json()
    id_ = a["Etiqueta"]["id"]
    try:
        r = api_post(page, "/SistemaWeb/EmailMarketing/Etiquetas/Editar/",
                     {"idE": str(id_), "etiquetaEditar": "TST-Etiqueta-API-004-B"})
        j = r.json()
        assert r.status == 200 and j["success"] is True
        assert "Etiqueta modificada exisomente" in j["mensaje"]
        assert j["nombre"] == "TST-Etiqueta-API-004-B"
        fila = [f for f in listar_etiquetas(page)["data"] if f["id"] == id_]
        ev.paso("pantalla de etiquetas")
        assert fila and fila[0]["nombre"] == "TST-Etiqueta-API-004-B"
    finally:
        eliminar_etiqueta(page, id_)


def test_CP_078_api_listas_listado(sesion_et, ev):
    page = sesion_et
    r = api_get(page, "/SistemaWeb/EmailMarketing/ListasSuscriptores/?draw=1&start=0&length=10")
    j = r.json()
    ev.paso("pantalla de etiquetas")
    assert r.status == 200 and j["draw"] == 1
    assert j["recordsTotal"] >= 1 and j["recordsFiltered"] >= 1 and len(j["data"]) >= 1
