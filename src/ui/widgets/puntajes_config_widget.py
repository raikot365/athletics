## @file puntajes_config_widget.py
#  @brief Widget reutilizable para configurar el sistema de puntajes (global o por torneo).

from typing import List, Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.logic import WAScoringCalculator, generar_escala_puntajes
from models.config_puntaje import ConfigPuntaje


class PuntajesConfigWidget(QWidget):
    """
    @brief Widget de configuración de puntajes utilizable en modo global o por torneo.

    Permite elegir entre puntuación por posición (configurable con tope de puestos,
    puntaje inicial, decremento y edición manual por puesto) o Tablas Húngaras de
    World Athletics (incluyendo una calculadora interactiva de prueba).
    """

    ## Señal emitida cada vez que se guarda una configuración de puntajes.
    configuracion_guardada = Signal()

    def __init__(self, config_repo, id_torneo: Optional[int] = None, parent=None):
        """
        @brief Constructor del widget de configuración de puntajes.
        @param config_repo Instancia de ConfigPuntajeRepository.
        @param id_torneo ID del torneo si se usa en modo torneo, o None para configuración global.
        @param parent Widget padre opcional.
        """
        super().__init__(parent)
        self.config_repo = config_repo
        self.id_torneo = id_torneo
        self.wa_calc = WAScoringCalculator()
        self._cargando = False

        self._setup_ui()
        self.cargar_configuracion()

    def _setup_ui(self) -> None:
        """
        @brief Construye los controles gráficos del formulario de configuración.
        """
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Contenedor editable
        self.panel_editable = QWidget()
        panel_layout = QVBoxLayout(self.panel_editable)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(12)

        # --- Selección de Modo ---
        grupo_modo = QGroupBox("Sistema de Puntuación")
        modo_layout = QHBoxLayout(grupo_modo)
        self.radio_posicion = QRadioButton("Por Posición (escala configurable)")
        self.radio_wa = QRadioButton("Tablas Húngaras (World Athletics - Pista)")
        self.radio_posicion.toggled.connect(self._actualizar_visibilidad_paneles)
        modo_layout.addWidget(self.radio_posicion)
        modo_layout.addSpacing(20)
        modo_layout.addWidget(self.radio_wa)
        modo_layout.addStretch()
        panel_layout.addWidget(grupo_modo)

        # --- Panel Modo Por Posición ---
        self.grupo_posicion = QGroupBox("Configuración por Posición")
        pos_layout = QVBoxLayout(self.grupo_posicion)

        grid = QGridLayout()
        grid.addWidget(QLabel("Suman puntos hasta el puesto:"), 0, 0)
        self.spin_hasta = QSpinBox()
        self.spin_hasta.setRange(1, 100)
        self.spin_hasta.setValue(10)
        grid.addWidget(self.spin_hasta, 0, 1)

        grid.addWidget(QLabel("Puntos del 1.º puesto:"), 0, 2)
        self.spin_primero = QSpinBox()
        self.spin_primero.setRange(1, 1000)
        self.spin_primero.setValue(10)
        grid.addWidget(self.spin_primero, 0, 3)

        grid.addWidget(QLabel("Decremento por puesto:"), 0, 4)
        self.spin_decremento = QSpinBox()
        self.spin_decremento.setRange(0, 500)
        self.spin_decremento.setValue(1)
        grid.addWidget(self.spin_decremento, 0, 5)

        self.btn_generar_escala = QPushButton("Generar Escala")
        self.btn_generar_escala.setStyleSheet(
            "background-color: #3498db; color: white; font-weight: bold; padding: 5px 12px; border-radius: 4px;"
        )
        self.btn_generar_escala.clicked.connect(self._regenerar_tabla_desde_parametros)
        grid.addWidget(self.btn_generar_escala, 0, 6)

        pos_layout.addLayout(grid)

        nota_tabla = QLabel(
            "Podés generar una escala automática (ej. 10, 9, 8... o 10, 7, 4...) o editar directamente los puntos de cualquier puesto:"
        )
        nota_tabla.setStyleSheet("color: #555; font-size: 12px;")
        pos_layout.addWidget(nota_tabla)

        self.tabla_escala = QTableWidget(0, 2)
        self.tabla_escala.setHorizontalHeaderLabels(["Posición", "Puntos"])
        self.tabla_escala.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tabla_escala.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabla_escala.setMinimumHeight(180)
        self.tabla_escala.setMaximumHeight(260)
        pos_layout.addWidget(self.tabla_escala)

        panel_layout.addWidget(self.grupo_posicion)

        # --- Panel Modo World Athletics (Tablas Húngaras) ---
        self.grupo_wa = QGroupBox("Tablas Húngaras (World Athletics 2025 - Pruebas de Pista)")
        wa_layout = QVBoxLayout(self.grupo_wa)

        desc_wa = QLabel(
            "Convierte las marcas de pista de cada Final en puntos unificados World Athletics.\n"
            "Asegurate de asignar la 'Disciplina WA' al crear o editar cada prueba del torneo."
        )
        desc_wa.setWordWrap(True)
        desc_wa.setStyleSheet("color: #34495e;")
        wa_layout.addWidget(desc_wa)

        # Calculadora interactiva WA
        calc_frame = QFrame()
        calc_frame.setFrameShape(QFrame.StyledPanel)
        calc_frame.setStyleSheet("background-color: #f8f9fa; border: 1px solid #dcdde1; border-radius: 4px;")
        calc_layout = QHBoxLayout(calc_frame)

        calc_layout.addWidget(QLabel("<b>Calculadora WA:</b>"))

        self.combo_wa_sexo = QComboBox()
        self.combo_wa_sexo.addItem("Masculino", "M")
        self.combo_wa_sexo.addItem("Femenino", "F")
        self.combo_wa_sexo.currentIndexChanged.connect(self._poblar_disciplinas_calculadora)
        calc_layout.addWidget(self.combo_wa_sexo)

        self.combo_wa_disciplina = QComboBox()
        self.combo_wa_disciplina.currentIndexChanged.connect(self._calcular_prueba_wa)
        calc_layout.addWidget(self.combo_wa_disciplina)

        calc_layout.addWidget(QLabel("Tiempo (MM:SS.CC):"))
        self.input_wa_tiempo = QLineEdit("00:11.00")
        self.input_wa_tiempo.setFixedWidth(90)
        self.input_wa_tiempo.textChanged.connect(self._calcular_prueba_wa)
        calc_layout.addWidget(self.input_wa_tiempo)

        self.lbl_wa_resultado = QLabel("= 0 pts")
        self.lbl_wa_resultado.setStyleSheet("font-weight: bold; font-size: 14px; color: #16a085;")
        calc_layout.addWidget(self.lbl_wa_resultado)
        calc_layout.addStretch()

        wa_layout.addWidget(calc_frame)
        panel_layout.addWidget(self.grupo_wa)

        layout.addWidget(self.panel_editable)

        # --- Botón Guardar ---
        footer_layout = QHBoxLayout()
        footer_layout.addStretch()
        self.btn_guardar = QPushButton("💾 Guardar Configuración")
        self.btn_guardar.setStyleSheet(
            "background-color: #27ae60; color: white; font-weight: bold; padding: 8px 18px; border-radius: 4px;"
        )
        self.btn_guardar.clicked.connect(self.guardar_configuracion)
        footer_layout.addWidget(self.btn_guardar)
        layout.addLayout(footer_layout)
        layout.addStretch()

        self._poblar_disciplinas_calculadora()

    def establecer_torneo(self, id_torneo: Optional[int]) -> None:
        """
        @brief Cambia el torneo asociado al widget y recarga su configuración desde la BD.
        @param id_torneo Nuevo ID de torneo (o None para modo global).
        """
        self.id_torneo = id_torneo
        self.cargar_configuracion()

    def cargar_configuracion(self) -> None:
        """
        @brief Carga la configuración vigente (global o personalizada del torneo) en los controles del formulario.
        """
        self._cargando = True
        try:
            self.panel_editable.setEnabled(True)
            if self.id_torneo is None:
                cfg = self.config_repo.obtener_global()
            else:
                cfg = self.config_repo.obtener_por_torneo(self.id_torneo)
            self._aplicar_modelo_a_ui(cfg)
        finally:
            self._cargando = False

    def _aplicar_modelo_a_ui(self, cfg: ConfigPuntaje) -> None:
        """
        @brief Refleja los atributos de un ConfigPuntaje en los widgets de entrada.
        @param cfg Objeto ConfigPuntaje a mostrar.
        """
        if cfg.modo == "WA":
            self.radio_wa.setChecked(True)
        else:
            self.radio_posicion.setChecked(True)

        self.spin_hasta.setValue(max(1, cfg.hasta_posicion))
        self.spin_primero.setValue(max(1, cfg.puntos_primero))
        self.spin_decremento.setValue(max(0, cfg.decremento))

        tabla = cfg.obtener_tabla_puntos()
        self._cargar_tabla_escala(tabla)
        self._actualizar_visibilidad_paneles()

    def _actualizar_visibilidad_paneles(self) -> None:
        """
        @brief Muestra el panel correspondiente al modo de puntuación seleccionado.
        """
        es_wa = self.radio_wa.isChecked()
        self.grupo_posicion.setVisible(not es_wa)
        self.grupo_wa.setVisible(es_wa)

    def _regenerar_tabla_desde_parametros(self) -> None:
        """
        @brief Regenera la tabla editable de puntos a partir de los valores de los SpinBox.
        """
        escala = generar_escala_puntajes(
            self.spin_hasta.value(),
            self.spin_primero.value(),
            self.spin_decremento.value(),
        )
        self._cargar_tabla_escala(escala)

    def _cargar_tabla_escala(self, puntos: List[int]) -> None:
        """
        @brief Rellena la tabla de posiciones y puntajes.
        @param puntos Lista de enteros con los puntos de cada posición (1.º en índice 0).
        """
        self.tabla_escala.setRowCount(0)
        for idx, pts in enumerate(puntos, start=1):
            row = idx - 1
            self.tabla_escala.insertRow(row)

            item_pos = QTableWidgetItem(f"{idx}.º")
            item_pos.setFlags(item_pos.flags() & ~Qt.ItemIsEditable)
            item_pos.setTextAlignment(Qt.AlignCenter)
            self.tabla_escala.setItem(row, 0, item_pos)

            item_pts = QTableWidgetItem(str(pts))
            item_pts.setTextAlignment(Qt.AlignCenter)
            self.tabla_escala.setItem(row, 1, item_pts)

    def _leer_tabla_escala(self) -> List[int]:
        """
        @brief Extrae la lista de puntajes enteros desde la tabla editable.
        @return Lista de enteros no negativos correspondientes a cada puesto.
        """
        puntos = []
        for row in range(self.tabla_escala.rowCount()):
            item = self.tabla_escala.item(row, 1)
            texto = item.text().strip() if item else "0"
            try:
                val = max(0, int(texto))
            except ValueError:
                val = 0
            puntos.append(val)
        return puntos

    def _poblar_disciplinas_calculadora(self) -> None:
        """
        @brief Actualiza el desplegable de disciplinas WA según el sexo elegido en la calculadora.
        """
        sexo = self.combo_wa_sexo.currentData() or "M"
        self.combo_wa_disciplina.blockSignals(True)
        self.combo_wa_disciplina.clear()
        for clave, etiqueta in self.wa_calc.obtener_disciplinas_pista(sexo):
            self.combo_wa_disciplina.addItem(etiqueta, clave)
        idx_100 = self.combo_wa_disciplina.findData("100m")
        if idx_100 >= 0:
            self.combo_wa_disciplina.setCurrentIndex(idx_100)
        self.combo_wa_disciplina.blockSignals(False)
        self._calcular_prueba_wa()

    def _calcular_prueba_wa(self) -> None:
        """
        @brief Calcula y muestra el puntaje WA en vivo dentro de la calculadora de prueba.
        """
        disciplina = self.combo_wa_disciplina.currentData()
        sexo = self.combo_wa_sexo.currentData() or "M"
        tiempo = self.input_wa_tiempo.text().strip()
        pts = self.wa_calc.calcular_puntos(disciplina, sexo, tiempo)
        self.lbl_wa_resultado.setText(f"= {pts} pts")

    def guardar_configuracion(self) -> None:
        """
        @brief Valida y persiste la configuración de puntajes en la base de datos.
        """
        modo = "WA" if self.radio_wa.isChecked() else "POSICION"
        puntos_tabla = self._leer_tabla_escala()
        if not puntos_tabla:
            puntos_tabla = generar_escala_puntajes(
                self.spin_hasta.value(),
                self.spin_primero.value(),
                self.spin_decremento.value(),
            )

        cfg = ConfigPuntaje(
            id_torneo=self.id_torneo,
            usar_global=False,
            modo=modo,
            hasta_posicion=len(puntos_tabla),
            puntos_primero=self.spin_primero.value(),
            decremento=self.spin_decremento.value(),
        )
        cfg.establecer_tabla_puntos(puntos_tabla)

        try:
            if self.id_torneo is None:
                self.config_repo.guardar_global(cfg)
            else:
                self.config_repo.guardar_por_torneo(cfg)
            self.configuracion_guardada.emit()
            QMessageBox.information(self, "Puntajes", "Configuración de puntajes guardada correctamente.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo guardar la configuración:\n{str(e)}")
