## @file exporter.py
#  @brief Servicio para la generación de reportes en formato Excel (.xlsx) con fechas y ranking general.

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from core.logic import RankingCalculator
from database.repositories.config_puntaje_repository import ConfigPuntajeRepository
from database.repositories.fecha_torneo_repository import FechaTorneoRepository


class ExcelExporter:
    """
    @brief Genera reportes profesionales en Excel con resultados por fecha y ranking general acumulado.
    """

    def __init__(
        self,
        torneo_repo,
        prueba_repo,
        participacion_repo,
        fecha_repo=None,
        config_puntaje_repo=None,
    ):
        """
        @brief Constructor del exportador Excel.
        @param torneo_repo Repositorio de torneos.
        @param prueba_repo Repositorio de pruebas.
        @param participacion_repo Repositorio de participaciones.
        @param fecha_repo Repositorio de fechas del torneo (opcional).
        @param config_puntaje_repo Repositorio de configuración de puntajes (opcional).
        """
        self.torneo_repo = torneo_repo
        self.prueba_repo = prueba_repo
        self.participacion_repo = participacion_repo
        self.fecha_repo = fecha_repo or FechaTorneoRepository(torneo_repo.db)
        self.config_puntaje_repo = config_puntaje_repo or ConfigPuntajeRepository(torneo_repo.db)
        self.ranking_calc = RankingCalculator()

    def generar_reporte_torneo(self, id_torneo: int, path_archivo: str) -> None:
        """
        @brief Genera un archivo .xlsx con dos hojas: 'Resultados' (agrupado por fecha e instancia)
               y 'Ranking General' (agrupado por categoría y sexo).

        @param id_torneo ID del torneo a exportar.
        @param path_archivo Ruta de destino del archivo Excel.
        """
        torneo = self.torneo_repo.obtener_por_id(id_torneo)
        fechas = self.fecha_repo.obtener_por_torneo(id_torneo)

        wb = Workbook()
        ws = wb.active
        ws.title = "Resultados"

        # Estilos compartidos
        header_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        fecha_fill = PatternFill(start_color="34495E", end_color="34495E", fill_type="solid")
        table_header_fill = PatternFill(start_color="ECF0F1", end_color="ECF0F1", fill_type="solid")
        white_font = Font(color="FFFFFF", bold=True, size=14)
        fecha_font = Font(color="FFFFFF", bold=True, size=12)
        sub_header_font = Font(bold=True, size=11)
        border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin"),
        )

        row = 1
        # --- ENCABEZADO DEL TORNEO ---
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=5)
        cell_t = ws.cell(
            row=row,
            column=1,
            value=f"TORNEO: {torneo.nombre.upper()} (EDICIÓN {torneo.edicion}) - {torneo.fecha_inicio}",
        )
        cell_t.fill = header_fill
        cell_t.font = white_font
        cell_t.alignment = Alignment(horizontal="center")
        row += 2

        for fecha in fechas:
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=5)
            titulo_fecha = f"{fecha.nombre.upper()} ({fecha.fecha})" if fecha.fecha else fecha.nombre.upper()
            cell_f = ws.cell(row=row, column=1, value=titulo_fecha)
            cell_f.fill = fecha_fill
            cell_f.font = fecha_font
            cell_f.alignment = Alignment(horizontal="left")
            row += 1

            pruebas = self.prueba_repo.obtener_por_fecha(fecha.id_fecha)
            if not pruebas:
                ws.cell(row=row, column=1, value="Sin pruebas registradas en esta fecha.")
                row += 2
                continue

            for prueba in pruebas:
                sexo_str = "MASCULINO" if prueba.sexo == "M" else ("FEMENINO" if prueba.sexo == "F" else "MIXTO")
                base_info = f"PRUEBA: {prueba.nombre} - {prueba.categoria} - {sexo_str}"

                participantes = self.participacion_repo.obtener_resultados_prueba(prueba.id_prueba)
                grupos = {}
                for p in participantes:
                    grupos.setdefault(p.instancia, []).append(p)

                for instancia, atletas in grupos.items():
                    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=5)
                    ws.cell(row=row, column=1, value=f"{base_info} - {instancia.upper()}").font = sub_header_font
                    row += 1

                    headers = ["Pos", "Nombre", "Apellido", "Club", "Tiempo"]
                    for c, text in enumerate(headers, 1):
                        cell = ws.cell(row=row, column=c, value=text)
                        cell.font = Font(bold=True)
                        cell.fill = table_header_fill
                        cell.border = border
                    row += 1

                    for i, p in enumerate(atletas, 1):
                        pos = f"{i}" if p.resultado and p.resultado not in ("---", "00:00.00") else "-"
                        club = getattr(p, "club", "---") or "---"
                        datos = [pos, p.nombre, p.apellido, club, p.resultado if p.resultado else "---"]
                        for c, val in enumerate(datos, 1):
                            cell = ws.cell(row=row, column=c, value=val)
                            cell.border = border
                        row += 1
                    row += 1
            row += 1

        for col in range(1, 6):
            ws.column_dimensions[get_column_letter(col)].width = 20

        # --- SEGUNDA HOJA: RANKING GENERAL ---
        self._generar_hoja_ranking(
            wb,
            torneo,
            fechas,
            header_fill,
            fecha_fill,
            table_header_fill,
            white_font,
            fecha_font,
            border,
        )

        wb.save(path_archivo)

    def _generar_hoja_ranking(
        self,
        wb: Workbook,
        torneo,
        fechas,
        header_fill,
        fecha_fill,
        table_header_fill,
        white_font,
        fecha_font,
        border,
    ) -> None:
        """
        @brief Construye la hoja 'Ranking General' con tablas separadas por categoría y sexo.

        @param wb Libro de trabajo de Openpyxl.
        @param torneo Objeto Torneo exportado.
        @param fechas Lista de objetos FechaTorneo del torneo.
        @param header_fill Estilo de relleno del encabezado principal.
        @param fecha_fill Estilo de relleno de subtítulos de categoría/sexo.
        @param table_header_fill Estilo de relleno de encabezados de tabla.
        @param white_font Fuente blanca para encabezados principales.
        @param fecha_font Fuente blanca para subtítulos.
        @param border Borde fino de celdas.
        """
        ws_rank = wb.create_sheet(title="Ranking General")
        total_cols = 4 + len(fechas)

        row = 1
        ws_rank.merge_cells(start_row=row, start_column=1, end_row=row, end_column=total_cols)
        cell_t = ws_rank.cell(
            row=row,
            column=1,
            value=f"RANKING GENERAL - {torneo.nombre.upper()} (EDICIÓN {torneo.edicion})",
        )
        cell_t.fill = header_fill
        cell_t.font = white_font
        cell_t.alignment = Alignment(horizontal="center")
        row += 2

        combinaciones = self.prueba_repo.obtener_categorias_y_sexos_torneo(torneo.id_torneo)
        if not combinaciones:
            ws_rank.cell(row=row, column=1, value="No hay pruebas registradas para calcular el ranking.")
            return

        for categoria, sexo in combinaciones:
            nombres_pruebas = self.prueba_repo.obtener_nombres_pruebas_torneo(
                torneo.id_torneo, categoria=categoria, sexo=sexo
            )
            bloques = [(None, "GENERAL (TODAS LAS PRUEBAS)")] if len(nombres_pruebas) > 1 else []
            bloques.extend([(nombre, f"PRUEBA: {nombre.upper()}") for nombre in nombres_pruebas])

            for nombre_prueba, etiqueta_bloque in bloques:
                fechas_r, filas, config = self.ranking_calc.calcular_ranking_torneo(
                    id_torneo=torneo.id_torneo,
                    categoria=categoria,
                    sexo=sexo,
                    fecha_repo=self.fecha_repo,
                    prueba_repo=self.prueba_repo,
                    participacion_repo=self.participacion_repo,
                    config_repo=self.config_puntaje_repo,
                    nombre_prueba=nombre_prueba,
                )

                sexo_str = "MASCULINO" if sexo == "M" else ("FEMENINO" if sexo == "F" else "MIXTO")
                modo_str = "Tablas Húngaras WA" if config.modo == "WA" else "Por Posición"
                ws_rank.merge_cells(start_row=row, start_column=1, end_row=row, end_column=total_cols)
                cell_sub = ws_rank.cell(
                    row=row,
                    column=1,
                    value=f"CATEGORÍA: {categoria} - {sexo_str} - {etiqueta_bloque}  ({modo_str})",
                )
                cell_sub.fill = fecha_fill
                cell_sub.font = fecha_font
                row += 1

                headers = ["Pos", "Atleta", "Club"] + [f.nombre for f in fechas_r] + ["Total Puntos"]
                for c, text in enumerate(headers, 1):
                    cell = ws_rank.cell(row=row, column=c, value=text)
                    cell.font = Font(bold=True)
                    cell.fill = table_header_fill
                    cell.border = border
                    cell.alignment = Alignment(horizontal="center")
                row += 1

                if not filas:
                    ws_rank.merge_cells(start_row=row, start_column=1, end_row=row, end_column=total_cols)
                    ws_rank.cell(row=row, column=1, value="Sin resultados de Final registrados.")
                    row += 2
                    continue

                for fila in filas:
                    valores = (
                        [fila.posicion, f"{fila.apellido}, {fila.nombre}", fila.club or "---"]
                        + [fila.puntos_por_fecha.get(f.id_fecha, 0) for f in fechas_r]
                        + [fila.total_puntos]
                    )
                    for c, val in enumerate(valores, 1):
                        cell = ws_rank.cell(row=row, column=c, value=val)
                        cell.border = border
                        if c == 1 or c >= 4:
                            cell.alignment = Alignment(horizontal="center")
                        if c == len(valores):
                            cell.font = Font(bold=True)
                    row += 1
                row += 1

        ws_rank.column_dimensions["A"].width = 8
        ws_rank.column_dimensions["B"].width = 28
        ws_rank.column_dimensions["C"].width = 20
        for col in range(4, total_cols + 1):
            ws_rank.column_dimensions[get_column_letter(col)].width = 15
