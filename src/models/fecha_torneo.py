## @file fecha_torneo.py
#  @brief Representa una fecha (jornada) perteneciente a un torneo de atletismo.

from dataclasses import dataclass
from typing import Optional


@dataclass
class FechaTorneo:
    """
    @brief Modelo de datos que representa una fecha o jornada dentro de un torneo.

    Un torneo puede tener una o múltiples fechas (días distintos) en las cuales
    se disputan distintas pruebas cuyos resultados suman al ranking general.
    """
    id_fecha: Optional[int] = None      ##< Identificador único de la fecha en la base de datos.
    id_torneo: Optional[int] = None     ##< ID del torneo al que pertenece esta fecha.
    numero_fecha: int = 1               ##< Número de orden de la fecha dentro del torneo (1, 2, 3...).
    nombre: str = "Fecha 1"             ##< Nombre descriptivo de la fecha (ej: 'Fecha 1', 'Jornada Inaugural').
    fecha: str = ""                     ##< Fecha calendario en formato ISO 'AAAA-MM-DD'.
