## @file database_manager.py
#  @brief Gestión de la base de datos SQLite para la App de Atletismo.

import sqlite3
import os

class DatabaseManager:
    """
    Clase responsable de la conexión, creación de tablas e inicialización de datos.
    """

    def __init__(self, db_name="atletismo.db"):
        ## Ruta del archivo de base de datos.
        self.db_name = db_name

    def obtener_conexion(self):
        """
        Establece una conexión con la base de datos.
        @return Objeto connection de sqlite3.
        """
        return sqlite3.connect(self.db_name)

    def inicializar_base_de_datos(self):
        """
        Crea las tablas necesarias y puebla la tabla de localidades.
        """
        with self.obtener_conexion() as conn:
            cursor = conn.cursor()

            # Habilitar claves foráneas en SQLite
            cursor.execute("PRAGMA foreign_keys = ON;")

            # 1. Tabla Localidad
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS LOCALIDAD (
                    id_localidad INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT NOT NULL
                )
            ''')

            # 2. Tabla Atleta
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS ATLETA (
                    id_atleta INTEGER PRIMARY KEY AUTOINCREMENT,
                    dni TEXT UNIQUE NOT NULL,
                    nombre TEXT NOT NULL,
                    apellido TEXT NOT NULL,
                    fecha_nacimiento TEXT NOT NULL,
                    genero TEXT NOT NULL CHECK(genero IN ('M', 'F')),
                    id_localidad INTEGER,
                    provincia TEXT DEFAULT 'Misiones',
                    pais TEXT DEFAULT 'Argentina',
                    club TEXT,
                    FOREIGN KEY (id_localidad) REFERENCES LOCALIDAD(id_localidad) ON DELETE SET NULL
                )
            ''')

            # 3. Tabla Torneo
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS TORNEO (
                    id_torneo INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT NOT NULL,
                    edicion INTEGER,
                    fecha_inicio TEXT NOT NULL
                )
            ''')

            # 4. Tabla Fecha de Torneo (Jornadas)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS FECHA_TORNEO (
                    id_fecha INTEGER PRIMARY KEY AUTOINCREMENT,
                    id_torneo INTEGER NOT NULL,
                    numero_fecha INTEGER NOT NULL DEFAULT 1,
                    nombre TEXT NOT NULL,
                    fecha TEXT NOT NULL,
                    FOREIGN KEY (id_torneo) REFERENCES TORNEO(id_torneo) ON DELETE CASCADE
                )
            ''')

            # 5. Tabla Prueba
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS PRUEBA (
                    id_prueba INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT NOT NULL,
                    categoria TEXT,
                    sexo TEXT CHECK(sexo IN ('M', 'F', 'X')),
                    id_torneo INTEGER NOT NULL,
                    id_fecha INTEGER,
                    disciplina_wa TEXT,
                    FOREIGN KEY (id_torneo) REFERENCES TORNEO(id_torneo) ON DELETE CASCADE,
                    FOREIGN KEY (id_fecha) REFERENCES FECHA_TORNEO(id_fecha) ON DELETE CASCADE
                )
            ''')

            # 6. Tabla Participa
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS PARTICIPA (
                    id_participacion INTEGER PRIMARY KEY AUTOINCREMENT,
                    id_atleta INTEGER NOT NULL,
                    id_prueba INTEGER NOT NULL,
                    instancia TEXT NOT NULL,
                    numero_dorsal INTEGER,
                    resultado TEXT,
                    FOREIGN KEY (id_atleta) REFERENCES ATLETA(id_atleta),
                    FOREIGN KEY (id_prueba) REFERENCES PRUEBA(id_prueba)
                )
            ''')

            # 7. Tabla Configuración de Puntajes (Global y por Torneo)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS CONFIG_PUNTAJE (
                    id_config INTEGER PRIMARY KEY AUTOINCREMENT,
                    id_torneo INTEGER UNIQUE,
                    usar_global INTEGER NOT NULL DEFAULT 1,
                    modo TEXT NOT NULL DEFAULT 'POSICION' CHECK(modo IN ('POSICION', 'WA')),
                    hasta_posicion INTEGER NOT NULL DEFAULT 10,
                    puntos_primero INTEGER NOT NULL DEFAULT 10,
                    decremento INTEGER NOT NULL DEFAULT 1,
                    puntos_personalizados TEXT,
                    FOREIGN KEY (id_torneo) REFERENCES TORNEO(id_torneo) ON DELETE CASCADE
                )
            ''')

            # Poblar localidades si la tabla está vacía
            cursor.execute("SELECT COUNT(*) FROM LOCALIDAD")
            if cursor.fetchone()[0] == 0:
                self._poblar_localidades(cursor)

            # Ejecutar migraciones retrocompatibles
            self._ejecutar_migraciones(cursor)

            # Asegurar configuración global de puntajes por defecto
            cursor.execute("SELECT COUNT(*) FROM CONFIG_PUNTAJE WHERE id_torneo IS NULL")
            if cursor.fetchone()[0] == 0:
                cursor.execute('''
                    INSERT INTO CONFIG_PUNTAJE (id_torneo, usar_global, modo, hasta_posicion, puntos_primero, decremento)
                    VALUES (NULL, 0, 'POSICION', 10, 10, 1)
                ''')

            conn.commit()
            print("Base de datos inicializada correctamente.")

    def _ejecutar_migraciones(self, cursor):
        """
        @brief Aplica migraciones incrementales de esquema y datos sobre bases existentes.
        @param cursor Cursor activo de SQLite dentro de la transacción de inicialización.
        """
        # Migración 1: Verificar columnas genero y pais en la tabla ATLETA
        cursor.execute("PRAGMA table_info(ATLETA)")
        columnas_atleta = [info[1] for info in cursor.fetchall()]
        if columnas_atleta and "genero" not in columnas_atleta:
            cursor.execute("ALTER TABLE ATLETA ADD COLUMN genero TEXT CHECK(genero IN ('M', 'F')) DEFAULT 'M'")
        if columnas_atleta and "pais" not in columnas_atleta:
            cursor.execute("ALTER TABLE ATLETA ADD COLUMN pais TEXT DEFAULT 'Argentina'")

        # Migración 2: Verificar columnas id_fecha y disciplina_wa en la tabla PRUEBA
        cursor.execute("PRAGMA table_info(PRUEBA)")
        columnas_prueba = [info[1] for info in cursor.fetchall()]
        if columnas_prueba and "id_fecha" not in columnas_prueba:
            cursor.execute("ALTER TABLE PRUEBA ADD COLUMN id_fecha INTEGER REFERENCES FECHA_TORNEO(id_fecha) ON DELETE CASCADE")
        if columnas_prueba and "disciplina_wa" not in columnas_prueba:
            cursor.execute("ALTER TABLE PRUEBA ADD COLUMN disciplina_wa TEXT")

        # Migración 3: Crear 'Fecha 1' para torneos existentes sin fechas y vincular sus pruebas
        cursor.execute("""
            SELECT t.id_torneo, t.fecha_inicio
            FROM TORNEO t
            WHERE NOT EXISTS (
                SELECT 1 FROM FECHA_TORNEO f WHERE f.id_torneo = t.id_torneo
            )
        """)
        for id_torneo, fecha_inicio in cursor.fetchall():
            cursor.execute(
                "INSERT INTO FECHA_TORNEO (id_torneo, numero_fecha, nombre, fecha) VALUES (?, 1, 'Fecha 1', ?)",
                (id_torneo, fecha_inicio or "")
            )

        cursor.execute("""
            UPDATE PRUEBA
            SET id_fecha = (
                SELECT f.id_fecha
                FROM FECHA_TORNEO f
                WHERE f.id_torneo = PRUEBA.id_torneo
                ORDER BY f.numero_fecha ASC, f.id_fecha ASC
                LIMIT 1
            )
            WHERE id_fecha IS NULL
        """)

    def _poblar_localidades(self, cursor):
        """
        Inserta la lista de localidades de Misiones.
        """
        # 1. Definimos una lista simple de strings (más fácil de leer y editar)
        nombres_localidades = [
            "------------","9 de Julio", "25 de Mayo", "Alba Posse", "Almafuerte", "Apóstoles",
            "Aristóbulo del Valle", "Arroyo del Medio", "Azara", "Barra Concepción",
            "Barrio Bernardino Rivadavia", "Barrio del Lago", "Barrio Rural", "Bernardo de Irigoyen",
            "Bonpland","Caá Yarí",
            "Camión Cue",
            "Campo Grande",
            "Campo Ramón",
            "Campo Viera",
            "Candelaria",
            "Capioví",
            "Caraguatay",
            "Cerro Azul",
            "Cerro Corá",
            "Colonia Alberdi",
            "Colonia Alicia",
            "Colonia Aparecida",
            "Colonia Aurora",
            "Colonia Delicia",
            "Colonia Helvecia",
            "Colonia Polana",
            "Colonia Victoria",
            "Comandante Andresito",
            "Concepción de la Sierra",
            "Corpus Christi",
            "Cruce Caballero",
            "Domingo Savio",
            "Dos Arroyos",
            "Dos de Mayo",
            "Dos Hermanas",
            "El Alcázar",
            "El Piñalito",
            "El Soberbio",
            "Eldorado",
            "Estación Apóstoles",
            "Fachinal",
            "Florentino Ameghino",
            "Fracrán",
            "Garuhapé",
            "Garuhapé-Mi",
            "General Alvear",
            "General Urquiza",
            "Gobernador Lanusse",
            "Gobernador López",
            "Gobernador Roca",
            "Guaraní",
            "Hipólito Yrigoyen",
            "Integración",
            "Itacaruaré",
            "Jardín América",
            "La Corita",
            "Laharrague",
            "Leandro N. Alem",
            "Loreto",
            "Los Helechos",
            "Mártires",
            "Mbopicuá",
            "Mojón Grande",
            "Montecarlo",
            "Nemesio Parma",
            "Nueve de Julio Kilómetro 20",
            "Oasis",
            "Olegario Víctor Andrade",
            "Panambí",
            "Panambí Kilómetro 8",
            "Paraje Fontana",
            "Peñón del Teyú Cuaré",
            "Pindapoy",
            "Piray Kilómetro 18",
            "Pozo Azul",
            "Primero de Mayo",
            "Profundidad",
            "Pueblo Illia",
            "Pueblo Salto",
            "Puerto Azara",
            "Puerto Esperanza",
            "Puerto Iguazú",
            "Puerto Leoni",
            "Puerto Libertad",
            "Puerto Mado",
            "Puerto Mineral",
            "Puerto Pinares",
            "Puerto Piray",
            "Puerto Rico",
            "Puerto Santa Ana",
            "Reserva natural de la defensa Puerto Península",
            "Roca Chica",
            "Ruiz de Montoya",
            "Salto Encantado",
            "San Alberto",
            "San Antonio",
            "San Francisco de Asís",
            "San Gotardo",
            "San Ignacio",
            "San Javier",
            "San José",
            "San Martín",
            "San Pedro",
            "San Vicente",
            "Santa Ana",
            "Santa María",
            "Santa Rita",
            "Santiago de Liniers",
            "Santo Pipó",
            "Tarumá",
            "Terciados Paraíso",
            "Tobuna",
            "Torta Quemada",
            "Tres Capones",
            "Valle Hermoso",
            "Villa Akerman",
            "Villa Bonita",
            "Villa Libertad",
            "Villa Parodi",
            "Villa Roulet",
            "Villalonga",
            "Wanda"
        ]

        # 2. TRUCO: Convertimos cada string en una tupla de un solo elemento (nombre,)
        # Esto genera: [('9 de Julio',), ('25 de Mayo',), ...]
        datos_formateados = [(nombre,) for nombre in nombres_localidades]

        # 3. Ahora executemany recibirá correctamente una "lista de tuplas de 1 elemento"
        cursor.executemany("INSERT INTO LOCALIDAD (nombre) VALUES (?)", datos_formateados)