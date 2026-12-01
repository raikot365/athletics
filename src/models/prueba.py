## @file prueba.py
#  @brief Representa una disciplina dentro de una fecha de un torneo.

from dataclasses import dataclass
from typing import Optional


@dataclass
class Prueba:
    """
    @brief Representa una prueba específica (ej: 100m llanos, 400m con vallas).
    """
    id_prueba: Optional[int] = None     ##< Identificador único de la prueba.
    nombre: str = ""                    ##< Nombre visible de la prueba (ej: '100m Llanos').
    categoria: str = ""                 ##< Categoría etaria (ej: 'U18', 'U20', 'Mayores').
    sexo: str = "X"                     ##< Género de la prueba ('M', 'F' o 'X').
    id_torneo: Optional[int] = None     ##< ID del torneo al que pertenece la prueba.
    id_fecha: Optional[int] = None      ##< ID de la fecha (jornada) del torneo en la que se disputa.
    disciplina_wa: Optional[str] = None ##< Clave de disciplina World Athletics (ej: '100m', '400m') para Tablas Húngaras.
