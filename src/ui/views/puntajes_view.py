## @file puntajes_view.py
#  @brief Vista global del menú lateral para configurar los puntajes por defecto del sistema.

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
from ui.widgets.puntajes_config_widget import PuntajesConfigWidget


class PuntajesView(QWidget):
    """
    @brief Pantalla principal de configuración global de puntajes.

    La configuración definida aquí se aplica por defecto a todos los torneos que
    no tengan una configuración personalizada activa.
    """

    def __init__(self, config_repo, parent=None):
        """
        @brief Constructor de la vista global de puntajes.
        @param config_repo Instancia de ConfigPuntajeRepository.
        @param parent Widget padre opcional.
        """
        super().__init__(parent)
        self.config_repo = config_repo
        self._setup_ui()

    def _setup_ui(self) -> None:
        """
        @brief Inicializa el layout con encabezado y widget de configuración global.
        """
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        titulo = QLabel("Configuración Global de Puntajes")
        titulo.setStyleSheet("font-size: 24px; font-weight: bold; color: #2c3e50;")
        layout.addWidget(titulo)

        subtitulo = QLabel(
            "Esta configuración se utilizará por defecto en todos los torneos. "
            "También podés personalizar puntajes de forma independiente dentro de cada torneo."
        )
        subtitulo.setWordWrap(True)
        subtitulo.setStyleSheet("color: #555; font-size: 13px; margin-bottom: 8px;")
        layout.addWidget(subtitulo)

        self.config_widget = PuntajesConfigWidget(self.config_repo, id_torneo=None, parent=self)
        layout.addWidget(self.config_widget)
