"""
Infraestructura comun de los scripts de la Etapa 2 (pytest + Playwright).

Principios de la tesina que aqui se hacen cumplir:
  * Preproduccion unicamente, un solo usuario, ejecucion secuencial (sin xdist).
  * Ventana horaria autorizada (Tabla 6) o excepcion explicita del responsable tecnico.
  * Senal de interrupcion: 3 respuestas 5xx consecutivas -> se detiene la ejecucion.
  * Evidencia por caso: capturas secuenciales en evidencias/cicloN/CP-xxx/ + traza si falla.
  * Resultado por caso en resultados/cicloN_<navegador>.jsonl (alimenta la matriz).
"""
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest

try:   # allure-pytest es opcional: solo se usa en la verificación de adaptabilidad (--perfil)
    import allure
except ImportError:
    allure = None

sys.path.insert(0, str(Path(__file__).parent))
from lib import config as C  # noqa: E402
from lib.helpers import Evidencia, login  # noqa: E402

RE_CP = re.compile(r"CP[-_]\d{3}")

# Casos automatizados de los flujos de medicion FM-1 a FM-5 (Tabla G4). CP-045 es manual.
CASOS_ADAPTABILIDAD = {"CP-001", "CP-037", "CP-072", "CP-085", "CP-104", "CP-116", "CP-142", "CP-144"}

_5XX_SEGUIDOS = {"n": 0}


# ----------------------------------------------------------------- ventana / arranque
def pytest_addoption(parser):
    parser.addoption("--fuera-de-ventana", action="store_true",
                     help="Excepcion autorizada por el responsable tecnico (queda en el registro).")
    parser.addoption("--autoriza", default="", help="Nombre de quien autoriza la excepcion.")
    parser.addoption("--perfil", default="", help="Perfil de la verificacion de adaptabilidad (firefox, webkit, android, iphone). Vacio en la corrida estandar.")


def pytest_configure(config):
    perfil = config.getoption("--perfil")
    if perfil:  # evidencias separadas por perfil: no reemplazan las de la corrida estandar en Chromium
        C.EVIDENCIAS = C.EVIDENCIAS / "adaptabilidad" / perfil


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    for item in items:
        if _cp_de(item) in CASOS_ADAPTABILIDAD:
            item.add_marker(pytest.mark.adaptabilidad)


def pytest_sessionstart(session):
    session.config._t0 = time.time()
    session.config._inicio = datetime.now()
    
    # Verificar ventana horaria solo si VENTANA_EJECUCION está activada
    if C.VENTANA_EJECUCION:
        ahora = datetime.now()
        ini, fin = C.VENTANAS.get(ahora.weekday(), (None, None))
        dentro = ini is not None and ini <= ahora.hour < fin
        session.config._ventana = {"dentro": dentro, "excepcion": False, "autoriza": ""}
        _tomar_candado()
        if dentro:
            return
        if session.config.getoption("--fuera-de-ventana") and session.config.getoption("--autoriza"):
            session.config._ventana.update(excepcion=True, autoriza=session.config.getoption("--autoriza"))
            print(f"\n[VENTANA] Fuera de ventana con excepcion autorizada por: {session.config._ventana['autoriza']}")
            return
        pytest.exit("Fuera de la ventana autorizada (Tabla 6). Use --fuera-de-ventana --autoriza \"Nombre\" "
                    "solo con autorizacion del responsable tecnico.", returncode=3)
    else:
        # Ventana de ejecución desactivada: permitir ejecución en cualquier momento
        session.config._ventana = {"dentro": True, "excepcion": True, "autoriza": "VENTANA_EJECUCION=false"}
        _tomar_candado()
        print("\n[VENTANA] Ejecución permitida (VENTANA_EJECUCION=false en .env)")


def _tomar_candado():
    """Garantiza ejecucion secuencial: una sola sesion de pruebas a la vez contra preproduccion."""
    lock = C.RESULTADOS / ".ejecucion.lock"
    C.RESULTADOS.mkdir(exist_ok=True)
    limite = time.time() + 7200
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode()); os.close(fd)
            import atexit
            atexit.register(lambda: lock.exists() and lock.unlink())
            return
        except FileExistsError:
            if time.time() - lock.stat().st_mtime > 3600:   # candado huerfano
                lock.unlink(missing_ok=True); continue
            if time.time() > limite:
                pytest.exit("Otra ejecucion contra preproduccion sigue en curso (candado).", returncode=5)
            time.sleep(3)


# ----------------------------------------------------------------- navegador
@pytest.fixture(scope="session")
def browser_context_args(browser_context_args, pytestconfig):
    if pytestconfig.getoption("--perfil"):
        # Adaptabilidad: se respeta el viewport y el agente del navegador o del dispositivo emulado (--device)
        return {**browser_context_args, "locale": "es-SV", "ignore_https_errors": False}
    return {**browser_context_args, "viewport": {"width": 1366, "height": 800},
            "locale": "es-SV", "ignore_https_errors": False}


