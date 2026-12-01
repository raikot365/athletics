## @file test_fechas_ranking_wa.py
#  @brief Pruebas unitarias para torneos multi-fecha, puntajes configurables, Tablas Húngaras WA y exportación.

import gc
import os
import sqlite3
import tempfile
from openpyxl import load_workbook

from core.logic import (
    RankingCalculator,
    WAScoringCalculator,
    generar_escala_puntajes,
    parsear_tiempo_a_segundos,
)
from database.database_manager import DatabaseManager
from models.atleta import Atleta
from models.config_puntaje import ConfigPuntaje
from models.fecha_torneo import FechaTorneo
from models.participacion import Participacion
from models.prueba import Prueba
from models.torneo import Torneo
from services.exporter import ExcelExporter
from ui.views.dialogs.nueva_fecha_dialog import NuevaFechaDialog
from ui.views.puntajes_view import PuntajesView
from ui.views.torneos_view import TorneosView


def _crear_atleta(repo_atleta, dni, nombre, apellido, genero="M", club=""):
    """Helper que persiste un atleta y devuelve la instancia con id_atleta asignado."""
    atleta = Atleta(None, dni, nombre, apellido, "2000-01-01", genero, club=club)
    repo_atleta.crear(atleta)
    return atleta


def test_torneo_crea_fecha_inicial_y_soporta_multiples_fechas(repo_torneo, repo_fecha, repo_prueba):
    """Verifica que un torneo cree automáticamente 'Fecha 1' y permita agregar múltiples fechas."""
    torneo = repo_torneo.crear(Torneo(None, "Torneo de Verano", 1, "2026-01-10"))
    fechas = repo_fecha.obtener_por_torneo(torneo.id_torneo)
    assert len(fechas) == 1
    assert fechas[0].nombre == "Fecha 1"
    assert fechas[0].numero_fecha == 1

    f2 = repo_fecha.crear(FechaTorneo(None, torneo.id_torneo, 2, "Fecha 2", "2026-01-17"))
    f3 = repo_fecha.crear(FechaTorneo(None, torneo.id_torneo, 3, "Fecha 3", "2026-01-24"))

    fechas = repo_fecha.obtener_por_torneo(torneo.id_torneo)
    assert [f.numero_fecha for f in fechas] == [1, 2, 3]

    p1 = repo_prueba.crear(Prueba(None, "100m Llanos", "Mayores", "M", torneo.id_torneo, fechas[0].id_fecha, "100m"))
    p2 = repo_prueba.crear(Prueba(None, "200m Llanos", "Mayores", "M", torneo.id_torneo, f2.id_fecha, "200m"))
    assert len(repo_prueba.obtener_por_fecha(fechas[0].id_fecha)) == 1
    assert len(repo_prueba.obtener_por_fecha(f2.id_fecha)) == 1
    assert len(repo_prueba.obtener_por_fecha(f3.id_fecha)) == 0
    assert p1.disciplina_wa == "100m"
    assert p2.disciplina_wa == "200m"


