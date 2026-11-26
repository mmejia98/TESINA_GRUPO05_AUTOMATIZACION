"""Ayudantes del grupo A: administracion de usuarios de la cuenta (Perfil > Usuarios)."""
import re
from playwright.sync_api import Page, expect
from . import config as C
from .helpers import notificacion

ID_CUENTA = "1041"   # id del dueno visible en /SistemaWeb/Perfil/<id>


def id_perfil(page: Page) -> str:
    """Obtiene el id del perfil leyendo el enlace 'Perfil' del menu de usuario."""
    href = page.locator("a[href*='/SistemaWeb/Perfil/']").first.get_attribute("href")
    return re.search(r"/Perfil/(\d+)", href).group(1)


def ir_usuarios(page: Page):
    page.goto(f"{C.URL}/SistemaWeb/Perfil/{id_perfil(page)}/Usuarios")
    page.wait_for_load_state("load")


def buscar_usuario(page: Page, texto: str):
    """Busca un usuario por texto usando el botón 'Buscar' del listado DataTables."""
    caja = page.get_by_placeholder(re.compile("Buscar", re.I)).first
    caja.fill(texto)

    page.locator("button[data-original-title='Buscar']").click()
    page.wait_for_timeout(1500)  # Esperar a que se actualice el listado


def limpiar_busqueda_usuario(page: Page):
    """Limpia el filtro de búsqueda del listado de usuarios."""
    page.locator("button[data-original-title='Limpiar']").click()
    page.wait_for_timeout(1000)


def fila_usuario(page: Page, correo: str):
    return page.locator("table tbody tr").filter(has_text=correo)


def _marcar_modulo_todo(page: Page, modulo: str):
    """Marca el modulo y pulsa 'Marcar Todo' (boton verde) de su cabecera."""
    panel = page.locator(f"#check-modulo-{modulo}").locator("xpath=ancestor::div[contains(@class,'panel-heading')][1]")
    if not page.locator(f"#check-modulo-{modulo}").is_checked():
        page.locator(f"#check-modulo-{modulo}").check()
    panel.locator("button.btn-success").click()


def _desplegar(page: Page, modulo: str):
    page.locator(f"a[href='#{modulo}']").click()
    page.wait_for_timeout(500)


def _submenu_todo(page: Page, modulo: str, submenu: str):
    """Dentro de un modulo desplegado, 'Marcar Todo' de un submenu (Prospectos, Calendario, Clientes...)."""
    chk = page.locator(f"input.check-todos-submenu[value='{submenu}']")
    head = chk.locator("xpath=ancestor::div[contains(@class,'panel-heading')][1]")
    if not chk.is_checked():
        chk.check()
    head.locator("button.btn-success").click()


def elegir_pagina_inicio(page: Page, texto: str):
    page.locator("#pagina_inicio ~ div button").first.click()
    page.locator("#pagina_inicio ~ div .dropdown-menu li:not(.disabled)").filter(has_text=texto).first.click()


def crear_usuario(page: Page, nombre: str, correo: str, clave: str, modulos_todo=(), submenus=None,
                  pagina_inicio: str | None = None):
    """Alta por UI. modulos_todo: ids de modulo con 'Marcar Todo'. submenus: {modulo: [submenu,...]}."""
    ir_usuarios(page)
    page.get_by_role("link", name=re.compile("Agregar usuario", re.I)).click()
    page.wait_for_url(re.compile("Usuarios/Agregar"))
    page.locator("input[name=nombre_completo]").fill(nombre)
    page.locator("input[name=correo_electronico]").fill(correo)
    page.locator("input[name=contrasenha]").fill(clave)
    for m in modulos_todo:
        _marcar_modulo_todo(page, m)
    for m, subs in (submenus or {}).items():
        page.locator(f"#check-modulo-{m}").check()
        _desplegar(page, m)
        for s in subs:
            _submenu_todo(page, m, s)
    if pagina_inicio:
        elegir_pagina_inicio(page, pagina_inicio)
    page.get_by_role("button", name="Guardar").click()


def eliminar_usuario(page: Page, correo: str) -> bool:
    """Limpieza por UI: Perfil > Usuarios > Eliminar (confirmando). Devuelve False si no existia."""
    ir_usuarios(page)
    buscar_usuario(page, correo)
    fila = fila_usuario(page, correo)
    if fila.count() == 0:
        return False
    fila.first.locator("a[data-original-title='Eliminar']").click()
    dlg = page.locator(".modal.in, .modal.show, .bootstrap-dialog").filter(has_text="Seguro que desea eliminar").last
    dlg.get_by_role("button", name=re.compile("Eliminar|Si|Sí|Aceptar", re.I)).last.click()
    expect(notificacion(page, "Felicidades")).to_contain_text("eliminado")
    return True


