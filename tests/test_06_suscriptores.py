"""Script 06 - Email marketing: Suscriptores (M-02).
Casos: CP-046, 047, 049, 050, 051, 052, 053, 054, 055, 056, 058, 070, 071, 161..165.

Desviacion documentada (datos): agregar suscriptores uno por uno consulta un servicio externo de verificacion
de correo (por eso CP-045/048 son manuales). Los datos de las pruebas se cargan con 'Importacion de otra
lista' (copia desde la lista existente 'Prueba'); por eso los correos son los de esa lista y no g5.prueba00x.
La importacion por Excel (CP-071, 161, 165) se abre con ?nNB=1 (sin verificacion externa de correos)."""
import re
import pytest
from playwright.sync_api import expect
from lib import config as C
from lib.helpers import notificacion
from lib.helpers_grupoB import (RUTA_LISTAS, archivo_pdf, buscar, correos_visibles, crear_lista_con_suscriptores, esperar_mensaje,
                                 fila_exacta, fila_sus, ir, lista_contadores, lista_eliminar, lista_guardar_valida,
                                 lista_id, modal_visible, ruta_importar, sufijo, ver_suscriptores)

DATA = C.RAIZ / "data"


@pytest.fixture(scope="module")
def datos(browser):
    """Lista de trabajo con suscriptores copiados; se crea y se elimina una vez por modulo."""
    from lib.helpers import login
    ctx = browser.new_context(viewport={"width": 1366, "height": 800}, locale="es-SV")
    pg = ctx.new_page()
    login(pg, *C.CUENTA_1)
    nombre, idl = crear_lista_con_suscriptores(pg, "TSTB-Sus")
    yield {"nombre": nombre, "id": idl}
    try:
        lista_eliminar(pg, nombre)
    finally:
        ctx.close()


# ---------------------------------------------------------------- alta uno por uno (solo validaciones)
@pytest.mark.parametrize("cp,valor,mensaje", [
    ("CP-046", "", "Este campo es obligatorio."),
    ("CP-047", "abc", "El correo electronico no es un correo válido."),
], ids=["CP-046-correo-vacio", "CP-047-correo-invalido"])
def test_alta_suscriptor_validaciones(page, ev, cuenta1, datos, cp, valor, mensaje):
    antes = lista_contadores(page, datos["nombre"])
    ir(page, f"{RUTA_LISTAS}/Suscriptor/{datos['id']}/Agregar")
    page.locator("input[name=correo_electronico]").fill(valor)
    page.click("#btnAgUnoaUno")
    expect(page.locator("#errcorreo_electronico")).to_contain_text(mensaje)
    ev.paso("mensaje de validacion")
    assert lista_contadores(page, datos["nombre"]) == antes


# ---------------------------------------------------------------- asistente de importacion por Excel
def _asistente_paso2(page, idl):
    ir(page, ruta_importar(idl) + "?nNB=1")
    page.locator("a:visible", has_text="Siguiente").first.click()     # paso 1 -> paso 2
    page.wait_for_selector("#archivocsv", state="attached")
    page.wait_for_timeout(500)


def _xlsx(nombre, encabezado, filas):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    if encabezado:
        ws.append(encabezado)
    for f in filas:
        ws.append(f)
    DATA.mkdir(exist_ok=True)
    ruta = DATA / nombre
    wb.save(ruta)
    return ruta


def _subir_y_siguiente(page, archivo):
    if archivo is not None:
        # Si el archivo es PDF, remover temporalmente el atributo 'accept' que solo permite Excel
        # (la plataforma valida el formato en el servidor y muestra el mensaje de error correcto)
        input_file = page.locator("#archivocsv")
        if str(archivo).lower().endswith(".pdf"):
            input_file.evaluate("el => el.removeAttribute('accept')")
            page.wait_for_timeout(300)
        input_file.set_input_files(str(archivo))
        page.wait_for_timeout(500)
    page.locator("a:visible", has_text="Siguiente").last.click()


def test_CP_049_rechazar_pdf(page, ev, cuenta1, datos):
    _asistente_paso2(page, datos["id"])
    _subir_y_siguiente(page, archivo_pdf("TST-lista.pdf"))
    ev.paso("respuesta al subir un PDF")
    esperar_mensaje(page, "La plantilla debe ser un archivo con formato: csv, txt, ods, xls, xlsx.")


