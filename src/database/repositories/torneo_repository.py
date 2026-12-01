## @file torneo_repository.py
#  @brief Repositorio para la gestión de Torneos.

from models.torneo import Torneo
import sqlite3


class TorneoRepository:
    """
    @brief Gestiona las operaciones CRUD de la tabla TORNEO y su ciclo de vida.
    """

    def __init__(self, db_manager):
        """
        @brief Constructor del repositorio de torneos.
        @param db_manager Instancia de DatabaseManager.
        """
        self.db = db_manager

    def obtener_todos(self):
        """
        @brief Retorna todos los torneos ordenados por fecha de inicio descendente.
        @return Lista de objetos Torneo.
        """
        query = "SELECT * FROM TORNEO ORDER BY fecha_inicio DESC"
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query)
            return [Torneo(**dict(row)) for row in cursor.fetchall()]

    def crear(self, torneo: Torneo):
        """
        @brief Crea un nuevo torneo e inicializa automáticamente su 'Fecha 1'.
        @param torneo Objeto Torneo a persistir.
        @return El objeto Torneo con id_torneo asignado.
        """
        query = "INSERT INTO TORNEO (nombre, edicion, fecha_inicio) VALUES (?, ?, ?)"
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (torneo.nombre, torneo.edicion, torneo.fecha_inicio))
            torneo.id_torneo = cursor.lastrowid

            # Crear automáticamente la primera fecha del torneo con su fecha de inicio
            cursor.execute(
                "INSERT INTO FECHA_TORNEO (id_torneo, numero_fecha, nombre, fecha) VALUES (?, 1, 'Fecha 1', ?)",
                (torneo.id_torneo, str(torneo.fecha_inicio or "")),
            )
            conn.commit()
            return torneo

    def obtener_por_id(self, id_torneo):
        """
        @brief Busca un torneo específico por su ID.
        @param id_torneo Identificador del torneo.
        @return Objeto Torneo o None si no se encuentra.
        """
        query = "SELECT * FROM TORNEO WHERE id_torneo = ?"
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (id_torneo,))
            row = cursor.fetchone()

            if row:
                return Torneo(**dict(row))
            return None

    def actualizar(self, torneo: Torneo):
        """
        @brief Actualiza los datos básicos de un torneo existente.
        @param torneo Objeto Torneo con los campos actualizados.
        """
        query = "UPDATE TORNEO SET nombre = ?, edicion = ?, fecha_inicio = ? WHERE id_torneo = ?"
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (torneo.nombre, torneo.edicion, torneo.fecha_inicio, torneo.id_torneo))
            conn.commit()

    def eliminar(self, id_torneo: int):
        """
        @brief Elimina un torneo y en cascada sus fechas, pruebas, participaciones y configuración de puntajes.
        @param id_torneo Identificador del torneo a eliminar.
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            # 1. Obtener las pruebas del torneo
            cursor.execute("SELECT id_prueba FROM PRUEBA WHERE id_torneo = ?", (id_torneo,))
            pruebas_ids = [row[0] for row in cursor.fetchall()]

            # 2. Eliminar participaciones asociadas
            if pruebas_ids:
                placeholders = ",".join("?" for _ in pruebas_ids)
                cursor.execute(f"DELETE FROM PARTICIPA WHERE id_prueba IN ({placeholders})", pruebas_ids)

            # 3. Eliminar pruebas
            cursor.execute("DELETE FROM PRUEBA WHERE id_torneo = ?", (id_torneo,))

            # 4. Eliminar fechas del torneo
            cursor.execute("DELETE FROM FECHA_TORNEO WHERE id_torneo = ?", (id_torneo,))

            # 5. Eliminar configuración de puntajes del torneo
            cursor.execute("DELETE FROM CONFIG_PUNTAJE WHERE id_torneo = ?", (id_torneo,))

            # 6. Eliminar torneo
            cursor.execute("DELETE FROM TORNEO WHERE id_torneo = ?", (id_torneo,))
            conn.commit()
