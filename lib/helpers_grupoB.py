"""Ayudantes del grupo B (Email marketing). Solo interfaz web (caja negra)."""
import re
import time
from pathlib import Path
from playwright.sync_api import Page, expect
from . import config as C

EM = f"{C.URL}/SistemaWeb/EmailMarketing"
RUTA_ETIQ = f"{EM}/EtiquetasV2"
RUTA_LISTAS = f"{EM}/ListasSuscriptores"
RUTA_PERFILES = f"{EM}/Configuracion/Perfiles"
RUTA_CAMP = f"{EM}/Campanhas"


def archivo_pdf(nombre: str = "TST-lista.pdf", carpeta: str = "data") -> Path:
    """Genera un PDF valido (no vacio, con contenido minimo) para pruebas de rechazo de formato.
    La plataforma necesita un PDF estructuralmente valido para reconocerlo como tal y mostrar
    el mensaje de formato no permitido. Un archivo con solo el encabezado '%PDF-1.4' no basta."""
    from reportlab.pdfgen import canvas
    ruta = Path(carpeta) / nombre
    ruta.parent.mkdir(exist_ok=True)
    c = canvas.Canvas(str(ruta))
    c.setFont("Helvetica", 12)
    c.drawString(72, 720, "Archivo PDF de prueba para validacion de formatos.")
    c.save()
    return ruta


def sufijo() -> str:
    return time.strftime("%m%d%H%M%S")


def ir(page: Page, url: str):
    try:
        page.goto(url)
    except Exception as e:                 # p. ej. net::ERR_ABORTED por una navegacion pendiente tras guardar
        if "ERR_ABORTED" not in str(e):
            raise
        page.wait_for_timeout(1500)
        page.goto(url)
    page.wait_for_load_state("load")


def buscar(page: Page, texto: str):
    """Usa el cuadro 'Buscar...' del listado (DataTables) y pulsa la lupa."""
    caja = page.locator("input[placeholder='Buscar...']:visible").first
    caja.fill(texto)
    boton = page.locator("button[data-original-title='Buscar']:visible").first
    try:
        boton.click(timeout=8000)
    except Exception:
        # Cuentas nuevas: un popover guia (webui-popover) con fondo tapa los clics; se cierra y se reintenta
        page.keyboard.press("Escape")
        page.evaluate("() => document.querySelectorAll('.webui-popover, .webui-popover-backdrop').forEach(e => e.remove())")
        boton.click()
    page.wait_for_timeout(1200)


def filas(page: Page, texto: str):
    return page.locator("table tbody tr").filter(has_text=texto)


def limpiar_busqueda(page: Page):
    page.locator("button[data-original-title='Limpiar']:visible").first.click()
    page.wait_for_timeout(800)


def modal():
    return None


def modal_visible(page: Page):
    return page.locator(".modal.in:visible, .modal.show:visible").last


def msg_obligatorio(page: Page):
    return page.get_by_text("Este campo es obligatorio.").first


# ------------------------------------------------------------------ etiquetas
def etiqueta_agregar(page: Page, nombre: str):
    ir(page, RUTA_ETIQ)
    page.fill("#etiqueta", nombre)
    page.click("#btnAgregarv2")
    page.wait_for_timeout(1500)


def etiqueta_eliminar_todas(page: Page, nombre: str):
    """Limpieza: elimina cada fila con ese nombre exacto (si existe)."""
    ir(page, RUTA_ETIQ)
    for _ in range(6):
        buscar(page, nombre)
        f = filas(page, nombre)
        if f.count() == 0 or not re.search(re.escape(nombre), f.first.inner_text()):
            break
        f.first.locator("button.btn-danger").click()
        page.wait_for_timeout(600)
        page.click("#btnEliminar")
        page.wait_for_timeout(1500)


# ------------------------------------------------------------------ listas
PERFIL = None  # se elige dinámicamente el primer perfil disponible


def fila_exacta(page: Page, nombre: str):
    """Fila de la tabla cuya primera celda es exactamente `nombre`."""
    return page.locator("table tbody tr").filter(
        has=page.locator("td:first-child", has_text=re.compile(rf"^\s*{re.escape(nombre)}\s*$")))


def lista_llenar(page: Page, nombre: str = "", descripcion: str = "Lista de pruebas del Grupo 5",
                 url: str = "https://example.com/baja", perfil: bool = True):
    page.locator("input[name=nombre]").fill(nombre)
    if perfil:
        page.locator("button[title^='Seleccione un perfil']").click()
        # Selecciona el primer perfil real (indice 1, ya que el indice 0 es "Seleccione un perfil...")
        page.locator(".dropdown-menu.open:visible li a").nth(1).click()
    page.locator("input[name=pagina_desuscripcion]").fill(url)
    page.locator("textarea[name=descripcion]").fill(descripcion)


def lista_guardar_valida(page: Page, nombre: str, **kw):
    """Abre el alta, llena y guarda; espera la redireccion al listado."""
    ir(page, f"{RUTA_LISTAS}/Agregar")
    lista_llenar(page, nombre, **kw)
    page.click("#btnAgregar")
    page.wait_for_url(re.compile(r"/ListasSuscriptores/?$"), timeout=20000)
    page.wait_for_load_state("load")


