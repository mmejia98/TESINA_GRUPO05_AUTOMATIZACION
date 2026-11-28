"""Ayudantes del grupo C (paginas de captura, CRM). Solo interfaz web (caja negra)."""
import re
import time
import pytest
from playwright.sync_api import Page, expect
from . import config as C

UA_ESCRITORIO = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                 "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args, pytestconfig):
    """La plataforma redirige a /SoloEscritorio si el agente es 'HeadlessChrome'. Se declara Chrome de
    escritorio, equivalente a abrir el navegador de un usuario real (alternativa: ?tablet=1 en la URL)."""
    if pytestconfig.getoption("--perfil"):
        return browser_context_args   # adaptabilidad: no se fuerza el escritorio
    return {**browser_context_args, "user_agent": UA_ESCRITORIO,
            "viewport": {"width": 1366, "height": 900}, "locale": "es-SV"}


def pausa(pagina: Page, ms: int):
    """Espera que tolera el cierre de la pestaña: el formulario de prospecto (ventana nueva) se cierra solo tras guardar."""
    try:
        pagina.wait_for_timeout(ms)
    except Exception as e:      # TargetClosedError cuando la ventana ya se cerró
        if "closed" not in str(e).lower():
            raise


def sufijo() -> str:
    return time.strftime("%H%M%S")


def ir(page: Page, ruta: str, esperar_red=False):
    page.goto(f"{C.URL}{ruta}")
    page.wait_for_load_state("load")
    if esperar_red:
        try:
            page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass


def cerrar_popovers(page: Page):
    """Los usuarios nuevos ven un popover guía (webui-popover) con un fondo que intercepta los clics; se cierra como lo haría una persona."""
    fondo = page.locator(".webui-popover-backdrop")
    for _ in range(3):
        if fondo.count() == 0 or not fondo.first.is_visible():
            return
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        if fondo.count() and fondo.first.is_visible():
            cerrar = page.locator(".webui-popover .close, .webui-popover [data-dismiss], .webui-popover button").first
            if cerrar.count():
                cerrar.click()
            else:
                fondo.first.click(position={"x": 5, "y": 5}, force=True)
            page.wait_for_timeout(300)


def buscar_en_listado(page: Page, texto: str):
    """Usa el cuadro 'Buscar...' del listado y pulsa la lupa 'Buscar'."""
    cerrar_popovers(page)
    caja = page.get_by_placeholder("Buscar...").first
    caja.fill(texto)
    caja.locator("xpath=following-sibling::div[contains(@class,'input-group-btn')]//button[@data-original-title='Buscar']").click()
    page.wait_for_timeout(1200)


def filas_visibles(page: Page):
    return page.locator("table tbody tr:visible")


def fila_con(page: Page, texto: str):
    return page.locator("table tbody tr").filter(has_text=texto)


# ------------------------------------------------------------------ paginas de captura
RUTA_LISTADO_PAGINAS = "/SistemaWeb/PaginasAterrizaje/MisPlantillas"


def listado_paginas(page: Page):
    ir(page, RUTA_LISTADO_PAGINAS)
    page.wait_for_selector("#tblPaginasxCliente tbody tr", timeout=20000)
    page.wait_for_timeout(800)


def total_registros(page: Page) -> int:
    """Lee 'de un total de N registros' del pie del DataTable (filtrado o no)."""
    txt = page.locator("#tblPaginasxCliente_info").inner_text()
    m = re.findall(r"(\d+) registros", txt)
    return int(m[-1]) if m else 0


def buscar_pagina(page: Page, nombre: str):
    buscar_en_listado(page, nombre)
    page.wait_for_timeout(600)


def abrir_dialogo_nueva_pagina(page: Page):
    """Listado > 'Agregar' > acordeon 'Captura o Contacto' > plantilla base (En Blanco) > Seleccionar."""
    page.locator("a.btnAgregar").first.click()
    page.wait_for_load_state("load")
    page.get_by_text("Captura o Contacto", exact=True).click()
    page.wait_for_timeout(700)
    page.locator("#plantC .btnSelectionP").first.click()
    expect(page.locator("#nombre")).to_be_visible()