def test_ranking_ejemplo_usuario_multiples_fechas(
    repo_torneo, repo_fecha, repo_prueba, repo_atleta, repo_participacion, repo_config_puntaje
):
    """
    Valida el ejemplo exacto del usuario:
    - Fecha 1: Atleta 1 (2.º), Atleta 2 (1.º), Atleta 3 (3.º)
    - Fecha 2: Atleta 1 (1.º), Atleta 2 (3.º), Atleta 3 (2.º)
    - Puntos 10 - 7 - 4 -> Ranking: Atleta 1 (17), Atleta 2 (14), Atleta 3 (11).
    """
    torneo = repo_torneo.crear(Torneo(None, "Torneo Verano", 1, "2026-01-10"))
    f1 = repo_fecha.obtener_por_torneo(torneo.id_torneo)[0]
    f2 = repo_fecha.crear(FechaTorneo(None, torneo.id_torneo, 2, "Fecha 2", "2026-01-17"))

    cfg = ConfigPuntaje(
        id_torneo=torneo.id_torneo,
        usar_global=False,
        modo="POSICION",
        hasta_posicion=3,
        puntos_primero=10,
        decremento=3,
    )
    repo_config_puntaje.guardar_por_torneo(cfg)

    a1 = _crear_atleta(repo_atleta, "101", "Uno", "Atleta", "M")
    a2 = _crear_atleta(repo_atleta, "102", "Dos", "Atleta", "M")
    a3 = _crear_atleta(repo_atleta, "103", "Tres", "Atleta", "M")

    p1 = repo_prueba.crear(Prueba(None, "100m", "Mayores", "M", torneo.id_torneo, f1.id_fecha, "100m"))
    p2 = repo_prueba.crear(Prueba(None, "100m", "Mayores", "M", torneo.id_torneo, f2.id_fecha, "100m"))

    # Fecha 1: a2 primero (10.50), a1 segundo (10.80), a3 tercero (11.10)
    for dorsal, atleta, tiempo in [(1, a1, "00:10.80"), (2, a2, "00:10.50"), (3, a3, "00:11.10")]:
        repo_participacion.inscribir_atleta(Participacion(None, atleta.id_atleta, p1.id_prueba, "Final", dorsal))
        repo_participacion.cargar_resultado_por_dorsal(p1.id_prueba, dorsal, "Final", tiempo)

    # Fecha 2: a1 primero (10.40), a3 segundo (10.70), a2 tercero (11.00)
    for dorsal, atleta, tiempo in [(1, a1, "00:10.40"), (2, a2, "00:11.00"), (3, a3, "00:10.70")]:
        repo_participacion.inscribir_atleta(Participacion(None, atleta.id_atleta, p2.id_prueba, "Final", dorsal))
        repo_participacion.cargar_resultado_por_dorsal(p2.id_prueba, dorsal, "Final", tiempo)

    calc = RankingCalculator()
    fechas, filas, _ = calc.calcular_ranking_torneo(
        torneo.id_torneo, "Mayores", "M", repo_fecha, repo_prueba, repo_participacion, repo_config_puntaje
    )

    assert len(fechas) == 2
    assert len(filas) == 3
    assert [(f.posicion, f.id_atleta, f.total_puntos) for f in filas] == [
        (1, a1.id_atleta, 17),
        (2, a2.id_atleta, 14),
        (3, a3.id_atleta, 11),
    ]
    assert filas[0].puntos_por_fecha[f1.id_fecha] == 7
    assert filas[0].puntos_por_fecha[f2.id_fecha] == 10


def test_ranking_solo_computa_final_y_separa_categoria_sexo(
    repo_torneo, repo_fecha, repo_prueba, repo_atleta, repo_participacion, repo_config_puntaje
):
    """Verifica que las series no sumen al ranking y que se separe estrictamente por categoría y sexo."""
    torneo = repo_torneo.crear(Torneo(None, "Torneo Reglas", 1, "2026-03-01"))
    f1 = repo_fecha.obtener_por_torneo(torneo.id_torneo)[0]

    a_m = _crear_atleta(repo_atleta, "201", "Juan", "M", "M")
    a_f = _crear_atleta(repo_atleta, "202", "Ana", "F", "F")

    p_m = repo_prueba.crear(Prueba(None, "100m", "U20", "M", torneo.id_torneo, f1.id_fecha, "100m"))
    p_f = repo_prueba.crear(Prueba(None, "100m", "U20", "F", torneo.id_torneo, f1.id_fecha, "100m"))

    # En masculino solo hay Serie 1 (sin Final) -> NO debe sumar
    repo_participacion.inscribir_atleta(Participacion(None, a_m.id_atleta, p_m.id_prueba, "Serie 1", 1))
    repo_participacion.cargar_resultado_por_dorsal(p_m.id_prueba, 1, "Serie 1", "00:11.00")

    # En femenino hay Final -> SÍ suma (10 pts por config global por defecto)
    repo_participacion.inscribir_atleta(Participacion(None, a_f.id_atleta, p_f.id_prueba, "Final", 2))
    repo_participacion.cargar_resultado_por_dorsal(p_f.id_prueba, 2, "Final", "00:12.50")

    calc = RankingCalculator()
    _, filas_m, _ = calc.calcular_ranking_torneo(
        torneo.id_torneo, "U20", "M", repo_fecha, repo_prueba, repo_participacion, repo_config_puntaje
    )
    _, filas_f, _ = calc.calcular_ranking_torneo(
        torneo.id_torneo, "U20", "F", repo_fecha, repo_prueba, repo_participacion, repo_config_puntaje
    )

    assert len(filas_m) == 0
    assert len(filas_f) == 1
    assert filas_f[0].total_puntos == 10


