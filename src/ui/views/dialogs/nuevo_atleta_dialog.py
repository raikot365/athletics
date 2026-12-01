## @file nuevo_atleta_dialog.py
#  @brief Formulario emergente para registrar o editar un atleta con soporte de países de Sudamérica y provincias argentinas.

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)
from models.atleta import Atleta


## Listado de países de Sudamérica disponibles para la procedencia del atleta.
PAISES_SUDAMERICA = [
    "Argentina",
    "Bolivia",
    "Brasil",
    "Chile",
    "Colombia",
    "Ecuador",
    "Guyana",
    "Paraguay",
    "Perú",
    "Surinam",
    "Uruguay",
    "Venezuela",
]

## Listado completo de provincias argentinas (incluyendo CABA).
PROVINCIAS_ARGENTINA = [
    "Buenos Aires",
    "Catamarca",
    "Chaco",
    "Chubut",
    "Ciudad Autónoma de Buenos Aires",
    "Córdoba",
    "Corrientes",
    "Entre Ríos",
    "Formosa",
    "Jujuy",
    "La Pampa",
    "La Rioja",
    "Mendoza",
    "Misiones",
    "Neuquén",
    "Río Negro",
    "Salta",
    "San Juan",
    "San Luis",
    "Santa Cruz",
    "Santa Fe",
    "Santiago del Estero",
    "Tierra del Fuego",
    "Tucumán",
]