def crear_pagina(page: Page, nombre: str):
    listado_paginas(page)
    abrir_dialogo_nueva_pagina(page)
    page.locator("#nombre").fill(nombre)
    page.locator("#btnAgrgarP").click()


def existe_pagina(page: Page, nombre: str) -> bool:
    listado_paginas(page)
    buscar_pagina(page, nombre)
    return fila_con(page, nombre).count() > 0 and nombre in page.locator("#tblPaginasxCliente tbody").inner_text()


def eliminar_pagina(page: Page, nombre: str, confirmar=True):
    """Elimina la pagina cuyo nombre coincide exactamente (si existe). Devuelve True si la elimino."""
    listado_paginas(page)
    buscar_pagina(page, nombre)
    fila = page.locator("#tblPaginasxCliente tbody tr").filter(has=page.locator("td", has_text=re.compile(f"^{re.escape(nombre)}$")))
    if fila.count() == 0:
        return False
    fila.first.locator("button[id^='btnEliminar']").click()
    dlg = page.locator(".bootstrap-dialog:visible, .modal.in")
    dlg.get_by_role("button", name="Eliminar").last.click()
    page.wait_for_timeout(1500)
    return True


def asegurar_pagina(page: Page, nombre: str):
    """Precondicion: la pagina existe (si no, se crea por la interfaz)."""
    if not existe_pagina(page, nombre):
        crear_pagina(page, nombre)
        page.wait_for_url(re.compile(r"PlantillasxCliente/(Editar|Ver)|SoloEscritorio"), timeout=30000)


def abrir_dialogo_nueva_pagina_desde_listado(page: Page):
    listado_paginas(page)
    abrir_dialogo_nueva_pagina(page)


def ir_a_publicar(page: Page, nombre: str):
    listado_paginas(page)
    buscar_pagina(page, nombre)
    fila_con(page, nombre).first.locator("a[data-original-title='Publicar página']").click()
    page.wait_for_url(re.compile(r"Seo/Publicar/"), timeout=20000)
    page.wait_for_load_state("load")
    expect(page.locator("#title")).to_be_visible()


def elegir_publicar_en(page: Page, texto: str):
    page.locator("button.dropdown-toggle[data-id='publicarEn'], .bootstrap-select:has(#publicarEn) button.dropdown-toggle").first.click()
    page.locator(".bootstrap-select.open li a, .bootstrap-select.show li a").filter(has_text=texto).first.click()


# ------------------------------------------------------------------ CRM: productos, referencias, listados
def esperar_tabla(page: Page, ms=1200):
    page.wait_for_load_state("load")
    page.wait_for_timeout(ms)


def pnotify_textos(page: Page) -> str:
    return " | ".join(page.locator(".ui-pnotify").all_inner_texts())


def esperar_notificacion(page: Page, patron: str, timeout=20000) -> str:
    """Espera una notificacion PNotify que contenga el texto (regex) y devuelve su texto completo."""
    loc = page.locator(".ui-pnotify").filter(has_text=re.compile(patron, re.I)).first
    expect(loc).to_be_visible(timeout=timeout)
    return loc.inner_text()


def listado(page: Page, ruta: str):
    ir(page, ruta)
    esperar_tabla(page, 1800)


def buscar_y_filas(page: Page, texto: str):
    """Busca en el listado y devuelve el locator de filas de datos (sin la fila 'sin resultados')."""
    buscar_en_listado(page, texto)
    page.wait_for_timeout(800)
    return page.locator("table tbody tr:not(:has(td.dataTables_empty))").filter(has_text=texto)


