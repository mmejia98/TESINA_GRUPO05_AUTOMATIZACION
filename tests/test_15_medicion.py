"""
Script 15 (complementario) - Medicion de tiempos, errores de solicitud y disponibilidad.
Casos: CP-156 (ER-1 / ER-2) y CP-157 (FI-2).

Un solo usuario, ejecucion secuencial, pausa >= 10 s entre mediciones, solo preproduccion.
Parametros por variable de entorno (para pruebas cortas):
    N_MEDICIONES   mediciones validas por punto (defecto 20, segun la Tabla 15)
    PAUSA_S        pausa entre mediciones en segundos (defecto 10, minimo permitido 10 salvo N_MEDICIONES<=3)
    PUNTOS         lista separada por comas de ids de punto a medir (defecto todos)
Salidas:
    resultados/mediciones_ciclo2.csv        (todas las mediciones, incluidas las descartadas)
    resultados/verificaciones_acceso_ciclo2.csv  (FI-2)
    resultados/er1_er2_ciclo2.md            (percentiles, umbrales y veredicto)
"""
import csv
import math
import os
import statistics
import time
from datetime import datetime

import pytest

from lib import config as C
from lib.helpers import login, notificacion

N = int(os.environ.get("N_MEDICIONES", "20"))
PAUSA = float(os.environ.get("PAUSA_S", "10"))
if N > 3:
    PAUSA = max(PAUSA, 10.0)                       # regla de la Tabla 6
SOLO = [p for p in os.environ.get("PUNTOS", "").split(",") if p]
INTERVALO_VERIF_S = 30 * 60

CSV_MED = C.RESULTADOS / f"mediciones_ciclo{C.CICLO}.csv"
CSV_ACC = C.RESULTADOS / f"verificaciones_acceso_ciclo{C.CICLO}.csv"
MD_RES = C.RESULTADOS / f"er1_er2_ciclo{C.CICLO}.md"

UMBRALES = {"navegacion": (2.5, 5.0), "transicion": (1.0, 2.0), "accion": (2.0, 4.0)}   # (p75, p95) en segundos

PANTALLAS = [   # (id, descripcion, ruta)  - 6 pantallas (navegacion inicial, LCP)
    ("N1", "Pantalla de acceso", "/Acceso"),
    ("N2", "Panel inicial", "/SistemaWeb"),
    ("N3", "Listado de suscriptores", "/SistemaWeb/EmailMarketing/ListasSuscriptores"),
    ("N4", "Listado de paginas de captura", "/SistemaWeb/PaginasAterrizaje/MisPlantillas"),
    ("N5", "Listado de prospectos", "/SistemaWeb/GestionClientes/Prospectos"),
    ("N6", "Listado de MTK y Ventas", "/SistemaWeb/InteligenciaArtificial/MarketingYVentas"),
]
TRANSICIONES = [  # (id, descripcion, fragmento del enlace del menu, fragmento de URL destino) - desde el Panel
    ("T1", "Panel > Suscriptores", "EmailMarketing/ListasSuscriptores", "/ListasSuscriptores"),
    ("T2", "Panel > Campanas", "EmailMarketing/Campanhas", "/Campanhas"),
    ("T3", "Panel > Listado de paginas", "PaginasAterrizaje/MisPlantillas", "/MisPlantillas"),
    ("T4", "Panel > Prospectos", "GestionClientes/Prospectos", "/Prospectos"),
    ("T5", "Panel > Clientes", "GestionClientes/Clientes", "/Clientes"),
    ("T6", "Panel > MTK y Ventas", "InteligenciaArtificial/MarketingYVentas", "/MarketingYVentas"),
]
ACCIONES = [      # 6 acciones de guardado -> confirmacion (ver funciones _accion_*)
    ("A1", "Iniciar sesion (INGRESAR > bienvenida)"),
    ("A2", "Crear etiqueta"),
    ("A3", "Crear producto o servicio"),
    ("A4", "Crear referencia"),
    ("A5", "Crear usuario de la cuenta"),
    ("A6", "Crear lista de suscriptores"),
]