def lista_id(page: Page, nombre: str) -> int:
    """Id de una lista por su nombre exacto. Lee los enlaces de la fila (cualquiera que lleve el id) y reintenta
    una vez si la lista recien creada aun no aparece en el listado."""
    ultimo = None
    for _ in range(2):
        ir(page, RUTA_LISTAS)
        buscar(page, nombre)
        page.wait_for_timeout(1000)
        fila = fila_exacta(page, nombre)
        if fila.count() > 0:
            for h in fila.first.locator("a[href]").evaluate_all("els => els.map(e => e.getAttribute('href'))"):
                m = re.search(r"/ListasSuscriptores/(?:Editar/|Suscriptor/)?(\d+)", h or "")
                if m:
                    return int(m.group(1))
        ultimo = f"fila={fila.count()}"
        page.wait_for_timeout(2000)
    raise AssertionError(f"No se encontro el id de la lista {nombre!r} en el listado ({ultimo})")


def lista_existe(page: Page, nombre: str) -> bool:
    ir(page, RUTA_LISTAS)
    buscar(page, nombre)
    return fila_exacta(page, nombre).count() > 0


def asegurar_lista(page: Page, nombre: str):
    if not lista_existe(page, nombre):
        lista_guardar_valida(page, nombre)


def lista_eliminar(page: Page, nombre: str) -> bool:
    ir(page, RUTA_LISTAS)
    buscar(page, nombre)
    f = fila_exacta(page, nombre)
    if f.count() == 0:
        return False
    f.first.locator("button.btn-danger").click()
    page.wait_for_selector("#btnEliminar", state="visible")
    page.click("#btnEliminar")
    page.wait_for_timeout(2500)
    return True


def lista_contadores(page: Page, nombre: str):
    """(suscriptores, desuscritos) que muestra el listado de listas."""
    ir(page, RUTA_LISTAS)
    buscar(page, nombre)
    celdas = fila_exacta(page, nombre).first.locator("td")
    return int(celdas.nth(1).inner_text()), int(celdas.nth(2).inner_text())


# ------------------------------------------------------------------ importacion por Excel
def ruta_importar(idl: int) -> str:
    return f"{RUTA_LISTAS}/Suscriptor/{idl}/Agregar/Importar"


def plantilla_descargar(page: Page, idl: int, destino) -> "Path":
    """Descarga la plantilla oficial (paso 1 del asistente) y devuelve su ruta."""
    from pathlib import Path
    ir(page, ruta_importar(idl))
    with page.expect_download() as d:
        page.get_by_text(re.compile("Descargar", re.I)).first.click()
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    d.value.save_as(str(destino))
    return destino


def armar_xlsx(plantilla, filas, salida, quitar_columna=None, renombrar=None):
    """Copia la plantilla oficial, reemplaza sus filas de datos por `filas` (lista de listas) y guarda."""
    import openpyxl
    wb = openpyxl.load_workbook(plantilla)
    ws = wb.active
    if ws.max_row > 1:
        ws.delete_rows(2, ws.max_row)
    for f in filas:
        ws.append(list(f))
    if renombrar:
        for c in ws[1]:
            if c.value in renombrar:
                c.value = renombrar[c.value]
    if quitar_columna:
        for c in list(ws[1]):
            if c.value == quitar_columna:
                ws.delete_cols(c.column)
                break
    wb.save(salida)
    return salida


# ------------------------------------------------------------------ perfiles de correo
def perfil_llenar(page: Page, remitente: str, correo: str, direccion="Calle Prueba 123",
                  empresa="TST Empresa Prueba", telefono="70000000", pais="El Salvador", estado="San Salvador"):
    page.locator("input[name=remitente]").fill(remitente)
    page.locator("input[name=correo_electronico]").fill(correo)
    # selectores bootstrap-select: se elige por el <select> subyacente y se refresca el widget
    page.evaluate("""([p, e]) => {
        const sp = document.querySelector('#pais'); const se = document.querySelector('#estado');
        for (const o of sp.options) if (o.text.trim() === p || o.value === p) { sp.value = o.value; break; }
        $(sp).selectpicker('refresh').trigger('change');
        return new Promise(r => setTimeout(() => {
            for (const o of se.options) if (o.text.trim() === e || o.value === e) { se.value = o.value; break; }
            $(se).selectpicker('refresh').trigger('change'); r();
        }, 1200));
    }""", [pais, estado])
    page.locator("input[name=direccion]").fill(direccion)
    page.locator("input[name=empresa]").fill(empresa)
    page.locator("input[name=telefono]").fill(telefono)


# ------------------------------------------------------------------ mensajes y datos de suscriptores
def textos_mensajes(page: Page) -> str:
    """Todo texto de aviso visible: notificaciones PNotify, mensajes bajo campos y modales."""
    return page.evaluate("""() => [...document.querySelectorAll('.ui-pnotify-text, .text-danger, .modal-body, .alert')]
        .map(e => (e.innerText || '').trim()).filter(Boolean).join(' || ')""")


