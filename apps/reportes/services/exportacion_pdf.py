"""Servicios de exportación del Reporte General Ejecutivo a PDF usando ReportLab."""
import io
from datetime import datetime

from django.http import HttpResponse

from reportlab.lib import colors
from reportlab.lib.colors import HexColor, white, black
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak,
    KeepTogether,
)
from reportlab.graphics.shapes import Drawing, String, Rect, Line, Group
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.textlabels import Label
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ── Colores institucionales SENA ──────────────────────────────────────────
SENA_VERDE = HexColor('#39A900')
SENA_VERDE_OSCURO = HexColor('#2D7A00')
SENA_AZUL = HexColor('#0067B1')
SENA_NARANJA = HexColor('#F57C00')
SENA_AMARILLO = HexColor('#F9A825')
SENA_ROJO = HexColor('#C62828')
SENA_MORADO = HexColor('#7B1FA2')
SENA_GRIS = HexColor('#555555')
SENA_GRIS_CLARO = HexColor('#F2F2F2')
SENA_BG_LIGHT = HexColor('#EEF8E7')

PALETA = ['#39A900', '#0067B1', '#F57C00', '#F9A825', '#C62828',
          '#7B1FA2', '#00838F', '#5D4037', '#455A64', '#2E7D32',
          '#1565C0', '#EF6C00', '#AD1457', '#00695C', '#6A1B9A']


def _path_logo():
    """Devuelve la ruta del logo SENA si existe."""
    from pathlib import Path
    from django.conf import settings
    static = Path(
        settings.STATICFILES_DIRS[0]
        if hasattr(settings, 'STATICFILES_DIRS') and settings.STATICFILES_DIRS
        else (settings.BASE_DIR / 'static')
    )
    for name in ['logo-sena-verde.png', 'logo-sena.png', 'logo-sena.svg', 'sena_logo.png']:
        p = static / 'img' / name
        if p.exists():
            return str(p)
    return None


def _estilos():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name='TituloPortada', textColor=SENA_VERDE, fontName='Helvetica-Bold',
        fontSize=26, leading=32, alignment=1, spaceAfter=12,
    ))
    styles.add(ParagraphStyle(
        name='SubtituloPortada', textColor=SENA_AZUL, fontName='Helvetica-Bold',
        fontSize=14, leading=18, alignment=1, spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        name='SeccionH2', textColor=white, fontName='Helvetica-Bold',
        fontSize=13, leading=16, alignment=0,
    ))
    styles.add(ParagraphStyle(
        name='SeccionH3', textColor=SENA_VERDE_OSCURO, fontName='Helvetica-Bold',
        fontSize=11, leading=14, alignment=0, spaceBefore=6, spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name='Celda', textColor=black, fontName='Helvetica',
        fontSize=8, leading=10,
    ))
    styles.add(ParagraphStyle(
        name='CeldaBold', textColor=black, fontName='Helvetica-Bold',
        fontSize=8, leading=10,
    ))
    styles.add(ParagraphStyle(
        name='CeldaHeader', textColor=white, fontName='Helvetica-Bold',
        fontSize=9, leading=11, alignment=1,
    ))
    styles.add(ParagraphStyle(
        name='KpiValor', textColor=SENA_AZUL, fontName='Helvetica-Bold',
        fontSize=10, leading=12, alignment=1,
    ))
    styles.add(ParagraphStyle(
        name='PiePagina', textColor=SENA_GRIS, fontName='Helvetica',
        fontSize=7, leading=9, alignment=1,
    ))
    styles.add(ParagraphStyle(
        name='AnexoTitulo', textColor=SENA_VERDE_OSCURO, fontName='Helvetica-Bold',
        fontSize=10, leading=12, alignment=1, spaceAfter=2,
    ))
    return styles


def _tabla_basica(encabezados, filas, col_widths=None, styles=None):
    """Construye una Table con estilo institucional."""
    if styles is None:
        styles = _estilos()

    datos = [[Paragraph(str(h), styles['CeldaHeader']) for h in encabezados]]
    for fila in filas:
        datos.append([Paragraph(str(c) if c is not None else '', styles['Celda']) for c in fila])

    tabla = Table(datos, colWidths=col_widths, repeatRows=1, hAlign='LEFT')
    estilo = [
        ('BACKGROUND', (0, 0), (-1, 0), SENA_VERDE),
        ('TEXTCOLOR', (0, 0), (-1, 0), white),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, SENA_GRIS),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, SENA_GRIS_CLARO]),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]
    tabla.setStyle(TableStyle(estilo))
    return tabla


