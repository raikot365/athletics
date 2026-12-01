## @file actualizaciones_view.py
#  @brief Vista de 'Actualizaciones' para verificar, descargar e instalar nuevas versiones desde GitHub.

import threading
from typing import Optional
from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.version import APP_NAME, APP_VERSION, GITHUB_REPO
from services.updater import ReleaseInfo, UpdaterService


class _CheckUpdateThread(QThread):
    """
    @brief Hilo en segundo plano que consulta la última release publicada en GitHub.
    """

    ## Emitida al finalizar la verificación: (hay_actualizacion, ReleaseInfo | None).
    finalizado = Signal(bool, object)
    ## Emitida si ocurre un error de red o de la API.
    error = Signal(str)

    def __init__(self, updater: UpdaterService, parent=None):
        """
        @brief Constructor del hilo de verificación.
        @param updater Instancia de UpdaterService.
        @param parent Objeto Qt padre opcional.
        """
        super().__init__(parent)
        self.updater = updater

    def run(self) -> None:
        """
        @brief Ejecuta la consulta HTTP en segundo plano.
        """
        try:
            hay_nueva, release = self.updater.verificar_actualizacion()
            self.finalizado.emit(hay_nueva, release)
        except Exception as e:
            self.error.emit(str(e))


class _DownloadUpdateThread(QThread):
    """
    @brief Hilo en segundo plano que descarga el instalador (.exe) reportando progreso.
    """

    ## Emitida periódicamente durante la descarga: (bytes_descargados, bytes_totales).
    progreso = Signal(int, int)
    ## Emitida cuando finaliza la descarga: ruta local del instalador.
    completado = Signal(str)
    ## Emitida si falla o se cancela la descarga.
    error = Signal(str)

    def __init__(self, updater: UpdaterService, release: ReleaseInfo, parent=None):
        """
        @brief Constructor del hilo de descarga.
        @param updater Instancia de UpdaterService.
        @param release Metadatos de la release a descargar.
        @param parent Objeto Qt padre opcional.
        """
        super().__init__(parent)
        self.updater = updater
        self.release = release
        self.evento_cancelar = threading.Event()

    def cancelar(self) -> None:
        """
        @brief Solicita la cancelación cooperativa de la descarga en curso.
        """
        self.evento_cancelar.set()

    def run(self) -> None:
        """
        @brief Descarga el archivo instalador emitiendo señales de avance.
        """
        try:
            ruta = self.updater.descargar_instalador(
                self.release,
                callback_progreso=lambda desc, tot: self.progreso.emit(desc, tot),
                evento_cancelar=self.evento_cancelar,
            )
            self.completado.emit(ruta)
        except Exception as e:
            self.error.emit(str(e))


