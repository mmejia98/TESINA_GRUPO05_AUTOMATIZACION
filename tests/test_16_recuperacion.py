"""Script 16 (complementario) - Recuperacion ante fallas inducidas (FI-3). Casos: CP-146 y CP-147."""
import re
from playwright.sync_api import expect
from lib import helpers_grupoB as B
from lib import helpers_grupoA as A
from lib.helpers import notificacion

NOMBRE_LISTA = "TST-GRP-REC-1"
NOMBRE_PROSPECTO = "TST Prospecto REC"
RUTA_AGREGAR_PROSPECTO = re.compile(r"/GestionClientes/Prospectos/Agregar")


def test_CP_146_perdida_conexion_durante_guardado(cuenta1, ev):
    page = cuenta1
    B.lista_eliminar(page, NOMBRE_LISTA)          # estado inicial limpio
    try:
        B.ir(page, f"{B.RUTA_LISTAS}/Agregar")
        B.lista_llenar(page, NOMBRE_LISTA)
        ev.paso("formulario completo")
        page.context.set_offline(True)             # falla inducida: sin red justo antes de Guardar
        page.click("#btnAgregar")
        page.wait_for_timeout(4000)
        avisos = page.locator(".ui-pnotify:visible").all_inner_texts()
        hay_mensaje = bool(avisos) or page.get_by_text(re.compile("error|conexi|red", re.I)).count() > 0
        ev.paso("sin conexion tras pulsar Guardar")
        page.context.set_offline(False)            # punto de recuperacion
        B.ir(page, B.RUTA_LISTAS)
        B.buscar(page, NOMBRE_LISTA)
        n = B.fila_exacta(page, NOMBRE_LISTA).count()
        ev.paso("listado filtrado por TST-GRP-REC-1")
        assert n <= 1, f"Registro duplicado: {n} listas '{NOMBRE_LISTA}'"
        if n == 0:
            assert hay_mensaje, ("No se guardo la lista y la plataforma no mostro ningun mensaje de error "
                                 "comprensible (el usuario no sabe que fallo)")
    finally:
        page.context.set_offline(False)
        B.lista_eliminar(page, NOMBRE_LISTA)


def test_CP_147_fallo_solicitud_de_guardado(cuenta1, ev):
    page = cuenta1
    A.asegurar_producto(page)
    A.asegurar_referencia(page)
    A.eliminar_primero_de(page, "/SistemaWeb/GestionClientes/Prospectos", NOMBRE_PROSPECTO)
    try:
        A.abrir_form_prospecto(page)
        A.llenar_prospecto(page, NOMBRE_PROSPECTO, "7000-0147")
        ev.paso("formulario completo")
        trazas = []

        def interrumpir(route):
            if route.request.method == "POST":
                trazas.append(route.request.url)
                route.abort("connectionreset")
            else:
                route.continue_()

        page.route(RUTA_AGREGAR_PROSPECTO, interrumpir)
        A.guardar_prospecto(page)
        page.wait_for_timeout(3000)
        ev.paso("solicitud interrumpida")
        (ev.carpeta / "traza_solicitud_fallida.txt").write_text("\n".join(trazas) or "sin solicitud", encoding="utf-8")
        assert trazas, "La solicitud de guardado no se envio"
        assert page.locator("input[name=contacto]").input_value() == NOMBRE_PROSPECTO, "El formulario perdio los datos"
        assert page.locator(".ui-pnotify:visible").count() > 0, "No hubo mensaje de error"
        page.unroute(RUTA_AGREGAR_PROSPECTO)
        boton = page.locator("#btnAgregar")
        assert boton.is_enabled(), "El boton Guardar quedo deshabilitado: no permite reintentar sin recargar"
        boton.click()
        expect(notificacion(page, "Realizado")).to_be_visible(timeout=20000)
        ev.paso("reintento exitoso")
        A.ir(page, "/SistemaWeb/GestionClientes/Prospectos")
        A.buscar_listado(page, NOMBRE_PROSPECTO)
        ev.paso("listado de prospectos")
        assert A.filas_con(page, NOMBRE_PROSPECTO).count() == 1
    finally:
        page.unroute_all()
        A.eliminar_primero_de(page, "/SistemaWeb/GestionClientes/Prospectos", NOMBRE_PROSPECTO)
