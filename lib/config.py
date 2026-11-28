"""Configuracion central. Lee scripts/.env (local, no versionado). Caja negra: solo URL y cuentas."""
import os
from pathlib import Path
from dotenv import dotenv_values

RAIZ = Path(__file__).resolve().parents[1]          # .../scripts o raíz del repo
PROYECTO = RAIZ.parent if RAIZ.name == "scripts" else RAIZ
_env = {**dotenv_values(RAIZ / ".env"), **{k: v for k, v in os.environ.items() if k in dotenv_values(RAIZ / ".env")}}


def cfg(clave: str, defecto: str | None = None) -> str:
    v = _env.get(clave, defecto)
    if v is None:
        raise KeyError(f"Falta {clave} en scripts/.env")
    return v


URL = cfg("URL_PRE").rstrip("/")
CICLO = cfg("CICLO", "2")
PREFIJO = "TST-"

CUENTA_1 = (cfg("USUARIO_PRUEBA"), cfg("CLAVE_PRUEBA"))
CUENTA_2 = (cfg("USUARIO_PRUEBA_2", ""), cfg("CLAVE_PRUEBA_2", ""))
SITIO_WEB = (cfg("USUARIO_SITIO_WEB", ""), cfg("CLAVE_SITIO_WEB", ""))
CRM_1 = cfg("USUARIO_CRM_RESTRINGIDO_1", "")
CRM_2 = cfg("USUARIO_CRM_RESTRINGIDO_2", "")
CLAVE_CRM = cfg("CLAVE_CRM_RESTRINGIDO", "")
CORREO_PERFIL_ENVIO = cfg("CORREO_PERFIL_ENVIO", "")

# Control de ventana de ejecución
# true = Restringir al horario autorizado, false = permitir en cualquier momento
VENTANA_EJECUCION = cfg("VENTANA_EJECUCION", "true").lower() == "true"

# ---------------------------------------------------------------------------
# Configuración para herramientas de post-procesamiento (futura implementación)
# ---------------------------------------------------------------------------
# La siguiente variable se usará cuando se incluyan las herramientas de
# actualización de matriz y generación de reportes.
# MATRIZ_ORIGEN = PROYECTO / cfg("MATRIZ_ORIGEN", "matriz/GRUPO-05-CDE115-2026-TESINA_MATRIZ_CASOS_PRUEBA.xlsx")

# Carpetas de salida (se ignoran en Git; se archivan por ciclo)
EVIDENCIAS = PROYECTO / "evidencias" / f"ciclo{CICLO}"
RESULTADOS = PROYECTO / "resultados"

# Ventana autorizada para ejecutar contra preproduccion (Tabla 6 de la tesina)
# Los horarios se leen desde scripts/.env para permitir configuración por cliente.
_vds = cfg("VENTANA_DIAS_SEMANA", "20,23").split(",")
_vsab = cfg("VENTANA_SABADO", "13,18").split(",")
VENTANAS = {
    **{d: (int(_vds[0]), int(_vds[1])) for d in range(0, 5)},   # 0=lunes ... 4=viernes
    5: (int(_vsab[0]), int(_vsab[1])),                          # 5=sábado
}