def _bloque_seccion(titulo, styles):
    """Crea una banda de sección con fondo verde y texto blanco."""
    celda = Paragraph(titulo, styles['SeccionH2'])
    t = Table([[celda]], colWidths=[277 * mm])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), SENA_VERDE),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    return t


def _construir_portada(story, styles, evento):
    """Portada del reporte."""
    logo_path = _path_logo()
    if logo_path:
        try:
            story.append(Spacer(1, 30 * mm))
            story.append(Image(logo_path, width=45 * mm, height=45 * mm, hAlign='CENTER'))
        except Exception:
            story.append(Spacer(1, 60 * mm))
    else:
        story.append(Spacer(1, 60 * mm))

    story.append(Spacer(1, 18 * mm))
    story.append(Paragraph('REPORTE GENERAL EJECUTIVO', styles['TituloPortada']))
    story.append(Spacer(1, 6 * mm))

    if evento:
        story.append(Paragraph(evento.nombre or '', styles['SubtituloPortada']))
        fecha_txt = ''
        if evento.fecha_inicio:
            fecha_txt = evento.fecha_inicio.strftime('%d/%m/%Y')
            if evento.fecha_fin:
                fecha_txt += f' - {evento.fecha_fin.strftime("%d/%m/%Y")}'
        if fecha_txt:
            story.append(Paragraph(fecha_txt, styles['SubtituloPortada']))
        if evento.lugar or evento.municipio:
            lugar = ', '.join(filter(None, [evento.lugar, evento.municipio]))
            story.append(Paragraph(lugar, styles['SubtituloPortada']))
    else:
        story.append(Paragraph('Sin evento activo', styles['SubtituloPortada']))

    story.append(Spacer(1, 25 * mm))
    story.append(Paragraph(
        f'Generado: {datetime.now().strftime("%d/%m/%Y %H:%M")}',
        styles['SubtituloPortada'],
    ))
    story.append(PageBreak())


def _construir_kpis(story, styles, evento):
    """Tabla de KPIs."""
    from apps.personas.models import Persona
    from apps.asistencia.models import AsistenciaEvento
    from apps.refrigerios.models import EntregaServicio
    from apps.certificados.models import CertificadoProyecto
    from apps.proyectos.models import Proyecto, Aprendiz
    from apps.instituciones.models import InstitucionEducativa
    from apps.programas.models import ProgramaTecnico

    story.append(_bloque_seccion('INDICADORES CLAVE DE DESEMPEÑO (KPIs)', styles))
    story.append(Spacer(1, 3 * mm))

    total_personas = Persona.objects.filter(activo=True).count()
    total_asistentes = (
        AsistenciaEvento.objects.filter(evento=evento).count()
        if evento else AsistenciaEvento.objects.count()
    )
    total_ausentes = max(total_personas - total_asistentes, 0)
    # Refrigerios solo para aprendices.
    total_refrigerios = (
        EntregaServicio.objects.filter(evento=evento, persona__tipo_persona='APRENDIZ').count()
        if evento else EntregaServicio.objects.filter(persona__tipo_persona='APRENDIZ').count()
    )
    # Certificados por proyecto (1 por proyecto), solo entregados.
    total_certificados = (
        CertificadoProyecto.objects.filter(evento=evento, estado='ENTREGADO').count()
        if evento else CertificadoProyecto.objects.filter(estado='ENTREGADO').count()
    )
    total_proyectos = (
        Proyecto.objects.filter(evento=evento).count()
        if evento else Proyecto.objects.count()
    )
    total_aprendices = (
        Aprendiz.objects.filter(proyecto__evento=evento).count()
        if evento else Aprendiz.objects.count()
    )
    if evento:
        inst_ids = Proyecto.objects.filter(evento=evento).values_list('institucion_id', flat=True)
        prog_ids = Proyecto.objects.filter(evento=evento).values_list('programa_id', flat=True)
        total_instituciones = InstitucionEducativa.objects.filter(id__in=inst_ids).count()
        total_programas = ProgramaTecnico.objects.filter(id__in=prog_ids).count()
    else:
        total_instituciones = InstitucionEducativa.objects.count()
        total_programas = ProgramaTecnico.objects.count()
    pct_asistencia = (
        f'{(total_asistentes / total_personas * 100):.1f}%'
        if total_personas > 0 else '0%'
    )

    filas = [
        ['Evento', evento.nombre if evento else 'Sin evento activo'],
        ['Total Personas Registradas', total_personas],
        ['Total Asistentes', total_asistentes],
        ['Total Ausentes', total_ausentes],
        ['% Asistencia', pct_asistencia],
        ['Total Refrigerios Entregados', total_refrigerios],
        ['Total Certificados Entregados', total_certificados],
        ['Total Proyectos', total_proyectos],
        ['Total Aprendices', total_aprendices],
        ['Total Instituciones Educativas', total_instituciones],
        ['Total Programas Técnicos', total_programas],
    ]

    datos = [[Paragraph('Indicador', styles['CeldaHeader']), Paragraph('Valor', styles['CeldaHeader'])]]
    for indicador, valor in filas:
        datos.append([
            Paragraph(str(indicador), styles['CeldaBold']),
            Paragraph(str(valor), styles['KpiValor']),
        ])

    tabla = Table(datos, colWidths=[160 * mm, 117 * mm], repeatRows=1, hAlign='LEFT')
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), SENA_VERDE),
        ('TEXTCOLOR', (0, 0), (-1, 0), white),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, SENA_GRIS),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, SENA_GRIS_CLARO]),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(tabla)
    story.append(PageBreak())


