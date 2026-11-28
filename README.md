# Automatización de pruebas - Sume Clientes (Grupo 05)

Scripts de pruebas automatizadas (pytest + Playwright, Python 3.12) para la plataforma Sume Clientes, entorno de preproducción.

## Inicio rápido

```bash
python -m venv venv
venv\Scripts\activate            # Windows (Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt
playwright install chromium
copy .env.example .env           # Linux/macOS: cp .env.example .env  -> completar los valores
python -m pytest tests/test_01_acceso.py -k CP_001 -v
```

Todos los comandos se ejecutan desde la raíz de este repositorio.

## Contenido

| Ruta | Descripción |
| :--- | :--- |
| `tests/` | 17 scripts de automatización (uno por módulo). |
| `lib/` | Configuración y funciones auxiliares compartidas. |
| `data/` | Archivos de prueba usados por los scripts de importación. |
| `tools/ejecutar_adaptabilidad.py` | Verificación de adaptabilidad en Firefox, WebKit, Android e iPhone. |
| `conftest.py`, `pytest.ini` | Configuración de pytest (ventana horaria, candado, evidencias, resultados). |
| `.env.example` | Plantilla de configuración. El archivo `.env` real no se versiona. |

Al ejecutar se crean `resultados/`, `evidencias/` y `test-results/` (no versionadas).

La instalación, configuración, ejecución y mantenimiento están descritos en el Manual técnico y en el Manual de uso.
