"""Helpers de prerrequisitos - Creación automática de datos necesarios para los tests.

Este módulo garantiza que todos los scripts de prueba sean autocontenidos y reproducibles,
creando automáticamente los prerrequisitos necesarios (perfiles de envío, listas, usuarios, etc.)
antes de ejecutar los casos de prueba.

Autor: Grupo 05 - Tesina CDE115-2026
Fecha: 24/11/2026
"""

import re
import time
import pytest
from playwright.sync_api import Page, expect
from lib import config as C


# ============================================================================
# PERFILES DE ENVÍO
# ============================================================================

def crear_perfil_envio(page: Page, nombre: str = "TST Perfil Envio", 
                       correo: str | None = None,
                       limpiar: bool = True) -> bool:
    """Crea un perfil de envío verificado si no existe.
    
    Args:
        page: Página de Playwright con sesión iniciada
        nombre: Nombre del perfil
        correo: Correo verificado para el perfil (si None, usa CORREO_PERFIL_ENVIO del .env)
        limpiar: Si True, elimina el perfil al final del test (usar en fixture autouse)
    
    Returns:
        True si se creó el perfil, False si ya existía
    
    Raises:
        AssertionError: Si no se puede crear el perfil
    """
    from lib.helpers_grupoB import RUTA_PERFILES
    
    if correo is None:
        correo = C.CORREO_PERFIL_ENVIO
    if not correo:
        raise ValueError("Falta CORREO_PERFIL_ENVIO en .env o no se proporcionó correo")
    
    # Verificar si ya existe
    page.goto(RUTA_PERFILES)
    page.wait_for_load_state("load")
    page.wait_for_timeout(1000)
    
    filas = page.locator("table tbody tr").filter(has_text=nombre)
    if filas.count() > 0:
        return False  # Ya existe
    
    # Ir directamente al formulario de alta (evita el modal)
    page.goto(RUTA_PERFILES + "/Agregar")
    page.wait_for_load_state("load")
    page.wait_for_timeout(1500)
    
    # Llenar formulario
    page.locator("input[name=remitente]").fill(nombre)
    page.locator("input[name=correo_electronico]").fill(correo)
    
    # Configurar ubicación (país y estado) - usar selectpicker de Bootstrap
    from lib.helpers_grupoC import seleccionar_selectpicker
    seleccionar_selectpicker(page, "#pais", "El Salvador")
    page.wait_for_timeout(1000)
    seleccionar_selectpicker(page, "#estado", "San Salvador")
    
    page.locator("input[name=direccion]").fill("Calle Prueba 123")
    page.locator("input[name=empresa]").fill("TST Empresa Prueba")
    page.locator("input[name=telefono]").fill("70000000")
    
    # Guardar
    page.locator("#btnAgregar").click()
    
    # Verificar creación - esperar notificación o redirección
    try:
        page.wait_for_timeout(2000)
        # Verificar que el perfil aparece en el listado
        page.goto(RUTA_PERFILES)
        page.wait_for_load_state("load")
        page.wait_for_timeout(1000)
        filas = page.locator("table tbody tr").filter(has_text=nombre)
        if filas.count() > 0:
            return True
    except Exception:
        pass
    
    raise AssertionError(f"No se pudo crear el perfil '{nombre}'")


def eliminar_perfil_envio(page: Page, nombre: str) -> int:
    """Elimina un perfil de envío por nombre exacto.
    
    Returns:
        Número de perfiles eliminados
    """
    from lib.helpers_grupoB import RUTA_PERFILES
    
    eliminados = 0
    for _ in range(5):
        page.goto(RUTA_PERFILES)
        page.wait_for_load_state("load")
        page.wait_for_timeout(1000)
        
        filas = page.locator("table tbody tr").filter(has_text=nombre)
        if filas.count() == 0:
            break
        
        filas.first.locator("a[data-original-title='Eliminar'], button.btn-danger").first.click()
        dlg = page.locator(".bootstrap-dialog:visible, .modal:visible")
        if dlg.count() > 0:
            dlg.locator("button:has-text('Eliminar')").last.click()
            page.wait_for_timeout(1500)
            eliminados += 1
    
    return eliminados


# ============================================================================
# LISTAS DE SUSCRIPTORES
# ============================================================================