def _construir_por_institucion(story, styles, evento):
    """Tabla de proyectos y aprendices por institución (solo participantes)."""
    from apps.proyectos.models import Proyecto, Aprendiz

    story.append(_bloque_seccion('DISTRIBUCIÓN POR INSTITUCIÓN EDUCATIVA', styles))
    story.append(Spacer(1, 3 * mm))

    # Solo instituciones que tienen proyectos en el evento.
    inst_ids = (
        Proyecto.objects.filter(evento=evento).values_list('institucion_id', flat=True).distinct()
        if evento else Proyecto.objects.values_list('institucion_id', flat=True).distinct()
    )
    from apps.instituciones.models import InstitucionEducativa
    qs_inst = InstitucionEducativa.objects.filter(id__in=list(inst_ids)).order_by('nombre')

    filas = []
    for i, inst in enumerate(qs_inst, 1):
        n_proy = Proyecto.objects.filter(institucion=inst, evento=evento).count() if evento else 0
        n_apr = (
            Aprendiz.objects.filter(proyecto__institucion=inst, proyecto__evento=evento).count()
            if evento else 0
        )
        filas.append([i, inst.nombre or '', n_proy, n_apr])

    tabla = _tabla_basica(
        ['#', 'Institución Educativa', '# Proyectos', '# Aprendices'],
        filas,
        col_widths=[10 * mm, 150 * mm, 40 * mm, 40 * mm],
        styles=styles,
    )
    story.append(tabla)


def _construir_grafico_instituciones(story, styles, evento):
    """Gráfico de barras: proyectos por institución (solo participantes)."""
    from apps.proyectos.models import Proyecto

    inst_ids = (
        Proyecto.objects.filter(evento=evento).values_list('institucion_id', flat=True).distinct()
        if evento else Proyecto.objects.values_list('institucion_id', flat=True).distinct()
    )
    from apps.instituciones.models import InstitucionEducativa
    qs_inst = InstitucionEducativa.objects.filter(id__in=list(inst_ids)).order_by('nombre')

    labels = []
    data = []
    for inst in qs_inst:
        n = Proyecto.objects.filter(institucion=inst, evento=evento).count() if evento else 0
        if n > 0:
            labels.append((inst.nombre or '')[:18])
            data.append(n)

    if not data:
        return

    d = Drawing(277 * mm, 100 * mm)
    bc = VerticalBarChart()
    bc.x = 50
    bc.y = 30
    bc.height = 80 * mm
    bc.width = 220 * mm
    bc.data = [data]
    bc.categoryAxis.categoryNames = labels
    bc.categoryAxis.labels.angle = 45
    bc.categoryAxis.labels.dy = -2
    bc.categoryAxis.labels.fontSize = 7
    bc.categoryAxis.labels.boxAnchor = 'n'
    bc.valueAxis.valueMin = 0
    bc.valueAxis.valueMax = max(data) + 1
    bc.valueAxis.valueStep = 1
    bc.valueAxis.labels.fontSize = 8
    bc.bars[0].fillColor = SENA_VERDE
    bc.bars.strokeColor = SENA_VERDE_OSCURO
    bc.barWidth = 6
    d.add(bc)

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph('Gráfico: Proyectos por Institución Educativa', styles['SeccionH3']))
    story.append(d)
    story.append(PageBreak())


