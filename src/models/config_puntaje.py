## @file config_puntaje.py
#  @brief Modelo de configuración de sistema de puntajes (global o por torneo).

import json
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class ConfigPuntaje:
    """
    @brief Define las reglas de asignación de puntos para el ranking general.

    Soporta dos modos de puntuación:
    - 'POSICION': asigna puntos según el puesto obtenido en la Final (escala lineal o personalizada).
    - 'WA': utiliza las Tablas Húngaras de World Athletics (puntuación unificada por marca).
    """
    id_config: Optional[int] = None             ##< Identificador único de la configuración.
    id_torneo: Optional[int] = None             ##< ID del torneo asociado (None para la configuración global).
    usar_global: bool = True                    ##< Si es True en un torneo, hereda la configuración global.
    modo: str = "POSICION"                      ##< Modo de puntuación: 'POSICION' o 'WA'.
    hasta_posicion: int = 10                    ##< Cantidad máxima de atletas que suman puntos (ej: los 10 primeros).
    puntos_primero: int = 10                    ##< Cantidad de puntos asignados al 1.º puesto.
    decremento: int = 1                         ##< Puntos que se restan por cada posición descendente hasta llegar a 0.
    puntos_personalizados: Optional[str] = None ##< Lista JSON opcional con puntos explícitos por posición (ej: '[10, 7, 4]').

    def obtener_tabla_puntos(self) -> List[int]:
        """
        @brief Retorna la lista ordenada de puntos por posición (índice 0 = 1.º puesto).

        Si existe una tabla personalizada válida en JSON, la utiliza; de lo contrario,
        genera la escala lineal a partir de puntos_primero, decremento y hasta_posicion.

        @return Lista de enteros con los puntos correspondientes a cada posición.
        """
        if self.puntos_personalizados:
            try:
                datos = json.loads(self.puntos_personalizados)
                if isinstance(datos, list) and all(isinstance(x, (int, float)) for x in datos):
                    return [max(0, int(x)) for x in datos[:self.hasta_posicion]]
            except (ValueError, TypeError):
                pass

        tabla = []
        for i in range(max(0, self.hasta_posicion)):
            pts = max(0, self.puntos_primero - i * self.decremento)
            tabla.append(pts)
        return tabla

    def establecer_tabla_puntos(self, puntos: List[int]) -> None:
        """
        @brief Serializa una lista de puntos por posición en el campo puntos_personalizados.

        @param puntos Lista de enteros positivos o cero correspondientes a cada puesto.
        """
        limpios = [max(0, int(p)) for p in puntos]
        self.hasta_posicion = len(limpios)
        if limpios:
            self.puntos_primero = limpios[0]
        self.puntos_personalizados = json.dumps(limpios)
