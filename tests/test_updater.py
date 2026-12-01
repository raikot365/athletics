## @file test_updater.py
#  @brief Pruebas unitarias para UpdaterService y la vista ActualizacionesView.

import io
import json
import os
import tempfile
from unittest.mock import MagicMock, patch

from services.updater import (
    ReleaseInfo,
    UpdaterService,
    comparar_versiones,
    normalizar_version,
)
from ui.views.actualizaciones_view import ActualizacionesView


def test_comparar_versiones_semanticas():
    """Verifica la comparación semántica de versiones con y sin prefijo 'v'."""
    assert normalizar_version("v1.2.0") == (1, 2, 0)
    assert comparar_versiones("1.2.0", "1.3.0") == -1
    assert comparar_versiones("1.2.0", "v1.10.0") == -1
    assert comparar_versiones("1.2.0", "v1.2.0") == 0
    assert comparar_versiones("2.0.0", "1.9.9") == 1
    assert comparar_versiones("1.2", "1.2.0") == 0


def test_parsear_release_prioriza_setup_exe():
    """Verifica que UpdaterService priorice el instalador Setup.exe sobre otros binarios."""
    payload = {
        "tag_name": "v1.3.0",
        "name": "Atletismo v1.3.0",
        "body": "## Novedades\n- Ranking general y Tablas WA",
        "html_url": "https://github.com/raikot365/athletics/releases/tag/v1.3.0",
        "assets": [
            {"name": "checksums.txt", "browser_download_url": "https://example.com/checksums.txt", "size": 120},
            {"name": "Atletismo.exe", "browser_download_url": "https://example.com/Atletismo.exe", "size": 5000000},
            {
                "name": "Atletismo_Setup_1.3.0.exe",
                "browser_download_url": "https://example.com/Atletismo_Setup_1.3.0.exe",
                "size": 12345678,
            },
        ],
    }

    release = UpdaterService.parsear_release_github(payload)
    assert release.version == "1.3.0"
    assert release.nombre_archivo == "Atletismo_Setup_1.3.0.exe"
    assert release.url_descarga == "https://example.com/Atletismo_Setup_1.3.0.exe"
    assert release.tamano_bytes == 12345678


def test_verificar_actualizacion_con_mock():
    """Verifica la detección de actualización y el caso 'ya actualizado' mockeando GitHub API."""
    payload = {
        "tag_name": "v2.0.0",
        "name": "v2.0.0",
        "body": "Mejoras",
        "html_url": "https://github.com/raikot365/athletics/releases/tag/v2.0.0",
        "assets": [
            {
                "name": "Atletismo_Setup_2.0.0.exe",
                "browser_download_url": "https://example.com/Atletismo_Setup_2.0.0.exe",
                "size": 1024,
            }
        ],
    }

    fake_resp = MagicMock()
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.read.return_value = json.dumps(payload).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=fake_resp):
        svc_viejo = UpdaterService(version_actual="1.2.0")
        hay_nueva, rel = svc_viejo.verificar_actualizacion()
        assert hay_nueva is True
        assert rel is not None and rel.version == "2.0.0"

        svc_actual = UpdaterService(version_actual="2.0.0")
        hay_nueva_2, _ = svc_actual.verificar_actualizacion()
        assert hay_nueva_2 is False


def test_descargar_instalador_con_progreso():
    """Verifica la descarga por bloques del instalador y el reporte de progreso."""
    contenido = b"MZ" + b"0" * 100000
    stream = io.BytesIO(contenido)

    fake_resp = MagicMock()
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.headers = {"Content-Length": str(len(contenido))}
    fake_resp.read.side_effect = lambda n: stream.read(n)

    rel = ReleaseInfo(
        version="2.0.0",
        tag_name="v2.0.0",
        url_descarga="https://example.com/Atletismo_Setup_2.0.0.exe",
        nombre_archivo="Atletismo_Setup_2.0.0.exe",
        tamano_bytes=len(contenido),
    )

    progresos = []
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch("urllib.request.urlopen", return_value=fake_resp):
            svc = UpdaterService(version_actual="1.2.0")
            ruta = svc.descargar_instalador(
                rel,
                carpeta_destino=tmpdir,
                callback_progreso=lambda d, t: progresos.append((d, t)),
            )

        assert os.path.exists(ruta)
        assert os.path.getsize(ruta) == len(contenido)
        assert progresos[-1] == (len(contenido), len(contenido))


def test_ui_actualizaciones_view_smoke(qtbot):
    """Prueba de humo de ActualizacionesView: renderizado inicial y actualización de estado."""
    svc = UpdaterService(version_actual="1.2.0")
    vista = ActualizacionesView(updater_service=svc)
    qtbot.addWidget(vista)

    assert "1.2.0" in vista.lbl_version_actual.text()
    assert vista.btn_instalar.isEnabled() is False

    rel = ReleaseInfo(
        version="1.3.0",
        tag_name="v1.3.0",
        nombre="Atletismo 1.3.0",
        notas="- Instalador Inno Setup",
        url_descarga="https://example.com/Atletismo_Setup_1.3.0.exe",
        nombre_archivo="Atletismo_Setup_1.3.0.exe",
        tamano_bytes=2 * 1024 * 1024,
    )
    vista._al_finalizar_verificacion(True, rel)
    assert vista.btn_instalar.isEnabled() is True
    assert "1.3.0" in vista.lbl_estado.text()