LCP_JS = """
window.__lcp = 0;
try { new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = e.startTime; })
      .observe({type: 'largest-contentful-paint', buffered: true}); } catch (e) {}
"""


# ------------------------------------------------------------------ utilidades
def _escribir(csv_path, cabecera, fila):
    nuevo = not csv_path.exists()
    C.RESULTADOS.mkdir(exist_ok=True)
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(cabecera)
        w.writerow(fila)


CAB_MED = ["fecha", "ciclo", "entorno", "punto", "tipo", "descripcion", "nro", "valida", "tiempo_ms",
           "solicitudes", "errores", "resp_5xx", "rtt_ms", "rtt_ref_ms", "nota"]
CAB_ACC = ["fecha", "ciclo", "momento", "http", "tiempo_ms", "resultado"]


def percentil(valores, p):
    """Valor en la posicion ceil(p*n) de las mediciones ordenadas (Tabla 15)."""
    v = sorted(valores)
    return v[max(1, math.ceil(p * len(v))) - 1]


def _rtt_ms(page):
    t = time.perf_counter()
    r = page.context.request.head(f"{C.URL}/Acceso", timeout=15000)
    return (time.perf_counter() - t) * 1000, r.status


def verificar_acceso(page, momento: str) -> bool:
    """Una verificacion FI-2: carga la pantalla de acceso SIN SESION y registra hora, codigo y resultado.
    Usa contexto anonimo para medir disponibilidad desde perspectiva de usuario anonimo (FI-2)."""
    ctx = page.context.browser.new_context()
    codigo = 0
    try:
        p = ctx.new_page()
        t = time.perf_counter()
        r = p.request.get(f"{C.URL}/Acceso", timeout=20000)
        codigo = r.status
        ok = r.status == 200 and "INGRESAR" in r.text().upper()
    except Exception:
        ok = False
    finally:
        ctx.close()
    _escribir(CSV_ACC, CAB_ACC, [datetime.now().isoformat(timespec="seconds"), C.CICLO, momento, codigo,
                                 round((time.perf_counter() - t) * 1000), "ok" if ok else "fallo"])
    return ok


class Colector:
    """Cuenta solicitudes, errores y 5xx del origen durante una medicion."""

    def __init__(self, page):
        self.sol = self.err = self.r5 = 0
        page.on("response", self._resp)
        page.on("requestfailed", self._fallo)

    def reiniciar(self):
        self.sol = self.err = self.r5 = 0

    def _resp(self, r):
        if r.url.startswith(C.URL):
            self.sol += 1
            if r.status >= 500:
                self.r5 += 1
                self.err += 1

    def _fallo(self, req):
        if req.url.startswith(C.URL):
            self.sol += 1
            self.err += 1


# ------------------------------------------------------------------ mediciones por tipo
def _med_navegacion(page, ruta):
    t0 = time.perf_counter()
    page.goto(f"{C.URL}{ruta}", wait_until="load")
    page.wait_for_timeout(500)
    lcp = page.evaluate("window.__lcp || 0")
    return lcp if lcp > 0 else (time.perf_counter() - t0) * 1000, "" if lcp > 0 else "sin LCP: se uso el tiempo de carga"


def _med_transicion(page, frag, destino):
    page.goto(f"{C.URL}/SistemaWeb", wait_until="load")
    enlace = page.locator(f"a[href*='{frag}']").first
    t0 = time.perf_counter()
    enlace.evaluate("e => e.click()")
    page.wait_for_url(lambda u: destino in u, timeout=30000)
    page.wait_for_load_state("load")
    page.locator("body").wait_for(state="visible")
    return (time.perf_counter() - t0) * 1000, ""


def _confirmacion(page, texto=None, timeout=20000):
    loc = notificacion(page, texto)
    loc.wait_for(state="visible", timeout=timeout)


_RESIDUOS = []          # datos creados aunque la accion falle a mitad (para limpiarlos al final)


