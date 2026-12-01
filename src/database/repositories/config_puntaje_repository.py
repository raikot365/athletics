## @file config_puntaje_repository.py
#  @brief Repositorio para la gestión de configuraciones de puntaje (global y por torneo).

import sqlite3
from models.config_puntaje import ConfigPuntaje


class ConfigPuntajeRepository:
    """
    @brief Gestiona la persistencia de la tabla CONFIG_PUNTAJE.

    Permite leer y actualizar tanto la configuración global por defecto (id_torneo = NULL)
    como las configuraciones personalizadas de cada torneo individual.
    """

    def __init__(self, db_manager):
        """
        @brief Constructor del repositorio de configuración de puntajes.
        @param db_manager Instancia de DatabaseManager.
        """
        self.db = db_manager

    @staticmethod
    def _row_to_model(row: sqlite3.Row) -> ConfigPuntaje:
        """
        @brief Convierte una fila SQLite en una instancia de ConfigPuntaje.
        @param row Fila obtenida con sqlite3.Row.
        @return Instancia de ConfigPuntaje.
        """
        data = dict(row)
        data["usar_global"] = bool(data.get("usar_global", 1))
        return ConfigPuntaje(**data)

    def obtener_global(self) -> ConfigPuntaje:
        """
        @brief Obtiene la configuración global de puntajes por defecto.
        @return Instancia de ConfigPuntaje correspondiente a la configuración global.
        """
        query = "SELECT * FROM CONFIG_PUNTAJE WHERE id_torneo IS NULL LIMIT 1"
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query)
            row = cursor.fetchone()
            if row:
                return self._row_to_model(row)

            # Si por algún motivo no existiera, se crea una por defecto
            default_cfg = ConfigPuntaje(
                id_torneo=None,
                usar_global=False,
                modo="POSICION",
                hasta_posicion=10,
                puntos_primero=10,
                decremento=1,
                puntos_personalizados=None,
            )
            return self.guardar_global(default_cfg)

    def guardar_global(self, config: ConfigPuntaje) -> ConfigPuntaje:
        """
        @brief Crea o actualiza la configuración global de puntajes.
        @param config Objeto ConfigPuntaje con los valores globales deseados.
        @return El objeto ConfigPuntaje guardado.
        """
        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id_config FROM CONFIG_PUNTAJE WHERE id_torneo IS NULL LIMIT 1")
            row = cursor.fetchone()
            if row:
                config.id_config = row[0]
                cursor.execute(
                    """
                    UPDATE CONFIG_PUNTAJE
                    SET usar_global = 0, modo = ?, hasta_posicion = ?,
                        puntos_primero = ?, decremento = ?, puntos_personalizados = ?
                    WHERE id_config = ?
                    """,
                    (
                        config.modo,
                        config.hasta_posicion,
                        config.puntos_primero,
                        config.decremento,
                        config.puntos_personalizados,
                        config.id_config,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO CONFIG_PUNTAJE
                        (id_torneo, usar_global, modo, hasta_posicion, puntos_primero, decremento, puntos_personalizados)
                    VALUES (NULL, 0, ?, ?, ?, ?, ?)
                    """,
                    (
                        config.modo,
                        config.hasta_posicion,
                        config.puntos_primero,
                        config.decremento,
                        config.puntos_personalizados,
                    ),
                )
                config.id_config = cursor.lastrowid
            conn.commit()
            config.id_torneo = None
            config.usar_global = False
            return config

    def obtener_por_torneo(self, id_torneo: int) -> ConfigPuntaje:
        """
        @brief Obtiene el registro de configuración propio de un torneo.

        Si el torneo todavía no tiene registro propio, retorna un objeto ConfigPuntaje
        con usar_global=True y los valores actuales de la configuración global.

        @param id_torneo ID del torneo.
        @return Instancia de ConfigPuntaje del torneo.
        """
        query = "SELECT * FROM CONFIG_PUNTAJE WHERE id_torneo = ?"
        with self.db.obtener_conexion() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, (id_torneo,))
            row = cursor.fetchone()
            if row:
                return self._row_to_model(row)

        global_cfg = self.obtener_global()
        return ConfigPuntaje(
            id_config=None,
            id_torneo=id_torneo,
            usar_global=True,
            modo=global_cfg.modo,
            hasta_posicion=global_cfg.hasta_posicion,
            puntos_primero=global_cfg.puntos_primero,
            decremento=global_cfg.decremento,
            puntos_personalizados=global_cfg.puntos_personalizados,
        )

    def obtener_efectiva_torneo(self, id_torneo: int) -> ConfigPuntaje:
        """
        @brief Retorna la configuración efectiva que debe aplicarse al calcular el ranking de un torneo.

        Si el torneo tiene usar_global=True (o no tiene configuración propia), devuelve
        la configuración global vigente; en caso contrario devuelve la del torneo.

        @param id_torneo ID del torneo.
        @return ConfigPuntaje efectiva a aplicar.
        """
        cfg_torneo = self.obtener_por_torneo(id_torneo)
        if cfg_torneo.usar_global:
            return self.obtener_global()
        return cfg_torneo

    def guardar_por_torneo(self, config: ConfigPuntaje) -> ConfigPuntaje:
        """
        @brief Crea o actualiza la configuración de puntajes de un torneo específico.
        @param config Objeto ConfigPuntaje con id_torneo definido.
        @return El objeto ConfigPuntaje guardado.
        """
        if config.id_torneo is None:
            return self.guardar_global(config)

        with self.db.obtener_conexion() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id_config FROM CONFIG_PUNTAJE WHERE id_torneo = ?", (config.id_torneo,))
            row = cursor.fetchone()
            usar_global_int = 1 if config.usar_global else 0
            if row:
                config.id_config = row[0]
                cursor.execute(
                    """
                    UPDATE CONFIG_PUNTAJE
                    SET usar_global = ?, modo = ?, hasta_posicion = ?,
                        puntos_primero = ?, decremento = ?, puntos_personalizados = ?
                    WHERE id_config = ?
                    """,
                    (
                        usar_global_int,
                        config.modo,
                        config.hasta_posicion,
                        config.puntos_primero,
                        config.decremento,
                        config.puntos_personalizados,
                        config.id_config,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO CONFIG_PUNTAJE
                        (id_torneo, usar_global, modo, hasta_posicion, puntos_primero, decremento, puntos_personalizados)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        config.id_torneo,
                        usar_global_int,
                        config.modo,
                        config.hasta_posicion,
                        config.puntos_primero,
                        config.decremento,
                        config.puntos_personalizados,
                    ),
                )
                config.id_config = cursor.lastrowid
            conn.commit()
            return config