def test_CP_050_rechazar_excel_vacio(page, ev, cuenta1, datos):
    _asistente_paso2(page, datos["id"])
    _subir_y_siguiente(page, _xlsx("TST-vacio.xlsx", None, []))
    ev.paso("respuesta al subir un Excel vacio")
    esperar_mensaje(page, "El archivo que intentas cargar se encuentra vacío")


def test_CP_051_rechazar_columna_renombrada(page, ev, cuenta1, datos):
    _asistente_paso2(page, datos["id"])
    _subir_y_siguiente(page, _xlsx("TST-plantilla-alterada.xlsx", ["Email"], [["g5.prueba001@example.com"]]))
    ev.paso("respuesta ante plantilla alterada")
    esperar_mensaje(page, "Oops! Parece que no has utilizado la plantilla que descargaste en el paso 1")


def test_CP_052_siguiente_sin_archivo(page, ev, cuenta1, datos):
    _asistente_paso2(page, datos["id"])
    _subir_y_siguiente(page, None)
    ev.paso("respuesta sin archivo")
    esperar_mensaje(page, re.compile(r"(carga el archivo|campo es obligatorio)", re.I))


# ---------------------------------------------------------------- acciones sobre suscriptores existentes
def test_CP_053_desuscribir_y_contador(page, ev, cuenta1, datos):
    _, desus = lista_contadores(page, datos["nombre"])
    ver_suscriptores(page, datos["id"])
    correo = correos_visibles(page)[1]
    ev.paso("lista de suscriptores")
    fila_sus(page, correo).first.locator("button[data-original-title=Desuscribir]").click()
    expect(notificacion(page, "")).to_contain_text("Suscriptor desuscrito exitosamente")
    ev.paso("suscriptor desuscrito")
    assert lista_contadores(page, datos["nombre"])[1] == desus + 1


def test_CP_054_resuscribir(page, ev, cuenta1, datos):
    ver_suscriptores(page, datos["id"])
    correo = correos_visibles(page)[2]
    fila_sus(page, correo).first.locator("button[data-original-title=Desuscribir]").click()   # preparacion
    page.wait_for_timeout(2500)
    fila_sus(page, correo).first.locator("button[data-original-title=Resuscribir]").click()
    expect(notificacion(page, "")).to_contain_text("Suscriptor resuscrito exitosamente")
    ev.paso("suscriptor resuscrito")
    page.wait_for_timeout(1500)
    assert fila_sus(page, correo).first.locator("button[data-original-title=Desuscribir]").count() == 1, \
        "La fila no volvio al estado 'Suscrito'"


def test_CP_055_editar_correo_invalido(page, ev, cuenta1, datos):
    ver_suscriptores(page, datos["id"])
    correo = correos_visibles(page)[0]
    fila_sus(page, correo).first.locator("a[data-original-title=Editar]").click()
    page.locator("input[name=correo_electronico]").fill("abc")
    page.click("#btnEditar")
    expect(page.locator("#errcorreo_electronico")).to_contain_text("El correo electronico no es un correo válido.")
    ev.paso("mensaje de formato invalido")
    ver_suscriptores(page, datos["id"])
    assert correo in correos_visibles(page), "El dato original cambio"


def test_CP_056_eliminar_individual(page, ev, cuenta1, datos):
    n = lista_contadores(page, datos["nombre"])[0]
    ver_suscriptores(page, datos["id"])
    correo = correos_visibles(page)[3]
    fila_sus(page, correo).first.locator("button.btn-danger").last.click()
    expect(modal_visible(page)).to_contain_text("Seguro que desea eliminar")
    ev.paso("modal de confirmacion")
    page.click("#btnEliminar")
    expect(notificacion(page, "")).to_contain_text("Suscriptor eliminado exitosamente")
    ev.paso("suscriptor eliminado")
    page.wait_for_timeout(2000)
    ir(page, RUTA_LISTAS)
    page.wait_for_timeout(1000)
    assert lista_contadores(page, datos["nombre"])[0] == n - 1


