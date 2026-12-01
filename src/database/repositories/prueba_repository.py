## @file prueba_repository.py
#  @brief Repositorio para la gestión de pruebas deportivas por torneo y fecha.

import sqlite3
from typing import List, Tuple
from models.prueba import Prueba


class PruebaRepository:
    """
    @brief Gestiona las operaciones CRUD de la tabla PRUEBA.
    """

    def __init__(self, db_manager):
        """
        @brief Constructor del repositorio de pruebas.
        @param db_manager Instancia de DatabaseManager.
        """
        self.db = db_manager

    def obtener_por_torneo(self, id_torneo: int) -> List[Prueba]:
        """
        @brief Obtiene todas las pruebas asociadas a un torneo (en todas sus fechas).
        @param id_torneo ID del torneo.
        @return Lista de objetos Prueba.
        """
        query = "SELECT * FROM PRUEBA WHERE id_torneo = ? ORDER BY id_fecha ASC, id_prueba ASC"
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (id_torneo,))
            return [Prueba(**dict(row)) for row in cursor.fetchall()]

    def obtener_por_fecha(self, id_fecha: int) -> List[Prueba]:
        """
        @brief Obtiene todas las pruebas programadas para una fecha específica.
        @param id_fecha ID de la fecha (FECHA_TORNEO).
        @return Lista de objetos Prueba pertenecientes a esa fecha.
        """
        query = "SELECT * FROM PRUEBA WHERE id_fecha = ? ORDER BY id_prueba ASC"
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (id_fecha,))
            return [Prueba(**dict(row)) for row in cursor.fetchall()]

    def obtener_categorias_y_sexos_torneo(self, id_torneo: int) -> List[Tuple[str, str]]:
        """
        @brief Obtiene las combinaciones únicas de (categoria, sexo) definidas en las pruebas de un torneo.
        @param id_torneo ID del torneo.
        @return Lista ordenada de tuplas (categoria, sexo).
        """
        query = """
            SELECT DISTINCT categoria, sexo
            FROM PRUEBA
            WHERE id_torneo = ?
            ORDER BY categoria ASC, sexo ASC
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (id_torneo,))
            return [(row[0] or "", row[1] or "X") for row in cursor.fetchall()]

    def obtener_nombres_pruebas_torneo(
        self, id_torneo: int, categoria: str = None, sexo: str = None
    ) -> List[str]:
        """
        @brief Obtiene los nombres únicos de pruebas de un torneo, opcionalmente filtrados por categoría y sexo.
        @param id_torneo ID del torneo.
        @param categoria Categoría a filtrar (opcional).
        @param sexo Sexo a filtrar ('M', 'F' o 'X', opcional).
        @return Lista ordenada de nombres de pruebas sin duplicados.
        """
        query = "SELECT DISTINCT nombre FROM PRUEBA WHERE id_torneo = ?"
        params = [id_torneo]
        if categoria is not None:
            query += " AND categoria = ?"
            params.append(categoria)
        if sexo is not None:
            query += " AND sexo = ?"
            params.append(sexo)
        query += " ORDER BY nombre ASC"

        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [row[0] for row in cursor.fetchall() if row[0]]

    def crear(self, prueba: Prueba) -> Prueba:
        """
        @brief Inserta una nueva prueba en la base de datos.

        Si no se especifica id_fecha, se vincula automáticamente a la primera fecha
        del torneo para mantener compatibilidad hacia atrás.

        @param prueba Objeto Prueba a registrar.
        @return El mismo objeto Prueba con id_prueba e id_fecha asignados.
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            id_fecha = prueba.id_fecha
            if id_fecha is None and prueba.id_torneo is not None:
                cursor.execute(
                    "SELECT id_fecha FROM FECHA_TORNEO WHERE id_torneo = ? ORDER BY numero_fecha ASC, id_fecha ASC LIMIT 1",
                    (prueba.id_torneo,),
                )
                row = cursor.fetchone()
                if row:
                    id_fecha = row[0]
                    prueba.id_fecha = id_fecha

            query = """
                INSERT INTO PRUEBA (nombre, categoria, sexo, id_torneo, id_fecha, disciplina_wa)
                VALUES (?, ?, ?, ?, ?, ?)
            """
            cursor.execute(query, (
                prueba.nombre,
                prueba.categoria,
                prueba.sexo,
                prueba.id_torneo,
                id_fecha,
                prueba.disciplina_wa,
            ))
            prueba.id_prueba = cursor.lastrowid
            conn.commit()
            return prueba

    def actualizar(self, prueba: Prueba) -> None:
        """
        @brief Actualiza los datos de una prueba existente.
        @param prueba Objeto Prueba con los campos modificados.
        """
        query = """
            UPDATE PRUEBA
            SET nombre = ?, categoria = ?, sexo = ?, id_fecha = ?, disciplina_wa = ?
            WHERE id_prueba = ?
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (
                prueba.nombre,
                prueba.categoria,
                prueba.sexo,
                prueba.id_fecha,
                prueba.disciplina_wa,
                prueba.id_prueba,
            ))
            conn.commit()

    def eliminar(self, id_prueba: int) -> None:
        """
        @brief Elimina una prueba y todas sus participaciones asociadas.
        @param id_prueba ID de la prueba a eliminar.
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            # 1. Eliminar participaciones asociadas a la prueba
            cursor.execute("DELETE FROM PARTICIPA WHERE id_prueba = ?", (id_prueba,))
            # 2. Eliminar la prueba
            cursor.execute("DELETE FROM PRUEBA WHERE id_prueba = ?", (id_prueba,))
            conn.commit()