def _construir_por_programa(story, styles, evento):
    """Tabla de proyectos y aprendices por programa técnico (solo participantes)."""
    from apps.programas.models import ProgramaTecnico
    from apps.proyectos.models import Proyecto, Aprendiz

    story.append(_bloque_seccion('DISTRIBUCIÓN POR PROGRAMA TÉCNICO', styles))
    story.append(Spacer(1, 3 * mm))

    # Solo programas que tienen proyectos en el evento.
    prog_ids = (
        Proyecto.objects.filter(evento=evento).values_list('programa_id', flat=True).distinct()
        if evento else Proyecto.objects.values_list('programa_id', flat=True).distinct()
    )
    qs_prog = ProgramaTecnico.objects.filter(id__in=list(prog_ids)).order_by('nombre')

    filas = []
    for i, prog in enumerate(qs_prog, 1):
        n_proy = Proyecto.objects.filter(programa=prog, evento=evento).count() if evento else 0
        n_apr = (
            Aprendiz.objects.filter(proyecto__programa=prog, proyecto__evento=evento).count()
            if evento else 0
        )
        filas.append([i, prog.nombre or '', prog.codigo or '', n_proy, n_apr])

    tabla = _tabla_basica(
        ['#', 'Programa Técnico', 'Código', '# Proyectos', '# Aprendices'],
        filas,
        col_widths=[10 * mm, 120 * mm, 40 * mm, 40 * mm, 40 * mm],
        styles=styles,
    )
    story.append(tabla)


def _construir_grafico_programas(story, styles, evento):
    """Gráfico de barras: proyectos por programa técnico (solo participantes)."""
    from apps.proyectos.models import Proyecto
    from apps.programas.models import ProgramaTecnico

    prog_ids = (
        Proyecto.objects.filter(evento=evento).values_list('programa_id', flat=True).distinct()
        if evento else Proyecto.objects.values_list('programa_id', flat=True).distinct()
    )
    qs_prog = ProgramaTecnico.objects.filter(id__in=list(prog_ids)).order_by('nombre')

    labels = []
    data = []
    for prog in qs_prog:
        n = Proyecto.objects.filter(programa=prog, evento=evento).count() if evento else 0
        if n > 0:
            labels.append((prog.nombre or '')[:20])
            data.append(n)

    if not data:
        return

    d = Drawing(277 * mm, 100 * mm)
    bc = VerticalBarChart()
    bc.x = 50
    bc.y = 30
    bc.height = 80 * mm
    bc.width = 220 * mm
    bc.data = [data]
    bc.categoryAxis.categoryNames = labels
    bc.categoryAxis.labels.angle = 45
    bc.categoryAxis.labels.dy = -2
    bc.categoryAxis.labels.fontSize = 7
    bc.categoryAxis.labels.boxAnchor = 'n'
    bc.valueAxis.valueMin = 0
    bc.valueAxis.valueMax = max(data) + 1
    bc.valueAxis.valueStep = 1
    bc.valueAxis.labels.fontSize = 8
    bc.bars[0].fillColor = SENA_AZUL
    bc.bars.strokeColor = SENA_AZUL
    bc.barWidth = 6
    d.add(bc)

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph('Gráfico: Proyectos por Programa Técnico', styles['SeccionH3']))
    story.append(d)
    story.append(PageBreak())


def _construir_proyectos(story, styles, evento):
    """Tabla de proyectos."""
    from apps.proyectos.models import Proyecto

    story.append(_bloque_seccion('PROYECTOS REGISTRADOS', styles))
    story.append(Spacer(1, 3 * mm))

    qs = Proyecto.objects.select_related(
        'ficha', 'institucion', 'programa', 'instructor_responsable', 'evento',
    )
    if evento:
        qs = qs.filter(evento=evento)
    qs = qs.order_by('codigo')

    filas = []
    for i, p in enumerate(qs, 1):
        instructor = ''
        if p.instructor_responsable_id and p.instructor_responsable and p.instructor_responsable.persona:
            instructor = p.instructor_responsable.persona.nombre_completo or ''
        filas.append([
            i,
            p.codigo or '',
            p.nombre or '',
            p.institucion.nombre if p.institucion_id else '',
            p.programa.nombre if p.programa_id else '',
            instructor,
            p.get_estado_display() or p.estado,
        ])

    tabla = _tabla_basica(
        ['#', 'Código', 'Proyecto', 'Institución', 'Programa', 'Instructor', 'Estado'],
        filas,
        col_widths=[10 * mm, 28 * mm, 75 * mm, 60 * mm, 50 * mm, 50 * mm, 22 * mm],
        styles=styles,
    )
    story.append(tabla)
    story.append(PageBreak())