def seleccionar_selectpicker(page: Page, selector_select: str, texto: str, ambito=None):
    """Elige una opcion en un <select class=selectpicker> (bootstrap-select) por texto visible.
    El contenedor visible es hermano (o ancestro) del <select> original."""
    base = ambito or page
    sel = base.locator(selector_select).first
    cont = sel.locator(
        "xpath=(ancestor::div[contains(@class,'bootstrap-select')][1]"
        " | preceding-sibling::div[contains(@class,'bootstrap-select')][1]"
        " | following-sibling::div[contains(@class,'bootstrap-select')][1])[1]")
    try:
        cont.locator("button.dropdown-toggle").click(timeout=8000)
        cont.locator("li a").filter(has_text=texto).first.click(timeout=8000)
        page.keyboard.press("Escape")
    except Exception:
        # Respaldo: si el widget no responde al clic (capas encima, componente aun sin inicializar), se fija la opcion
        # directamente en el <select> y se avisa al componente; el valor enviado al servidor es el mismo.
        base.evaluate("""([css, t]) => { const s = document.querySelector(css);
            const o = [...s.options].find(o => o.text.trim().includes(t));
            if (!o) throw new Error('Opcion no encontrada: ' + t);
            s.value = o.value;
            if (window.jQuery) { try { jQuery(s).selectpicker('refresh'); } catch (e) {} jQuery(s).trigger('change'); } }""",
                      [selector_select, texto])


RUTA_PRODUCTOS = "/SistemaWeb/GestionClientes/Productos"
RUTA_REFERENCIAS = "/SistemaWeb/GestionClientes/Referencias"
RUTA_PROSPECTOS = "/SistemaWeb/GestionClientes/Prospectos"
RUTA_CLIENTES = "/SistemaWeb/GestionClientes/Clientes"


def guardar_producto(page: Page, nombre: str, tipo="Servicio", precio="100", cantidad="10", esperar=True):
    ir(page, RUTA_PRODUCTOS + "/Agregar")
    page.wait_for_timeout(1500)
    page.locator("input[name='nombre']").fill(nombre)
    seleccionar_selectpicker(page, "#slTipo", tipo)
    if precio is not None:
        page.locator("input[name='precio']").fill(precio)
    if cantidad is not None:
        page.locator("input[name='cantidad']").fill(cantidad)
    gracias = page.locator("input[name='urlAgradecimiento']")
    if tipo == "Servicio" and gracias.is_visible() and nombre:
        # En esta cuenta (tienda en linea configurada) la ruta de agradecimiento es obligatoria para servicios
        gracias.fill("https://example.com/gracias")
    if tipo == "Producto":
        _completar_producto_fisico(page)
    page.locator("button:has-text('Guardar'):visible").first.click()


# ------------------------------------------------------------------ fotografía de productos
def _generar_y_subir_imagen(page: Page, img_path: str, color: str = "blue"):
    """Genera una imagen PNG simple y la sube a la biblioteca de imágenes del diálogo."""
    from PIL import Image
    img = Image.new('RGB', (400, 400), color=color)
    img.save(img_path)
    
    dlg = page.locator('.bootstrap-dialog:visible').last
    dlg.locator('input[type=file]').first.set_input_files(img_path)
    page.wait_for_timeout(5000)  # esperar a que se suba
    
    # Seleccionar la última imagen del select
    page.evaluate('''() => {
        const sel = document.querySelector("#slBiblioteca");
        const options = [...sel.options].filter(o => o.value);
        if (options.length > 0) {
            sel.value = options[options.length - 1].value;
            if (window.jQuery) jQuery(sel).trigger("change");
        }
    }''')
    page.wait_for_timeout(1000)
    
    # Hacer clic en el botón para confirmar
    btn = dlg.locator('#btnCrearImagen')
    if btn.count() > 0:
        btn.first.click()
        # Esperar a que el diálogo se cierre
        try:
            dlg.wait_for(state="hidden", timeout=10000)
        except Exception:
            # Si no se cierra automáticamente, cerrar manualmente
            page.wait_for_timeout(1000)
            dlg_cerrado = page.locator('.bootstrap-dialog:visible').last
            if dlg_cerrado.count() > 0:
                cerrar = dlg_cerrado.locator('.bootstrap-dialog-close-button button.close')
                if cerrar.count() > 0:
                    cerrar.first.click()
                    page.wait_for_timeout(1000)


