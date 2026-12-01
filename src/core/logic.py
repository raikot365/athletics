## @file logic.py
#  @brief Lógica de negocio para puntajes, Tablas Húngaras (World Athletics) y ranking general.

import json
import math
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union

from models.config_puntaje import ConfigPuntaje
from models.fecha_torneo import FechaTorneo


## Catálogo ordenado de disciplinas de pista soportadas por las Tablas Húngaras de World Athletics.
#  Cada tupla contiene: (clave_json_wa, etiqueta_visible_es, sexos_soportados).
DISCIPLINAS_PISTA_WA: List[Tuple[str, str, Tuple[str, ...]]] = [
    ("50m", "50m Llanos", ("M", "F")),
    ("60m", "60m Llanos", ("M", "F")),
    ("100m", "100m Llanos", ("M", "F")),
    ("200m", "200m Llanos", ("M", "F")),
    ("300m", "300m Llanos", ("M", "F")),
    ("400m", "400m Llanos", ("M", "F")),
    ("500m", "500m Llanos", ("M", "F")),
    ("600m", "600m Llanos", ("M", "F")),
    ("800m", "800m", ("M", "F")),
    ("1000m", "1000m", ("M", "F")),
    ("1500m", "1500m", ("M", "F")),
    ("Mile", "Milla (1609m)", ("M", "F")),
    ("2000m", "2000m", ("M", "F")),
    ("3000m", "3000m", ("M", "F")),
    ("5000m", "5000m", ("M", "F")),
    ("10000m", "10000m", ("M", "F")),
    ("60mH", "60m con Vallas", ("M", "F")),
    ("100mH", "100m con Vallas (F)", ("F",)),
    ("110mH", "110m con Vallas (M)", ("M",)),
    ("400mH", "400m con Vallas", ("M", "F")),
    ("2000m SC", "2000m con Obstáculos", ("M", "F")),
    ("3000m SC", "3000m con Obstáculos", ("M", "F")),
    ("3000mW", "3000m Marcha", ("M", "F")),
    ("5000mW", "5000m Marcha", ("M", "F")),
    ("10,000mW", "10000m Marcha", ("M", "F")),
]


def parsear_tiempo_a_segundos(tiempo_str: Optional[str]) -> Optional[float]:
    """
    @brief Convierte una marca de tiempo formateada a segundos decimales.

    Soporta los formatos 'MM:SS.CC', 'HH:MM:SS.CC' y 'SS.CC'.
    Considera inválidos los valores vacíos, '---' o '00:00.00'.

    @param tiempo_str Cadena de tiempo registrada en la participación.
    @return Cantidad de segundos como float, o None si el resultado no es válido.
    """
    if not tiempo_str:
        return None
    texto = str(tiempo_str).strip().replace(",", ".")
    if not texto or texto == "---" or texto == "00:00.00":
        return None

    try:
        partes = texto.split(":")
        if len(partes) == 1:
            segundos = float(partes[0])
        elif len(partes) == 2:
            segundos = int(partes[0]) * 60.0 + float(partes[1])
        elif len(partes) == 3:
            segundos = int(partes[0]) * 3600.0 + int(partes[1]) * 60.0 + float(partes[2])
        else:
            return None
        return segundos if segundos > 0 else None
    except (ValueError, TypeError):
        return None


def generar_escala_puntajes(hasta_posicion: int, puntos_primero: int, decremento: int) -> List[int]:
    """
    @brief Genera una escala lineal de puntajes desde el 1.º puesto hasta la posición indicada.

    @param hasta_posicion Cantidad máxima de puestos que suman puntos.
    @param puntos_primero Puntos asignados al 1.º puesto.
    @param decremento Cantidad de puntos que se restan por cada puesto descendente.
    @return Lista de enteros no negativos (mínimo 0) con los puntos de cada posición.
    """
    cantidad = max(0, int(hasta_posicion))
    inicio = max(0, int(puntos_primero))
    paso = max(0, int(decremento))
    return [max(0, inicio - i * paso) for i in range(cantidad)]


def _resolver_ruta_recurso(ruta_relativa: str) -> str:
    """
    @brief Resuelve rutas de archivos de recursos tanto en desarrollo como empaquetados con PyInstaller.
    @param ruta_relativa Ruta relativa desde la raíz del proyecto (ej: 'assets/wa_coefficients_2025.json').
    @return Ruta absoluta al recurso.
    """
    base_path = getattr(sys, "_MEIPASS", None)
    if base_path:
        return os.path.join(base_path, ruta_relativa)
    raiz_proyecto = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return os.path.join(raiz_proyecto, ruta_relativa)


