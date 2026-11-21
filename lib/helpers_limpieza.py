"""Limpieza ACOTADA de datos de prueba en el listado de prospectos: solo nombres EXACTOS de la matriz y solo referencias de prueba.

Autorizada por el responsable (16/11/2026): son restos de las pruebas manuales y automatizadas, creados con los datos de la matriz. Regla de seguridad:
  - se busca por el nombre exacto y se compara el nombre del contacto con IGUALDAD (no por prefijo);
  - solo se elimina si la referencia del registro es una de las de prueba de la matriz (así no se tocan datos ajenos, p. ej. los de referencia TEST-01);
  - cada decisión (eliminado u omitido) queda en un registro.
"""
import re
from playwright.sync_api import Page, expect
from .helpers_grupoC import RUTA_PROSPECTOS, buscar_en_listado, esperar_notificacion, listado

REFERENCIAS_PRUEBA = ("TST Referencia 001", "Cliente existente")


def _nombre_y_referencia(texto_fila: str):
    t = re.sub(r"\s+", " ", texto_fila)
    m = re.search(r"Nombre del contacto:\s*(.+?)\s*N[uú]mero del tel", t)
    r = re.search(r"Referencia:\s*(.+?)\s*(?:\|\||Nombre del contacto|$)", t)
    return (m.group(1).strip() if m else ""), (r.group(1).strip() if r else "")


def texto_de_fila(fila) -> str:
    """Texto de la fila uniendo sus celdas con ' || ' (así el nombre y la referencia quedan separados de forma fiable)."""
    return " || ".join(fila.locator("td").all_inner_texts())


def eliminar_exacto(page: Page, nombre: str, registro: list, simular: bool = False, tope: int = 6) -> int:
    """Elimina los prospectos cuyo nombre es EXACTAMENTE `nombre` y cuya referencia es de prueba. Devuelve cuántos eliminó."""
    n = 0
    vistos = set()
    for _ in range(tope):
        listado(page, RUTA_PROSPECTOS)
        buscar_en_listado(page, nombre)
        page.wait_for_timeout(1000)
        largo = page.locator("select[name$='_length']").first        # mostrar 100 filas: la búsqueda puede coincidir con muchos registros
        if largo.count():
            largo.select_option("100")
            page.wait_for_timeout(1500)
        filas = page.locator("table tbody tr:not(:has(td.dataTables_empty))")
        objetivo = None
        for i in range(filas.count()):
            texto = texto_de_fila(filas.nth(i))
            nom, ref = _nombre_y_referencia(texto)
            clave = (nom, ref, re.sub(r"\s+", " ", texto)[:200])
            if nom != nombre:
                continue
            if ref not in REFERENCIAS_PRUEBA:
                if clave not in vistos:
                    registro.append(f"OMITIDO  | {nombre} | referencia '{ref}' no es de prueba")
                    vistos.add(clave)
                continue
            objetivo = (i, ref, re.sub(r"\s+", " ", texto)[:160])
            break
        if objetivo is None:
            break
        registro.append(f"{'SIMULA ' if simular else 'ELIMINA '} | {nombre} | ref '{objetivo[1]}' | {objetivo[2]}")
        if simular:
            n += 1
            break                               # en simulación solo se cuenta que existe al menos una coincidencia
        fila = filas.nth(objetivo[0])
        boton = fila.locator("a[data-original-title='Eliminar']")
        if boton.count() == 0:
            registro.append(f"OMITIDO  | {nombre} | la plataforma no ofrece Eliminar (asociado a compras o cotizaciones)")
            break
        boton.click()
        dlg = page.locator(".bootstrap-dialog:visible")
        expect(dlg).to_contain_text("Eliminar registro")
        dlg.get_by_role("button", name="Eliminar").last.click()
        esperar_notificacion(page, "eliminado")
        page.wait_for_timeout(1200)
        n += 1
    return n


# ------------------------------------------------------------------ clientes (listado de Clientes: allí sí se ve el nombre)
def eliminar_cliente_exacto(page: Page, nombre: str, registro: list, tope: int = 4) -> int:
    """Elimina del listado de Clientes los registros cuyo nombre de contacto o de empresa es EXACTAMENTE `nombre`."""
    from .helpers_grupoC import RUTA_CLIENTES
    n = 0
    for _ in range(tope):
        listado(page, RUTA_CLIENTES)
        buscar_en_listado(page, nombre)
        page.wait_for_timeout(1000)
        filas = page.locator("table tbody tr:not(:has(td.dataTables_empty))")
        objetivo = None
        for i in range(filas.count()):
            t = re.sub(r"\s+", " ", " || ".join(filas.nth(i).locator("td").all_inner_texts()))
            nom = (re.search(r"Nombre del contacto:\s*(.+?)\s*N[uú]mero del tel", t) or [None, ""])[1]
            emp = (re.search(r"Nombre del cliente \[Empresa\]:\s*(.+?)\s*Nombre del contacto", t) or [None, ""])[1]
            if nombre in (nom, emp):
                objetivo = (i, t[:120])
                break
        if objetivo is None:
            break
        boton = filas.nth(objetivo[0]).locator("a[data-original-title='Eliminar cliente']")
        if boton.count() == 0:
            registro.append(f"OMITIDO  | cliente {nombre} | no ofrece Eliminar cliente")
            break
        registro.append(f"ELIMINA  | cliente {nombre} | {objetivo[1]}")
        boton.click()
        dlg = page.locator(".bootstrap-dialog:visible")
        expect(dlg).to_be_visible()
        dlg.get_by_role("button", name=re.compile("Eliminar")).last.click()
        page.wait_for_timeout(2500)
        n += 1
    return n


# ------------------------------------------------------------------ fixture reutilizable: cada caso limpia SUS nombres exactos antes y después
def nombres_del_caso(request) -> list:
    """Nombres 'TST Prospecto …' / 'TST Cliente …' que aparecen literalmente en el código del caso (más los de su parametrización)."""
    import inspect
    src = inspect.getsource(request.function)
    nombres = set(re.findall(r'"(TST (?:Prospecto|Cliente) [^"{}]+)"', src))
    params = getattr(getattr(request.node, "callspec", None), "params", {}) or {}
    if "pnum" in params:
        nombres.add(f"TST Prospecto {params['pnum']}")
    return sorted(nombres)


def limpieza_exacta(request):
    """Uso (en el módulo de pruebas):
         @pytest.fixture(autouse=True)
         def _limpieza(request):
             yield from limpieza_exacta(request)
    Requiere un fixture `sesion` (página con la sesión iniciada)."""
    page = request.getfixturevalue("sesion")
    nombres = nombres_del_caso(request)
    reg: list = []

    def limpiar():
        for nombre in nombres:
            try:
                eliminar_exacto(page, nombre, reg)
                if nombre.startswith("TST Cliente"):
                    eliminar_cliente_exacto(page, nombre, reg)
            except Exception:
                pass

    limpiar()
    yield
    limpiar()