def _elegir_fotografia(page: Page):
    """Abre la biblioteca, sube una imagen generada y la selecciona como fotografía del producto."""
    import tempfile, os, time
    
    # Abrir el diálogo de la biblioteca
    page.locator("#imgFotografia").click()
    page.wait_for_timeout(2000)
    
    img_path = os.path.join(tempfile.gettempdir(), f"fotografia_{os.getpid()}_{int(time.time())}.png")
    try:
        _generar_y_subir_imagen(page, img_path, color="blue")
    finally:
        # Esperar un poco para que Playwright libere el archivo
        time.sleep(1)
        try:
            if os.path.exists(img_path):
                os.remove(img_path)
        except Exception:
            pass  # Si no se puede eliminar, no es crítico


def _completar_producto_fisico(page: Page):
    """Un producto FÍSICO exige, además del precio y la cantidad: fotografía, caducidad, margen de ganancia, peso y ruta de
    agradecimiento (comprobado en la interfaz; el servicio solo exige la ruta de agradecimiento)."""
    _elegir_fotografia(page)
    page.locator("input[name='txtCaducidad']").fill("1")
    cad = page.locator("select[name='slCaducidad']")
    cad.select_option(index=1, force=True) if cad.is_visible() else cad.evaluate(
        "e => { e.selectedIndex = 1; $(e).selectpicker && $(e).selectpicker('refresh'); e.dispatchEvent(new Event('change')); }")
    page.locator("input[name='txtGanancia']").fill("10")
    peso = page.locator("input[name='peso']")
    if peso.count() and peso.is_visible():
        peso.fill("1")
    gracias = page.locator("input[name='urlAgradecimiento']")
    if gracias.count() and gracias.is_visible():
        gracias.fill("https://example.com/gracias")


def existe_producto(page: Page, nombre: str) -> bool:
    listado(page, RUTA_PRODUCTOS)
    return buscar_y_filas(page, nombre).count() > 0


def asegurar_producto(page: Page, nombre: str, tipo="Servicio", precio="100", cantidad="10"):
    if existe_producto(page, nombre):
        return
    guardar_producto(page, nombre, tipo, precio, cantidad)
    esperar_notificacion(page, "ingresado exitosamente")
    page.wait_for_timeout(2500)


def guardar_referencia(page: Page, nombre: str):
    ir(page, RUTA_REFERENCIAS + "/Agregar")
    page.wait_for_timeout(1200)
    page.locator("input[name='nombre']").fill(nombre)
    page.locator("#btnAgregar").click()


def asegurar_referencia(page: Page, nombre: str):
    listado(page, RUTA_REFERENCIAS)
    if buscar_y_filas(page, nombre).count() > 0:
        return
    guardar_referencia(page, nombre)
    page.wait_for_timeout(3500)


# ------------------------------------------------------------------ CRM: prospectos
def abrir_form_prospecto(page: Page):
    """Prospectos > icono 'Agregar prospecto' > 'Agregar como nuevo' (abre el formulario en ventana nueva)."""
    listado(page, RUTA_PROSPECTOS)
    # El boton puede ser #iconoAgregar, un enlace con clase btnAgregar, o un enlace con texto "Agregar prospecto"
    btn = page.locator("#iconoAgregar, a.btnAgregar, a:has-text('Agregar prospecto')").first
    btn.click()
    expect(page.get_by_role("button", name="Agregar como nuevo")).to_be_visible(timeout=10000)
    with page.context.expect_page() as nueva:
        page.get_by_role("button", name="Agregar como nuevo").click()
    f = nueva.value
    f.wait_for_load_state("load")
    f.wait_for_selector("#frmAgregar", timeout=20000)
    pausa(f, 1500)
    return f