class WAScoringCalculator:
    r"""
    @brief Calculador de puntos según las Tablas Húngaras de World Athletics (edición 2025).

    Utiliza los coeficientes cuadráticos oficiales por disciplina y género:
    \f$ P = \max(0, \lfloor a \cdot x^2 + b \cdot x + c \rfloor) \f$,
    respetando el punto de corte del vértice para marcas lentas en pruebas de pista.
    """

    def __init__(self, ruta_json: Optional[str] = None):
        """
        @brief Inicializa el calculador cargando los coeficientes WA desde disco.
        @param ruta_json Ruta opcional al JSON de coeficientes. Si es None, usa assets/wa_coefficients_2025.json.
        """
        self.ruta_json = ruta_json or _resolver_ruta_recurso(os.path.join("assets", "wa_coefficients_2025.json"))
        self._coeficientes: Dict[str, Dict[str, List[float]]] = {"men": {}, "women": {}}
        self._cargar_coeficientes()

    def _cargar_coeficientes(self) -> None:
        """
        @brief Carga el diccionario de coeficientes cuadráticos desde el archivo JSON.
        """
        if os.path.exists(self.ruta_json):
            with open(self.ruta_json, "r", encoding="utf-8") as f:
                datos = json.load(f)
                self._coeficientes["men"] = datos.get("men", {})
                self._coeficientes["women"] = datos.get("women", {})

    def obtener_disciplinas_pista(self, sexo: Optional[str] = None) -> List[Tuple[str, str]]:
        """
        @brief Retorna la lista de disciplinas de pista disponibles para un sexo dado (o todas).
        @param sexo 'M', 'F' o None para listar todas las disciplinas de pista.
        @return Lista de tuplas (clave_wa, etiqueta_visible).
        """
        resultado = []
        for clave, etiqueta, sexos in DISCIPLINAS_PISTA_WA:
            if sexo in ("M", "F") and sexo not in sexos:
                continue
            resultado.append((clave, etiqueta))
        return resultado

    def sugerir_disciplina_wa(self, nombre_prueba: str, sexo: str = "M") -> Optional[str]:
        """
        @brief Intenta inferir la clave de disciplina WA a partir del nombre libre de una prueba.

        @param nombre_prueba Nombre de la prueba (ej: '100m Llanos', '400m con Vallas', '1500 mts').
        @param sexo Género de la prueba ('M' o 'F') para desambiguar 100mH/110mH.
        @return Clave WA correspondiente (ej: '100m', '400mH') o None si no se reconoce.
        """
        if not nombre_prueba:
            return None
        texto = nombre_prueba.lower().strip()
        es_vallas = any(k in texto for k in ("valla", "hurdle", "mh", " c/v", "c/v"))
        es_obstaculos = any(k in texto for k in ("obst", "steeple", " sc"))
        es_marcha = any(k in texto for k in ("marcha", "walk", "mw"))

        if "milla" in texto or "mile" in texto:
            return "Mile"

        match_num = re.search(r"(\d[\d\.,]*)", texto)
        if not match_num:
            return None
        distancia = match_num.group(1).replace(".", "").replace(",", "")

        if es_vallas:
            if distancia == "60":
                return "60mH"
            if distancia == "100":
                return "100mH"
            if distancia == "110":
                return "110mH"
            if distancia == "400":
                return "400mH"
            return None

        if es_obstaculos:
            if distancia == "2000":
                return "2000m SC"
            if distancia == "3000":
                return "3000m SC"
            return None

        if es_marcha:
            if distancia == "3000":
                return "3000mW"
            if distancia == "5000":
                return "5000mW"
            if distancia == "10000":
                return "10,000mW"
            return None

        clave_directa = f"{distancia}m"
        claves_validas = {c for c, _, _ in DISCIPLINAS_PISTA_WA}
        if clave_directa in claves_validas:
            return clave_directa
        return None

    def calcular_puntos(self, disciplina_wa: Optional[str], sexo: str, marca: Union[str, float, None]) -> int:
        """
        @brief Calcula el puntaje World Athletics (Tablas Húngaras) para una marca de pista.

        @param disciplina_wa Clave de la disciplina WA (ej: '100m', '800m', '110mH').
        @param sexo Género del atleta o prueba ('M' para masculino, 'F' para femenino).
        @param marca Tiempo en segundos (float) o cadena formateada ('MM:SS.CC').
        @return Puntaje entero World Athletics (>= 0). Retorna 0 si la marca o disciplina es inválida.
        """
        if not disciplina_wa:
            return 0

        if isinstance(marca, (int, float)):
            segundos = float(marca) if marca > 0 else None
        else:
            segundos = parsear_tiempo_a_segundos(marca)

        if segundos is None:
            return 0

        clave_sexo = "men" if sexo == "M" else ("women" if sexo == "F" else None)
        if not clave_sexo:
            return 0

        coefs = self._coeficientes.get(clave_sexo, {}).get(disciplina_wa)
        if not coefs or len(coefs) != 3:
            return 0

        a, b, c = coefs

        # En pruebas de pista (a > 0, b < 0), el vértice marca el tiempo límite de 0 puntos.
        # Cualquier tiempo mayor o igual al vértice debe puntuar 0 (evitando la rama ascendente).
        if a > 0 and b < 0:
            vertice = -b / (2.0 * a)
            if segundos >= vertice:
                return 0

        valor = a * (segundos ** 2) + b * segundos + c
        if valor <= 0:
            return 0
        return int(math.floor(valor))