def test_CP_058_eliminar_seleccionados(page, ev, cuenta1, datos):
    n = lista_contadores(page, datos["nombre"])[0]
    ver_suscriptores(page, datos["id"])
    for c in correos_visibles(page)[:2]:
        fila_sus(page, c).first.locator("td").first.click(position={"x": 4, "y": 4})
    page.wait_for_timeout(500)
    ev.paso("dos filas seleccionadas")
    page.click("#btnEliminarSeleccionados")
    expect(modal_visible(page)).to_contain_text("Seguro que desea eliminar")
    page.locator(".modal.in:visible .btn-danger").last.click()
    expect(notificacion(page, "")).to_contain_text("Suscriptores eliminados exitosamente")
    ev.paso("suscriptores eliminados")
    page.wait_for_timeout(2000)
    ir(page, RUTA_LISTAS)
    page.wait_for_timeout(1000)
    assert lista_contadores(page, datos["nombre"])[0] == n - 2


# ---------------------------------------------------------------- CP-070 modificar lista
def test_CP_070_modificar_lista(page, ev, cuenta1):
    original = f"TSTB-GRP-002-{sufijo()}"
    nuevo = original + "-MOD"
    lista_guardar_valida(page, original)
    try:
        ir(page, RUTA_LISTAS)
        page.wait_for_timeout(1000)
        # Limpiar búsqueda antes de contar (botón específico del listado)
        page.locator("button[data-original-title='Limpiar']").first.click()
        page.wait_for_timeout(1000)
        total_antes = page.locator(r"text=/de un total de \d+ registros/").first.inner_text()
        buscar(page, original)
        fila_exacta(page, original).first.locator("a[data-original-title='Editar lista']").click()
        page.wait_for_url(re.compile(r"/ListasSuscriptores/Editar/\d+"), timeout=15000)
        page.locator("input[name=nombre]:not([disabled]):not([readonly])").fill(nuevo)
        ev.paso("nombre cambiado")
        page.locator("#btnEditar, #btnAgregar, button:has-text('Guardar'), button:has-text('Editar')").first.click()
        page.wait_for_timeout(3000)
        ev.paso("tras guardar")
        ir(page, RUTA_LISTAS)
        page.wait_for_timeout(1000)
        # Limpiar búsqueda después también
        page.locator("button[data-original-title='Limpiar']").first.click()
        page.wait_for_timeout(1000)
        assert page.locator(r"text=/de un total de \d+ registros/").first.inner_text() == total_antes
        buscar(page, nuevo)
        expect(fila_exacta(page, nuevo)).to_have_count(1)
        buscar(page, original)
        expect(fila_exacta(page, original)).to_have_count(0)
        ev.paso("busqueda del nombre nuevo y del anterior")
    finally:
        lista_eliminar(page, nuevo)
        lista_eliminar(page, original)


# ---------------------------------------------------------------- importaciones completas (nNB=1)
# Pasos 3 y 4 del asistente: se avanza con «Siguiente» y se confirma con el boton «Finalizar» (carga inmediata si hay < 300 correos).
def _importar_completo(page, idl, archivo):
    """Paso 2 -> 3 -> 4 del asistente. Devuelve el texto de avisos tras confirmar."""
    _asistente_paso2(page, idl)
    _subir_y_siguiente(page, archivo)
    page.wait_for_timeout(3000)
    
    # Paso 3: si hay correos invalidos (en rojo), la plataforma bloquea el avance.
    # Se deben eliminar antes de continuar.
    filas_invalidas = page.locator("table tbody tr.danger, table tbody tr.text-danger")
    while filas_invalidas.count() > 0:
        filas_invalidas.first.locator("button.btn-danger, a.btn-danger").last.click()
        # Confirmar eliminacion si aparece modal
        page.wait_for_timeout(500)
        modal = page.locator(".ModalEliminar:visible")
        if modal.count() > 0:
            # El boton de confirmar en ModalEliminar suele ser btn-danger con texto "Eliminar"
            modal.locator("button.btn-danger").first.click()
            page.wait_for_timeout(1500)
    
    for _ in range(5):
        # Paso 4: el boton verde grande «Finalizar» esta en el cuerpo; el «Siguiente» del pie queda deshabilitado
        fin = page.get_by_text(re.compile(r"^\s*Finalizar\s*$")).locator("visible=true")
        if fin.count() > 0:
            fin.first.click()
            page.wait_for_timeout(3000)
            return
        sig = page.locator("a:visible, button:visible").filter(has_text=re.compile(r"^\s*(Siguiente|Importar.*)\s*$"))
        if sig.count() == 0:
            break
        sig.last.click()
        page.wait_for_timeout(2500)