def agregar_producto_a_form(f: Page, nombre_producto: str, cantidad="1", precio=None):
    """Pulsa el '+' de 'Producto/Servicio (*)', elige el producto en el dialogo y pulsa 'Agregar'."""
    f.locator("#tblProductosVenta thead span.label-success").click()
    dlg = f.locator(".bootstrap-dialog:visible")
    expect(dlg).to_be_visible()
    dlg.locator(".bootstrap-select button.dropdown-toggle").first.click()
    dlg.locator(".bootstrap-select li a").filter(has_text=nombre_producto).first.click()
    f.keyboard.press("Escape") if False else dlg.locator(".modal-title, .bootstrap-dialog-title").first.click()
    # El botón cambia según el contexto: Clientes usa #btnEliminar, Prospectos usa #btnAgregar
    btn = dlg.locator("#btnAgregar:visible, #btnEliminar:visible").first
    btn.click()
    pausa(f, 800)
    fila = f.locator("#tblProductosVenta tbody tr").filter(has_text=nombre_producto).first
    if cantidad != "1":
        fila.locator("input.nmPVC").fill(cantidad)
    if precio is not None:
        fila.locator("input.nmPVPV").fill(precio)


def elegir_vendedor(f: Page, texto: str | None = None):
    """Elige el vendedor de 'Asignar a...'. Las opciones muestran el NOMBRE del usuario (p. ej. 'SC Tienda - Pendientes: 49'),
    no su nombre de usuario de acceso. Sin texto, elige el primer vendedor real de la lista (el dueño de la cuenta)."""
    if texto:
        seleccionar_selectpicker(f, "#asignado_a", texto)
        return
    cont = f.locator("#asignado_a").locator("xpath=following-sibling::div[contains(@class,'bootstrap-select')][1]")
    cont.locator("button.dropdown-toggle").click()
    cont.locator("li:not(.disabled) a").nth(1).click()      # índice 0 = 'Seleccione un vendedor...'
    f.keyboard.press("Escape")


def cerrar_coincidencia(f: Page):
    """Al escribir un teléfono o correo parecido al de otro registro la plataforma abre «Coincidencia de Datos» (tapa el formulario).
    Se cierra con la X, como lo haría una persona, para poder seguir llenando el formulario."""
    pausa(f, 900)
    dlg = f.locator(".bootstrap-dialog:visible").filter(has_text="Coincidencia")
    if dlg.count():
        dlg.last.get_by_role("button", name="Eliminar Mensaje").click()      # descarta el aviso sin cargar el registro existente
        pausa(f, 500)


def completar_form_prospecto(f: Page, contacto: str, telefono: str | None, correo: str | None = None,
                             producto: str | None = "TST Servicio 001", cantidad="1", precio=None,
                             referencia: str | None = "TST Referencia 001", asignado: str | None = None,
                             comentario: str | None = None):
    f.locator("input[name='contacto']").fill(contacto)
    if telefono is not None:
        f.locator("input[name='telefono-in']").fill(telefono)
        f.locator("input[name='telefono-in']").blur()
        cerrar_coincidencia(f)
    if correo is not None:
        f.locator("input[name='correo_electronico']").fill(correo)
        f.locator("input[name='correo_electronico']").blur()
        cerrar_coincidencia(f)
    if comentario:
        f.locator("#comentario").fill(comentario)
    if producto:
        agregar_producto_a_form(f, producto, cantidad, precio)
    if referencia:
        seleccionar_selectpicker(f, "#referencias_id", referencia)
    elegir_vendedor(f, asignado)


def guardar_form(f: Page):
    f.locator("#btnAgregar").click()


def crear_prospecto(page: Page, contacto: str, telefono: str, correo: str | None = None, **kw):
    """Alta completa de un prospecto por la interfaz. Devuelve el texto de la notificacion."""
    f = abrir_form_prospecto(page)
    completar_form_prospecto(f, contacto, telefono, correo, **kw)
    guardar_form(f)
    try:
        txt = esperar_notificacion(f, "ingresado exitosamente", timeout=20000)
    except Exception:
        txt = pnotify_textos(f)
    pausa(f, 3500)
    if not f.is_closed():
        f.close()
    return txt