def _construir_anexos(story, styles, evento):
    """Sección de anexos fotográficos con marcos para pegar fotos.

    Cada marco es un recuadro (área de foto) + línea para descripción.
    Se generan 2 columnas x 2 filas por página, en 3 páginas = 12 espacios.
    """
    story.append(_bloque_seccion('ANEXOS FOTOGRÁFICOS', styles))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        'Espacio para la integración de evidencias fotográficas del evento. '
        'Pegar imágenes en los recuadros y registrar su descripción.',
        styles['Celda'],
    ))
    story.append(Spacer(1, 4 * mm))

    ancho_marco = 130 * mm
    alto_foto = 60 * mm
    alto_desc = 8 * mm
    num_paginas_anexo = 3

    foto_idx = 1
    for _ in range(num_paginas_anexo):
        # Una sola tabla grande de 2 columnas x 2 filas (cada celda = marco).
        celdas = []
        for _ in range(2):
            fila = []
            for _ in range(2):
                # Marco = tabla interna: título, foto, descripción.
                interno = Table(
                    [[Paragraph(f'Foto {foto_idx}', styles['AnexoTitulo'])],
                     [''],
                     ['']],
                    colWidths=[ancho_marco],
                    rowHeights=[8 * mm, alto_foto, alto_desc],
                )
                interno.setStyle(TableStyle([
                    ('BOX', (0, 1), (0, 1), 1, SENA_GRIS),
                    ('BACKGROUND', (0, 1), (0, 1), HexColor('#FAFAFA')),
                    ('LINEBELOW', (0, 2), (0, 2), 0.5, SENA_GRIS),
                    ('ALIGN', (0, 0), (0, 0), 'CENTER'),
                    ('VALIGN', (0, 1), (0, 1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 1),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
                ]))
                fila.append(interno)
                foto_idx += 1
            celdas.append(fila)

        pagina = Table(
            celdas,
            colWidths=[ancho_marco, ancho_marco],
            rowHeights=[alto_foto + alto_desc + 12 * mm, alto_foto + alto_desc + 12 * mm],
        )
        pagina.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(pagina)
        story.append(PageBreak())


def _evento_activo():
    from apps.eventos.models import Evento
    return Evento.objects.filter(activo=True).order_by('-fecha_inicio').first()


def _pie_pagina(canvas, doc):
    """Dibuja el pie de página en cada página."""
    canvas.saveState()
    canvas.setFont('Helvetica', 7)
    canvas.setFillColor(SENA_GRIS)
    page_num = canvas.getPageNumber()
    canvas.drawCentredString(
        landscape(A4)[0] / 2, 10 * mm,
        f'SENA Regional Guajira · VI Feria de Proyectos Productivos · Página {page_num}',
    )
    canvas.restoreState()


def reporte_general_pdf(evento=None):
    """Genera el Reporte General Ejecutivo en PDF (formato ejecutivo listo para impresión).

    Contenido: Portada · KPIs · Por Institución (tabla + gráfico) ·
    Por Programa (tabla + gráfico) · Proyectos · Anexos fotográficos.
    """
    if evento is None:
        evento = _evento_activo()

    styles = _estilos()
    story = []

    _construir_portada(story, styles, evento)
    _construir_kpis(story, styles, evento)
    _construir_por_institucion(story, styles, evento)
    _construir_grafico_instituciones(story, styles, evento)
    _construir_por_programa(story, styles, evento)
    _construir_grafico_programas(story, styles, evento)
    _construir_proyectos(story, styles, evento)
    _construir_anexos(story, styles, evento)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title='Reporte General Ejecutivo',
        author='SENA Regional Guajira',
    )
    doc.build(story, onFirstPage=_pie_pagina, onLaterPages=_pie_pagina)

    buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = (
        f'inline; filename="reporte_general_{datetime.now():%Y%m%d_%H%M}.pdf"'
    )
    return response