# ================================================================ selectpicker / productos / referencias / prospectos
def elegir_selectpicker(page: Page, select_css: str, texto: str | None = None, ambito=None):
    """Abre el bootstrap-select hermano del <select> oculto y elige la opcion (por texto o la primera real)."""
    raiz = ambito or page
    try:
        raiz.locator(f"{select_css} ~ div button").first.click(timeout=8000)
        items = raiz.locator(f"{select_css} ~ div .dropdown-menu li:not(.disabled)")
        if texto:
            items.filter(has_text=texto).first.click(timeout=8000)
        else:
            items.nth(1).click(timeout=8000)
    except Exception:
        # Respaldo: fijar la opcion directamente en el <select> y avisar al componente (mismo valor enviado al servidor)
        raiz.evaluate("""([css, t]) => { const s = document.querySelector(css);
            const o = t ? [...s.options].find(o => o.text.trim().includes(t)) : [...s.options].filter(o => o.value)[0];
            if (!o) throw new Error('Opcion no encontrada: ' + t);
            if (s.multiple) { o.selected = true; } else { s.value = o.value; }
            if (window.jQuery) { try { jQuery(s).selectpicker('refresh'); } catch (e) {} jQuery(s).trigger('change'); } }""",
                      [select_css, texto])


def ir(page: Page, ruta: str):
    page.goto(f"{C.URL}{ruta}")
    page.wait_for_load_state("load")


def buscar_listado(page: Page, texto: str):
    caja = page.locator("input[placeholder='Buscar...']:visible").first
    caja.fill(texto)
    page.locator("button[data-original-title='Buscar']:visible, button.btn-primary.btn-sm:visible").first.click()
    page.wait_for_timeout(1200)


def filas_con(page: Page, texto: str):
    return page.locator("table tbody tr").filter(has_text=texto)


def llenar_producto(page: Page, nombre: str, tipo: str = "Servicio", precio="100", cantidad="10"):
    page.locator("input[name=nombre]").fill(nombre)
    elegir_selectpicker(page, "#slTipo", tipo)
    page.locator("input[name=precio]").fill(str(precio))
    page.locator("input[name=cantidad]").fill(str(cantidad))
    gracias = page.locator("input[name=urlAgradecimiento]")
    if gracias.count() and gracias.first.is_visible():       # obligatoria cuando la cuenta tiene Tienda en linea
        gracias.first.fill("https://example.com/gracias")


def existe_en_listado(page: Page, ruta: str, nombre: str) -> int:
    ir(page, ruta)
    buscar_listado(page, nombre)
    return filas_con(page, nombre).count()


def crear_producto(page: Page, nombre: str, **kw):
    ir(page, "/SistemaWeb/GestionClientes/Productos/Agregar")
    llenar_producto(page, nombre, **kw)
    page.locator("#btnAgregar").click()
    expect(notificacion(page, "Realizado")).to_be_visible(timeout=20000)


def asegurar_producto(page: Page, nombre: str = "TST Servicio 001"):
    if existe_en_listado(page, "/SistemaWeb/GestionClientes/Productos", nombre) == 0:
        crear_producto(page, nombre)


def asegurar_referencia(page: Page, nombre: str = "TST Referencia 001"):
    if existe_en_listado(page, "/SistemaWeb/GestionClientes/Referencias", nombre) == 0:
        ir(page, "/SistemaWeb/GestionClientes/Referencias/Agregar")
        page.locator("input[name=nombre]").fill(nombre)
        page.locator("#btnAgregar").click()
        expect(notificacion(page)).to_be_visible(timeout=20000)


def eliminar_primero_de(page: Page, ruta: str, nombre: str) -> bool:
    """Limpieza generica: busca `nombre` en el listado y elimina la primera fila (boton Eliminar + confirmacion)."""
    ir(page, ruta)
    buscar_listado(page, nombre)
    f = filas_con(page, nombre)
    if f.count() == 0:
        return False
    f.first.locator("[data-original-title='Eliminar'], .btn-danger").first.click()
    dlg = page.locator(".modal.in:visible, .modal.show:visible, .bootstrap-dialog:visible").last
    dlg.get_by_role("button", name=re.compile("Eliminar|Si|Sí|Aceptar", re.I)).last.click()
    page.wait_for_timeout(1500)
    return True


def abrir_form_prospecto(page: Page):
    ir(page, "/SistemaWeb/GestionClientes/Prospectos/Agregar")


def llenar_prospecto(page: Page, contacto: str, telefono: str = "7000-0001", producto: str | None = "TST Servicio 001",
                     referencia: str | None = "TST Referencia 001", asignar_a: str | None = None):
    page.locator("input[name=contacto]").fill(contacto)
    page.locator("input[name='telefono-in']").fill(telefono)
    if producto:
        page.locator("th:has-text('Producto') span.label-success").first.click()
        dlg = page.locator(".modal.in:visible, .modal.show:visible").last
        elegir_selectpicker(page, "[name=slProductos]", producto, ambito=dlg)
        dlg.get_by_role("button", name=re.compile("^Agregar$")).click()
        page.wait_for_timeout(600)
    if referencia:
        elegir_selectpicker(page, "#referencias_id", referencia)
    elegir_selectpicker(page, "#asignado_a", asignar_a)


def guardar_prospecto(page: Page):
    page.locator("#btnAgregar").click()