@pytest.fixture(autouse=True)
def _perfil_allure(request):
    """En el reporte de Allure, cada perfil aparece como una ejecucion distinta (no como reintento)."""
    perfil = request.config.getoption("--perfil")
    if perfil and allure is not None:
        allure.dynamic.parameter("perfil", perfil)
        allure.dynamic.tag(perfil)


@pytest.fixture(autouse=True)
def _vigilar_5xx(page, request):
    """Senal de interrupcion de la Tabla 6: tres respuestas 5xx consecutivas."""
    errores = []

    def al_responder(r):
        if r.status >= 500 and r.url.startswith(C.URL):
            errores.append((r.status, r.url))
            if request.node.get_closest_marker("espera_5xx"):
                return          # 5xx documentado como defecto conocido: se registra pero no interrumpe
            _5XX_SEGUIDOS["n"] += 1
            if _5XX_SEGUIDOS["n"] >= 3:
                pytest.exit("SENAL DE INTERRUPCION: 3 respuestas 5xx consecutivas. Notificar al contacto tecnico.",
                            returncode=4)
        elif r.url.startswith(C.URL) and r.request.resource_type in ("document", "xhr", "fetch"):
            _5XX_SEGUIDOS["n"] = 0

    page.on("response", al_responder)
    request.node._5xx = errores
    yield


# ----------------------------------------------------------------- evidencia
def _cp_de(item):
    m = RE_CP.search(item.nodeid)
    if m:
        return m.group(0).replace("_", "-")
    mk = item.get_closest_marker("cp")
    return mk.args[0] if mk else item.name


@pytest.fixture
def ev(page, request):
    """ev.paso('descripcion') guarda una captura numerada en evidencias/cicloN/CP-xxx/."""
    cp = _cp_de(request.node)
    e = Evidencia(page, cp)
    request.node._evidencia = e
    yield e


@pytest.fixture
def cuenta1(page, ev):
    """Sesion iniciada con la cuenta de pruebas 1 (dueno)."""
    login(page, *C.CUENTA_1)
    return page


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    out = yield
    rep = out.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.outcome != "passed"):
        page = item.funcargs.get("page") if hasattr(item, "funcargs") else None
        e = getattr(item, "_evidencia", None)
        if page is not None and e is not None:
            try:
                e.paso("resultado final" + (" (FALLO)" if rep.outcome != "passed" else ""), final=True)
            except Exception:
                pass
        resultado = {
            "cp": _cp_de(item), "prueba": item.nodeid, "resultado": rep.outcome,
            "duracion_s": round(rep.duration, 2), "fecha": datetime.now().isoformat(timespec="seconds"),
            "navegador": item.config.getoption("--browser") or ["chromium"],
            "perfil": item.config.getoption("--perfil") or "estandar",
            "dispositivo": item.config.getoption("--device") or "",
            "ventana": getattr(item.config, "_ventana", {}),
            "errores_5xx": getattr(item, "_5xx", []),
            "mensaje": (str(call.excinfo.value)[:600] if call.excinfo else ""),
            "evidencia": str(e.carpeta) if e else "",
        }
        C.RESULTADOS.mkdir(exist_ok=True)
        nav = resultado["navegador"]
        nav = nav[0] if isinstance(nav, list) else nav
        nav = item.config.getoption("--perfil") or nav
        with open(C.RESULTADOS / f"ciclo{C.CICLO}_{nav}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(resultado, ensure_ascii=False) + "\n")


def pytest_sessionfinish(session, exitstatus):
    """Registra el tiempo total de cada corrida (reloj de pared) en resultados/corridas_cicloN.jsonl, para comparar con la ejecución manual."""
    try:
        t0 = getattr(session.config, "_t0", None)
        if t0 is None:
            return
        tr = session.config.pluginmanager.get_plugin("terminalreporter")
        st = getattr(tr, "stats", {}) if tr else {}
        linea = {
            "inicio": session.config._inicio.isoformat(timespec="seconds"),
            "fin": datetime.now().isoformat(timespec="seconds"),
            "duracion_s": round(time.time() - t0, 1),
            "argumentos": " ".join(session.config.invocation_params.args),
            "aprobados": len(st.get("passed", [])), "fallidos": len(st.get("failed", [])),
            "omitidos": len(st.get("skipped", [])), "errores": len(st.get("error", [])),
            "estado_salida": int(exitstatus), "ciclo": C.CICLO,
            "ventana": getattr(session.config, "_ventana", {}),
        }
        C.RESULTADOS.mkdir(exist_ok=True)
        with open(C.RESULTADOS / f"corridas_ciclo{C.CICLO}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(linea, ensure_ascii=False) + chr(10))
    except Exception:
        pass
