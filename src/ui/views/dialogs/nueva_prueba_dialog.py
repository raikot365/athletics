## @file nueva_prueba_dialog.py
#  @brief Formulario emergente para registrar o editar una prueba deportiva.

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)
from core.logic import WAScoringCalculator
from models.prueba import Prueba


class NuevaPruebaDialog(QDialog):
    """
    @brief Ventana para capturar los datos de una nueva prueba vinculada a un torneo y una fecha.
    """

    def __init__(self, id_torneo, prueba=None, id_fecha=None, parent=None):
        """
        @brief Constructor del diálogo de prueba.
        @param id_torneo ID del torneo al que pertenece la prueba.
        @param prueba Objeto Prueba existente si se está editando, o None para creación.
        @param id_fecha ID de la fecha del torneo a la que se asignará la prueba.
        @param parent Widget padre opcional.
        """
        super().__init__(parent)
        self.id_torneo = id_torneo
        self.prueba = prueba
        self.id_fecha = prueba.id_fecha if prueba and prueba.id_fecha is not None else id_fecha
        self.prueba_creada = None
        self.wa_calc = WAScoringCalculator()
        self._usuario_eligio_wa = False

        if self.prueba:
            self.setWindowTitle("Editar Prueba")
        else:
            self.setWindowTitle("Crear Nueva Prueba")
        self.setFixedSize(380, 310)
        self._setup_ui()

    def _setup_ui(self):
        """
        @brief Inicializa los campos del formulario, incluyendo el selector de disciplina WA.
        """
        layout = QVBoxLayout(self)

        # --- Nombre de la Prueba ---
        layout.addWidget(QLabel('<html><font color="red">*</font> Nombre de la Prueba:</html>'))
        self.input_nombre = QLineEdit()
        self.input_nombre.setPlaceholderText("Ej: 100m Llanos, 400m con Vallas...")
        self.input_nombre.textChanged.connect(self._sugerir_disciplina_wa)
        layout.addWidget(self.input_nombre)

        # --- Categoría ---
        layout.addWidget(QLabel("Categoría:"))
        self.combo_categoria = QComboBox()
        self.combo_categoria.addItems(["U12", "U14", "U16", "U18", "U20", "U23", "Mayores", "Master"])
        self.combo_categoria.setEditable(True)
        layout.addWidget(self.combo_categoria)

        # --- Sexo ---
        layout.addWidget(QLabel("Sexo / Género de la Prueba:"))
        self.combo_sexo = QComboBox()
        self.combo_sexo.addItem("Masculino", "M")
        self.combo_sexo.addItem("Femenino", "F")
        self.combo_sexo.currentIndexChanged.connect(self._poblar_disciplinas_wa)
        layout.addWidget(self.combo_sexo)

        # --- Disciplina WA (Opcional, para Tablas Húngaras) ---
        layout.addWidget(QLabel("Disciplina World Athletics (para Tablas Húngaras):"))
        self.combo_disciplina_wa = QComboBox()
        self.combo_disciplina_wa.activated.connect(self._marcar_seleccion_manual_wa)
        layout.addWidget(self.combo_disciplina_wa)

        layout.addStretch()

        # --- Botones Guardar / Cancelar ---
        btn_layout = QHBoxLayout()
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_guardar = QPushButton("Guardar")
        self.btn_guardar.setStyleSheet("background-color: #e67e22; color: white; font-weight: bold;")
        self.btn_guardar.setDefault(True)

        btn_layout.addWidget(self.btn_cancelar)
        btn_layout.addWidget(self.btn_guardar)
        layout.addLayout(btn_layout)

        # Conexiones
        self.btn_cancelar.clicked.connect(self.reject)
        self.btn_guardar.clicked.connect(self.validar_y_guardar)

        # Poblar disciplinas iniciales
        self._poblar_disciplinas_wa()

        # Si estamos editando, rellenamos los datos
        if self.prueba:
            self.input_nombre.blockSignals(True)
            self.input_nombre.setText(self.prueba.nombre)
            self.input_nombre.blockSignals(False)

            idx_cat = self.combo_categoria.findText(self.prueba.categoria)
            if idx_cat >= 0:
                self.combo_categoria.setCurrentIndex(idx_cat)
            else:
                self.combo_categoria.setEditText(self.prueba.categoria)

            idx_sex = self.combo_sexo.findData(self.prueba.sexo)
            if idx_sex >= 0:
                self.combo_sexo.setCurrentIndex(idx_sex)

            self._poblar_disciplinas_wa()
            if self.prueba.disciplina_wa:
                idx_wa = self.combo_disciplina_wa.findData(self.prueba.disciplina_wa)
                if idx_wa >= 0:
                    self.combo_disciplina_wa.setCurrentIndex(idx_wa)
                    self._usuario_eligio_wa = True

            self.btn_guardar.setText("Guardar Cambios")

    def _poblar_disciplinas_wa(self):
        """
        @brief Rellena el combo de disciplinas WA compatibles con el sexo seleccionado.
        """
        valor_actual = self.combo_disciplina_wa.currentData()
        sexo = self.combo_sexo.currentData() or "M"

        self.combo_disciplina_wa.blockSignals(True)
        self.combo_disciplina_wa.clear()
        self.combo_disciplina_wa.addItem("(Ninguna / No aplica)", None)
        for clave, etiqueta in self.wa_calc.obtener_disciplinas_pista(sexo):
            self.combo_disciplina_wa.addItem(etiqueta, clave)

        if valor_actual:
            idx = self.combo_disciplina_wa.findData(valor_actual)
            if idx >= 0:
                self.combo_disciplina_wa.setCurrentIndex(idx)
        self.combo_disciplina_wa.blockSignals(False)

        if not self._usuario_eligio_wa:
            self._sugerir_disciplina_wa(self.input_nombre.text())

    def _marcar_seleccion_manual_wa(self):
        """
        @brief Marca que el usuario seleccionó manualmente una disciplina WA para no sobreescribirla.
        """
        self._usuario_eligio_wa = True

    def _sugerir_disciplina_wa(self, texto: str):
        """
        @brief Preselecciona automáticamente la disciplina WA que coincida con el nombre escrito.
        @param texto Nombre actual ingresado para la prueba.
        """
        if self._usuario_eligio_wa:
            return
        sexo = self.combo_sexo.currentData() or "M"
        sugerida = self.wa_calc.sugerir_disciplina_wa(texto, sexo)
        if sugerida:
            idx = self.combo_disciplina_wa.findData(sugerida)
            if idx >= 0:
                self.combo_disciplina_wa.setCurrentIndex(idx)

    def validar_y_guardar(self):
        """
        @brief Valida el formulario y construye el objeto Prueba resultante.
        """
        nombre = self.input_nombre.text().strip()

        if not nombre:
            QMessageBox.warning(self, "Error", "Debe ingresar el nombre de la prueba.")
            return

        categoria = self.combo_categoria.currentText().strip()
        sexo = self.combo_sexo.currentData()
        disciplina_wa = self.combo_disciplina_wa.currentData()

        id_prueba = self.prueba.id_prueba if self.prueba else None

        self.prueba_creada = Prueba(
            id_prueba=id_prueba,
            nombre=nombre,
            categoria=categoria,
            sexo=sexo,
            id_torneo=self.id_torneo,
            id_fecha=self.id_fecha,
            disciplina_wa=disciplina_wa,
        )

        self.accept()