def esperar_mensaje(page: Page, patron, timeout_ms: int = 12000) -> str:
    """Espera a que algun aviso coincida con `patron` (regex o texto). Devuelve el texto de avisos visto."""
    rx = patron if hasattr(patron, "search") else re.compile(re.escape(patron), re.I)
    fin = time.time() + timeout_ms / 1000
    ult = ""
    while time.time() < fin:
        ult = textos_mensajes(page)
        if rx.search(ult):
            return ult
        page.wait_for_timeout(300)
    raise AssertionError(f"No aparecio el mensaje esperado ({rx.pattern}). Avisos vistos: {ult[:400]!r}")


def origen_con_suscriptores(page: Page, minimo: int = 4) -> str:
    """Nombre de una lista NO de prueba (sin prefijo TST) con al menos `minimo` suscriptores activos, para copiarlos.
    Evita depender de que una lista concreta («Prueba») conserve sus suscriptores activos."""
    ir(page, RUTA_LISTAS)
    page.wait_for_timeout(1500)
    mejor, n_mejor = None, 0
    for fila in page.locator("table tbody tr").all():
        celdas = [c.strip() for c in fila.locator("td").all_inner_texts()]
        if len(celdas) < 3 or not celdas[1].isdigit() or celdas[0].upper().startswith("TST"):
            continue
        if int(celdas[1]) > n_mejor:
            mejor, n_mejor = celdas[0], int(celdas[1])
    assert mejor and n_mejor >= minimo, (
        f"Ninguna lista de origen tiene {minimo} suscriptores activos (dato externo de la sandbox; "
        "reponer suscriptores en la lista 'Prueba' o en 'Lista Normal')")
    return re.sub(r"^[0-9A-Z]{6}\s+", "", mejor)


def importar_de_lista(page: Page, idl: int, origen: str = None):
    """Copia (no mueve) los suscriptores de una lista existente: evita verificar correos con terceros.
    Si no se indica `origen`, se elige la lista no-TST con mas suscriptores activos."""
    origen = origen or origen_con_suscriptores(page)
    ir(page, f"{RUTA_LISTAS}/Suscriptor/{idl}/Agregar")
    page.get_by_text("Importación de otra lista").click()
    page.wait_for_timeout(600)
    page.locator("button[title^='Selecciona una lista']").click()
    page.locator(".dropdown-menu.open:visible li a").filter(has_text=origen).first.click()
    page.check("#rdAccionC")          # C = copiar; M = mover (no se usa jamas)
    page.click("#btnImpOtraLista")
    esperar_mensaje(page, re.compile("importado"), 15000)
    page.wait_for_timeout(2500)


def crear_lista_con_suscriptores(page: Page, prefijo: str = "TSTB"):
    nombre = f"{prefijo}-{sufijo()}"
    lista_guardar_valida(page, nombre)
    idl = lista_id(page, nombre)
    importar_de_lista(page, idl)
    return nombre, idl


def elegir_plantilla(pg: Page):
    """Paso 2 del asistente de campana/secuencia: las plantillas estan en acordeones (bootstrap collapse) cerrados.
    Abre cada categoria hasta que haya un boton `.btnSelectionP` visible y pulsa el primero.
    Confirma el modal que aparece tras la seleccion."""
    import re
    for enlace in pg.locator("a[data-toggle=collapse][href^='#plantilla']").all():
        if not enlace.is_visible():          # categorias ocultas (p. ej. sin plantillas) no se pueden abrir
            continue
        enlace.click(timeout=5000)
        pg.wait_for_timeout(900)
        boton = pg.locator(".panel-collapse.in .btnSelectionP:visible")
        if boton.count() > 0:
            boton.first.click()
            # Confirmar modal "¿Estas seguro de que deseas seleccionar esta plantilla?"
            pg.wait_for_timeout(1500)
            modal = pg.locator(".bootstrap-dialog:visible, .modal.in")
            if modal.count() > 0:
                btns = modal.first.locator("button:not(.close)")
                if btns.count() > 0:
                    btns.last.click()
                    pg.wait_for_timeout(2000)
            return
    # ultimo recurso: pulsar por JavaScript el primer boton de seleccion aunque este oculto por el diseno
    pg.evaluate("() => { const b = document.querySelector('.btnSelectionP'); if (b) b.click(); }")


def correos_visibles(page: Page) -> list:
    return [t.strip() for t in page.locator("#tblSuscriptores tbody tr a.collapsed").all_inner_texts()]


def ver_suscriptores(page: Page, idl: int):
    ir(page, f"{RUTA_LISTAS}/{idl}/Suscriptor/Ver")
    page.wait_for_selector("#tblSuscriptores tbody tr", timeout=15000)
    page.wait_for_timeout(800)


def fila_sus(page: Page, correo: str):
    return page.locator("#tblSuscriptores tbody tr").filter(has_text=correo)