def _accion(page, browser, aid, k):
    """Ejecuta una accion de guardado y devuelve (ms, limpieza_callable)."""
    suf = f"{int(time.time()) % 100000}{k}"
    if aid == "A1":
        ctx = browser.new_context()
        p = ctx.new_page()
        p.goto(f"{C.URL}/Acceso", wait_until="load")
        p.get_by_placeholder("Nombre de usuario Ó Correo electrónico").fill(C.CUENTA_1[0])
        p.get_by_placeholder("Contraseña").fill(C.CUENTA_1[1])
        t0 = time.perf_counter()
        p.get_by_role("button", name="INGRESAR").click()
        _confirmacion(p, "Bienvenido")
        ms = (time.perf_counter() - t0) * 1000
        ctx.close()
        return ms, None
    if aid == "A2":
        nombre = f"TST-MED-{suf}"
        page.goto(f"{C.URL}/SistemaWeb/EmailMarketing/EtiquetasV2", wait_until="load")
        page.fill("#etiqueta", nombre)
        _RESIDUOS.append(("etiqueta", nombre))
        t0 = time.perf_counter()
        page.click("#btnAgregarv2")
        # confirmacion del guardado: el campo se limpia (igual que CP-030); la fila nueva puede no verse en la primera pagina
        page.wait_for_function("() => document.querySelector('#etiqueta').value === ''", timeout=20000)
        return (time.perf_counter() - t0) * 1000, ("etiqueta", nombre)
    if aid == "A3":
        from lib import helpers_grupoA as A
        nombre = f"TST-MED-PROD-{suf}"
        A.ir(page, "/SistemaWeb/GestionClientes/Productos/Agregar")
        A.llenar_producto(page, nombre)
        _RESIDUOS.append(("producto", nombre))
        t0 = time.perf_counter()
        page.locator("#btnAgregar").click()
        _confirmacion(page, "Realizado")
        return (time.perf_counter() - t0) * 1000, ("producto", nombre)
    if aid == "A4":
        from lib import helpers_grupoA as A
        nombre = f"TST-MED-REF-{suf}"
        A.ir(page, "/SistemaWeb/GestionClientes/Referencias/Agregar")
        page.locator("input[name=nombre]").fill(nombre)
        _RESIDUOS.append(("referencia", nombre))
        t0 = time.perf_counter()
        page.locator("#btnAgregar").click()
        _confirmacion(page)
        return (time.perf_counter() - t0) * 1000, ("referencia", nombre)
    if aid == "A5":
        from lib import helpers_grupoA as A
        correo = f"calidadgrupo05+med{suf}@gmail.com"
        A.ir_usuarios(page)
        page.get_by_role("link", name="Agregar usuario").click()
        page.wait_for_url("**/Usuarios/Agregar**")
        page.locator("input[name=nombre_completo]").fill(f"TST Med {suf}")
        page.locator("input[name=correo_electronico]").fill(correo)
        page.locator("input[name=contrasenha]").fill(C.CLAVE_CRM)
        A._marcar_modulo_todo(page, "SysWebGestionClientes")
        A.elegir_pagina_inicio(page, "Gestor de prospectos")
        _RESIDUOS.append(("usuario", correo))
        t0 = time.perf_counter()
        page.get_by_role("button", name="Guardar").click()
        _confirmacion(page, "Realizado")
        return (time.perf_counter() - t0) * 1000, ("usuario", correo)
    if aid == "A6":
        from lib import helpers_grupoB as B
        nombre = f"TST-MED-LST-{suf}"
        B.ir(page, f"{B.RUTA_LISTAS}/Agregar")
        B.lista_llenar(page, nombre)
        _RESIDUOS.append(("lista", nombre))
        t0 = time.perf_counter()
        page.click("#btnAgregar")
        page.wait_for_url(lambda u: u.rstrip("/").endswith("/ListasSuscriptores"), timeout=20000)
        return (time.perf_counter() - t0) * 1000, ("lista", nombre)
    raise ValueError(aid)