def crear_lista_suscriptores(page: Page, nombre: str = "TST-Lista-Test",
                              tipo: str = "Normal",
                              perfil: str = None,
                              limpiar: bool = True) -> int:
    """Crea una lista de suscriptores si no existe.
    
    Args:
        page: Página de Playwright con sesión iniciada
        nombre: Nombre de la lista
        tipo: Tipo de lista (Normal, Prospectos, etc.)
        perfil: Nombre del perfil de envío (si None, usa el primero disponible)
        limpiar: Si True, marca para limpiar al final
    
    Returns:
        ID de la lista creada o existente
    """
    from lib.helpers_grupoB import RUTA_LISTAS
    
    # Verificar si ya existe
    page.goto(RUTA_LISTAS)
    page.wait_for_load_state("load")
    page.wait_for_timeout(1000)
    
    filas = page.locator("table tbody tr").filter(has_text=nombre)
    if filas.count() > 0:
        # Obtener ID de lista existente
        href = filas.first.locator("a[href*='/Editar/']").first.get_attribute("href")
        if href:
            match = re.search(r"/Editar/(\d+)", href)
            if match:
                return int(match.group(1))
    
    # Crear lista
    page.locator("a:has-text('Agregar lista'), button:has-text('Agregar')").first.click()
    page.wait_for_url(re.compile(r"/ListasSuscriptores/Agregar"), timeout=10000)
    
    # Llenar formulario
    page.locator("input[name=nombre]").fill(nombre)
    
    # Seleccionar tipo
    if tipo:
        page.locator("button[title*='Seleccione un tipo']").first.click()
        page.wait_for_timeout(500)
        page.locator(f"li:has-text('{tipo}'):visible").first.click()
        page.wait_for_timeout(500)
    
    # Seleccionar perfil de envío
    if perfil:
        page.locator("button[title*='Seleccione un perfil']").first.click()
        page.wait_for_timeout(500)
        page.locator(f"li:has-text('{perfil}'):visible").first.click()
        page.wait_for_timeout(500)
    else:
        # Usar primer perfil disponible
        page.locator("button[title*='Seleccione un perfil']").first.click()
        page.wait_for_timeout(500)
        page.locator("ul.dropdown-menu.open li a:visible").nth(1).click()  # Saltar "Seleccione..."
        page.wait_for_timeout(500)
    
    # Página de desuscripción
    page.locator("input[name=pagina_desuscripcion]").fill("https://example.com/baja")
    
    # Descripción
    page.locator("textarea[name=descripcion]").fill("Lista de pruebas automatizadas")
    
    # Guardar
    page.locator("#btnAgregar, button:has-text('Guardar')").first.click()
    
    # Verificar creación y obtener ID
    try:
        page.wait_for_url(re.compile(r"/ListasSuscriptores/?$"), timeout=15000)
        page.wait_for_timeout(1000)
        
        # Buscar lista creada y obtener ID
        filas = page.locator("table tbody tr").filter(has_text=nombre)
        if filas.count() > 0:
            href = filas.first.locator("a[href*='/Editar/']").first.get_attribute("href")
            if href:
                match = re.search(r"/Editar/(\d+)", href)
                if match:
                    return int(match.group(1))
        
        raise AssertionError(f"No se pudo obtener el ID de la lista '{nombre}'")
    except Exception as e:
        if "No se pudo obtener" in str(e):
            raise
        raise AssertionError(f"No se pudo crear la lista '{nombre}': {e}")


def eliminar_lista_suscriptores(page: Page, nombre: str) -> int:
    """Elimina una lista de suscriptores por nombre exacto.
    
    Returns:
        Número de listas eliminadas
    """
    from lib.helpers_grupoB import RUTA_LISTAS
    
    eliminadas = 0
    for _ in range(5):
        page.goto(RUTA_LISTAS)
        page.wait_for_load_state("load")
        page.wait_for_timeout(1000)
        
        filas = page.locator("table tbody tr").filter(has_text=nombre)
        if filas.count() == 0:
            break
        
        filas.first.locator("button.btn-danger, a[data-original-title='Eliminar']").first.click()
        dlg = page.locator(".bootstrap-dialog:visible, .modal:visible")
        if dlg.count() > 0:
            dlg.locator("button:has-text('Eliminar')").last.click()
            page.wait_for_timeout(2000)
            eliminadas += 1
    
    return eliminadas


# ============================================================================
# USUARIOS
# ============================================================================