def test_tablas_hungaras_wa_calculo_y_ranking(
    repo_torneo, repo_fecha, repo_prueba, repo_atleta, repo_participacion, repo_config_puntaje
):
    """Verifica el cálculo de puntos World Athletics (2025) y su uso en el ranking general."""
    wa = WAScoringCalculator()

    pts_100m_m_10 = wa.calcular_puntos("100m", "M", "00:10.00")
    pts_100m_m_11 = wa.calcular_puntos("100m", "M", "00:11.00")
    pts_100m_m_lento = wa.calcular_puntos("100m", "M", "00:25.00")
    pts_100m_f_11 = wa.calcular_puntos("100m", "F", "00:11.00")

    assert 1190 <= pts_100m_m_10 <= 1225
    assert 860 <= pts_100m_m_11 <= 920
    assert pts_100m_m_lento == 0
    assert 1170 <= pts_100m_f_11 <= 1220

    assert wa.sugerir_disciplina_wa("100m Llanos", "M") == "100m"
    assert wa.sugerir_disciplina_wa("400m con Vallas", "F") == "400mH"
    assert wa.sugerir_disciplina_wa("3000m con Obstáculos", "M") == "3000m SC"

    torneo = repo_torneo.crear(Torneo(None, "Torneo WA", 1, "2026-04-01"))
    f1 = repo_fecha.obtener_por_torneo(torneo.id_torneo)[0]
    repo_config_puntaje.guardar_por_torneo(
        ConfigPuntaje(id_torneo=torneo.id_torneo, usar_global=False, modo="WA")
    )

    atleta = _crear_atleta(repo_atleta, "301", "Usain", "Bolt", "M")
    p1 = repo_prueba.crear(Prueba(None, "100m Llanos", "Mayores", "M", torneo.id_torneo, f1.id_fecha, "100m"))
    repo_participacion.inscribir_atleta(Participacion(None, atleta.id_atleta, p1.id_prueba, "Final", 9))
    repo_participacion.cargar_resultado_por_dorsal(p1.id_prueba, 9, "Final", "00:10.00")

    calc = RankingCalculator(wa)
    _, filas, cfg = calc.calcular_ranking_torneo(
        torneo.id_torneo, "Mayores", "M", repo_fecha, repo_prueba, repo_participacion, repo_config_puntaje
    )
    assert cfg.modo == "WA"
    assert len(filas) == 1
    assert filas[0].total_puntos == pts_100m_m_10


def test_config_global_y_sobreescritura_por_torneo(repo_torneo, repo_config_puntaje):
    """Verifica la herencia de configuración global y la sobreescritura por torneo."""
    t1 = repo_torneo.crear(Torneo(None, "T1", 1, "2026-05-01"))
    t2 = repo_torneo.crear(Torneo(None, "T2", 1, "2026-05-02"))

    global_cfg = ConfigPuntaje(modo="POSICION", hasta_posicion=5, puntos_primero=15, decremento=2)
    repo_config_puntaje.guardar_global(global_cfg)

    ef_t1 = repo_config_puntaje.obtener_efectiva_torneo(t1.id_torneo)
    assert ef_t1.puntos_primero == 15
    assert ef_t1.obtener_tabla_puntos() == [15, 13, 11, 9, 7]

    repo_config_puntaje.guardar_por_torneo(
        ConfigPuntaje(id_torneo=t2.id_torneo, usar_global=False, modo="WA")
    )
    ef_t2 = repo_config_puntaje.obtener_efectiva_torneo(t2.id_torneo)
    assert ef_t2.modo == "WA"
    assert repo_config_puntaje.obtener_efectiva_torneo(t1.id_torneo).modo == "POSICION"