def _limpiar(page, pendientes):
    """Depura los datos sinteticos creados por las mediciones (al cierre, Tabla 6)."""
    from lib import helpers_grupoA as A
    from lib import helpers_grupoB as B
    for tipo, nombre in pendientes:
        try:
            if tipo == "etiqueta":
                B.etiqueta_eliminar_todas(page, nombre)
            elif tipo == "producto":
                A.eliminar_primero_de(page, "/SistemaWeb/GestionClientes/Productos", nombre)
                B.etiqueta_eliminar_todas(page, nombre)        # el alta del producto tambien deja una etiqueta con su nombre
            elif tipo == "referencia":
                A.eliminar_primero_de(page, "/SistemaWeb/GestionClientes/Referencias", nombre)
            elif tipo == "usuario":
                A.eliminar_usuario(page, nombre)
            elif tipo == "lista":
                B.lista_eliminar(page, nombre)
        except Exception:
            pass


# ------------------------------------------------------------------ CP-156
@pytest.mark.medicion
@pytest.mark.espera_5xx
def test_CP_156_medicion_tiempos_y_errores(page, browser, ev):
    """Mide los puntos de ER-1 (6 pantallas, 6 transiciones, 6 acciones) y calcula ER-1 y ER-2 en preproduccion."""
    page.context.add_init_script(LCP_JS)
    col = Colector(page)
    puntos = ([(i, "navegacion", d, r) for i, d, r in PANTALLAS] +
              [(i, "transicion", d, (f, u)) for i, d, f, u in TRANSICIONES] +
              [(i, "accion", d, None) for i, d in ACCIONES])
    if SOLO:
        puntos = [p for p in puntos if p[0] in SOLO]
    inicio_sesion = time.time()
    ultima_verif = time.time()
    verificar_acceso(page, "inicio")
    login(page, *C.CUENTA_1)
    # Referencia de RTT de la sesion (mediana de 5 sondeos) en las MISMAS condiciones que los sondeos posteriores
    # (con la sesion iniciada): antes se medía sin sesion y el sondeo con sesion (que /Acceso redirige) tardaba ~3 veces mas,
    # lo que marcaba el 100 % de las mediciones como «red inestable».
    ref = statistics.median(_rtt_ms(page)[0] for _ in range(5))
    resultados, pendientes, descartadas_total, medidas_total = {}, [], 0, 0

    try:
        for pid, tipo, desc, dato in puntos:
            validos, intentos, descartadas = [], 0, 0
            while len(validos) < N and intentos < N * 3:
                intentos += 1
                if time.time() - ultima_verif >= INTERVALO_VERIF_S:
                    verificar_acceso(page, "durante")
                    ultima_verif = time.time()
                rtt, _ = _rtt_ms(page)
                col.reiniciar()
                nota = ""
                try:
                    if tipo == "navegacion":
                        if pid == "N1":                         # pantalla de acceso: contexto sin sesion
                            ctx = browser.new_context()
                            p0 = ctx.new_page()
                            p0.add_init_script(LCP_JS)
                            c0 = Colector(p0)
                            ms, nota = _med_navegacion(p0, dato)
                            col.sol, col.err, col.r5 = c0.sol, c0.err, c0.r5
                            ctx.close()
                        else:
                            ms, nota = _med_navegacion(page, dato)
                    elif tipo == "transicion":
                        ms, nota = _med_transicion(page, *dato)
                    else:
                        ms, limpieza = _accion(page, browser, pid, intentos)
                        if limpieza:
                            pendientes.append(limpieza)
                        if pid == "A1":
                            login(page, *C.CUENTA_1) if "/Acceso" in page.url else None
                except Exception as e:          # la medicion no se pudo completar: queda registrada
                    ms, nota = -1, f"error: {str(e)[:120]}"
                    col.err += 1
                inestable = rtt > 2 * ref
                valida = (not inestable) and ms >= 0
                if inestable:
                    nota = (nota + " red inestable").strip()
                    descartadas += 1
                if valida:
                    validos.append(ms)
                _escribir(CSV_MED, CAB_MED, [datetime.now().isoformat(timespec="seconds"), C.CICLO, "Preproduccion",
                                             pid, tipo, desc, intentos, "si" if valida else "no", round(ms),
                                             col.sol, col.err, col.r5, round(rtt), round(ref), nota])
                time.sleep(PAUSA)
            resultados[pid] = dict(tipo=tipo, desc=desc, valores=validos, solicitudes=0,
                                   descartadas=descartadas, intentos=intentos)
            descartadas_total += descartadas
            medidas_total += intentos
            if intentos and descartadas / intentos > 0.20:
                pytest.fail(f"Sesion descartada: {descartadas}/{intentos} mediciones con red inestable en {pid} (>20 %)")
            ev.paso(f"punto {pid} medido")
    finally:
        # los datos de prueba se depuran siempre, aunque la sesion se descarte o falle a mitad
        _limpiar(page, pendientes + [r for r in _RESIDUOS if r not in pendientes])

    # ---------------------------------------------------------------- calculo ER-1 / ER-2
    filas = []
    for pid, r in resultados.items():
        v = [x / 1000 for x in r["valores"]]
        if not v:
            filas.append(f"| {pid} | {r['desc']} | {r['tipo']} | 0 | - | - | sin mediciones validas |")
            continue
        p75, p95 = percentil(v, 0.75), percentil(v, 0.95)
        u75, u95 = UMBRALES[r["tipo"]]
        cumple = p75 <= u75 and p95 <= u95
        filas.append(f"| {pid} | {r['desc']} | {r['tipo']} | {len(v)} | {p75:.2f} s | {p95:.2f} s | "
                     f"{'cumple' if cumple else 'NO cumple'} (umbral {u75}/{u95} s) |")
    tot_sol = tot_err = tot_5xx = 0
    with open(CSV_MED, encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            tot_sol += int(fila["solicitudes"]); tot_err += int(fila["errores"]); tot_5xx += int(fila["resp_5xx"])
    tes = (tot_err / tot_sol * 100) if tot_sol else 0
    MD_RES.write_text(
        f"# ER-1 / ER-2 - ciclo {C.CICLO} (generado {datetime.now():%Y-%m-%d %H:%M})\n\n"
        f"Condiciones: preproduccion, Chromium, un usuario, {N} mediciones validas por punto, pausa {PAUSA:.0f} s, "
        f"RTT de referencia {ref:.0f} ms (mediana de 5 sondeos); {descartadas_total} de {medidas_total} mediciones "
        f"descartadas por red inestable.\n\n| Punto | Descripcion | Tipo | n | p75 | p95 | Resultado |\n|---|---|---|---|---|---|---|\n"
        + "\n".join(filas) +
        f"\n\n**ER-2**: {tot_err} errores de {tot_sol} solicitudes = {tes:.2f} %; respuestas 5xx: {tot_5xx} "
        f"(umbral: 0 respuestas 5xx y <= 1 %). Resultado: {'cumple' if tot_5xx == 0 and tes <= 1 else 'NO cumple'}.\n",
        encoding="utf-8")
    ev.paso("calculo de ER-1 y ER-2")
    assert all(len(r["valores"]) >= 1 for r in resultados.values()), "Hay puntos sin mediciones validas"


# ------------------------------------------------------------------ CP-157
def test_CP_157_verificaciones_de_acceso(page, ev):
    """FI-2: verificacion inicial y final de la sesion; DO = verificaciones exitosas / totales (umbral >= 98 %)."""
    ok_inicio = verificar_acceso(page, "inicio")
    ev.paso("pantalla de acceso (verificacion inicial)")
    page.goto(f"{C.URL}/Acceso", wait_until="load")
    ok_final = verificar_acceso(page, "final")
    ev.paso("pantalla de acceso (verificacion final)")
    with open(CSV_ACC, encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    ok = sum(1 for r in filas if r["resultado"] == "ok")
    do = ok / len(filas) * 100
    (C.RESULTADOS / f"fi2_ciclo{C.CICLO}.md").write_text(
        f"# FI-2 disponibilidad observable - ciclo {C.CICLO}\n\nVerificaciones: {len(filas)}; exitosas: {ok}; "
        f"DO = {do:.1f} % (umbral >= 98 %).\n", encoding="utf-8")
    assert ok_inicio and ok_final, "Fallo una verificacion de acceso"
    assert do >= 98, f"DO = {do:.1f} % < 98 %"
