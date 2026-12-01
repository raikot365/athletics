## @file updater.py
#  @brief Servicio de verificación, descarga e instalación de actualizaciones desde GitHub Releases.

import json
import os
import re
import subprocess
import tempfile
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

from core.version import APP_NAME, APP_VERSION, GITHUB_REPO


@dataclass
class ReleaseInfo:
    """
    @brief Información estructurada de una release publicada en GitHub.
    """
    version: str = ""                           ##< Versión normalizada sin prefijo 'v' (ej: '1.3.0').
    tag_name: str = ""                          ##< Nombre exacto del tag en GitHub (ej: 'v1.3.0').
    nombre: str = ""                            ##< Título de la release.
    notas: str = ""                             ##< Descripción / changelog de la release.
    url_descarga: Optional[str] = None          ##< URL directa de descarga del instalador (.exe).
    nombre_archivo: Optional[str] = None        ##< Nombre del archivo instalador (.exe).
    tamano_bytes: int = 0                       ##< Tamaño del archivo instalador en bytes.
    url_pagina: str = ""                        ##< URL pública de la release en GitHub.


def normalizar_version(version_str: str) -> Tuple[int, ...]:
    """
    @brief Convierte una cadena de versión semántica en una tupla numérica comparable.

    Elimina el prefijo 'v'/'V' y sufijos de pre-lanzamiento (ej: '-beta') para comparar
    los componentes numéricos principales (major, minor, patch).

    @param version_str Cadena de versión (ej: 'v1.2.0', '1.10.3').
    @return Tupla de enteros (ej: (1, 2, 0)).
    """
    limpia = (version_str or "").strip().lstrip("vV")
    parte_principal = re.split(r"[-+]", limpia, maxsplit=1)[0]
    numeros = re.findall(r"\d+", parte_principal)
    if not numeros:
        return (0,)
    return tuple(int(n) for n in numeros)


def comparar_versiones(version_actual: str, version_remota: str) -> int:
    """
    @brief Compara dos versiones semánticas.

    @param version_actual Versión instalada actualmente.
    @param version_remota Versión publicada en GitHub.
    @return -1 si version_remota es más nueva, 0 si son iguales, 1 si version_actual es mayor.
    """
    v_act = list(normalizar_version(version_actual))
    v_rem = list(normalizar_version(version_remota))
    longitud = max(len(v_act), len(v_rem))
    v_act.extend([0] * (longitud - len(v_act)))
    v_rem.extend([0] * (longitud - len(v_rem)))

    if v_act < v_rem:
        return -1
    if v_act > v_rem:
        return 1
    return 0


