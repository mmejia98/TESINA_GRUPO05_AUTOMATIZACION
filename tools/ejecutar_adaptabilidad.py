"""Verificacion complementaria de adaptabilidad (Tabla G4 de la tesina).

Se ejecuta DESPUES de la corrida estandar en Chromium y por separado. Repite los casos automatizados
de los flujos de medicion (marcador 'adaptabilidad') en cuatro perfiles, uno tras otro, y al final
genera el reporte de Allure en resultados/reporte_adaptabilidad.

Uso (desde la raiz del repositorio):
    python tools/ejecutar_adaptabilidad.py
    python tools/ejecutar_adaptabilidad.py --fuera-de-ventana --autoriza "Nombre"   (solo con autorizacion)

Los argumentos adicionales se pasan tal cual a pytest. Los resultados no intervienen en las metricas.
Requisitos: navegadores instalados (playwright install chromium firefox webkit) y, para el reporte HTML,
la herramienta de linea de comandos Allure (opcional; sin ella solo se omite el reporte).
"""
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]            # raiz del repositorio (donde estan conftest.py y pytest.ini)
sys.path.insert(0, str(RAIZ))
from lib import config as C  # noqa: E402  (calcula la misma carpeta resultados/ que usa conftest.py)

RESULTADOS = C.RESULTADOS
ALLURE_DATOS = RESULTADOS / "allure-adaptabilidad"
ALLURE_REPORTE = RESULTADOS / "reporte_adaptabilidad"

# perfil -> argumentos de pytest-playwright (Chromium de escritorio es la referencia y ya se ejecuto)
PERFILES = {
    "firefox": ["--browser", "firefox"],
    "webkit":  ["--browser", "webkit"],
    "android": ["--browser", "chromium", "--device", "Pixel 7"],
    "iphone":  ["--browser", "webkit", "--device", "iPhone 14"],
}


def main():
    extra = sys.argv[1:]
    codigos = {}
    for i, (perfil, args) in enumerate(PERFILES.items()):
        cmd = [sys.executable, "-m", "pytest", "-m", "adaptabilidad", "--perfil", perfil, *args,
               "--alluredir", str(ALLURE_DATOS), *extra]
        if i == 0:
            cmd.append("--clean-alluredir")             # solo la primera corrida limpia los datos anteriores
        print(f"\n===== Adaptabilidad: {perfil} =====\n" + " ".join(cmd), flush=True)
        r = subprocess.run(cmd, cwd=RAIZ)
        codigos[perfil] = r.returncode
        if r.returncode in (3, 4, 5):                   # fuera de ventana, senal de 5xx o candado: no seguir
            print(f"Se detiene la verificacion: pytest termino con codigo {r.returncode} en {perfil}.")
            break

    print("\nResumen (0 = todos aprobados, 1 = hubo fallos):", codigos)
    allure = shutil.which("allure")
    if allure is None:
        print("No se encontro la herramienta Allure. Instalela y ejecute:\n"
              f"  allure generate \"{ALLURE_DATOS}\" -o \"{ALLURE_REPORTE}\" --clean")
        return
    subprocess.run([allure, "generate", str(ALLURE_DATOS), "-o", str(ALLURE_REPORTE), "--clean"], check=False)
    print(f"Reporte: {ALLURE_REPORTE / 'index.html'}  (abralo con: allure open \"{ALLURE_REPORTE}\")")


if __name__ == "__main__":
    main()