def crear_usuario_restringido(page: Page, nombre: str = "TST Usuario Restringido",
                               correo: str = None,
                               clave: str = "TST-Clave-Usuario-001",
                               modulos: list = None,
                               limpiar: bool = True) -> str:
    """Crea un usuario con permisos restringidos si no existe.
    
    Args:
        page: Página de Playwright con sesión iniciada (debe ser el dueño de la cuenta)
        nombre: Nombre del usuario
        correo: Correo del usuario (si None, genera uno único)
        clave: Contraseña del usuario
        modulos: Lista de módulos con permisos (ej: ['Gestión de Prospectos'])
        limpiar: Si True, marca para limpiar al final
    
    Returns:
        Correo del usuario creado
    """
    if correo is None:
        import hashlib
        timestamp = str(int(time.time()))
        hash_correo = hashlib.md5(timestamp.encode()).hexdigest()[:8]
        correo = f"tst.usuario.{hash_correo}@example.com"
    
    # Navegar a gestión de usuarios
    page.goto(f"{C.URL}/SistemaWeb/Perfil")
    page.wait_for_load_state("load")
    page.wait_for_timeout(1000)
    
    # Hacer clic en "Usuarios"
    page.locator("a:has-text('Usuarios'), button:has-text('Usuarios')").first.click()
    page.wait_for_timeout(1000)
    
    # Verificar si ya existe
    buscar = page.locator("input[placeholder*='Buscar']")
    if buscar.count() > 0:
        buscar.fill(correo)
        page.wait_for_timeout(1000)
        filas = page.locator("table tbody tr").filter(has_text=correo)
        if filas.count() > 0:
            return correo  # Ya existe
    
    # Crear usuario
    page.locator("a:has-text('Agregar usuario'), button:has-text('Agregar')").first.click()
    page.wait_for_timeout(1000)
    
    # Llenar formulario
    page.locator("input[name=nombre]").fill(nombre)
    page.locator("input[name=correo_electronico]").fill(correo)
    page.locator("input[name=contrasena]").fill(clave)
    page.locator("input[name=telefono]").fill("70000000")
    
    # Configurar permisos
    if modulos:
        for modulo in modulos:
            # Marcar permisos del módulo
            page.locator(f"text={modulo}").first.locator("input[type='checkbox']").check()
    
    # Página de inicio
    page.locator("select[name=pagina_inicio]").select_option("Gestor de prospectos")
    
    # Guardar
    page.locator("#btnAgregar, button:has-text('Guardar')").first.click()
    
    # Verificar creación
    try:
        page.wait_for_timeout(2000)
        notificaciones = page.locator(".ui-pnotify").all_inner_texts()
        if any("Usuario agregado exitosamente" in t for t in notificaciones):
            return correo
        raise AssertionError(f"No se recibió confirmación de creación del usuario '{nombre}'")
    except Exception as e:
        if "No se recibió" in str(e):
            raise
        raise AssertionError(f"No se pudo crear el usuario '{nombre}': {e}")


def eliminar_usuario(page: Page, correo: str) -> int:
    """Elimina un usuario por correo exacto.
    
    Returns:
        Número de usuarios eliminados
    """
    eliminados = 0
    
    # Navegar a gestión de usuarios
    page.goto(f"{C.URL}/SistemaWeb/Perfil")
    page.wait_for_load_state("load")
    page.wait_for_timeout(1000)
    
    page.locator("a:has-text('Usuarios'), button:has-text('Usuarios')").first.click()
    page.wait_for_timeout(1000)
    
    for _ in range(5):
        # Buscar usuario
        buscar = page.locator("input[placeholder*='Buscar']")
        if buscar.count() > 0:
            buscar.fill(correo)
            page.wait_for_timeout(1000)
        
        filas = page.locator("table tbody tr").filter(has_text=correo)
        if filas.count() == 0:
            break
        
        filas.first.locator("a[data-original-title='Eliminar'], button.btn-danger").first.click()
        dlg = page.locator(".bootstrap-dialog:visible, .modal:visible")
        if dlg.count() > 0:
            dlg.locator("button:has-text('Eliminar')").last.click()
            page.wait_for_timeout(1500)
            eliminados += 1
    
    return eliminados


# ============================================================================
# FIXTURES REUTILIZABLES
# ============================================================================

@pytest.fixture(scope="module")
def prerrequisitos_modulo(browser):
    """Fixture de módulo para crear prerrequisitos una sola vez por módulo."""
    from lib.helpers import login
    
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, locale="es-SV")
    page = ctx.new_page()
    login(page, *C.CUENTA_1)
    
    try:
        yield page
    finally:
        ctx.close()


@pytest.fixture(autouse=True)
def limpiar_datos_tst(request):
    """Fixture automático que limpia todos los datos TST al final de cada test."""
    yield
    
    # Limpiar después del test
    from lib.helpers import login
    
    page = request.getfixturevalue("page") if "page" in request.fixturenames else None
    if page:
        try:
            login(page, *C.CUENTA_1)
            
            # Limpiar perfiles TST
            for nombre in ["TST Perfil Envio", "TST Perfil Test"]:
                eliminar_perfil_envio(page, nombre)
            
            # Limpiar listas TST
            import re
            nombre_test = request.node.name
            lista_patron = f"TST-Lista-{nombre_test}"
            eliminar_lista_suscriptores(page, lista_patron)
            
            # Limpiar usuarios TST
            for correo in ["tst.usuario"]:
                eliminar_usuario(page, correo)
        except Exception:
            pass  # No fallar el test por errores de limpieza
