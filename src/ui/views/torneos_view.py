## @file torneos_view.py
#  @brief Vista principal para la gestión de torneos, múltiples fechas, pruebas, ranking general y puntajes.

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from core.logic import RankingCalculator
from database.repositories.config_puntaje_repository import ConfigPuntajeRepository
from database.repositories.fecha_torneo_repository import FechaTorneoRepository
from services.exporter import ExcelExporter
from ui.views.dialogs.nueva_fecha_dialog import NuevaFechaDialog
from ui.views.dialogs.nueva_prueba_dialog import NuevaPruebaDialog
from ui.views.dialogs.nuevo_torneo_dialog import NuevoTorneoDialog
from ui.widgets.prueba_widget import PruebaWidget
from ui.widgets.puntajes_config_widget import PuntajesConfigWidget


class TorneosView(QWidget):
    """
    @brief Vista integral de torneos con soporte para múltiples fechas, ranking general y puntajes.

    Presenta la lista de torneos en la parte superior y, para el torneo seleccionado,
    un panel con pestañas:
    - 'Fechas y Pruebas': administra las distintas fechas del torneo y sus pruebas.
    - 'Ranking General': muestra el puntaje acumulado por categoría y sexo.
    - 'Puntajes' (ocultable mediante botón): permite sobreescribir la configuración global para ese torneo.
    """

    def __init__(
        self,
        torneo_repo,
        prueba_repo,
        atleta_repo,
        participacion_repo,
        fecha_repo=None,
        config_puntaje_repo=None,
    ):
        """
        @brief Constructor de la vista de torneos.
        @param torneo_repo Repositorio de torneos.
        @param prueba_repo Repositorio de pruebas.
        @param atleta_repo Repositorio de atletas.
        @param participacion_repo Repositorio de participaciones.
        @param fecha_repo Repositorio de fechas de torneo (opcional, se crea si se omite).
        @param config_puntaje_repo Repositorio de configuración de puntajes (opcional, se crea si se omite).
        """
        super().__init__()
        self.repo = torneo_repo
        self.repo_prueba = prueba_repo
        self.repo_atleta = atleta_repo
        self.repo_participacion = participacion_repo
        self.repo_fecha = fecha_repo or FechaTorneoRepository(torneo_repo.db)
        self.repo_config = config_puntaje_repo or ConfigPuntajeRepository(torneo_repo.db)

        self.torneo_seleccionado_id = None
        self.fecha_seleccionada_id = None
        self.fechas_actuales = []
        self._tab_puntajes_visible = False

        self.ranking_calc = RankingCalculator()
        self.exporter = ExcelExporter(
            self.repo,
            self.repo_prueba,
            self.repo_participacion,
            self.repo_fecha,
            self.repo_config,
        )

        self._setup_ui()
        self.cargar_torneos()

    def _setup_ui(self):
        """
        @brief Construye la interfaz de gestión de torneos y sus pestañas internas.
        """
        self.layout = QVBoxLayout(self)

        # --- CABECERA Y CONTROLES ---
        self.header_layout = QHBoxLayout()
        titulo = QLabel("Gestión de Torneos")
        titulo.setStyleSheet("font-size: 24px; font-weight: bold; color: #2c3e50;")

        self.btn_nuevo_torneo = QPushButton("Nuevo Torneo")
        self.btn_nuevo_torneo.clicked.connect(self.abrir_dialogo_nuevo_torneo)
        self.btn_nuevo_torneo.setStyleSheet(
            "background-color: #2980b9; color: white; padding: 8px; font-weight: bold; border-radius: 4px;"
        )

        self.header_layout.addWidget(titulo)
        self.header_layout.addStretch()
        self.header_layout.addWidget(self.btn_nuevo_torneo)
        self.layout.addLayout(self.header_layout)

        # --- TABLA DE TORNEOS ---
        self.tabla_torneos = QTableWidget(0, 4)
        self.tabla_torneos.setHorizontalHeaderLabels(["Nombre", "Edición", "Fecha Inicio", "Acciones"])

        header = self.tabla_torneos.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)

        self.tabla_torneos.setSelectionBehavior(QTableWidget.SelectRows)
        self.tabla_torneos.setFixedHeight(140)
        self.tabla_torneos.itemSelectionChanged.connect(self.al_seleccionar_torneo)
        self.layout.addWidget(self.tabla_torneos)

        # --- CABECERA DEL TORNEO SELECCIONADO ---
        self.header_pruebas_layout = QHBoxLayout()
        self.label_pruebas = QLabel("Seleccione un torneo para ver sus fechas y pruebas")
        self.label_pruebas.setStyleSheet("font-size: 16px; margin-top: 10px; font-weight: bold; color: #34495e;")

        self.btn_toggle_puntajes = QPushButton("⚙ Puntajes")
        self.btn_toggle_puntajes.setCheckable(True)
        self.btn_toggle_puntajes.setToolTip(
            "Encendido (violeta): usa puntaje personalizado del torneo y muestra su pestaña.\n"
            "Apagado: usa la configuración global y oculta la pestaña."
        )
        self.btn_toggle_puntajes.setStyleSheet(
            "QPushButton { background-color: #7f8c8d; color: white; padding: 5px 12px; font-weight: bold; border-radius: 4px; }"
            "QPushButton:checked { background-color: #8e44ad; }"
        )
        self.btn_toggle_puntajes.setVisible(False)
        self.btn_toggle_puntajes.toggled.connect(self.alternar_pestana_puntajes)

        self.btn_reporte = QPushButton("📊 Exportar Excel")
        self.btn_reporte.setStyleSheet(
            "background-color: #16a085; color: white; padding: 5px 15px; font-weight: bold; border-radius: 4px;"
        )
        self.btn_reporte.setVisible(False)
        self.btn_reporte.clicked.connect(self.exportar_excel)

        self.header_pruebas_layout.addWidget(self.label_pruebas)
        self.header_pruebas_layout.addStretch()
        self.header_pruebas_layout.addWidget(self.btn_toggle_puntajes)
        self.header_pruebas_layout.addSpacing(8)
        self.header_pruebas_layout.addWidget(self.btn_reporte)
        self.layout.addLayout(self.header_pruebas_layout)

        # --- PESTAÑAS DEL TORNEO ---
        self.tabs_torneo = QTabWidget()
        self.tabs_torneo.setVisible(False)

        # Tab 0: Fechas y Pruebas
        self.tab_fechas_pruebas = QWidget()
        self._setup_tab_fechas_pruebas()
        self.tabs_torneo.addTab(self.tab_fechas_pruebas, "📅 Fechas y Pruebas")

        # Tab 1: Ranking General
        self.tab_ranking = QWidget()
        self._setup_tab_ranking()
        self.tabs_torneo.addTab(self.tab_ranking, "🏆 Ranking General")

        # Tab 2 (ocultable): Puntajes del Torneo
        self.widget_puntajes_torneo = PuntajesConfigWidget(self.repo_config, id_torneo=None, parent=self)
        self.widget_puntajes_torneo.configuracion_guardada.connect(self.refrescar_tras_cambio_puntajes)

        self.tabs_torneo.currentChanged.connect(self._al_cambiar_pestana)
        self.layout.addWidget(self.tabs_torneo)

    def _setup_tab_fechas_pruebas(self):
        """
        @brief Configura la pestaña de selector de fechas y acordeones de pruebas.
        """
        tab_layout = QVBoxLayout(self.tab_fechas_pruebas)

        # Barra de selección y gestión de fechas
        barra_fechas = QHBoxLayout()
        barra_fechas.addWidget(QLabel("<b>Fecha:</b>"))

        self.combo_fechas = QComboBox()
        self.combo_fechas.setMinimumWidth(240)
        self.combo_fechas.currentIndexChanged.connect(self._al_cambiar_fecha)
        barra_fechas.addWidget(self.combo_fechas)

        self.btn_nueva_fecha = QPushButton("+ Nueva Fecha")
        self.btn_nueva_fecha.setStyleSheet(
            "background-color: #2980b9; color: white; padding: 5px 10px; font-weight: bold; border-radius: 4px;"
        )
        self.btn_nueva_fecha.clicked.connect(self.abrir_dialogo_nueva_fecha)
        barra_fechas.addWidget(self.btn_nueva_fecha)

        self.btn_editar_fecha = QPushButton("✏️")
        self.btn_editar_fecha.setToolTip("Editar fecha seleccionada")
        self.btn_editar_fecha.setFixedWidth(32)
        self.btn_editar_fecha.clicked.connect(self.abrir_dialogo_editar_fecha)
        barra_fechas.addWidget(self.btn_editar_fecha)

        self.btn_eliminar_fecha = QPushButton("🗑️")
        self.btn_eliminar_fecha.setToolTip("Eliminar fecha seleccionada")
        self.btn_eliminar_fecha.setFixedWidth(32)
        self.btn_eliminar_fecha.clicked.connect(self.confirmar_eliminacion_fecha)
        barra_fechas.addWidget(self.btn_eliminar_fecha)

        barra_fechas.addStretch()

        self.btn_nueva_prueba = QPushButton("+ Nueva Prueba")
        self.btn_nueva_prueba.setStyleSheet(
            "background-color: #e67e22; color: white; padding: 5px 15px; font-weight: bold; border-radius: 4px;"
        )
        self.btn_nueva_prueba.clicked.connect(self.abrir_dialogo_nueva_prueba)
        barra_fechas.addWidget(self.btn_nueva_prueba)

        tab_layout.addLayout(barra_fechas)

        # Scroll Area para acordeones de pruebas
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)

        self.scroll_content = QWidget()
        self.layout_pruebas = QVBoxLayout(self.scroll_content)
        self.layout_pruebas.setAlignment(Qt.AlignTop)

        self.scroll_area.setWidget(self.scroll_content)
        tab_layout.addWidget(self.scroll_area)

    def _setup_tab_ranking(self):
        """
        @brief Configura la pestaña de Ranking General filtrado por categoría y sexo.
        """
        rank_layout = QVBoxLayout(self.tab_ranking)

        filtros_layout = QHBoxLayout()
        filtros_layout.addWidget(QLabel("<b>Categoría:</b>"))
        self.combo_rank_categoria = QComboBox()
        self.combo_rank_categoria.setMinimumWidth(120)
        self.combo_rank_categoria.currentIndexChanged.connect(self._al_cambiar_filtro_cat_sexo)
        filtros_layout.addWidget(self.combo_rank_categoria)

        filtros_layout.addSpacing(10)
        filtros_layout.addWidget(QLabel("<b>Sexo:</b>"))
        self.combo_rank_sexo = QComboBox()
        self.combo_rank_sexo.setMinimumWidth(110)
        self.combo_rank_sexo.currentIndexChanged.connect(self._al_cambiar_filtro_cat_sexo)
        filtros_layout.addWidget(self.combo_rank_sexo)

        filtros_layout.addSpacing(10)
        filtros_layout.addWidget(QLabel("<b>Prueba:</b>"))
        self.combo_rank_prueba = QComboBox()
        self.combo_rank_prueba.setMinimumWidth(160)
        self.combo_rank_prueba.currentIndexChanged.connect(self.cargar_ranking)
        filtros_layout.addWidget(self.combo_rank_prueba)

        filtros_layout.addSpacing(14)
        self.lbl_modo_puntaje = QLabel("")
        self.lbl_modo_puntaje.setStyleSheet(
            "background-color: #ecf0f1; color: #2c3e50; padding: 4px 10px; border-radius: 4px; font-weight: bold;"
        )
        filtros_layout.addWidget(self.lbl_modo_puntaje)

        filtros_layout.addStretch()

        self.btn_refrescar_ranking = QPushButton("🔄 Actualizar")
        self.btn_refrescar_ranking.clicked.connect(self.cargar_ranking)
        filtros_layout.addWidget(self.btn_refrescar_ranking)

        rank_layout.addLayout(filtros_layout)

        self.tabla_ranking = QTableWidget(0, 4)
        self.tabla_ranking.setHorizontalHeaderLabels(["Pos", "Atleta", "Club", "Total Puntos"])
        self.tabla_ranking.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla_ranking.setSelectionBehavior(QTableWidget.SelectRows)
        rank_layout.addWidget(self.tabla_ranking)

        self.lbl_info_ranking = QLabel(
            "El ranking general suma únicamente los resultados válidos de la instancia Final de cada prueba."
        )
        self.lbl_info_ranking.setStyleSheet("color: #666; font-size: 12px;")
        rank_layout.addWidget(self.lbl_info_ranking)

    def _sincronizar_pestana_puntajes(self, mostrar: bool, cambiar_a_pestana: bool = False):
        """
        @brief Muestra u oculta la pestaña 'Puntajes' sin modificar el estado persistido en BD.
        @param mostrar True para mostrar la pestaña personalizada, False para ocultarla.
        @param cambiar_a_pestana Si es True y mostrar es True, activa automáticamente la pestaña.
        """
        idx = self.tabs_torneo.indexOf(self.widget_puntajes_torneo)
        if mostrar and self.torneo_seleccionado_id:
            self.widget_puntajes_torneo.establecer_torneo(self.torneo_seleccionado_id)
            if idx == -1:
                idx = self.tabs_torneo.addTab(self.widget_puntajes_torneo, "⚙ Puntajes")
            if cambiar_a_pestana:
                self.tabs_torneo.setCurrentIndex(idx)
            self._tab_puntajes_visible = True
        else:
            if idx != -1:
                self.tabs_torneo.removeTab(idx)
            self._tab_puntajes_visible = False

    def alternar_pestana_puntajes(self, usar_personalizado: bool):
        """
        @brief Activa o desactiva el puntaje personalizado del torneo desde el botón '⚙ Puntajes'.

        Si está encendido (violeta), el torneo usa su puntaje personalizado y se muestra la pestaña.
        Si está apagado, el torneo usa la configuración global y se oculta la pestaña.

        @param usar_personalizado True para usar puntaje personalizado del torneo, False para usar el global.
        """
        if not self.torneo_seleccionado_id:
            return

        cfg = self.repo_config.obtener_por_torneo(self.torneo_seleccionado_id)
        cfg.id_torneo = self.torneo_seleccionado_id
        cfg.usar_global = not usar_personalizado
        self.repo_config.guardar_por_torneo(cfg)

        self._sincronizar_pestana_puntajes(usar_personalizado, cambiar_a_pestana=usar_personalizado)
        self.cargar_ranking()

    def _al_cambiar_pestana(self, index: int):
        """
        @brief Refresca el ranking automáticamente al entrar en la pestaña 'Ranking General'.
        @param index Índice de la pestaña activa.
        """
        if self.tabs_torneo.widget(index) is self.tab_ranking and self.torneo_seleccionado_id:
            self._poblar_filtros_ranking()
            self.cargar_ranking()

    def refrescar_tras_cambio_puntajes(self):
        """
        @brief Refresca el ranking y el widget de puntajes cuando cambia la configuración global o local.
        """
        if not self.torneo_seleccionado_id:
            return
        if self._tab_puntajes_visible:
            self.widget_puntajes_torneo.cargar_configuracion()
        self.cargar_ranking()

    def cargar_torneos(self):
        """
        @brief Lee los torneos de la BD y los carga en la tabla superior.
        """
        torneos = self.repo.obtener_todos()
        self.tabla_torneos.setRowCount(0)

        for row, torneo in enumerate(torneos):
            self.tabla_torneos.insertRow(row)
            item_nombre = QTableWidgetItem(torneo.nombre)
            item_nombre.setData(Qt.UserRole, torneo.id_torneo)

            self.tabla_torneos.setItem(row, 0, item_nombre)
            self.tabla_torneos.setItem(row, 1, QTableWidgetItem(str(torneo.edicion)))
            self.tabla_torneos.setItem(row, 2, QTableWidgetItem(str(torneo.fecha_inicio)))

            # Botones de Acciones
            actions_widget = QWidget()
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(0, 0, 0, 0)
            actions_layout.setSpacing(5)

            btn_edit = QPushButton("✏️")
            btn_edit.setToolTip("Editar Torneo")
            btn_edit.setFixedWidth(30)
            btn_edit.clicked.connect(lambda checked=False, t=torneo: self.abrir_editar_torneo(t))

            btn_delete = QPushButton("🗑️")
            btn_delete.setToolTip("Eliminar Torneo")
            btn_delete.setFixedWidth(30)
            btn_delete.clicked.connect(
                lambda checked=False, tid=torneo.id_torneo: self.confirmar_eliminacion_torneo(tid)
            )

            actions_layout.addWidget(btn_edit)
            actions_layout.addWidget(btn_delete)
            actions_layout.addStretch()

            self.tabla_torneos.setCellWidget(row, 3, actions_widget)

    def abrir_dialogo_nuevo_torneo(self):
        """
        @brief Muestra el formulario para crear un nuevo torneo y actualiza la tabla.
        """
        dialog = NuevoTorneoDialog(self.repo, self.repo_prueba, self.repo_atleta, self.repo_participacion)
        if dialog.exec() == QDialog.Accepted:
            nuevo_torneo = dialog.torneo_creado
            try:
                self.repo.crear(nuevo_torneo)
                self.cargar_torneos()
            except Exception as e:
                QMessageBox.critical(self, "Error de Base de Datos", f"No se pudo guardar:\n{str(e)}")

    def al_seleccionar_torneo(self):
        """
        @brief Carga fechas, pruebas, filtros de ranking y controles al seleccionar un torneo.
        """
        selected_items = self.tabla_torneos.selectedItems()
        if not selected_items:
            return

        fila = selected_items[0].row()
        item_nombre = self.tabla_torneos.item(fila, 0)
        if not item_nombre:
            return

        self.torneo_seleccionado_id = item_nombre.data(Qt.UserRole)
        self.label_pruebas.setText(f"Torneo: {item_nombre.text()}")
        self.btn_reporte.setVisible(True)
        self.btn_toggle_puntajes.setVisible(True)
        self.tabs_torneo.setVisible(True)

        cfg_torneo = self.repo_config.obtener_por_torneo(self.torneo_seleccionado_id)
        usar_personalizado = not cfg_torneo.usar_global
        self.btn_toggle_puntajes.blockSignals(True)
        self.btn_toggle_puntajes.setChecked(usar_personalizado)
        self.btn_toggle_puntajes.blockSignals(False)
        self._sincronizar_pestana_puntajes(usar_personalizado, cambiar_a_pestana=False)

        self.cargar_fechas()
        self._poblar_filtros_ranking()
        self.cargar_ranking()

    def cargar_fechas(self, id_fecha_a_seleccionar=None):
        """
        @brief Carga las fechas del torneo seleccionado en el selector y actualiza las pruebas visibles.
        @param id_fecha_a_seleccionar ID opcional de la fecha que se desea dejar seleccionada.
        """
        if not self.torneo_seleccionado_id:
            return

        self.fechas_actuales = self.repo_fecha.obtener_por_torneo(self.torneo_seleccionado_id)
        self.combo_fechas.blockSignals(True)
        self.combo_fechas.clear()

        for f in self.fechas_actuales:
            etiqueta = f"{f.nombre} ({f.fecha})" if f.fecha else f.nombre
            self.combo_fechas.addItem(etiqueta, f.id_fecha)

        if id_fecha_a_seleccionar is not None:
            idx = self.combo_fechas.findData(id_fecha_a_seleccionar)
            if idx >= 0:
                self.combo_fechas.setCurrentIndex(idx)

        self.combo_fechas.blockSignals(False)

        tiene_fechas = len(self.fechas_actuales) > 0
        self.btn_editar_fecha.setEnabled(tiene_fechas)
        self.btn_eliminar_fecha.setEnabled(tiene_fechas)
        self.btn_nueva_prueba.setEnabled(tiene_fechas)

        self.fecha_seleccionada_id = self.combo_fechas.currentData() if tiene_fechas else None
        self.cargar_pruebas()

    def _al_cambiar_fecha(self):
        """
        @brief Actualiza la fecha seleccionada y recarga la lista de pruebas correspondiente.
        """
        self.fecha_seleccionada_id = self.combo_fechas.currentData()
        self.cargar_pruebas()

    def abrir_dialogo_nueva_fecha(self):
        """
        @brief Abre el diálogo para agregar una nueva fecha al torneo seleccionado,
               permitiendo clonar pruebas y atletas desde la fecha anterior.
        """
        if not self.torneo_seleccionado_id:
            return
        siguiente = self.repo_fecha.obtener_siguiente_numero(self.torneo_seleccionado_id)
        fecha_anterior = self.fechas_actuales[-1] if self.fechas_actuales else None
        dialog = NuevaFechaDialog(
            self.torneo_seleccionado_id,
            numero_sugerido=siguiente,
            tiene_fecha_anterior=fecha_anterior is not None,
            parent=self,
        )
        if dialog.exec() == QDialog.Accepted:
            try:
                creada = self.repo_fecha.crear(dialog.fecha_creada)
                if dialog.copiar_pruebas and fecha_anterior is not None:
                    self.repo_fecha.clonar_desde_fecha(
                        fecha_anterior.id_fecha,
                        creada.id_fecha,
                        copiar_atletas=dialog.copiar_atletas,
                    )
                self.cargar_fechas(id_fecha_a_seleccionar=creada.id_fecha)
                self._poblar_filtros_ranking()
                self.cargar_ranking()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo crear la fecha:\n{str(e)}")

    def abrir_dialogo_editar_fecha(self):
        """
        @brief Abre el diálogo para editar la fecha actualmente seleccionada.
        """
        if not self.fecha_seleccionada_id:
            return
        fecha_actual = self.repo_fecha.obtener_por_id(self.fecha_seleccionada_id)
        if not fecha_actual:
            return
        dialog = NuevaFechaDialog(
            self.torneo_seleccionado_id,
            numero_sugerido=fecha_actual.numero_fecha,
            fecha_torneo=fecha_actual,
            parent=self,
        )
        if dialog.exec() == QDialog.Accepted:
            try:
                self.repo_fecha.actualizar(dialog.fecha_creada)
                self.cargar_fechas(id_fecha_a_seleccionar=fecha_actual.id_fecha)
                self.cargar_ranking()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo actualizar la fecha:\n{str(e)}")

    def confirmar_eliminacion_fecha(self):
        """
        @brief Solicita confirmación y elimina la fecha seleccionada junto a sus pruebas.
        """
        if not self.fecha_seleccionada_id:
            return
        if len(self.fechas_actuales) <= 1:
            QMessageBox.warning(
                self,
                "Operación no permitida",
                "Un torneo debe tener al menos una fecha. Si desea eliminar todo el torneo, utilice la tabla superior.",
            )
            return

        res = QMessageBox.warning(
            self,
            "Confirmar Eliminación",
            "¿Está seguro de eliminar esta fecha?\n\nSe eliminarán todas las pruebas y resultados cargados en ella.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if res == QMessageBox.Yes:
            try:
                self.repo_fecha.eliminar(self.fecha_seleccionada_id)
                self.cargar_fechas()
                self._poblar_filtros_ranking()
                self.cargar_ranking()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo eliminar la fecha:\n{str(e)}")

    def cargar_pruebas(self):
        """
        @brief Busca las pruebas de la fecha seleccionada y dibuja sus acordeones.
        """
        while self.layout_pruebas.count():
            item = self.layout_pruebas.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        if not self.fecha_seleccionada_id:
            self.layout_pruebas.addWidget(QLabel("Cree una fecha para comenzar a cargar pruebas."))
            return

        pruebas = self.repo_prueba.obtener_por_fecha(self.fecha_seleccionada_id)

        if not pruebas:
            self.layout_pruebas.addWidget(QLabel("No hay pruebas registradas en esta fecha."))
        else:
            for prueba in pruebas:
                widget_acordeon = PruebaWidget(
                    prueba,
                    self.repo_atleta,
                    self.repo_participacion,
                )
                widget_acordeon.resultados_actualizados.connect(self.cargar_ranking)
                self.layout_pruebas.addWidget(widget_acordeon)

    def abrir_dialogo_nueva_prueba(self):
        """
        @brief Abre el formulario para crear una nueva prueba en la fecha seleccionada.
        """
        if not self.torneo_seleccionado_id or not self.fecha_seleccionada_id:
            return

        dialog = NuevaPruebaDialog(
            self.torneo_seleccionado_id,
            id_fecha=self.fecha_seleccionada_id,
            parent=self,
        )

        if dialog.exec() == QDialog.Accepted:
            nueva_prueba = dialog.prueba_creada
            try:
                self.repo_prueba.crear(nueva_prueba)
                self.cargar_pruebas()
                self._poblar_filtros_ranking()
                self.cargar_ranking()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo crear la prueba:\n{str(e)}")

    def _poblar_filtros_ranking(self):
        """
        @brief Pobla los combos de Categoría y Sexo del Ranking General según las pruebas del torneo.
        """
        if not self.torneo_seleccionado_id:
            return

        cat_actual = self.combo_rank_categoria.currentText()
        sexo_actual = self.combo_rank_sexo.currentData()

        combinaciones = self.repo_prueba.obtener_categorias_y_sexos_torneo(self.torneo_seleccionado_id)
        categorias = sorted({c for c, _ in combinaciones})
        sexos = sorted({s for _, s in combinaciones})

        self.combo_rank_categoria.blockSignals(True)
        self.combo_rank_categoria.clear()
        for cat in categorias:
            self.combo_rank_categoria.addItem(cat)
        if cat_actual:
            idx = self.combo_rank_categoria.findText(cat_actual)
            if idx >= 0:
                self.combo_rank_categoria.setCurrentIndex(idx)
        self.combo_rank_categoria.blockSignals(False)

        etiquetas_sexo = {"M": "Masculino", "F": "Femenino", "X": "Mixto"}
        self.combo_rank_sexo.blockSignals(True)
        self.combo_rank_sexo.clear()
        for s in sexos:
            self.combo_rank_sexo.addItem(etiquetas_sexo.get(s, s), s)
        if sexo_actual:
            idx_s = self.combo_rank_sexo.findData(sexo_actual)
            if idx_s >= 0:
                self.combo_rank_sexo.setCurrentIndex(idx_s)
        self.combo_rank_sexo.blockSignals(False)
        self._poblar_filtro_pruebas_ranking()

    def _poblar_filtro_pruebas_ranking(self):
        """
        @brief Pobla el combo de pruebas del Ranking General según la categoría y sexo seleccionados.
        """
        if not self.torneo_seleccionado_id:
            return

        prueba_actual = self.combo_rank_prueba.currentData()
        categoria = self.combo_rank_categoria.currentText()
        sexo = self.combo_rank_sexo.currentData()

        self.combo_rank_prueba.blockSignals(True)
        self.combo_rank_prueba.clear()
        self.combo_rank_prueba.addItem("Todas las pruebas", None)

        if categoria and sexo:
            nombres = self.repo_prueba.obtener_nombres_pruebas_torneo(
                self.torneo_seleccionado_id, categoria=categoria, sexo=sexo
            )
            for nombre in nombres:
                self.combo_rank_prueba.addItem(nombre, nombre)

        if prueba_actual is not None:
            idx = self.combo_rank_prueba.findData(prueba_actual)
            if idx >= 0:
                self.combo_rank_prueba.setCurrentIndex(idx)
        self.combo_rank_prueba.blockSignals(False)

    def _al_cambiar_filtro_cat_sexo(self):
        """
        @brief Actualiza las pruebas disponibles al cambiar categoría o sexo y recalcula el ranking.
        """
        self._poblar_filtro_pruebas_ranking()
        self.cargar_ranking()

    def cargar_ranking(self):
        """
        @brief Calcula y renderiza la tabla del Ranking General para la categoría, sexo y prueba seleccionados.
        """
        if not self.torneo_seleccionado_id:
            return

        categoria = self.combo_rank_categoria.currentText()
        sexo = self.combo_rank_sexo.currentData()
        nombre_prueba = self.combo_rank_prueba.currentData()

        if not categoria or not sexo:
            self.tabla_ranking.setRowCount(0)
            self.lbl_modo_puntaje.setText("Sin pruebas definidas")
            return

        fechas, filas, config = self.ranking_calc.calcular_ranking_torneo(
            id_torneo=self.torneo_seleccionado_id,
            categoria=categoria,
            sexo=sexo,
            fecha_repo=self.repo_fecha,
            prueba_repo=self.repo_prueba,
            participacion_repo=self.repo_participacion,
            config_repo=self.repo_config,
            nombre_prueba=nombre_prueba,
        )

        origen = "Global" if self.repo_config.obtener_por_torneo(self.torneo_seleccionado_id).usar_global else "Torneo"
        if config.modo == "WA":
            self.lbl_modo_puntaje.setText(f"Modo: Tablas Húngaras WA ({origen})")
        else:
            tabla_pts = config.obtener_tabla_puntos()
            muestra = " - ".join(str(p) for p in tabla_pts[:5])
            if len(tabla_pts) > 5:
                muestra += "..."
            self.lbl_modo_puntaje.setText(f"Modo: Por Posición [{muestra}] ({origen})")

        headers = ["Pos", "Atleta", "Club"] + [f.nombre for f in fechas] + ["Total Puntos"]
        self.tabla_ranking.setColumnCount(len(headers))
        self.tabla_ranking.setHorizontalHeaderLabels(headers)

        header = self.tabla_ranking.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        for col in range(3, len(headers)):
            header.setSectionResizeMode(col, QHeaderView.ResizeToContents)

        self.tabla_ranking.setRowCount(0)
        for row, fila in enumerate(filas):
            self.tabla_ranking.insertRow(row)

            item_pos = QTableWidgetItem(f"{fila.posicion}.º")
            item_pos.setTextAlignment(Qt.AlignCenter)
            self.tabla_ranking.setItem(row, 0, item_pos)

            self.tabla_ranking.setItem(row, 1, QTableWidgetItem(f"{fila.apellido}, {fila.nombre}"))
            self.tabla_ranking.setItem(row, 2, QTableWidgetItem(fila.club or "---"))

            for idx_f, fecha in enumerate(fechas):
                pts_f = fila.puntos_por_fecha.get(fecha.id_fecha, 0)
                item_f = QTableWidgetItem(str(pts_f))
                item_f.setTextAlignment(Qt.AlignCenter)
                self.tabla_ranking.setItem(row, 3 + idx_f, item_f)

            item_total = QTableWidgetItem(str(fila.total_puntos))
            item_total.setTextAlignment(Qt.AlignCenter)
            font_bold = item_total.font()
            font_bold.setBold(True)
            item_total.setFont(font_bold)
            self.tabla_ranking.setItem(row, 3 + len(fechas), item_total)

    def exportar_excel(self):
        """
        @brief Exporta a Excel los resultados por fecha y la hoja de Ranking General del torneo.
        """
        if not self.torneo_seleccionado_id:
            return

        nombre_limpio = self.label_pruebas.text().replace("Torneo: ", "").strip()
        nombre_sugerido = f"Reporte_{nombre_limpio}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Guardar Reporte", nombre_sugerido, "Excel Files (*.xlsx)")

        if path:
            try:
                self.exporter.generar_reporte_torneo(self.torneo_seleccionado_id, path)
                QMessageBox.information(self, "Éxito", "Reporte generado correctamente.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo generar el Excel:\n{str(e)}")

    def abrir_editar_torneo(self, torneo):
        """
        @brief Abre el diálogo de edición de un torneo existente.
        @param torneo Objeto Torneo a modificar.
        """
        dialog = NuevoTorneoDialog(
            self.repo,
            self.repo_prueba,
            self.repo_atleta,
            self.repo_participacion,
            torneo=torneo,
            parent=self,
        )
        if dialog.exec() == QDialog.Accepted:
            try:
                self.repo.actualizar(dialog.torneo_creado)
                self.cargar_torneos()
                if self.torneo_seleccionado_id == torneo.id_torneo:
                    self.label_pruebas.setText(f"Torneo: {dialog.torneo_creado.nombre}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo guardar el torneo:\n{str(e)}")

    def confirmar_eliminacion_torneo(self, id_torneo):
        """
        @brief Confirma y elimina un torneo en cascada junto con sus fechas, pruebas y resultados.
        @param id_torneo ID del torneo a eliminar.
        """
        res = QMessageBox.warning(
            self,
            "Confirmar Eliminación",
            "¿Está seguro de que desea eliminar este torneo?\n\n"
            "¡ADVERTENCIA! Se eliminarán en cascada todas sus fechas, pruebas, inscripciones y resultados de forma permanente.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if res == QMessageBox.Yes:
            try:
                self.repo.eliminar(id_torneo)
                if self.torneo_seleccionado_id == id_torneo:
                    self.torneo_seleccionado_id = None
                    self.fecha_seleccionada_id = None
                    self.label_pruebas.setText("Seleccione un torneo para ver sus fechas y pruebas")
                    self.btn_reporte.setVisible(False)
                    self.btn_toggle_puntajes.setChecked(False)
                    self.btn_toggle_puntajes.setVisible(False)
                    self.tabs_torneo.setVisible(False)
                self.cargar_torneos()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo eliminar el torneo:\n{str(e)}")