@pytest.fixture
def lista_imp(page, cuenta1):
    nombre = f"TSTB-IMP-{sufijo()}"
    lista_guardar_valida(page, nombre)
    idl = lista_id(page, nombre)
    yield nombre, idl
    lista_eliminar(page, nombre)


def lista_contadores_total(page, idl):
    ir(page, f"{RUTA_LISTAS}/{idl}/Suscriptor/Ver")
    page.wait_for_timeout(2500)
    return page.locator("#tblSuscriptores tbody tr a.collapsed").count()


def test_CP_071_importar_plantilla_valida(page, ev, cuenta1, lista_imp):
    nombre, idl = lista_imp
    filas = [[f"tst.import{i}@sumetest.invalid"] for i in range(1, 6)]
    _importar_completo(page, idl, _xlsx("TST-import-5.xlsx", ["Correo electronico"], filas))
    ev.paso("tras el asistente")
    page.wait_for_timeout(8000)
    lista_contadores_total(page, idl)
    ev.paso("suscriptores de la lista")
    assert sorted(correos_visibles(page)) == sorted(f[0] for f in filas)


def _preparar_con_previos(page, idl):
    _importar_completo(page, idl, _xlsx("TST-previos.xlsx", ["Correo electronico"],
                                        [["tst.previo1@sumetest.invalid"], ["tst.previo2@sumetest.invalid"]]))
    page.wait_for_timeout(8000)
    assert lista_contadores_total(page, idl) == 2, "No se pudo preparar el estado previo (2 suscriptores)"


def test_CP_161_importacion_parcial(page, ev, cuenta1, lista_imp):
    _, idl = lista_imp
    _preparar_con_previos(page, idl)
    filas = [[f"tst.import{i}@sumetest.invalid"] for i in range(1, 5)] + [["tst.malo@"]]
    _importar_completo(page, idl, _xlsx("TST-parcial.xlsx", ["Correo electronico"], filas))
    page.wait_for_timeout(8000)
    ev.paso("tras importar")
    assert lista_contadores_total(page, idl) == 6, "Se esperaban 6 suscriptores (2 previos + 4 validos)"
    ev.paso("lista con 6 suscriptores")


def test_CP_162_sin_columna_correo(page, ev, cuenta1, lista_imp):
    _, idl = lista_imp
    _asistente_paso2(page, idl)
    _subir_y_siguiente(page, _xlsx("TST-sin-correo.xlsx", ["Nombre"], [["Ana"], ["Luis"], ["Eva"]]))
    ev.paso("respuesta ante archivo sin columna de correo")
    esperar_mensaje(page, re.compile(r"no has utilizado la plantilla|columna|correo", re.I))
    assert lista_contadores_total(page, idl) == 0


def test_CP_163_pdf_rechazado(page, ev, cuenta1, lista_imp):
    _, idl = lista_imp
    _asistente_paso2(page, idl)
    _subir_y_siguiente(page, archivo_pdf("tst-suscriptores.pdf"))
    ev.paso("respuesta al subir PDF")
    esperar_mensaje(page, re.compile(r"debe ser un archivo con formato", re.I))
    assert lista_contadores_total(page, idl) == 0


def test_CP_164_plantilla_vacia(page, ev, cuenta1, lista_imp):
    _, idl = lista_imp
    _asistente_paso2(page, idl)
    _subir_y_siguiente(page, _xlsx("TST-solo-encabezado.xlsx", ["Correo electronico"], []))
    ev.paso("respuesta ante plantilla sin filas")
    esperar_mensaje(page, re.compile(r"vac[ií]o|sin datos", re.I))
    assert lista_contadores_total(page, idl) == 0


def test_CP_165_correos_repetidos(page, ev, cuenta1, lista_imp):
    _, idl = lista_imp
    _preparar_con_previos(page, idl)
    filas = [["tst.dup1@sumetest.invalid"], ["tst.dup1@sumetest.invalid"], ["tst.previo1@sumetest.invalid"]]
    _importar_completo(page, idl, _xlsx("TST-duplicados.xlsx", ["Correo electronico"], filas))
    page.wait_for_timeout(8000)
    ev.paso("tras importar")
    assert lista_contadores_total(page, idl) == 3, "Se esperaban 3 suscriptores (sin duplicados)"
    ev.paso("lista con 3 suscriptores")