class NuevoAtletaDialog(QDialog):
    """
    @brief Ventana emergente para el alta y edición de atletas.

    Permite seleccionar países de Sudamérica, provincias de Argentina (o dejarla vacía
    si es de otro país o no se especifica) y localidad opcional de Misiones.
    """

    def __init__(self, localidad_repo, atleta=None, parent=None):
        """
        @brief Constructor del diálogo de atleta.
        @param localidad_repo Repositorio de localidades.
        @param atleta Objeto Atleta existente en modo edición, o None para alta.
        @param parent Widget padre opcional.
        """
        super().__init__(parent)
        self.localidad_repo = localidad_repo
        self.atleta = atleta
        self.atleta_creado = None

        if self.atleta:
            self.setWindowTitle("Editar Atleta")
        else:
            self.setWindowTitle("Registrar Nuevo Atleta")
        self.setFixedWidth(420)
        self._setup_ui()

    def _setup_ui(self):
        """
        @brief Construye los campos del formulario y conecta la lógica dependiente País -> Provincia -> Localidad.
        """
        layout = QVBoxLayout(self)

        # Campos de texto simples
        self.input_dni = self._add_field(layout, '<html><font color="red">*</font> DNI / Documento:</html>')
        self.input_apellido = self._add_field(layout, '<html><font color="red">*</font> Apellido:</html>')
        self.input_nombre = self._add_field(layout, "Nombre:")

        # Fecha de Nacimiento
        layout.addWidget(QLabel("Fecha de Nacimiento:"))
        self.input_fecha = QDateEdit()
        self.input_fecha.setCalendarPopup(True)
        self.input_fecha.setMaximumDate(QDate.currentDate())
        layout.addWidget(self.input_fecha)

        # Género (Selector)
        layout.addWidget(QLabel("Género:"))
        self.combo_genero = QComboBox()
        self.combo_genero.addItem("Masculino", "M")
        self.combo_genero.addItem("Femenino", "F")
        layout.addWidget(self.combo_genero)

        # País (Sudamérica)
        layout.addWidget(QLabel("País:"))
        self.combo_pais = QComboBox()
        for pais in PAISES_SUDAMERICA:
            self.combo_pais.addItem(pais, pais)
        self.combo_pais.currentIndexChanged.connect(self._al_cambiar_pais)
        layout.addWidget(self.combo_pais)

        # Provincia (Argentina u opcional vacía)
        layout.addWidget(QLabel("Provincia:"))
        self.combo_provincia = QComboBox()
        self.combo_provincia.addItem("(Sin especificar)", "")
        for prov in PROVINCIAS_ARGENTINA:
            self.combo_provincia.addItem(prov, prov)
        idx_misiones = self.combo_provincia.findData("Misiones")
        if idx_misiones >= 0:
            self.combo_provincia.setCurrentIndex(idx_misiones)
        self.combo_provincia.currentIndexChanged.connect(self._al_cambiar_provincia)
        layout.addWidget(self.combo_provincia)

        # Localidad (Misiones u opcional vacía)
        layout.addWidget(QLabel("Localidad (Misiones):"))
        self.combo_localidad = QComboBox()
        self.combo_localidad.addItem("(Sin especificar)", None)
        localidades = self.localidad_repo.obtener_todas()
        for loc in localidades:
            self.combo_localidad.addItem(loc.nombre, loc.id_localidad)
        layout.addWidget(self.combo_localidad)

        self.input_club = self._add_field(layout, "Club / Institución:")

        # Botones
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Guardar Atleta")
        btn_save.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold;")
        btn_save.setDefault(True)
        btn_save.clicked.connect(self.validar_y_guardar)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)

        btn_layout.addWidget(btn_cancel)
        btn_layout.addWidget(btn_save)
        layout.addLayout(btn_layout)

        # Si estamos editando, rellenamos los datos
        if self.atleta:
            self.input_dni.setText(self.atleta.dni)
            self.input_apellido.setText(self.atleta.apellido)
            self.input_nombre.setText(self.atleta.nombre)

            if self.atleta.fecha_nacimiento:
                qdate = QDate.fromString(self.atleta.fecha_nacimiento, "yyyy-MM-dd")
                if qdate.isValid():
                    self.input_fecha.setDate(qdate)

            idx_g = self.combo_genero.findData(self.atleta.genero)
            if idx_g >= 0:
                self.combo_genero.setCurrentIndex(idx_g)

            pais_atleta = getattr(self.atleta, "pais", "Argentina") or "Argentina"
            idx_pais = self.combo_pais.findData(pais_atleta)
            if idx_pais < 0:
                self.combo_pais.addItem(pais_atleta, pais_atleta)
                idx_pais = self.combo_pais.findData(pais_atleta)
            self.combo_pais.blockSignals(True)
            self.combo_pais.setCurrentIndex(idx_pais)
            self.combo_pais.blockSignals(False)

            self._al_cambiar_pais()

            prov_atleta = self.atleta.provincia or ""
            if pais_atleta == "Argentina":
                idx_prov = self.combo_provincia.findData(prov_atleta)
                if idx_prov < 0 and prov_atleta:
                    self.combo_provincia.addItem(prov_atleta, prov_atleta)
                    idx_prov = self.combo_provincia.findData(prov_atleta)
                if idx_prov >= 0:
                    self.combo_provincia.setCurrentIndex(idx_prov)
                self._al_cambiar_provincia()

            if self.atleta.id_localidad is not None and self.combo_localidad.isEnabled():
                idx_loc = self.combo_localidad.findData(self.atleta.id_localidad)
                if idx_loc >= 0:
                    self.combo_localidad.setCurrentIndex(idx_loc)
            else:
                self.combo_localidad.setCurrentIndex(0)

            self.input_club.setText(self.atleta.club or "")
            btn_save.setText("Guardar Cambios")
        else:
            self._al_cambiar_pais()

    def _al_cambiar_pais(self):
        """
        @brief Habilita provincia solo para Argentina; para otros países limpia y deshabilita provincia y localidad.
        """
        es_argentina = (self.combo_pais.currentData() == "Argentina")
        self.combo_provincia.setEnabled(es_argentina)
        if not es_argentina:
            self.combo_provincia.blockSignals(True)
            self.combo_provincia.setCurrentIndex(0)  # (Sin especificar) -> ""
            self.combo_provincia.blockSignals(False)
            self.combo_localidad.setCurrentIndex(0)  # (Sin especificar) -> None
            self.combo_localidad.setEnabled(False)
        else:
            self._al_cambiar_provincia()

    def _al_cambiar_provincia(self):
        """
        @brief Habilita el selector de localidades de Misiones solo cuando la provincia seleccionada es Misiones.
        """
        es_misiones = (
            self.combo_pais.currentData() == "Argentina"
            and self.combo_provincia.currentData() == "Misiones"
        )
        self.combo_localidad.setEnabled(es_misiones)
        if not es_misiones:
            self.combo_localidad.setCurrentIndex(0)  # (Sin especificar) -> None

    def _add_field(self, layout, label_text):
        """
        @brief Helper para agregar una etiqueta y un campo de texto al layout.
        @param layout Layout destino.
        @param label_text Texto de la etiqueta.
        @return QLineEdit creado.
        """
        layout.addWidget(QLabel(label_text))
        field = QLineEdit()
        layout.addWidget(field)
        return field

    def validar_y_guardar(self):
        """
        @brief Valida los campos obligatorios y construye el objeto Atleta resultante.
        """
        if not self.input_dni.text().strip() or not self.input_apellido.text().strip():
            QMessageBox.warning(self, "Error", "DNI y Apellido son obligatorios.")
            return

        id_atleta = self.atleta.id_atleta if self.atleta else None
        pais = self.combo_pais.currentData() or "Argentina"
        provincia = self.combo_provincia.currentData() if self.combo_provincia.isEnabled() else ""
        id_localidad = self.combo_localidad.currentData() if self.combo_localidad.isEnabled() else None

        self.atleta_creado = Atleta(
            id_atleta=id_atleta,
            dni=self.input_dni.text().strip(),
            apellido=self.input_apellido.text().strip(),
            nombre=self.input_nombre.text().strip(),
            fecha_nacimiento=self.input_fecha.date().toString("yyyy-MM-dd"),
            genero=self.combo_genero.currentData(),
            id_localidad=id_localidad,
            provincia=provincia or "",
            club=self.input_club.text().strip(),
            pais=pais,
        )
        self.accept()
