## @file fecha_torneo_repository.py
#  @brief Repositorio para la gestión de fechas (jornadas) de un torneo.

import sqlite3
from typing import List, Optional
from models.fecha_torneo import FechaTorneo


class FechaTorneoRepository:
    """
    @brief Gestiona el acceso a datos de la tabla FECHA_TORNEO.
    """

    def __init__(self, db_manager):
        """
        @brief Constructor del repositorio de fechas de torneo.
        @param db_manager Instancia de DatabaseManager.
        """
        self.db = db_manager

    def obtener_por_torneo(self, id_torneo: int) -> List[FechaTorneo]:
        """
        @brief Obtiene todas las fechas de un torneo ordenadas por número de fecha y calendario.
        @param id_torneo ID del torneo a consultar.
        @return Lista de objetos FechaTorneo.
        """
        query = """
            SELECT id_fecha, id_torneo, numero_fecha, nombre, fecha
            FROM FECHA_TORNEO
            WHERE id_torneo = ?
            ORDER BY numero_fecha ASC, fecha ASC, id_fecha ASC
        """
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (id_torneo,))
            return [FechaTorneo(**dict(row)) for row in cursor.fetchall()]

    def obtener_por_id(self, id_fecha: int) -> Optional[FechaTorneo]:
        """
        @brief Busca una fecha específica por su identificador.
        @param id_fecha ID de la fecha.
        @return Objeto FechaTorneo o None si no existe.
        """
        query = "SELECT id_fecha, id_torneo, numero_fecha, nombre, fecha FROM FECHA_TORNEO WHERE id_fecha = ?"
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (id_fecha,))
            row = cursor.fetchone()
            return FechaTorneo(**dict(row)) if row else None

    def crear(self, fecha_torneo: FechaTorneo) -> FechaTorneo:
        """
        @brief Inserta una nueva fecha en un torneo.
        @param fecha_torneo Objeto FechaTorneo con los datos a guardar.
        @return El mismo objeto FechaTorneo con su id_fecha asignado.
        """
        query = """
            INSERT INTO FECHA_TORNEO (id_torneo, numero_fecha, nombre, fecha)
            VALUES (?, ?, ?, ?)
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (
                fecha_torneo.id_torneo,
                fecha_torneo.numero_fecha,
                fecha_torneo.nombre,
                fecha_torneo.fecha
            ))
            fecha_torneo.id_fecha = cursor.lastrowid
            conn.commit()
            return fecha_torneo

    def actualizar(self, fecha_torneo: FechaTorneo) -> None:
        """
        @brief Actualiza los datos de una fecha existente.
        @param fecha_torneo Objeto FechaTorneo con los valores modificados.
        """
        query = """
            UPDATE FECHA_TORNEO
            SET numero_fecha = ?, nombre = ?, fecha = ?
            WHERE id_fecha = ?
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (
                fecha_torneo.numero_fecha,
                fecha_torneo.nombre,
                fecha_torneo.fecha,
                fecha_torneo.id_fecha
            ))
            conn.commit()

    def eliminar(self, id_fecha: int) -> None:
        """
        @brief Elimina una fecha y en cascada sus pruebas y participaciones asociadas.
        @param id_fecha ID de la fecha a eliminar.
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id_prueba FROM PRUEBA WHERE id_fecha = ?", (id_fecha,))
            pruebas_ids = [row[0] for row in cursor.fetchall()]

            if pruebas_ids:
                placeholders = ",".join("?" for _ in pruebas_ids)
                cursor.execute(f"DELETE FROM PARTICIPA WHERE id_prueba IN ({placeholders})", pruebas_ids)

            cursor.execute("DELETE FROM PRUEBA WHERE id_fecha = ?", (id_fecha,))
            cursor.execute("DELETE FROM FECHA_TORNEO WHERE id_fecha = ?", (id_fecha,))
            conn.commit()

    def obtener_siguiente_numero(self, id_torneo: int) -> int:
        """
        @brief Calcula el siguiente número correlativo de fecha para un torneo.
        @param id_torneo ID del torneo.
        @return Entero correspondiente al próximo número de fecha.
        """
        query = "SELECT COALESCE(MAX(numero_fecha), 0) + 1 FROM FECHA_TORNEO WHERE id_torneo = ?"
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (id_torneo,))
            return int(cursor.fetchone()[0])

    def clonar_desde_fecha(self, id_fecha_origen: int, id_fecha_destino: int, copiar_atletas: bool = False) -> int:
        """
        @brief Copia las pruebas (y opcionalmente las inscripciones de atletas sin resultados)
               desde una fecha anterior hacia una nueva fecha del mismo torneo.

        @param id_fecha_origen ID de la fecha fuente desde donde se copian las pruebas.
        @param id_fecha_destino ID de la nueva fecha destino.
        @param copiar_atletas Si es True, inscribe también a los mismos atletas (misma instancia y dorsal, resultado vacío).
        @return Cantidad de pruebas copiadas.
        """
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id_prueba, nombre, categoria, sexo, id_torneo, disciplina_wa
                FROM PRUEBA
                WHERE id_fecha = ?
                ORDER BY id_prueba ASC
                """,
                (id_fecha_origen,),
            )
            pruebas_origen = cursor.fetchall()

            copiadas = 0
            for p in pruebas_origen:
                cursor.execute(
                    """
                    INSERT INTO PRUEBA (nombre, categoria, sexo, id_torneo, id_fecha, disciplina_wa)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p["nombre"],
                        p["categoria"],
                        p["sexo"],
                        p["id_torneo"],
                        id_fecha_destino,
                        p["disciplina_wa"],
                    ),
                )
                nuevo_id_prueba = cursor.lastrowid
                copiadas += 1

                if copiar_atletas:
                    cursor.execute(
                        """
                        SELECT id_atleta, instancia, numero_dorsal
                        FROM PARTICIPA
                        WHERE id_prueba = ?
                        ORDER BY id_participacion ASC
                        """,
                        (p["id_prueba"],),
                    )
                    participaciones = cursor.fetchall()
                    for part in participaciones:
                        cursor.execute(
                            """
                            INSERT INTO PARTICIPA (id_atleta, id_prueba, instancia, numero_dorsal, resultado)
                            VALUES (?, ?, ?, ?, NULL)
                            """,
                            (
                                part["id_atleta"],
                                nuevo_id_prueba,
                                part["instancia"],
                                part["numero_dorsal"],
                            ),
                        )

            conn.commit()
            return copiadas