class ActualizacionesView(QWidget):
    """
    @brief Pantalla dedicada a la gestión de actualizaciones de la aplicación desde GitHub Releases.
    """

    def __init__(self, updater_service: Optional[UpdaterService] = None, parent=None):
        """
        @brief Constructor de la vista de Actualizaciones.
        @param updater_service Instancia opcional de UpdaterService (útil para inyección en pruebas).
        @param parent Widget padre opcional.
        """
        super().__init__(parent)
        self.updater = updater_service or UpdaterService(GITHUB_REPO, APP_VERSION)
        self.release_disponible: Optional[ReleaseInfo] = None
        self._check_thread: Optional[_CheckUpdateThread] = None
        self._download_thread: Optional[_DownloadUpdateThread] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        """
        @brief Construye los controles visuales de la pantalla de Actualizaciones.
        """
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        # Título
        titulo = QLabel("Actualizaciones")
        titulo.setStyleSheet("font-size: 24px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(titulo)

        # Tarjeta de información actual
        card = QFrame()
        card.setFrameShape(QFrame.StyledPanel)
        card.setStyleSheet(
            "QFrame { background-color: #f8f9fa; border: 1px solid #dcdde1; border-radius: 6px; }"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(6)

        self.lbl_version_actual = QLabel(f"<b>{APP_NAME}</b> — Versión instalada: <b>v{self.updater.version_actual}</b>")
        self.lbl_version_actual.setStyleSheet("font-size: 14px; color: #2c3e50; border: none;")
        card_layout.addWidget(self.lbl_version_actual)

        lbl_repo = QLabel(
            f'Repositorio oficial: <a href="https://github.com/{self.updater.repo}/releases">'
            f"github.com/{self.updater.repo}</a>"
        )
        lbl_repo.setOpenExternalLinks(True)
        lbl_repo.setStyleSheet("font-size: 12px; color: #555; border: none;")
        card_layout.addWidget(lbl_repo)

        layout.addWidget(card)

        # Barra de estado y acción de verificación
        acciones_layout = QHBoxLayout()
        self.btn_buscar = QPushButton("🔍 Buscar actualizaciones")
        self.btn_buscar.setStyleSheet(
            "background-color: #2980b9; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;"
        )
        self.btn_buscar.clicked.connect(self.buscar_actualizaciones)
        acciones_layout.addWidget(self.btn_buscar)

        self.btn_instalar = QPushButton("⬇️ Descargar e Instalar")
        self.btn_instalar.setStyleSheet(
            "background-color: #27ae60; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px;"
        )
        self.btn_instalar.setEnabled(False)
        self.btn_instalar.clicked.connect(self.iniciar_descarga_instalacion)
        acciones_layout.addWidget(self.btn_instalar)

        self.btn_cancelar_descarga = QPushButton("Cancelar")
        self.btn_cancelar_descarga.setVisible(False)
        self.btn_cancelar_descarga.clicked.connect(self.cancelar_descarga)
        acciones_layout.addWidget(self.btn_cancelar_descarga)

        acciones_layout.addStretch()
        layout.addLayout(acciones_layout)

        # Banner de estado
        self.lbl_estado = QLabel("Presioná 'Buscar actualizaciones' para verificar si existe una versión más reciente.")
        self.lbl_estado.setWordWrap(True)
        self.lbl_estado.setStyleSheet(
            "background-color: #ecf0f1; color: #2c3e50; padding: 10px; border-radius: 4px; font-weight: bold;"
        )
        layout.addWidget(self.lbl_estado)

        # Barra de progreso (oculta hasta iniciar descarga)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        # Notas de la versión
        layout.addWidget(QLabel("<b>Notas de la versión:</b>"))
        self.txt_notas = QTextEdit()
        self.txt_notas.setReadOnly(True)
        self.txt_notas.setPlaceholderText("Aquí se mostrarán las novedades de la última versión disponible.")
        self.txt_notas.setMinimumHeight(200)
        layout.addWidget(self.txt_notas)

        layout.addStretch()

    def _set_estado(self, texto: str, bg: str = "#ecf0f1", fg: str = "#2c3e50") -> None:
        """
        @brief Actualiza el mensaje y el color del banner de estado.
        @param texto Mensaje a mostrar.
        @param bg Color de fondo CSS.
        @param fg Color de texto CSS.
        """
        self.lbl_estado.setText(texto)
        self.lbl_estado.setStyleSheet(
            f"background-color: {bg}; color: {fg}; padding: 10px; border-radius: 4px; font-weight: bold;"
        )

    def buscar_actualizaciones(self) -> None:
        """
        @brief Inicia una verificación asíncrona de actualizaciones en GitHub Releases.
        """
        if self._check_thread and self._check_thread.isRunning():
            return

        self.release_disponible = None
        self.btn_buscar.setEnabled(False)
        self.btn_instalar.setEnabled(False)
        self._set_estado("Consultando GitHub Releases...", bg="#eaf2f8", fg="#1f618d")

        self._check_thread = _CheckUpdateThread(self.updater, self)
        self._check_thread.finalizado.connect(self._al_finalizar_verificacion)
        self._check_thread.error.connect(self._al_error_verificacion)
        self._check_thread.start()

    def _al_finalizar_verificacion(self, hay_nueva: bool, release: Optional[ReleaseInfo]) -> None:
        """
        @brief Procesa el resultado de la verificación de actualizaciones.
        @param hay_nueva True si existe una versión superior a la instalada.
        @param release Metadatos de la última release encontrada, o None si no hay releases publicadas.
        """
        self.btn_buscar.setEnabled(True)

        if release is None:
            self._set_estado(
                "Todavía no hay versiones publicadas en GitHub Releases.",
                bg="#fef9e7",
                fg="#7d6608",
            )
            self.txt_notas.clear()
            return

        self.txt_notas.setMarkdown(release.notas or "Sin notas de versión.")

        if hay_nueva:
            self.release_disponible = release
            if release.url_descarga:
                tam_mb = release.tamano_bytes / (1024 * 1024) if release.tamano_bytes else 0
                extra = f" ({tam_mb:.1f} MB)" if tam_mb > 0 else ""
                self._set_estado(
                    f"Nueva versión disponible: v{release.version} ({release.nombre}){extra}",
                    bg="#d4efdf",
                    fg="#196f3d",
                )
                self.btn_instalar.setEnabled(True)
            else:
                self._set_estado(
                    f"Nueva versión v{release.version} disponible, pero no contiene un instalador .exe adjunto.",
                    bg="#fef9e7",
                    fg="#7d6608",
                )
        else:
            self._set_estado(
                f"Ya tenés la última versión instalada (v{self.updater.version_actual}).",
                bg="#d4efdf",
                fg="#196f3d",
            )

    def _al_error_verificacion(self, mensaje: str) -> None:
        """
        @brief Muestra un mensaje claro cuando falla la consulta de actualizaciones.
        @param mensaje Descripción del error ocurrido.
        """
        self.btn_buscar.setEnabled(True)
        self._set_estado(f"Error al verificar actualizaciones: {mensaje}", bg="#fadbd8", fg="#922b21")

    def iniciar_descarga_instalacion(self) -> None:
        """
        @brief Inicia la descarga en segundo plano del instalador de la versión disponible.
        """
        if not self.release_disponible or not self.release_disponible.url_descarga:
            return
        if self._download_thread and self._download_thread.isRunning():
            return

        self.btn_buscar.setEnabled(False)
        self.btn_instalar.setEnabled(False)
        self.btn_cancelar_descarga.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self._set_estado(
            f"Descargando {self.release_disponible.nombre_archivo}...",
            bg="#eaf2f8",
            fg="#1f618d",
        )

        self._download_thread = _DownloadUpdateThread(self.updater, self.release_disponible, self)
        self._download_thread.progreso.connect(self._al_progreso_descarga)
        self._download_thread.completado.connect(self._al_completar_descarga)
        self._download_thread.error.connect(self._al_error_descarga)
        self._download_thread.start()

    def cancelar_descarga(self) -> None:
        """
        @brief Cancela la descarga del instalador en curso.
        """
        if self._download_thread and self._download_thread.isRunning():
            self._download_thread.cancelar()

    def _al_progreso_descarga(self, descargados: int, totales: int) -> None:
        """
        @brief Actualiza la barra de progreso durante la descarga del instalador.
        @param descargados Cantidad de bytes descargados hasta el momento.
        @param totales Cantidad total de bytes del instalador (0 si es desconocido).
        """
        if totales > 0:
            self.progress_bar.setRange(0, 100)
            porcentaje = min(100, int((descargados * 100) / totales))
            self.progress_bar.setValue(porcentaje)
        else:
            self.progress_bar.setRange(0, 0)

    def _al_completar_descarga(self, ruta_instalador: str) -> None:
        """
        @brief Confirma con el usuario, lanza el instalador y cierra la aplicación para aplicar la actualización.
        @param ruta_instalador Ruta local al instalador descargado.
        """
        self.btn_buscar.setEnabled(True)
        self.btn_cancelar_descarga.setVisible(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self._set_estado("Descarga completada. Listo para instalar.", bg="#d4efdf", fg="#196f3d")

        res = QMessageBox.question(
            self,
            "Instalar actualización",
            "El instalador se descargó correctamente.\n\n"
            "La aplicación se cerrará para iniciar el asistente de instalación. ¿Desea continuar ahora?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if res == QMessageBox.Yes:
            try:
                self.updater.ejecutar_instalador(ruta_instalador)
                app = QApplication.instance()
                if app:
                    app.quit()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo iniciar el instalador:\n{str(e)}")
        else:
            self.btn_instalar.setEnabled(True)

    def _al_error_descarga(self, mensaje: str) -> None:
        """
        @brief Restablece la interfaz y muestra el error si falla o se cancela la descarga.
        @param mensaje Motivo del fallo o cancelación.
        """
        self.btn_buscar.setEnabled(True)
        self.btn_instalar.setEnabled(self.release_disponible is not None)
        self.btn_cancelar_descarga.setVisible(False)
        self.progress_bar.setVisible(False)
        self._set_estado(f"No se completó la descarga: {mensaje}", bg="#fadbd8", fg="#922b21")
