## @file nueva_fecha_dialog.py
#  @brief Formulario emergente para crear o editar una fecha (jornada) de un torneo.

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)
from models.fecha_torneo import FechaTorneo


class NuevaFechaDialog(QDialog):
    """
    @brief Ventana emergente para capturar o editar los datos de una fecha de torneo.

    Al crear una nueva fecha cuando ya existe una fecha previa en el torneo, ofrece
    dos opciones para acelerar la carga:
    - Crear las mismas pruebas que en la fecha anterior.
    - Inscribir a los mismos atletas (dependiente de la primera opción).
    """

    def __init__(
        self,
        id_torneo: int,
        numero_sugerido: int = 1,
        fecha_torneo: FechaTorneo = None,
        tiene_fecha_anterior: bool = False,
        parent=None,
    ):
        """
        @brief Constructor del diálogo de fecha de torneo.
        @param id_torneo ID del torneo al que pertenece la fecha.
        @param numero_sugerido Número correlativo sugerido al crear una nueva fecha.
        @param fecha_torneo Objeto FechaTorneo existente si se está editando, o None para creación.
        @param tiene_fecha_anterior True si el torneo ya posee al menos una fecha previa para clonar.
        @param parent Widget padre opcional.
        """
        super().__init__(parent)
        self.id_torneo = id_torneo
        self.numero_sugerido = numero_sugerido
        self.fecha_torneo = fecha_torneo
        self.tiene_fecha_anterior = tiene_fecha_anterior and (fecha_torneo is None)
        self.fecha_creada = None
        self.copiar_pruebas = False
        self.copiar_atletas = False

        self.setWindowTitle("Editar Fecha del Torneo" if self.fecha_torneo else "Nueva Fecha del Torneo")
        self.setFixedSize(380, 320 if self.tiene_fecha_anterior else 260)
        self._setup_ui()

    def _setup_ui(self) -> None:
        """
        @brief Construye los controles del formulario de fecha y las opciones de clonación.
        """
        layout = QVBoxLayout(self)

        # Número de Fecha
        layout.addWidget(QLabel("Número de Fecha:"))
        self.input_numero = QSpinBox()
        self.input_numero.setRange(1, 100)
        self.input_numero.setValue(self.numero_sugerido)
        self.input_numero.valueChanged.connect(self._actualizar_nombre_sugerido)
        layout.addWidget(self.input_numero)

        # Nombre de la Fecha
        layout.addWidget(QLabel('<html><font color="red">*</font> Nombre de la Fecha:</html>'))
        self.input_nombre = QLineEdit()
        self.input_nombre.setText(f"Fecha {self.numero_sugerido}")
        self.input_nombre.setPlaceholderText("Ej: Fecha 1, Jornada de Velocidad...")
        layout.addWidget(self.input_nombre)

        # Día calendario
        layout.addWidget(QLabel("Día de realización:"))
        self.input_fecha = QDateEdit()
        self.input_fecha.setCalendarPopup(True)
        self.input_fecha.setDate(QDate.currentDate())
        layout.addWidget(self.input_fecha)

        # Opciones de clonación desde la fecha anterior (solo en alta)
        self.chk_copiar_pruebas = QCheckBox("Crear las mismas pruebas que en la fecha anterior")
        self.chk_copiar_atletas = QCheckBox("Inscribir a los mismos atletas")
        self.chk_copiar_atletas.setEnabled(False)
        self.chk_copiar_pruebas.toggled.connect(self._al_cambiar_copiar_pruebas)

        if self.tiene_fecha_anterior:
            layout.addSpacing(8)
            layout.addWidget(self.chk_copiar_pruebas)
            layout.addWidget(self.chk_copiar_atletas)
        else:
            self.chk_copiar_pruebas.setVisible(False)
            self.chk_copiar_atletas.setVisible(False)

        layout.addStretch()

        # Botones
        btn_layout = QHBoxLayout()
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_guardar = QPushButton("Guardar")
        self.btn_guardar.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold;")
        self.btn_guardar.setDefault(True)

        btn_layout.addWidget(self.btn_cancelar)
        btn_layout.addWidget(self.btn_guardar)
        layout.addLayout(btn_layout)

        self.btn_cancelar.clicked.connect(self.reject)
        self.btn_guardar.clicked.connect(self.validar_y_guardar)

        # Precarga en modo edición
        if self.fecha_torneo:
            self.input_numero.blockSignals(True)
            self.input_numero.setValue(self.fecha_torneo.numero_fecha)
            self.input_numero.blockSignals(False)
            self.input_nombre.setText(self.fecha_torneo.nombre)
            if self.fecha_torneo.fecha:
                qdate = QDate.fromString(self.fecha_torneo.fecha, "yyyy-MM-dd")
                if qdate.isValid():
                    self.input_fecha.setDate(qdate)
            self.btn_guardar.setText("Guardar Cambios")

    def _al_cambiar_copiar_pruebas(self, checked: bool) -> None:
        """
        @brief Habilita o deshabilita el checkbox de atletas según si se copian las pruebas.
        @param checked True si el usuario eligió copiar las pruebas de la fecha anterior.
        """
        self.chk_copiar_atletas.setEnabled(checked)
        if not checked:
            self.chk_copiar_atletas.setChecked(False)

    def _actualizar_nombre_sugerido(self, numero: int) -> None:
        """
        @brief Actualiza automáticamente el nombre si aún mantiene el formato por defecto 'Fecha N'.
        @param numero Nuevo número seleccionado en el SpinBox.
        """
        if self.fecha_torneo is None:
            actual = self.input_nombre.text().strip()
            if not actual or actual.startswith("Fecha "):
                self.input_nombre.setText(f"Fecha {numero}")

    def validar_y_guardar(self) -> None:
        """
        @brief Valida los datos ingresados y construye el objeto FechaTorneo y las banderas de clonación.
        """
        nombre = self.input_nombre.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Error de Validación", "El nombre de la fecha es obligatorio.")
            return

        fecha_str = self.input_fecha.date().toString("yyyy-MM-dd")
        id_fecha = self.fecha_torneo.id_fecha if self.fecha_torneo else None

        self.fecha_creada = FechaTorneo(
            id_fecha=id_fecha,
            id_torneo=self.id_torneo,
            numero_fecha=self.input_numero.value(),
            nombre=nombre,
            fecha=fecha_str,
        )
        self.copiar_pruebas = self.tiene_fecha_anterior and self.chk_copiar_pruebas.isChecked()
        self.copiar_atletas = self.copiar_pruebas and self.chk_copiar_atletas.isChecked()
        self.accept()