class UpdaterService:
    """
    @brief Gestiona la consulta de releases en GitHub, descarga del instalador Inno Setup y su ejecución.
    """

    def __init__(self, repo: str = GITHUB_REPO, version_actual: str = APP_VERSION):
        """
        @brief Constructor del servicio de actualizaciones.
        @param repo Repositorio de GitHub en formato 'propietario/repositorio'.
        @param version_actual Versión semántica actualmente instalada.
        """
        self.repo = repo
        self.version_actual = version_actual

    @property
    def url_api_latest(self) -> str:
        """
        @brief Retorna la URL del endpoint de GitHub API para la última release publicada.
        @return URL HTTPS de GitHub Releases API.
        """
        return f"https://api.github.com/repos/{self.repo}/releases/latest"

    @staticmethod
    def _seleccionar_asset_instalador(assets: list) -> Optional[dict]:
        """
        @brief Selecciona el ejecutable instalador de Windows (.exe) entre los assets de una release.

        Prioriza archivos cuyo nombre contenga 'setup' o 'instalador' y terminen en '.exe'.
        Si no hay ninguno con esa palabra clave, toma el primer archivo '.exe' disponible.

        @param assets Lista de diccionarios de assets retornados por GitHub API.
        @return Diccionario del asset seleccionado o None si no se encontró un .exe.
        """
        exes = [a for a in assets if str(a.get("name", "")).lower().endswith(".exe")]
        if not exes:
            return None

        for asset in exes:
            nombre = str(asset.get("name", "")).lower()
            if "setup" in nombre or "instalador" in nombre or "installer" in nombre:
                return asset
        return exes[0]

    @classmethod
    def parsear_release_github(cls, payload: dict) -> ReleaseInfo:
        """
        @brief Convierte la respuesta JSON de GitHub Releases API en un objeto ReleaseInfo.
        @param payload Diccionario deserializado del JSON de GitHub.
        @return Objeto ReleaseInfo con metadatos y enlace al instalador.
        """
        tag = str(payload.get("tag_name") or "").strip()
        version = tag.lstrip("vV")
        asset = cls._seleccionar_asset_instalador(payload.get("assets") or [])

        return ReleaseInfo(
            version=version,
            tag_name=tag,
            nombre=str(payload.get("name") or tag),
            notas=str(payload.get("body") or "Sin notas de versión disponibles."),
            url_descarga=asset.get("browser_download_url") if asset else None,
            nombre_archivo=asset.get("name") if asset else None,
            tamano_bytes=int(asset.get("size") or 0) if asset else 0,
            url_pagina=str(payload.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases"),
        )

    def verificar_actualizacion(self, timeout: int = 10) -> Tuple[bool, Optional[ReleaseInfo]]:
        """
        @brief Consulta GitHub Releases para determinar si existe una versión más reciente.

        @param timeout Tiempo máximo de espera en segundos para la petición HTTP.
        @return Tupla (hay_actualizacion, release_info).
        @throws RuntimeError Si ocurre un error de red o de la API de GitHub.
        """
        req = urllib.request.Request(
            self.url_api_latest,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"{APP_NAME}/{self.version_actual}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False, None
            raise RuntimeError(f"Error HTTP {e.code} al consultar GitHub Releases.") from e
        except urllib.error.URLError as e:
            raise RuntimeError("No se pudo conectar con GitHub. Verificá tu conexión a internet.") from e
        except Exception as e:
            raise RuntimeError(f"Error inesperado al verificar actualizaciones: {e}") from e

        release = self.parsear_release_github(data)
        hay_nueva = comparar_versiones(self.version_actual, release.version) < 0
        return hay_nueva, release

    def descargar_instalador(
        self,
        release: ReleaseInfo,
        carpeta_destino: Optional[str] = None,
        callback_progreso: Optional[Callable[[int, int], None]] = None,
        evento_cancelar: Optional[threading.Event] = None,
        timeout: int = 30,
    ) -> str:
        """
        @brief Descarga el instalador (.exe) de la release indicada a disco con reporte de progreso.

        @param release Información de la release que contiene url_descarga y nombre_archivo.
        @param carpeta_destino Carpeta donde guardar el archivo (por defecto usa la carpeta temporal del sistema).
        @param callback_progreso Función opcional callback(bytes_descargados, bytes_totales).
        @param evento_cancelar Evento threading.Event opcional para cancelar la descarga en curso.
        @param timeout Tiempo máximo de espera por lectura en segundos.
        @return Ruta absoluta al archivo instalador descargado.
        @throws ValueError Si la release no incluye una URL de descarga válida.
        @throws RuntimeError Si la descarga falla o es cancelada por el usuario.
        """
        if not release.url_descarga:
            raise ValueError("La release seleccionada no contiene un instalador (.exe) disponible.")

        destino_dir = carpeta_destino or tempfile.gettempdir()
        os.makedirs(destino_dir, exist_ok=True)
        nombre_archivo = os.path.basename(release.nombre_archivo or f"{APP_NAME}_Setup_{release.version}.exe")
        ruta_final = os.path.join(destino_dir, nombre_archivo)
        ruta_parcial = ruta_final + ".part"

        req = urllib.request.Request(
            release.url_descarga,
            headers={"User-Agent": f"{APP_NAME}/{self.version_actual}"},
        )

        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                total_header = resp.headers.get("Content-Length")
                total_bytes = int(total_header) if total_header and total_header.isdigit() else release.tamano_bytes
                descargados = 0

                with open(ruta_parcial, "wb") as archivo:
                    while True:
                        if evento_cancelar and evento_cancelar.is_set():
                            raise RuntimeError("Descarga cancelada por el usuario.")
                        bloque = resp.read(65536)
                        if not bloque:
                            break
                        archivo.write(bloque)
                        descargados += len(bloque)
                        if callback_progreso:
                            callback_progreso(descargados, total_bytes)

            os.replace(ruta_parcial, ruta_final)
            return ruta_final
        except Exception:
            if os.path.exists(ruta_parcial):
                try:
                    os.remove(ruta_parcial)
                except OSError:
                    pass
            raise

    @staticmethod
    def ejecutar_instalador(ruta_instalador: str, silencioso: bool = False) -> None:
        """
        @brief Lanza el instalador de Inno Setup en un proceso independiente.

        @param ruta_instalador Ruta absoluta al ejecutable descargado.
        @param silencioso Si es True, pasa '/SILENT' a Inno Setup para una actualización sin pasos manuales.
        @throws FileNotFoundError Si el archivo instalador no existe en disco.
        """
        if not os.path.exists(ruta_instalador):
            raise FileNotFoundError(f"No se encontró el instalador en: {ruta_instalador}")

        comando = [ruta_instalador]
        if silencioso:
            comando.extend(["/SILENT", "/CLOSEAPPLICATIONS"])
        else:
            comando.append("/CLOSEAPPLICATIONS")

        subprocess.Popen(comando, close_fds=True)