@dataclass
class FilaRanking:
    """
    @brief Representa una fila consolidada del ranking general de un torneo para una categoría y sexo.
    """
    posicion: int = 0                                   ##< Posición final en el ranking general (1, 2, 3...).
    id_atleta: int = 0                                  ##< ID del atleta.
    apellido: str = ""                                  ##< Apellido del atleta.
    nombre: str = ""                                    ##< Nombre del atleta.
    club: str = ""                                      ##< Club o entidad del atleta.
    puntos_por_fecha: Dict[int, int] = field(default_factory=dict)  ##< Mapa {id_fecha: puntos_sumados_en_esa_fecha}.
    total_puntos: int = 0                               ##< Suma total de puntos acumulados en el torneo.
    pruebas_puntuadas: int = 0                          ##< Cantidad de finales con resultado válido computadas.


class RankingCalculator:
    """
    @brief Motor de cálculo del Ranking General de un torneo a través de múltiples fechas.

    Reglas de negocio:
    - Solo computa resultados de la instancia 'Final' con marca válida.
    - Calcula rankings estrictamente separados por categoría y sexo.
    - Soporta puntuación por posición (escala configurable) o por Tablas Húngaras (World Athletics).
    - Maneja empates exactos de marca y de puntaje total siguiendo el criterio estándar (1, 1, 3).
    """

    def __init__(self, wa_calculator: Optional[WAScoringCalculator] = None):
        """
        @brief Constructor del calculador de ranking.
        @param wa_calculator Instancia opcional de WAScoringCalculator (se crea una por defecto si se omite).
        """
        self.wa_calculator = wa_calculator or WAScoringCalculator()

    def calcular_puntos_prueba_final(
        self,
        resultados_final: list,
        config: ConfigPuntaje,
        disciplina_wa: Optional[str] = None,
        nombre_prueba: str = "",
        sexo_prueba: str = "M",
    ) -> Dict[int, int]:
        """
        @brief Calcula los puntos obtenidos por cada atleta en la instancia Final de una prueba.

        @param resultados_final Lista de registros de participación correspondientes a la instancia 'Final'.
        @param config Configuración de puntajes vigente para el torneo.
        @param disciplina_wa Clave de disciplina WA asociada a la prueba (si aplica).
        @param nombre_prueba Nombre de la prueba (usado como respaldo para inferir disciplina WA).
        @param sexo_prueba Sexo de la prueba ('M', 'F' o 'X').
        @return Diccionario {id_atleta: puntos_obtenidos}.
        """
        validos = []
        for reg in resultados_final:
            segundos = parsear_tiempo_a_segundos(getattr(reg, "resultado", None))
            if segundos is not None:
                validos.append((segundos, reg))

        # Orden ascendente: menor tiempo es mejor en pruebas de pista
        validos.sort(key=lambda item: item[0])

        puntos_atleta: Dict[int, int] = {}

        if config.modo == "WA":
            for segundos, reg in validos:
                sexo_efectivo = sexo_prueba if sexo_prueba in ("M", "F") else (getattr(reg, "genero", "M") or "M")
                clave_wa = disciplina_wa or self.wa_calculator.sugerir_disciplina_wa(nombre_prueba, sexo_efectivo)
                pts = self.wa_calculator.calcular_puntos(clave_wa, sexo_efectivo, segundos)
                puntos_atleta[reg.id_atleta] = pts
        else:
            tabla = config.obtener_tabla_puntos()
            posicion_efectiva = 0
            ultimo_tiempo = None

            for idx, (segundos, reg) in enumerate(validos, start=1):
                if ultimo_tiempo is None or not math.isclose(segundos, ultimo_tiempo, abs_tol=1e-6):
                    posicion_efectiva = idx
                    ultimo_tiempo = segundos

                pts = tabla[posicion_efectiva - 1] if posicion_efectiva <= len(tabla) else 0
                puntos_atleta[reg.id_atleta] = pts

        return puntos_atleta

    def calcular_ranking_torneo(
        self,
        id_torneo: int,
        categoria: str,
        sexo: str,
        fecha_repo,
        prueba_repo,
        participacion_repo,
        config_repo,
        nombre_prueba: Optional[str] = None,
    ) -> Tuple[List[FechaTorneo], List[FilaRanking], ConfigPuntaje]:
        """
        @brief Calcula el ranking general acumulado de un torneo para una categoría, sexo y prueba opcional.

        @param id_torneo ID del torneo.
        @param categoria Categoría a rankear (ej: 'U20', 'Mayores').
        @param sexo Sexo a rankear ('M', 'F' o 'X').
        @param fecha_repo Repositorio de fechas del torneo.
        @param prueba_repo Repositorio de pruebas.
        @param participacion_repo Repositorio de participaciones.
        @param config_repo Repositorio de configuración de puntajes.
        @param nombre_prueba Nombre específico de prueba a filtrar (ej: '100m Llanos'), o None para sumar todas las pruebas.
        @return Tupla (lista_de_fechas, lista_de_FilaRanking_ordenada, config_efectiva).
        """
        fechas = fecha_repo.obtener_por_torneo(id_torneo)
        config = config_repo.obtener_efectiva_torneo(id_torneo)
        todas_pruebas = prueba_repo.obtener_por_torneo(id_torneo)

        filtro_prueba_norm = nombre_prueba.strip().lower() if nombre_prueba else None
        pruebas_filtradas = [
            p for p in todas_pruebas
            if (p.categoria or "") == (categoria or "")
            and (p.sexo or "X") == (sexo or "X")
            and (filtro_prueba_norm is None or (p.nombre or "").strip().lower() == filtro_prueba_norm)
        ]

        acumulado: Dict[int, FilaRanking] = {}

        for prueba in pruebas_filtradas:
            # Regla de negocio: solo se computa la instancia 'Final'
            finalistas = participacion_repo.obtener_resultados_prueba(prueba.id_prueba, "Final")
            if not finalistas:
                continue

            puntos_prueba = self.calcular_puntos_prueba_final(
                resultados_final=finalistas,
                config=config,
                disciplina_wa=prueba.disciplina_wa,
                nombre_prueba=prueba.nombre,
                sexo_prueba=prueba.sexo,
            )

            id_fecha = prueba.id_fecha
            for reg in finalistas:
                if reg.id_atleta not in puntos_prueba:
                    continue

                if reg.id_atleta not in acumulado:
                    acumulado[reg.id_atleta] = FilaRanking(
                        id_atleta=reg.id_atleta,
                        apellido=reg.apellido,
                        nombre=reg.nombre,
                        club=getattr(reg, "club", "") or "",
                        puntos_por_fecha={f.id_fecha: 0 for f in fechas},
                        total_puntos=0,
                        pruebas_puntuadas=0,
                    )

                pts = puntos_prueba[reg.id_atleta]
                fila = acumulado[reg.id_atleta]
                if id_fecha is not None:
                    fila.puntos_por_fecha[id_fecha] = fila.puntos_por_fecha.get(id_fecha, 0) + pts
                fila.total_puntos += pts
                fila.pruebas_puntuadas += 1

        filas = sorted(
            acumulado.values(),
            key=lambda f: (-f.total_puntos, f.apellido.lower(), f.nombre.lower()),
        )

        pos_actual = 0
        ultimo_total = None
        for idx, fila in enumerate(filas, start=1):
            if ultimo_total is None or fila.total_puntos != ultimo_total:
                pos_actual = idx
                ultimo_total = fila.total_puntos
            fila.posicion = pos_actual

        return fechas, filas, config