def test_migracion_base_datos_antigua():
    """Verifica que una BD sin FECHA_TORNEO ni id_fecha migre automáticamente sin perder pruebas."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = os.path.join(tmpdir, "legacy.db")
        conn = sqlite3.connect(db_path)
        try:
            c = conn.cursor()
            c.execute("CREATE TABLE LOCALIDAD (id_localidad INTEGER PRIMARY KEY, nombre TEXT NOT NULL)")
            c.execute("INSERT INTO LOCALIDAD (nombre) VALUES ('Posadas')")
            c.execute("""
                CREATE TABLE ATLETA (
                    id_atleta INTEGER PRIMARY KEY, dni TEXT UNIQUE NOT NULL,
                    nombre TEXT NOT NULL, apellido TEXT NOT NULL, fecha_nacimiento TEXT NOT NULL
                )
            """)
            c.execute("CREATE TABLE TORNEO (id_torneo INTEGER PRIMARY KEY, nombre TEXT NOT NULL, edicion INTEGER, fecha_inicio TEXT NOT NULL)")
            c.execute("CREATE TABLE PRUEBA (id_prueba INTEGER PRIMARY KEY, nombre TEXT NOT NULL, categoria TEXT, sexo TEXT, id_torneo INTEGER NOT NULL)")
            c.execute("CREATE TABLE PARTICIPA (id_participacion INTEGER PRIMARY KEY, id_atleta INTEGER, id_prueba INTEGER, instancia TEXT, numero_dorsal INTEGER, resultado TEXT)")
            c.execute("INSERT INTO TORNEO (id_torneo, nombre, edicion, fecha_inicio) VALUES (1, 'Legacy Cup', 1, '2025-11-10')")
            c.execute("INSERT INTO PRUEBA (id_prueba, nombre, categoria, sexo, id_torneo) VALUES (1, '100m', 'Mayores', 'M', 1)")
            conn.commit()
        finally:
            conn.close()

        mgr = DatabaseManager(db_path)
        mgr.inicializar_base_de_datos()

        conn2 = sqlite3.connect(db_path)
        try:
            c = conn2.cursor()
            c.execute("SELECT id_fecha, nombre, fecha FROM FECHA_TORNEO WHERE id_torneo = 1")
            fecha_row = c.fetchone()
            assert fecha_row is not None
            assert fecha_row[1] == "Fecha 1"
            assert fecha_row[2] == "2025-11-10"

            c.execute("SELECT id_fecha FROM PRUEBA WHERE id_prueba = 1")
            assert c.fetchone()[0] == fecha_row[0]
        finally:
            conn2.close()
            gc.collect()


def test_exportar_excel_con_fechas_y_ranking(
    repo_torneo, repo_fecha, repo_prueba, repo_atleta, repo_participacion, repo_config_puntaje
):
    """Verifica que el Excel generado contenga las hojas 'Resultados' y 'Ranking General'."""
    torneo = repo_torneo.crear(Torneo(None, "Torneo Export", 1, "2026-06-01"))
    f1 = repo_fecha.obtener_por_torneo(torneo.id_torneo)[0]
    a1 = _crear_atleta(repo_atleta, "401", "Laura", "Diaz", "F", club="CEF")
    p1 = repo_prueba.crear(Prueba(None, "200m", "Mayores", "F", torneo.id_torneo, f1.id_fecha, "200m"))
    repo_participacion.inscribir_atleta(Participacion(None, a1.id_atleta, p1.id_prueba, "Final", 5))
    repo_participacion.cargar_resultado_por_dorsal(p1.id_prueba, 5, "Final", "00:25.40")

    exporter = ExcelExporter(repo_torneo, repo_prueba, repo_participacion, repo_fecha, repo_config_puntaje)
    with tempfile.TemporaryDirectory() as tmpdir:
        out_xlsx = os.path.join(tmpdir, "reporte.xlsx")
        exporter.generar_reporte_torneo(torneo.id_torneo, out_xlsx)
        assert os.path.exists(out_xlsx)

        wb = load_workbook(out_xlsx)
        assert "Resultados" in wb.sheetnames
        assert "Ranking General" in wb.sheetnames
        wb.close()


def test_utilidades_tiempo_y_escala():
    """Verifica el parseo de tiempos y la generación de escalas de puntaje."""
    assert parsear_tiempo_a_segundos("00:10.50") == 10.5
    assert parsear_tiempo_a_segundos("01:52.35") == 112.35
    assert parsear_tiempo_a_segundos("00:00.00") is None
    assert parsear_tiempo_a_segundos("---") is None
    assert generar_escala_puntajes(5, 10, 3) == [10, 7, 4, 1, 0]
    assert generar_escala_puntajes(10, 10, 1) == [10, 9, 8, 7, 6, 5, 4, 3, 2, 1]


def test_ui_torneos_y_puntajes_smoke(
    qtbot, repo_torneo, repo_fecha, repo_prueba, repo_atleta, repo_participacion, repo_config_puntaje
):
    """Prueba de humo de UI: instanciación de PuntajesView y TorneosView con pestaña Puntajes ocultable."""
    torneo = repo_torneo.crear(Torneo(None, "Torneo UI", 1, "2026-07-01"))

    vista_puntajes = PuntajesView(repo_config_puntaje)
    qtbot.addWidget(vista_puntajes)
    assert vista_puntajes.config_widget.spin_hasta.value() == 10

    vista_torneos = TorneosView(
        repo_torneo, repo_prueba, repo_atleta, repo_participacion, repo_fecha, repo_config_puntaje
    )
    qtbot.addWidget(vista_torneos)
    vista_torneos.tabla_torneos.selectRow(0)

    assert vista_torneos.torneo_seleccionado_id == torneo.id_torneo
    assert vista_torneos.btn_toggle_puntajes.isChecked() is False
    assert vista_torneos.tabs_torneo.count() == 2  # Fechas y Pruebas + Ranking General (Puntajes oculta)
    assert repo_config_puntaje.obtener_por_torneo(torneo.id_torneo).usar_global is True

    # Encender botón Puntajes -> usa personalizado y aparece la pestaña
    vista_torneos.btn_toggle_puntajes.setChecked(True)
    assert vista_torneos.tabs_torneo.count() == 3
    assert repo_config_puntaje.obtener_por_torneo(torneo.id_torneo).usar_global is False

    # Apagar botón Puntajes -> vuelve a global y desaparece la pestaña
    vista_torneos.btn_toggle_puntajes.setChecked(False)
    assert vista_torneos.tabs_torneo.count() == 2
    assert repo_config_puntaje.obtener_por_torneo(torneo.id_torneo).usar_global is True


def test_clonar_pruebas_y_atletas_en_nueva_fecha(
    qtbot, repo_torneo, repo_fecha, repo_prueba, repo_atleta, repo_participacion
):
    """Verifica la clonación de pruebas y atletas (sin tiempos) al crear una nueva fecha y la UI del diálogo."""
    torneo = repo_torneo.crear(Torneo(None, "Torneo Clon", 1, "2026-08-01"))
    f1 = repo_fecha.obtener_por_torneo(torneo.id_torneo)[0]

    a1 = _crear_atleta(repo_atleta, "501", "Carlos", "Rojas", "M")
    a2 = _crear_atleta(repo_atleta, "502", "Diego", "Silva", "M")

    p1 = repo_prueba.crear(Prueba(None, "100m Llanos", "Mayores", "M", torneo.id_torneo, f1.id_fecha, "100m"))
    repo_participacion.inscribir_atleta(Participacion(None, a1.id_atleta, p1.id_prueba, "Final", 10))
    repo_participacion.inscribir_atleta(Participacion(None, a2.id_atleta, p1.id_prueba, "Final", 11))
    repo_participacion.cargar_resultado_por_dorsal(p1.id_prueba, 10, "Final", "00:10.90")

    # 1. Clonar solo pruebas (sin atletas) a Fecha 2
    f2 = repo_fecha.crear(FechaTorneo(None, torneo.id_torneo, 2, "Fecha 2", "2026-08-08"))
    copiadas_f2 = repo_fecha.clonar_desde_fecha(f1.id_fecha, f2.id_fecha, copiar_atletas=False)
    assert copiadas_f2 == 1
    pruebas_f2 = repo_prueba.obtener_por_fecha(f2.id_fecha)
    assert len(pruebas_f2) == 1
    assert pruebas_f2[0].nombre == "100m Llanos"
    assert pruebas_f2[0].disciplina_wa == "100m"
    assert len(repo_participacion.obtener_resultados_prueba(pruebas_f2[0].id_prueba)) == 0

    # 2. Clonar pruebas + atletas a Fecha 3 (sin copiar resultados/tiempos)
    f3 = repo_fecha.crear(FechaTorneo(None, torneo.id_torneo, 3, "Fecha 3", "2026-08-15"))
    copiadas_f3 = repo_fecha.clonar_desde_fecha(f1.id_fecha, f3.id_fecha, copiar_atletas=True)
    assert copiadas_f3 == 1
    pruebas_f3 = repo_prueba.obtener_por_fecha(f3.id_fecha)
    inscritos_f3 = repo_participacion.obtener_resultados_prueba(pruebas_f3[0].id_prueba)
    assert len(inscritos_f3) == 2
    assert {r.id_atleta for r in inscritos_f3} == {a1.id_atleta, a2.id_atleta}
    assert all(r.resultado is None for r in inscritos_f3)

    # 3. Verificar dependencia entre checkboxes en NuevaFechaDialog
    dlg = NuevaFechaDialog(torneo.id_torneo, numero_sugerido=4, tiene_fecha_anterior=True)
    qtbot.addWidget(dlg)
    assert dlg.chk_copiar_pruebas.isChecked() is False
    assert dlg.chk_copiar_atletas.isEnabled() is False

    dlg.chk_copiar_pruebas.setChecked(True)
    assert dlg.chk_copiar_atletas.isEnabled() is True
    dlg.chk_copiar_atletas.setChecked(True)

    dlg.chk_copiar_pruebas.setChecked(False)
    assert dlg.chk_copiar_atletas.isEnabled() is False
    assert dlg.chk_copiar_atletas.isChecked() is False


def test_ranking_filtrado_por_prueba_y_combo_ui(
    qtbot, repo_torneo, repo_fecha, repo_prueba, repo_atleta, repo_participacion, repo_config_puntaje
):
    """Verifica el filtrado del ranking por prueba individual y la carga del combo de pruebas en la UI."""
    torneo = repo_torneo.crear(Torneo(None, "Torneo Pruebas", 1, "2026-09-01"))
    f1 = repo_fecha.obtener_por_torneo(torneo.id_torneo)[0]

    a1 = _crear_atleta(repo_atleta, "601", "Mario", "Paz", "M")
    a2 = _crear_atleta(repo_atleta, "602", "Lucas", "Vera", "M")

    p100 = repo_prueba.crear(Prueba(None, "100m Llanos", "Mayores", "M", torneo.id_torneo, f1.id_fecha, "100m"))
    p400 = repo_prueba.crear(Prueba(None, "400m Llanos", "Mayores", "M", torneo.id_torneo, f1.id_fecha, "400m"))

    # En 100m gana a1 (10 pts), segundo a2 (9 pts)
    repo_participacion.inscribir_atleta(Participacion(None, a1.id_atleta, p100.id_prueba, "Final", 1))
    repo_participacion.inscribir_atleta(Participacion(None, a2.id_atleta, p100.id_prueba, "Final", 2))
    repo_participacion.cargar_resultado_por_dorsal(p100.id_prueba, 1, "Final", "00:10.60")
    repo_participacion.cargar_resultado_por_dorsal(p100.id_prueba, 2, "Final", "00:10.90")

    # En 400m gana a2 (10 pts), a1 no corre
    repo_participacion.inscribir_atleta(Participacion(None, a2.id_atleta, p400.id_prueba, "Final", 2))
    repo_participacion.cargar_resultado_por_dorsal(p400.id_prueba, 2, "Final", "00:49.50")

    calc = RankingCalculator()
    _, filas_100, _ = calc.calcular_ranking_torneo(
        torneo.id_torneo, "Mayores", "M", repo_fecha, repo_prueba, repo_participacion, repo_config_puntaje,
        nombre_prueba="100m Llanos",
    )
    _, filas_400, _ = calc.calcular_ranking_torneo(
        torneo.id_torneo, "Mayores", "M", repo_fecha, repo_prueba, repo_participacion, repo_config_puntaje,
        nombre_prueba="400m Llanos",
    )
    _, filas_todas, _ = calc.calcular_ranking_torneo(
        torneo.id_torneo, "Mayores", "M", repo_fecha, repo_prueba, repo_participacion, repo_config_puntaje,
        nombre_prueba=None,
    )

    assert [(f.id_atleta, f.total_puntos) for f in filas_100] == [(a1.id_atleta, 10), (a2.id_atleta, 9)]
    assert [(f.id_atleta, f.total_puntos) for f in filas_400] == [(a2.id_atleta, 10)]
    assert [(f.id_atleta, f.total_puntos) for f in filas_todas] == [(a2.id_atleta, 19), (a1.id_atleta, 10)]

    # Verificar combo de pruebas en TorneosView
    vista = TorneosView(
        repo_torneo, repo_prueba, repo_atleta, repo_participacion, repo_fecha, repo_config_puntaje
    )
    qtbot.addWidget(vista)
    vista.tabla_torneos.selectRow(0)
    opciones = [vista.combo_rank_prueba.itemText(i) for i in range(vista.combo_rank_prueba.count())]
    assert opciones == ["Todas las pruebas", "100m Llanos", "400m Llanos"]