def asegurar_prospecto(page: Page, contacto: str, telefono: str, correo: str | None = None, **kw):
    listado(page, RUTA_PROSPECTOS)
    if buscar_y_filas(page, contacto).count() == 0:
        crear_prospecto(page, contacto, telefono, correo, **kw)


def eliminar_prospecto(page: Page, contacto: str) -> int:
    """Elimina por la interfaz los prospectos cuyo nombre contiene `contacto` (limpieza de datos TST). Devuelve cuántos eliminó."""
    eliminados = 0
    for _ in range(10):                                  # tope de seguridad
        listado(page, RUTA_PROSPECTOS)
        filas = buscar_y_filas(page, contacto)
        if filas.count() == 0:
            break
        filas.first.locator("a[data-original-title='Eliminar']").click()
        dlg = page.locator(".bootstrap-dialog:visible")
        expect(dlg).to_contain_text("Eliminar registro")
        dlg.get_by_role("button", name="Eliminar").last.click()
        esperar_notificacion(page, "eliminado")
        eliminados += 1
        page.wait_for_timeout(1200)
    return eliminados


def eliminar_productos(page: Page, texto: str, tope: int = 6) -> int:
    """Elimina por la interfaz todos los productos/servicios cuyo nombre contiene `texto` (limpieza de datos TST)."""
    n = 0
    for _ in range(tope):
        listado(page, RUTA_PRODUCTOS)
        filas = buscar_y_filas(page, texto)
        if filas.count() == 0:
            break
        boton = filas.first.locator("a[data-original-title='Eliminar']")
        if boton.count() == 0:       # la plataforma no deja eliminar productos asociados a un pedido o prospecto
            break
        boton.click()
        dlg = page.locator(".bootstrap-dialog:visible")
        expect(dlg).to_contain_text("Eliminar registro")
        dlg.get_by_role("button", name="Eliminar").last.click()
        esperar_notificacion(page, "eliminado")
        page.wait_for_timeout(1200)
        n += 1
    return n


def con_limpieza_productos(prefijo: str):
    """Decorador: deja el caso repetible. Borra los productos TST del prefijo antes (precondición limpia) y después de ejecutar."""
    import functools

    def deco(fn):
        @functools.wraps(fn)
        def envuelto(*a, **k):
            page = k.get("sesion") or a[0]
            eliminar_productos(page, prefijo)
            try:
                return fn(*a, **k)
            finally:
                try:
                    eliminar_productos(page, prefijo)
                except Exception:
                    pass
        return envuelto
    return deco


def escribir_comentario(pagina: Page, texto: str):
    """El «Comentario» de un seguimiento es un editor de texto enriquecido (wysihtml5) dentro de un iframe: el textarea #comentario
    está oculto. Se escribe en el cuerpo editable del iframe, como lo haría una persona."""
    cuerpo = pagina.frame_locator("iframe.wysihtml5-sandbox").first.locator("body")
    cuerpo.click()
    pagina.wait_for_timeout(500)
    cuerpo.press_sequentially(texto, delay=5)       # teclas reales: el editor sincroniza el textarea oculto
    pagina.wait_for_timeout(1000)
    # Forzar sincronización del editor WYSIWYG con el textarea oculto
    pagina.evaluate("""() => { 
        const t = document.querySelector('#comentario'); 
        const w = window.jQuery && jQuery(t).data('wysihtml5');
        if (w && w.editor && w.editor.synchronizer) w.editor.synchronizer.sync(); 
    }""")
    pagina.wait_for_timeout(500)
    # Verificar que el texto llegó al textarea oculto
    valor = pagina.locator("#comentario").input_value().strip()
    if not valor or texto not in valor:
        # Respaldo: escribir directamente en el textarea oculto
        pagina.evaluate("t => { document.querySelector('#comentario').value = t; }", texto)
        pagina.wait_for_timeout(300)
