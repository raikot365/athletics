## @file main_window.py
#  @brief Ventana principal de la aplicación con navegación lateral.

from database.repositories.atleta_repository import AtletaRepository
from database.repositories.config_puntaje_repository import ConfigPuntajeRepository
from database.repositories.fecha_torneo_repository import FechaTorneoRepository
from database.repositories.localidad_repository import LocalidadRepository
from database.repositories.participacion_repository import ParticipacionRepository
from database.repositories.prueba_repository import PruebaRepository
from database.repositories.torneo_repository import TorneoRepository
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from ui.views.actualizaciones_view import ActualizacionesView
from ui.views.atletas_view import AtletasView
from ui.views.puntajes_view import PuntajesView
from ui.views.torneos_view import TorneosView


class MainWindow(QMainWindow):
    """
    @brief Clase principal que gestiona el Sidebar y el intercambio de vistas.
    """

    def __init__(self, db_manager):
        """
        @brief Inicializa repositorios, menú lateral y vistas principales.
        @param db_manager Instancia de DatabaseManager inicializada.
        """
        super().__init__()
        self.db_manager = db_manager
        self.atleta_repo = AtletaRepository(self.db_manager)
        self.localidad_repo = LocalidadRepository(self.db_manager)
        self.torneo_repo = TorneoRepository(self.db_manager)
        self.fecha_repo = FechaTorneoRepository(self.db_manager)
        self.prueba_repo = PruebaRepository(self.db_manager)
        self.participacion_repo = ParticipacionRepository(self.db_manager)
        self.config_puntaje_repo = ConfigPuntajeRepository(self.db_manager)

        self.setWindowTitle("Sistema de Gestión de Atletismo - Misiones")
        self.resize(1100, 700)

        # Widget central y layout horizontal principal
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Inicializar componentes
        self._setup_sidebar()
        self._setup_main_area()
        self.display_page(0)
        self.showMaximized()

    def _setup_sidebar(self):
        """
        @brief Configura el panel lateral izquierdo de navegación.
        """
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(220)
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setStyleSheet("""
            #sidebar { background-color: #2c3e50; }
            QPushButton { 
                color: white; border: none; padding: 15px; 
                text-align: left; font-size: 14px;
            }
            QPushButton:hover { background-color: #34495e; }
            QPushButton#active { background-color: #3498db; font-weight: bold; }
        """)

        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(0, 20, 0, 0)
        sidebar_layout.setSpacing(5)

        # Botones del menú
        self.btn_atletas = QPushButton("  Atletas")
        self.btn_torneos = QPushButton("  Torneos")
        self.btn_puntajes = QPushButton("  Puntajes")
        self.btn_actualizaciones = QPushButton("  Actualizaciones")

        # Añadir botones al layout
        sidebar_layout.addWidget(self.btn_atletas)
        sidebar_layout.addWidget(self.btn_torneos)
        sidebar_layout.addWidget(self.btn_puntajes)
        sidebar_layout.addStretch()
        sidebar_layout.addWidget(self.btn_actualizaciones)

        self.main_layout.addWidget(self.sidebar)

        # Conectar señales
        self.btn_atletas.clicked.connect(lambda: self.display_page(0))
        self.btn_torneos.clicked.connect(lambda: self.display_page(1))
        self.btn_puntajes.clicked.connect(lambda: self.display_page(2))
        self.btn_actualizaciones.clicked.connect(lambda: self.display_page(3))

    def _setup_main_area(self):
        """
        @brief Configura el área de contenido dinámico con las vistas de la aplicación.
        """
        self.content_stack = QStackedWidget()

        # Página 0: Gestión de Atletas
        self.view_atletas = AtletasView(self.atleta_repo, self.localidad_repo)

        # Página 1: Gestión de Torneos
        self.view_torneos = TorneosView(
            self.torneo_repo,
            self.prueba_repo,
            self.atleta_repo,
            self.participacion_repo,
            self.fecha_repo,
            self.config_puntaje_repo,
        )

        # Página 2: Configuración Global de Puntajes
        self.view_puntajes = PuntajesView(self.config_puntaje_repo)
        self.view_puntajes.config_widget.configuracion_guardada.connect(
            self.view_torneos.refrescar_tras_cambio_puntajes
        )

        # Página 3: Actualizaciones desde GitHub Releases
        self.view_actualizaciones = ActualizacionesView()

        # Añadir páginas al stack
        self.content_stack.addWidget(self.view_atletas)
        self.content_stack.addWidget(self.view_torneos)
        self.content_stack.addWidget(self.view_puntajes)
        self.content_stack.addWidget(self.view_actualizaciones)

        self.main_layout.addWidget(self.content_stack)

    def display_page(self, index: int):
        """
        @brief Cambia la página visible en el stack.
        @param index Índice de la página a mostrar (0: Atletas, 1: Torneos, 2: Puntajes, 3: Actualizaciones).
        """
        self.content_stack.setCurrentIndex(index)
        self._update_button_styles(index)
        if index == 2:
            self.view_puntajes.config_widget.cargar_configuracion()

    def _update_button_styles(self, current_index: int):
        """
        @brief Resalta visualmente el botón seleccionado en la barra lateral.
        @param current_index Índice del botón activo.
        """
        for i, btn in enumerate(
            [self.btn_atletas, self.btn_torneos, self.btn_puntajes, self.btn_actualizaciones]
        ):
            btn.setObjectName("active" if i == current_index else "")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
