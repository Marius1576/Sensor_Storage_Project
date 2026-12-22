import json
import os

from docx import Document
from docx.shared import Mm, Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DOCX = os.path.join(ROOT, "docs", os.environ.get("REPORT_FILENAME", "poyasnitelnaya_zapiska.docx"))
MEAS = os.path.join(ROOT, "measurements", "measurement_results.json")


def set_run_font(run, size=14, bold=False, italic=False, underline=False, name="Times New Roman"):
    run.font.name = name
    run._element.rPr.rFonts.set(qn('w:eastAsia'), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.underline = underline


def set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=1.25, before=0, after=0, line_spacing=1.5, keep=False):
    pf = p.paragraph_format
    pf.alignment = align
    pf.first_line_indent = Cm(indent_cm)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line_spacing
    pf.keep_with_next = keep


def add_para(doc, text="", size=14, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=1.25, before=0, after=0, line_spacing=1.5, keep=False, style="Normal", caps=False):
    p = doc.add_paragraph(style=style)
    set_para_format(p, align=align, indent_cm=indent_cm, before=before, after=after, line_spacing=line_spacing, keep=keep)
    if text:
        run = p.add_run(text)
        set_run_font(run, size=size, bold=bold, italic=italic)
        run.font.all_caps = caps
    return p


def add_empty(doc, n=1):
    for _ in range(n):
        add_para(doc, "", indent_cm=0, before=0, after=0)


def add_heading_like(doc, text, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=1.25, caps=False, before=0, after=0, space_after_pt=6, page_break_before=False):
    p = doc.add_paragraph()
    if page_break_before:
        p.paragraph_format.page_break_before = True
    set_para_format(p, align=align, indent_cm=indent_cm, before=before, after=space_after_pt, line_spacing=1.5)
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold)
    run.font.all_caps = caps
    return p


def add_center(doc, text, size=14, bold=False, caps=False, indent_cm=0, before=0, after=0, line_spacing=1.5):
    return add_para(doc, text, size=size, bold=bold, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=indent_cm, before=before, after=after, line_spacing=line_spacing, caps=caps)


def setup_document():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Mm(30)
    section.right_margin = Mm(10)
    section.top_margin = Mm(20)
    section.bottom_margin = Mm(20)
    section.footer_distance = Mm(10)

    style = doc.styles['Normal']
    style.font.name = 'Times New Roman'
    style._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    style.font.size = Pt(14)
    pf = style.paragraph_format
    pf.line_spacing = 1.5
    pf.first_line_indent = Cm(1.25)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return doc


def add_page_number_field(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Cm(0)
    fldChar1 = OxmlElement('w:fldChar')
    fldChar1.set(qn('w:fldCharType'), 'begin')
    instrText = OxmlElement('w:instrText')
    instrText.set(qn('xml:space'), 'preserve')
    instrText.text = 'PAGE'
    fldChar2 = OxmlElement('w:fldChar')
    fldChar2.set(qn('w:fldCharType'), 'separate')
    fldChar3 = OxmlElement('w:t')
    fldChar3.text = ''
    fldChar4 = OxmlElement('w:fldChar')
    fldChar4.set(qn('w:fldCharType'), 'end')

    for element in (fldChar1, instrText, fldChar2, fldChar3, fldChar4):
        run = paragraph.add_run()
        set_run_font(run, size=14)
        run._element.append(element)


def configure_page_numbers(doc):
    # Титульный лист без номера, остальные страницы — номер снизу по центру.
    section = doc.sections[0]
    section.different_first_page_header_footer = True

    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.clear()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    add_page_number_field(p)

    first_footer = section.first_page_footer
    first_footer.is_linked_to_previous = False
    fp = first_footer.paragraphs[0] if first_footer.paragraphs else first_footer.add_paragraph()
    fp.clear()
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.first_line_indent = Cm(0)


def add_table(doc, headers, rows, col_widths=None, caption=None, caption_before=True):
    if caption and caption_before:
        add_para(doc, caption, size=12, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, before=6, after=3, line_spacing=1.0)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    hdr_cells = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = h
        for para in hdr_cells[i].paragraphs:
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            para.paragraph_format.first_line_indent = Cm(0)
            para.paragraph_format.line_spacing = 1.0
            para.paragraph_format.space_before = Pt(2)
            para.paragraph_format.space_after = Pt(2)
            for run in para.runs:
                set_run_font(run, size=12, bold=True)
    for row in rows:
        row_cells = t.add_row().cells
        for i, val in enumerate(row):
            row_cells[i].text = str(val)
            for para in row_cells[i].paragraphs:
                para.paragraph_format.first_line_indent = Cm(0)
                para.paragraph_format.line_spacing = 1.0
                para.paragraph_format.space_before = Pt(2)
                para.paragraph_format.space_after = Pt(2)
                para.alignment = WD_ALIGN_PARAGRAPH.LEFT
                for run in para.runs:
                    set_run_font(run, size=12, bold=False)
    doc.add_paragraph()
    last = doc.paragraphs[-1]
    last.paragraph_format.space_before = Pt(0)
    last.paragraph_format.space_after = Pt(0)
    last.paragraph_format.first_line_indent = Cm(0)
    return t


def add_picture(doc, path, width_mm=160, caption=None):
    if caption:
        add_para(doc, caption, size=12, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, before=6, after=3, line_spacing=1.0)
    p = doc.add_paragraph()
    if os.path.exists(path):
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(6)
        run = p.add_run()
        run.add_picture(path, width=Mm(width_mm))
    else:
        add_para(doc, f"[Рисунок не найден: {os.path.basename(path)}]", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0)
    return p


def add_figure_caption(doc, text):
    return add_para(doc, text, size=12, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, before=0, after=6, line_spacing=1.0)


def add_list_item(doc, text, level=0, bullet="–"):
    p = doc.add_paragraph()
    indent = 1.25 + level * 0.75
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=indent, before=0, after=0, line_spacing=1.5)
    p.paragraph_format.left_indent = Cm(indent)
    p.paragraph_format.first_line_indent = Cm(-0.6)
    run = p.add_run(f"{bullet} {text}")
    set_run_font(run, size=14)
    return p


def add_numbered_subheading(doc, text):
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=1.25, before=6, after=6, line_spacing=1.5)
    run = p.add_run(text)
    set_run_font(run, size=14, bold=True)
    return p


def build_title_page(doc):
    lines = [
        ("Федеральное государственное образовательное бюджетное", 14, False),
        ("учреждение высшего образования", 14, False),
        ("«Финансовый университет при Правительстве Российской Федерации»", 14, False),
        ("(Финансовый университет)", 14, False),
        ("Департамент анализа данных, принятия решений и финансовых технологий", 14, False),
        ("КУРСОВАЯ РАБОТА", 16, True),
        ("по дисциплине «Экология данных»", 14, False),
        ("на тему:", 14, False),
        ("«Система хранения показаний датчиков промышленного предприятия с многоуровневым прореживанием»", 14, True),
    ]
    for text, size, bold in lines:
        add_center(doc, text, size=size, bold=bold, indent_cm=0, line_spacing=1.2)

    add_empty(doc, 3)

    p = add_para(doc, "Выполнил(а):", size=14, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, line_spacing=1.2)
    p.paragraph_format.left_indent = Cm(9)
    p = add_para(doc, "студент(ка) группы ____________________", size=14, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, line_spacing=1.2)
    p.paragraph_format.left_indent = Cm(9)
    p = add_para(doc, "__________________________________________", size=14, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, line_spacing=1.2)
    p.paragraph_format.left_indent = Cm(9)
    p = add_para(doc, "(ФИО)", size=12, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, line_spacing=1.2)
    p.paragraph_format.left_indent = Cm(12)
    add_empty(doc, 1)
    p = add_para(doc, "Проверил(а):", size=14, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, line_spacing=1.2)
    p.paragraph_format.left_indent = Cm(9)
    p = add_para(doc, "__________________________________________", size=14, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, line_spacing=1.2)
    p.paragraph_format.left_indent = Cm(9)
    p = add_para(doc, "(Эбрахим А.)", size=12, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0, line_spacing=1.2)
    p.paragraph_format.left_indent = Cm(12)

    add_empty(doc, 3)
    add_center(doc, "Москва 2026", size=14, bold=False, indent_cm=0, line_spacing=1.2)
    doc.add_page_break()


def build_toc(doc):
    add_heading_like(doc, "Оглавление", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, caps=True, before=0, after=6)
    toc_items = [
        ("ВВЕДЕНИЕ", "3"),
        ("ГЛАВА 1. ТЕОРЕТИЧЕСКИЕ ОСНОВЫ ХРАНЕНИЯ И ПРОРЕЖИВАНИЯ ДАННЫХ ДАТЧИКОВ", "5"),
        ("1.1. Анализ предметной области с позиций экологии данных", "5"),
        ("1.2. Особенности данных промышленных датчиков и требования к их хранению", "6"),
        ("1.3. Обзор методов прореживания временных рядов", "8"),
        ("1.4. Обзор существующих решений", "10"),
        ("ГЛАВА 2. ПРОЕКТИРОВАНИЕ И РЕАЛИЗАЦИЯ СИСТЕМЫ", "13"),
        ("2.1. Постановка задачи и выбор архитектуры", "13"),
        ("2.2. Методика расчёта метрик и обоснование весов", "14"),
        ("2.3. Проектирование базы данных и структуры классов", "16"),
        ("2.4. Реализация сервера, клиента и интерфейса", "19"),
        ("2.5. Обеспечение безопасности", "20"),
        ("2.6. Результаты измерений и оценка эффективности", "22"),
        ("2.7. Трудности при разработке и принятые решения", "25"),
        ("2.8. Предложенные меры по улучшению экологии данных", "26"),
        ("ЗАКЛЮЧЕНИЕ", "28"),
        ("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "30"),
        ("ПРИЛОЖЕНИЕ", "32"),
    ]
    for title, page in toc_items:
        p = doc.add_paragraph()
        indent = 0 if (title.startswith("ГЛАВА") or title.startswith("ВВЕДЕНИЕ") or title.startswith("ЗАКЛЮЧЕНИЕ")
                       or title.startswith("СПИСОК") or title.startswith("ПРИЛОЖЕНИЕ")) else 0.5
        bold = indent == 0
        set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=0, before=0, after=0, line_spacing=1.5)
        p.paragraph_format.left_indent = Cm(indent)
        p.paragraph_format.tab_stops.clear_all()
        p.paragraph_format.tab_stops.add_tab_stop(Cm(16.5))
        run = p.add_run(title)
        set_run_font(run, size=14, bold=bold)
        run2 = p.add_run("\t" + page)
        set_run_font(run2, size=14, bold=bold)
    doc.add_page_break()


def body_intro(doc):
    add_heading_like(doc, "ВВЕДЕНИЕ", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, caps=True, before=0, after=6)
    paras = [
        "Показания одного и того же датчика нужны с разной подробностью. При выяснении причин остановки оборудования важно восстановить последовательность изменений за несколько секунд. Для сравнения расхода за месяц обычно достаточно суточных итогов. Если оба запроса обслуживаются по исходным измерениям, база годами хранит детализацию, которая требуется лишь для части задач.",
        "Актуальность работы связана с ростом такого архива: 500 датчиков при опросе раз в секунду формируют около 15,8 млрд записей за год. Частота поступления известна заранее, но срок полезного использования отдельных показаний зависит от назначения данных. В подходе экологии данных [1] это требует согласовать накопление информации с её дальнейшим использованием. В работе рассматривается один способ такого согласования: свежие показания сохраняются полностью, а для более давних периодов остаются агрегаты с последовательно увеличивающимся интервалом.",
        "Цель работы — разработать систему хранения показаний датчиков промышленного предприятия с многоуровневым прореживанием, обеспечивающую сокращение объёма хранимых данных при сохранении точности, необходимой для анализа и отчётности.",
        "Для достижения поставленной цели решаются следующие задачи:",
    ]
    for t in paras:
        add_para(doc, t)
    tasks = [
        "провести анализ предметной области с позиций экологии данных и сформулировать требования к системе;",
        "рассмотреть существующие методы прореживания временных рядов и обзор решений;",
        "разработать методику расчёта метрик и обосновать веса интегральной оценки;",
        "спроектировать архитектуру, базу данных и структуру классов системы, включая обеспечение безопасности;",
        "реализовать серверную и клиентскую части с веб-интерфейсом;",
        "провести измерения, оценить эффективность и предложить меры по улучшению экологии данных."
    ]
    for i, task in enumerate(tasks, 1):
        p = doc.add_paragraph()
        set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=1.25, before=0, after=0, line_spacing=1.5)
        p.paragraph_format.left_indent = Cm(1.25)
        p.paragraph_format.first_line_indent = Cm(0)
        run = p.add_run(f"{i}) {task}")
        set_run_font(run, size=14)

    add_para(doc, "Объект исследования — процесс сбора, хранения и обработки показаний датчиков промышленного предприятия.")
    add_para(doc, "Предмет исследования — методы и программные механизмы многоуровневого прореживания временных рядов показаний датчиков.")
    add_para(doc, "Работа включает проектирование хранилища PostgreSQL, реализацию API на FastAPI и расчёт характеристик прореживания на синтетических временных рядах. Измеряемый результат — изменение числа записей и ошибки восстановления сигнала при переходе между уровнями. Модельный эксперимент выполнен средствами NumPy; отдельно проведены интеграционные проверки PostgreSQL и контрольный замер SQL-запроса на небольшой базе.")
    add_para(doc, "Структура работы: первая глава посвящена теоретическим основам хранения и прореживания данных датчиков, вторая — проектированию, реализации и оценке эффективности системы. В заключении сформулированы выводы, приведены список источников и приложение с описанием репозитория.")


def body_ch1(doc):
    add_heading_like(doc, "ГЛАВА 1. ТЕОРЕТИЧЕСКИЕ ОСНОВЫ ХРАНЕНИЯ И ПРОРЕЖИВАНИЯ ДАННЫХ ДАТЧИКОВ",
                     size=14, bold=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=1.25,
                     caps=False, before=0, after=6, page_break_before=True)

    add_numbered_subheading(doc, "1.1. Анализ предметной области с позиций экологии данных")
    paras = [
        "Рассмотрим архив температуры котла. Пока оборудование работает в установившемся режиме, соседние измерения близки, хотя каждое занимает отдельную строку. При изменении нагрузки тот же поток содержит переходный процесс, для которого последовательность точек уже существенна. Следовательно, нельзя считать показания избыточными только потому, что их много: решение зависит от того, какие вопросы должен позволять решать архив.",
        "Для оператора важны последние значения и выход за допустимые границы. Специалист по обслуживанию сопоставляет изменение температуры с остановками и ремонтом. При подготовке отчёта требуется среднее или экстремум за интервал. Эти запросы используют один источник, но предъявляют разные требования к глубине истории и разрешению по времени.",
        "В монографии В. Г. Абашина [1] вопросы накопления данных рассматриваются в связи с их качеством, использованием и влиянием на информационную среду. Для данной предметной области этот подход означает, что объём архива сам по себе не является показателем его ценности. Имеет значение возможность получить нужный ответ, понять происхождение показаний и оценить последствия их преобразования.",
        "Проблема качества возникает ещё до прореживания. Повторно доставленный пакет увеличит количество измерений, если при записи не проверяются дубли. Значение без единицы измерения нельзя уверенно сопоставить с соседним датчиком. Ошибка часового пояса сместит событие на графике. Уменьшение размера таблицы не исправляет эти нарушения; напротив, агрегация может скрыть их в средних значениях.",
        "При непрерывном опросе один датчик даёт 86 400 точек в сутки и 31 536 000 за обычный год. За десять лет это 315 360 000 точек; для 500 датчиков — около 157,7 млрд. Расчёт учитывает только количество измерений. Физический объём дополнительно зависит от полей строки, индексов, свободного места на страницах и способа резервного копирования.",
        "Хранение всей истории в секундном разрешении позволяет повторно исследовать любой участок, но увеличивает объём обслуживания архива. Предварительный расчёт агрегатов сокращает число строк, читаемых для отчётности. Цена этого решения — невозможность восстановить точное расположение измерений внутри интервала после удаления исходных данных. Поэтому экономию следует оценивать совместно с потерей информации, а не отдельно от неё.",
        "Переход между уровнями должен происходить в определённом порядке. Сначала по исходным значениям рассчитываются агрегаты и фиксируются в базе; затем удаляются записи с истёкшим сроком хранения. Для разбора событий нужен запас времени до удаления. Его продолжительность задаётся регламентом, а не выводится непосредственно из коэффициента сжатия.",
        "На этой основе для проекта приняты следующие правила обращения с данными:",
    ]
    for t in paras:
        add_para(doc, t)
    principles = [
        "принцип достаточности — хранить ту детализацию, которая нужна для конкретных задач;",
        "принцип жизненного цикла — определять сроки хранения для каждого уровня данных;",
        "принцип качества — фиксировать метаданные датчика, единицы измерения, время и корректность значений;",
        "принцип безопасности — ограничивать доступ и защищать данные от повреждения;",
        "принцип измеримости — оценивать объём, скорость доступа и потери точности при прореживании;",
        "принцип управляемости — обеспечивать возможность настройки политик хранения и агрегации."
    ]
    for ptxt in principles:
        add_list_item(doc, ptxt)

    add_numbered_subheading(doc, "1.2. Особенности данных промышленных датчиков и требования к их хранению")
    paras = [
        "Минимальная запись показания содержит идентификатор датчика, время измерения и численное значение. Время приёма сервером не заменяет время измерения: пакет может задержаться в сети или поступить после восстановления связи. В проекте эти сведения разделены полями ts и created_at, а принадлежность записи задаётся ссылкой на справочник sensors.",
        "При выборе структуры хранения существенны три обстоятельства.",
    ]
    for t in paras:
        add_para(doc, t)
    feats = [
        "Поступление данных не прекращается после выполнения отчёта. Таблица пополняется независимо от того, просматривает ли её пользователь; без удаления число строк растёт пропорционально времени наблюдения.",
        "Запрос обычно ограничен датчиком и периодом. Поэтому составной индекс по идентификатору и времени соответствует способу доступа лучше, чем индекс только по значению показания.",
        "Число точек в интервале не всегда постоянно. Пропуски и задержки нарушают регулярную сетку, поэтому при объединении агрегатов необходимо знать фактическое количество исходных измерений."
    ]
    for ptxt in feats:
        add_list_item(doc, ptxt)
    paras = [
        "Измерения разных датчиков нельзя смешивать в одном агрегате, даже если они имеют одинаковую единицу измерения. Средняя температура двух котлов не заменяет историю каждого из них. Группировка должна учитывать и идентификатор источника, и начало временного интервала.",
        "Для повторной доставки выбран критерий уникальности (sensor_id, ts). Он соответствует принятой модели: один датчик формирует одно показание в заданный момент. Если оборудование выдаёт несколько разных каналов с общим идентификатором, их потребуется разделить в справочнике. Иначе ограничение уникальности будет отбрасывать не повтор, а самостоятельное измерение.",
        "Временные границы также должны трактоваться одинаково на приёме и при агрегации. Две записи одного момента, переданные с разными смещениями часового пояса, должны попасть в один интервал. В API время приводится к UTC; согласование часового пояса SQL-сессии относится к настройке развёртывания.",
        "Пакетный приём уменьшает число обращений к серверу. При этом операция записи должна сохранять целостность ссылок: показание неизвестного датчика нельзя принять без решения о создании его метаданных. В проекте справочник заполняется отдельно, а API проверяет наличие источника перед записью.",
        "Для графика требуется не только отбор периода, но и ограничение числа возвращаемых строк. Секундные данные удобны на коротком участке; при просмотре месяца тот же уровень создаёт слишком большой ответ. Выбор raw, 1min, 1hour или 1day вынесен в явный параметр запроса, чтобы пользователь понимал детализацию результата.",
        "Доступ на запись отделён от чтения: ошибочный или посторонний источник способен изменить последующие агрегаты. Проверка структуры запроса и полномочий отправителя выполняется до работы с данными. Резервное копирование решает другую задачу — восстановление архива после сбоя — и не заменяет проверку входного потока.",
        "Работу политики хранения можно контролировать по числу строк и их возрасту на каждом уровне. Если количество raw продолжает расти после достижения заданного срока, следует проверить выполнение удаления. Если агрегаты перестали появляться, сокращение raw опасно: оно может уничтожить единственный доступный вариант истории."
    ]
    for t in paras:
        add_para(doc, t)

    add_numbered_subheading(doc, "1.3. Обзор методов прореживания временных рядов")
    paras = [
        "Метод прореживания выбирается под последующий запрос. Для среднего расхода за смену нужна статистика интервала, а для графика — характерные точки кривой. Одинаковое число выходных точек ещё не означает, что два метода сохраняют одинаковую информацию.",
        "В работе сравниваются усреднение по интервалам, регулярная выборка и LTTB. Дополнительно рассматриваются адаптивные способы и сжатие представления данных."
    ]
    for t in paras:
        add_para(doc, t)
    methods = [
        "При агрегации по окнам (bucket aggregation) каждому интервалу соответствует запись со средним, минимумом, максимумом, суммой и числом измерений. Например, секундный ряд превращается в минутный. Сохранённый максимум позволяет установить наличие пика, но не его точное время и длительность. При восстановлении только по среднему пик исчезнет, поэтому ошибку такого восстановления нельзя отождествлять с потерей всей информации об экстремуме.",
        "Регулярная выборка (decimation) оставляет каждую N-ю точку. Она почти не требует вычислений, однако результат зависит от положения сетки: короткий всплеск между двумя выбранными моментами будет пропущен полностью. Кроме того, выбранное значение не является средним за интервал. По нему нельзя корректно рассчитывать итоговую статистику за более длительный период.",
        "LTTB выбирает исходные точки по площади треугольника, образуемого соседними участками ряда [9]. Метод предназначен прежде всего для сохранения формы графика. Его результатом остаются отдельные наблюдения, а не суммы или количества значений в интервале. Поэтому последовательное применение LTTB не заменяет расчёт часового среднего по минутной статистике.",
        "Адаптивные способы, включая RDP и MinMaxLTTB, позволяют уделять больше точек участкам с заметными изменениями. При их использовании требуется отдельно выбрать критерий отбора или порог допустимого отклонения. Для архива с фиксированными сроками и интервалами это добавляет параметры, влияние которых придётся проверять для каждого типа сигнала.",
        "Сжатие представления решает другую задачу. Разностное кодирование и схемы семейства Gorilla уменьшают число байтов, необходимых для хранения последовательности. При сжатии без потерь исходные точки можно восстановить, но их логическое количество сохраняется. Такие методы могут дополнять прореживание, однако не задают срок хранения и состав отчётных агрегатов."
    ]
    for m in methods:
        add_para(doc, m)

    add_para(doc, "Сравнение методов приведено в таблице 1.")
    add_table(doc,
        ["Метод", "Плюсы", "Минусы", "Подходящий сценарий"],
        [
            ["Bucket aggregation", "Простота, SQL-поддержка, min/max/avg/count, идемпотентность", "Потеря формы внутри окна", "Хранение, отчёты, тренды, BI"],
            ["Decimation", "Минимальные вычисления", "Потеря пиков/аномалий", "Грубый просмотр стабильных сигналов"],
            ["LTTB", "Хорошо сохраняет форму графика", "Нет min/max/count, сложнее в БД", "Визуализация больших рядов"],
            ["Адаптивные (MinMaxLTTB и др.)", "Баланс формы и экстремумов", "Сложность реализации", "Интерактивные графики, telemetry"],
            ["Кодеки сжатия", "Экономия места без потери или с малой потерей", "Не решают вопрос retention/агрегации", "Внутреннее хранение TSDB"],
        ],
        caption="Таблица 1 — Сравнение методов прореживания временных рядов"
    )

    add_para(doc, "Для поставленной задачи выбран bucket aggregation: сохранённые сумма и количество позволяют объединять интервалы без усреднения средних с разным весом. Минимум и максимум нужны для просмотра диапазона колебаний. Это решение не означает, что усреднение лучше сохраняет любой сигнал; его преимущество здесь связано с составом запросов и возможностью последовательно строить уровни хранения.")

    add_numbered_subheading(doc, "1.4. Обзор существующих решений")
    add_para(doc, "На рынке и в open-source экосистеме существует несколько классов решений для хранения временных рядов.")
    add_table(doc,
        ["Решение", "Тип", "Механизм прореживания/rollup", "Особенности"],
        [
            ["Prometheus", "TSDB мониторинга", "Recording rules, retention", "Подходит для метрик; raw хранится ограниченно, агрегаты задаются правилами [5]."],
            ["InfluxDB", "TSDB", "Retention policies, continuous queries/tasks", "Удобно для time-series; есть downsampling tasks [6]."],
            ["TimescaleDB", "Расширение PostgreSQL", "Continuous aggregates, retention, hypertables", "Сильная интеграция с SQL/PostgreSQL, удобно для rollup [7]."],
            ["Apache IoTDB", "IoT/TSDB", "Downsampling queries, TTL", "Ориентирована на IoT и промышленность [8]."],
            ["PI System / Historian (OSIsoft и аналоги)", "Промышленный historian", "Архивация, сжатие, агрегаты", "Промышленный стандарт, но дорого и сложно [10]."],
            ["Собственное решение на PostgreSQL", "Реляционная СУБД + приложение", "Rollup-таблицы, cron/worker, retention", "Гибкость, контроль, простая интеграция с корпоративными системами."],
        ],
        caption="Таблица 2 — Сравнение существующих решений"
    )

    paras = [
        "Prometheus ориентирован на мониторинг инфраструктуры и приложений. Он эффективно хранит метрики, но модель данных и экосистема заточены под pull-мониторинг и алертинг, а не под произвольные промышленные измерения с длительным хранением сырых показаний [5].",
        "InfluxDB предоставляет встроенные механизмы retention и downsampling через задачи/запросы [6]. Это удобное решение, но требует освоения отдельной СУБД и языка/подхода экосистемы InfluxDB.",
        "TimescaleDB — расширение PostgreSQL для временных рядов, поддерживающее continuous aggregates и политики хранения [7]. Это сильный вариант для промышленной эксплуатации.",
        "Apache IoTDB поддерживает временные ряды устройств, агрегацию и TTL [8]. В рассматриваемой системе эти задачи ограничены четырьмя уровнями хранения и выборками по датчику; введение отдельной СУБД потребовало бы дополнительного сопровождения и собственного слоя доступа.",
        "Historian-системы, в том числе PI System, объединяют сбор, архивирование и доступ к технологическим данным [10]. Их выбор связан не только с форматом хранения, но и с существующей инфраструктурой предприятия, доступными коннекторами и условиями лицензирования. Эти условия выходят за рамки сравнения алгоритмов прореживания.",
        "PostgreSQL выбран из-за сочетания справочников, внешних ключей, уникальных ограничений и SQL-агрегации в одной базе [2]. Собственная процедура rollup позволяет задать нужный состав статистик и порядок удаления. TimescaleDB остаётся близкой альтернативой, но перенос процедур на continuous aggregates потребует отдельной проверки правил обновления и хранения."
    ]
    for t in paras:
        add_para(doc, t)


def body_ch2(doc, meas):
    add_heading_like(doc, "ГЛАВА 2. ПРОЕКТИРОВАНИЕ И РЕАЛИЗАЦИЯ СИСТЕМЫ",
                     size=14, bold=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=1.25,
                     caps=False, before=0, after=6, page_break_before=True)

    add_numbered_subheading(doc, "2.1. Постановка задачи и выбор архитектуры")
    paras = [
        "В ходе проектирования была поставлена задача создать прототип системы, которая принимает показания датчиков, хранит краткосрочные сырые данные, формирует долгосрочные агрегаты и предоставляет доступ к ним через API и веб-интерфейс.",
        "Функциональные требования к системе:",
    ]
    for t in paras:
        add_para(doc, t)
    reqs = [
        "регистрация датчиков и их метаданных (имя, тип, единицы измерения, местоположение);",
        "приём одиночных и пакетных измерений;",
        "хранение сырых данных (raw) и агрегированных уровней 1min, 1hour, 1day;",
        "периодическое формирование агрегатов по расписанию;",
        "политика срока хранения (retention) для каждого уровня;",
        "запрос данных по датчику, диапазону времени и уровню детализации;",
        "веб-интерфейс для просмотра датчиков, графиков и метрик;",
        "получение служебной статистики API-методами и защита записи."
    ]
    for r in reqs:
        add_list_item(doc, r)

    paras = [
        "Для реализации выбраны Python 3.12, FastAPI, SQLAlchemy 2.0 (async), PostgreSQL 16. Выбор обусловлен следующими факторами. FastAPI обеспечивает быструю разработку REST API, автоматическую генерацию документации OpenAPI/Swagger и удобную валидацию данных с помощью Pydantic. PostgreSQL является надёжной реляционной СУБД с поддержкой транзакций, индексов, UPSERT и богатыми возможностями работы с временными метками. Асинхронный драйвер asyncpg позволяет эффективно обрабатывать параллельные запросы веб-приложения.",
        "В системе четыре компонента: браузерный клиент, сервер FastAPI, фоновый планировщик и база PostgreSQL. Взаимодействие компонентов показано на рисунке 1."
    ]
    for t in paras:
        add_para(doc, t)

    add_picture(doc, os.path.join(ROOT, "docs", "figures", "fig1_architecture.png"), width_mm=165)
    add_figure_caption(doc, "Рисунок 1 — Архитектура системы хранения показаний датчиков")

    paras = [
        "Клиент отправляет HTTP-запросы на API. Валидация входных данных выполняется на уровне Pydantic-схем. Принятые измерения записываются в таблицу readings_raw. Фоновая задача периодически запускает процедуру rollup: из сырых данных формируются минутные агрегаты, из них — часовые, из часовых — суточные. Для каждого уровня действует политика retention: устаревшие данные удаляются. Статистика используется веб-интерфейсом для отображения состояния системы; API предоставляет служебную статистику.",
        "Приложение и PostgreSQL размещаются в отдельных контейнерах. Такая схема разделяет зависимости сервера и базы, а параметры подключения задаются через окружение. Планировщик работает внутри процесса приложения; запуск нескольких экземпляров потребует координации фоновой агрегации, чтобы они не выполняли один и тот же проход одновременно."
    ]
    for t in paras:
        add_para(doc, t)

    add_numbered_subheading(doc, "2.2. Методика расчёта метрик и обоснование весов")
    paras = [
        "Для оценки эффективности многоуровневого прореживания была разработана методика, объединяющая метрики объёма, точности, производительности и удобства использования. Метрики позволяют количественно сравнить предлагаемое решение с базовым вариантом (хранение только сырых данных).",
        "Метрики объёма хранения:",
    ]
    for t in paras:
        add_para(doc, t)
    vol = [
        "N_raw — количество сырых точек за период;",
        "N_level — количество точек на уровне агрегации;",
        "S_raw, S_level — оцениваемый объём данных (МиБ/ГиБ);",
        "CR (Compression Ratio) — коэффициент сжатия: CR = N_raw / N_level;",
        "SR (Storage Reduction) — экономия дискового пространства: SR = (1 - S_multi / S_raw_only) * 100%."
    ]
    for v in vol:
        add_list_item(doc, v)

    add_para(doc, "Метрики точности/качества:")
    acc = [
        "MAE (средняя абсолютная ошибка): MAE = (1/n) * Σ|x_i - x̂_i|;",
        "RMSE (среднеквадратичная ошибка): RMSE = sqrt((1/n) * Σ(x_i - x̂_i)^2);",
        "MAPE (средняя абсолютная процентная ошибка): MAPE = (100%/n) * Σ|x_i - x̂_i| / |x_i|;",
        "Max Error — максимальная абсолютная ошибка: max|x_i - x̂_i|."
    ]
    for a in acc:
        add_list_item(doc, a)

    add_para(doc, "Метрики производительности:")
    perf = [
        "T_rollup — время формирования агрегатов;",
        "T_query — время выборки данных по запросу;",
        "QPS/throughput — пропускная способность при пакетной записи (для нагрузочного тестирования)."
    ]
    for ptxt in perf:
        add_list_item(doc, ptxt)

    add_para(doc, "Для сводной оценки используется интегральный показатель:")
    add_para(doc, "Score = w1 * StorageNorm + w2 * AccuracyNorm + w3 * PerformanceNorm + w4 * UsabilityNorm,",
             align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, before=6, after=6)
    add_para(doc, "где StorageNorm характеризует экономию пространства, AccuracyNorm — точность, PerformanceNorm — быстродействие, UsabilityNorm — удобство эксплуатации. Для определения весов использована матрица парных сравнений AHP. Её элементы заданы автором как проектные предпочтения, а не получены опросом независимых экспертов. Применены дробные отношения важности 1,3 и 1,5; это вариант непрерывных парных оценок, а не буквальное использование целочисленной шкалы 1–9. Нормированный главный собственный вектор даёт веса в таблице 3.")

    add_table(doc,
        ["Критерий", "Storage", "Accuracy", "Perf.", "Usability", "Вес"],
        [
            ["Storage", "1", "1,3", "2", "2", "0,3544"],
            ["Accuracy", "1/1,3", "1", "2", "2", "0,3109"],
            ["Performance", "1/2", "1/2", "1", "1,5", "0,1843"],
            ["Usability", "1/2", "1/2", "1/1,5", "1", "0,1504"],
            ["Итого", "—", "—", "—", "—", "1,000"],
        ],
        caption="Таблица 3 — Матрица парных сравнений критериев и веса (AHP)"
    )

    paras = [
        "Экономия и точность приняты основными критериями: первая отвечает цели сокращения архива, вторая ограничивает допустимую потерю информации. Их отношение 1,3 задаёт небольшое предпочтение экономии; относительно скорости и удобства обоим присвоено отношение 2. Для скорости по отношению к удобству принято 1,5. Расчёт даёт λ_max = 4,0292, CI = (λ_max − 4)/3 = 0,0097, CR = CI/0,90 = 0,0108. Значение ниже 0,10 указывает на согласованность матрицы, но не доказывает объективность выбранных приоритетов. Веса до округления: 0,3544; 0,3109; 0,1843; 0,1504. Проверка воспроизводится в scripts/verify_report_calculations.py.",
        "Нормализация: StorageNorm = min(SR/100, 1); AccuracyNorm = 1 - min(MAPE/10, 1); PerformanceNorm = min(100/T_sql_ms, 1), где 100 мс — выбранный целевой порог; UsabilityNorm — доля успешных проверок четырёх типовых операций API. Порог точности 10% и порог времени 100 мс заданы как проектные критерии, а не получены из производственного регламента. Конкретный расчёт Score по демонстрационной базе приведён в разделе 2.6."
    ]
    for t in paras:
        add_para(doc, t)

    add_numbered_subheading(doc, "2.3. Проектирование базы данных и структуры классов")
    paras = [
        "Логическая модель данных включает четыре основные таблицы: sensors (справочник датчиков), readings_raw (сырые показания), readings_rollup (агрегированные показания), rollup_state (состояние процедур агрегации). Схема приведена на рисунке 2."
    ]
    for t in paras:
        add_para(doc, t)

    add_picture(doc, os.path.join(ROOT, "docs", "figures", "fig3_schema.png"), width_mm=165)
    add_figure_caption(doc, "Рисунок 2 — Схема базы данных системы")

    add_table(doc, ["Поле", "Тип", "Описание"],
        [
            ["id", "INTEGER, PK", "Уникальный идентификатор"],
            ["name", "VARCHAR(100), UNIQUE", "Имя датчика"],
            ["type", "VARCHAR(50)", "Тип (temperature, pressure и др.)"],
            ["unit", "VARCHAR(20)", "Единица измерения"],
            ["location", "VARCHAR(120)", "Цех/участок"],
            ["description", "VARCHAR(255)", "Описание"],
            ["created_at", "TIMESTAMPTZ", "Дата регистрации"],
        ],
        caption="Таблица 4 — Таблица sensors (справочник датчиков)"
    )

    add_table(doc, ["Поле", "Тип", "Описание"],
        [
            ["id", "BIGINT, PK", "Уникальный идентификатор"],
            ["sensor_id", "INTEGER, FK", "Ссылка на датчик"],
            ["ts", "TIMESTAMPTZ", "Время измерения"],
            ["value", "DOUBLE PRECISION", "Значение измерения"],
            ["created_at", "TIMESTAMPTZ", "Время записи в БД"],
            ["UQ(sensor_id, ts)", "ограничение", "Защита от дублей"],
        ],
        caption="Таблица 5 — Таблица readings_raw (сырые показания)"
    )

    add_table(doc, ["Поле", "Тип", "Описание"],
        [
            ["id", "BIGINT, PK", "Уникальный идентификатор"],
            ["sensor_id", "INTEGER, FK", "Ссылка на датчик"],
            ["level", "VARCHAR(10)", "Уровень: 1min / 1hour / 1day"],
            ["bucket_start", "TIMESTAMPTZ", "Начало интервала"],
            ["avg_value", "DOUBLE PRECISION", "Среднее значение"],
            ["min_value", "DOUBLE PRECISION", "Минимум"],
            ["max_value", "DOUBLE PRECISION", "Максимум"],
            ["sum_value", "DOUBLE PRECISION", "Сумма (для взвешенного среднего)"],
            ["count", "INTEGER", "Количество исходных точек"],
            ["UQ(sensor_id,level,bucket_start)", "ограничение", "Одна запись на бакет"],
        ],
        caption="Таблица 6 — Таблица readings_rollup (агрегированные данные)"
    )

    paras = [
        "Индексы ix_raw_sensor_ts (sensor_id, ts) и ix_rollup_sensor_level_bucket (sensor_id, level, bucket_start) ускоряют выборки по датчику и времени и поддерживают ограничения уникальности.",
        "Поля sum_value и count введены для корректного объединения неполных временных интервалов при расчёте среднего на следующем уровне; формула приведена в разделе 2.4.",
        "Таблица rollup_state содержит id, sensor_id, source_level, target_level и nullable-поле last_bucket_start. Ограничение UNIQUE(sensor_id, source_level, target_level) предусматривает одну отметку для каждого направления обработки датчика. В текущем алгоритме таблица не используется: повторный запуск пересчитывает доступную часть источника, а не продолжает обработку от сохранённой отметки.",
        "Основные классы backend-приложения:"
    ]
    for t in paras:
        add_para(doc, t)
    classes = [
        "config.Settings — конфигурация приложения (строка подключения, ключ API, параметры retention/rollup);",
        "db.Base/SessionLocal — подключение к PostgreSQL и фабрика сессий;",
        "models.Sensor, ReadingRaw, ReadingRollup, RollupState — ORM-классы таблиц;",
        "schemas.* — Pydantic-схемы валидации запросов/ответов;",
        "routers.sensors — CRUD-операции с датчиками;",
        "routers.readings — приём и запрос измерений;",
        "routers.rollup — ручной запуск агрегации;",
        "routers.stats — метрики хранения;",
        "downsampling.run_rollup/apply_retention — функции агрегации и удаления;",
        "main.app — точка входа FastAPI, фоновые задачи, страницы интерфейса."
    ]
    for c in classes:
        add_list_item(doc, c)

    add_numbered_subheading(doc, "2.4. Реализация сервера, клиента и интерфейса")
    paras = [
        "Серверная часть реализована на базе FastAPI. Точка входа находится в файле main.py, где создаётся приложение, подключаются маршрутизаторы, статические файлы, шаблоны и фоновая задача агрегации.",
        "Инициализация схемы автоматизирована вызовом SQLAlchemy metadata.create_all. После запуска приложения фоновая задача rollup_scheduler с заданным интервалом вызывает расчёт агрегатов и удаление записей с истёкшим сроком хранения.",
        "Основные API-эндпоинты системы приведены в таблице 7."
    ]
    for t in paras:
        add_para(doc, t)

    add_table(doc,
        ["Метод и путь", "Назначение", "Ключ"],
        [
            ["POST /api/sensors", "Создание датчика", "X-API-Key"],
            ["GET /api/sensors", "Список датчиков", "нет"],
            ["GET /api/sensors/{id}", "Информация о датчике", "нет"],
            ["DELETE /api/sensors/{id}", "Удаление датчика", "X-API-Key"],
            ["POST /api/readings", "Добавление измерения", "X-API-Key"],
            ["POST /api/readings/batch", "Пакетная загрузка измерений", "X-API-Key"],
            ["GET /api/readings", "Выборка измерений (sensor_id, from, to, level)", "нет"],
            ["POST /api/rollup/run", "Запуск агрегации", "X-API-Key"],
            ["GET /api/stats/storage", "Статистика хранения", "нет"],
            ["GET /api/health", "Проверка состояния", "нет"],
        ],
        caption="Таблица 7 — Основные API-эндпоинты системы"
    )

    paras = [
        "Метод GET /api/readings принимает параметр level со значениями raw, 1min, 1hour, 1day. Для уровня raw выборка выполняется из таблицы readings_raw. Для остальных уровней данные читаются из readings_rollup с фильтром по level. Такой подход позволяет использовать один интерфейс доступа для разных сроков хранения и детализации.",
        "Логика прореживания вынесена в модуль downsampling.py. Переход raw -> 1min выполняется SQL-запросом с GROUP BY date_trunc('minute', ts). Для каждого бакета рассчитываются AVG(value), MIN(value), MAX(value), SUM(value), COUNT(*). Результат записывается в readings_rollup с помощью UPSERT (ON CONFLICT DO UPDATE), что обеспечивает идемпотентность повторного запуска.",
        "Переходы 1min -> 1hour и 1hour -> 1day выполняются по той же схеме. Среднее значение рассчитывается как SUM(avg_value * count) / SUM(count), то есть с учётом количества исходных точек в каждом бакете. Экстремумы определяются как MIN(min_value) и MAX(max_value); sum_value и count суммируются. Пересчёт ограничен целыми целевыми интервалами внутри срока хранения источника: бакет, пересекающий границу retention, не перезаписывается по оставшимся данным.",
        "Политика срока хранения (retention) реализована функцией apply_retention. Для каждой таблицы и уровня определяется максимальный возраст записи (от текущего времени), после чего выполняется DELETE для устаревших строк. Значения по умолчанию: raw — 7 дней, 1min — 90 дней, 1hour — 730 дней, 1day — 3650 дней.",
        "Клиентская часть выполнена на HTML/CSS/JavaScript с шаблонизацией Jinja2. Для построения графиков используется библиотека Chart.js (подключается через CDN). Интерфейс содержит страницы: дашборд, список датчиков, данные и метрики. На странице данных пользователь выбирает датчик, диапазон и уровень детализации; график и таблица перестраиваются без перезагрузки страницы. На странице метрик отображаются результаты измерений и статистика хранения.",
        "Поток типового сценария работы пользователя следующий: регистрация датчика -> запись raw -> агрегация -> просмотр графиков. Для отладки предусмотрены API-документация Swagger и конечная точка проверки состояния.",
        "Запуск системы упрощён с помощью Docker Compose. Файл docker-compose.yml описывает два сервиса: PostgreSQL 16 и приложение FastAPI. Переменные окружения задаются в файле .env (шаблон — .env.example)."
    ]
    for t in paras:
        add_para(doc, t)

    add_numbered_subheading(doc, "2.5. Обеспечение безопасности")
    paras = [
        "Для защиты системы и данных реализован комплекс мер, описываемый в следующих пунктах."
    ]
    for t in paras:
        add_para(doc, t)
    sec = [
        "Аутентификация записи. Операции создания датчиков, загрузки измерений и ручного запуска rollup требуют заголовок X-API-Key. Ключ хранится в переменных окружения и не включается в репозиторий.",
        "Валидация входных данных охватывает типы, длину текстовых полей, формат времени и допустимые значения level. Проверка физических границ конкретного датчика требует отдельного регламента; структурно корректное число само по себе ещё не означает достоверного измерения.",
        "Защита от SQL-инъекций. Все запросы выполняются через SQLAlchemy ORM и параметризованные выражения (text() с привязкой параметров), поэтому данные пользователя не подставляются в SQL напрямую.",
        "Разграничение доступа соответствует двум операциям: чтение выполняется без ключа, изменение данных требует X-API-Key. Это разделение задано зависимостями маршрутов FastAPI; ключ не передаётся в параметрах URL.",
        "Надёжность хранения. При записи измерений используются транзакции; уникальные ограничения (sensor_id, ts) и (sensor_id, level, bucket_start) защищают от дублирования. Рекомендуется использовать пул соединений и TLS.",
        "Интерфейс и API обслуживаются с одного origin, поэтому отдельная настройка CORS не требуется. При размещении клиента на другом домене список разрешённых источников задаётся явно.",
        "Резервное копирование. PostgreSQL поддерживает создание backup и восстановление по журналу; для производственной эксплуатации необходимо настроить регулярные копии и проверку восстановления."
    ]
    for s in sec:
        add_list_item(doc, s)
    add_para(doc, "Оценка безопасности ограничена статическим анализом кода. В security.py неверный API-ключ отклоняется с кодом 401; отсутствие обязательного заголовка относится к ошибкам валидации FastAPI (ожидаемый код 422). Аналогично проверяется допустимый уровень детализации. Параметры записи передаются через ORM, а значения в текстовых SQL-запросах — через привязку параметров. Файл .env исключён из отслеживания правилом .gitignore. Для интеграционной проверки предусмотрены запросы без ключа, с неверным ключом и с level=5min, а также запись имени с SQL-подобным текстом и последующая проверка доступности sensors. Указанные коды описывают ожидаемое поведение обработчиков, а не протокол выполненных HTTP-испытаний.")

    add_numbered_subheading(doc, "2.6. Результаты измерений и оценка эффективности")
    paras = [
        "Для получения численных результатов был разработан сценарий моделирования scripts/generate_measurements.py: пять датчиков с частотой 1 Гц, интервал моделирования 24 часа (86 400 точек на датчик), всего 432 000 измерений в сутки. Результаты сохранены в measurements/measurement_results.json.",
        "Для расчёта приняты условные размеры записи: 59 байт для raw и 91 байт для rollup. Это параметры модели, а не замеры размера PostgreSQL с индексами. Во всех таблицах объём выражен в двоичных единицах: 1 МиБ = 2²⁰ байт, 1 ГиБ = 2³⁰ байт. Реальное размещение строк и индексов проверяется отдельно средствами pg_total_relation_size."
    ]
    for t in paras:
        add_para(doc, t)

    levels = meas["levels"]
    rows = []
    for l in levels:
        rows.append([l["level"], str(l["interval_sec"]), str(l["retention_days"]),
                     f"{l['points_total_per_day']:,}".replace(",", " "),
                     f"{l['projected_size_mb']:,}".replace(",", " ")])
    add_table(doc,
        ["Уровень", "Интервал (с)", "Срок хранения (дн.)", "Точек/сутки (всего)", "Объём за срок хранения (МиБ)"],
        rows,
        caption="Таблица 8 — Расчётные показатели уровней хранения (5 датчиков, 1 Гц)"
    )

    ssum = meas["storage_summary"]
    add_para(doc, f"Суммарный объём данных при многоуровневом хранении составляет {ssum['multi_level_total_mb']} МиБ ({ssum['multi_level_total_gb']} ГиБ) с учётом сроков хранения. Если хранить только сырые показания за 10 лет, объём составил бы {ssum['raw_only_10years_mb']} МиБ ({ssum['raw_only_10years_tb']} ТиБ). Экономия составляет {ssum['savings_pct']}% (в {ssum['savings_ratio']} раза).")
    add_para(doc, "Экономия достигается за счёт того, что сырые данные хранятся только 7 дней, минутные — 90 дней, часовые — 2 года, суточные — 10 лет. При этом для любого периода сохраняется доступ к данным с подходящей детализацией.")

    add_picture(doc, os.path.join(ROOT, "docs", "figures", "fig2_downsampling.png"), width_mm=165)
    add_figure_caption(doc, "Рисунок 3 — Схема многоуровневого прореживания и сроков хранения")

    add_para(doc, "Для оценки потери точности выбран датчик температуры котла (temperature_boiler) с эталонным рядом из 86 400 значений. Сравнивались bucket-average (среднее по интервалу), decimation (каждая N-я точка) и LTTB (Largest-Triangle-Three-Buckets). Чтобы метрики были сопоставимы, результат каждого метода вписывался обратно в сетку из 86 400 точек: для bucket-average и decimation применялась кусочно-постоянная интерполяция, для LTTB — линейная.")
    qual = meas["quality_temperature_boiler"]
    method_names = [("bucket-average", "bucket_avg"), ("decimation", "decimation"), ("LTTB", "lttb")]
    rows = []
    for q in qual:
        for label, key in method_names:
            m = q[key]
            actual_points = max(2, q["points"]) if key == "lttb" else q["points"]
            method_label = "2 крайние точки" if key == "lttb" and q["points"] == 1 else label
            rows.append([q["level"], method_label, str(actual_points), str(round(86400 / actual_points, 2)),
                         str(m["rmse"]), str(m["mae"]), str(m["mape_pct"]), str(m["max_error"])])
    add_table(doc,
        ["Уровень", "Метод", "Точек", "Сжатие", "RMSE", "MAE", "MAPE, %", "Max error"],
        rows,
        caption="Таблица 9 — Сравнение методов прореживания (temperature_boiler, сутки, 86 400 точек)"
    )

    add_para(doc, "На минутном уровне наименьшую RMSE дал bucket-average: 0,4588 против 0,6388 у decimation и 0,9489 у LTTB. При 24 точках LTTB даёт RMSE 4,5177; отбор характерных точек и линейное восстановление в данном случае хуже воспроизводят значения на полной сетке, чем интервальное среднее. Это результат для выбранного ряда и способа восстановления, а не универсальная оценка качества LTTB.")
    add_para(doc, "Для запроса одной выходной точки стандартная схема LTTB с двумя закреплёнными концами неприменима. В сценарии threshold <= 2 возвращает первую и последнюю точки, между которыми строится прямая. Поэтому последняя строка таблицы обозначена «2 крайние точки»: она содержит две точки и сжатие 43 200:1, а не одну точку и 86 400:1. Значение MAPE 2,4161% относится к этому граничному варианту и не участвует в сравнении методов при одинаковом числе точек.")
    add_para(doc, "Максимальная ошибка восстановления по средним составляет около 11–12 °C; для часового варианта LTTB она достигает 14,18 °C. В исходный ряд добавлены 50 выбросов из нормального распределения со стандартным отклонением 4,5 °C, без жёсткого ограничения амплитуды. Средняя ошибка поэтому не описывает поведение на редких пиках. Сохранённые min и max позволяют увидеть диапазон значений интервала, но для восстановления формы события необходимы исходные точки.")

    perf = meas["aggregation_performance"]
    add_table(doc,
        ["Операция", "Время, мс", "Примечание"],
        [
            ["Агрегация raw -> 1min (5 датчиков, 432 000 точек)", str(perf["rollup_1min_5sensors_1day_ms"]), "прогон алгоритма на NumPy"],
            ["Агрегация raw -> 1hour", str(perf["rollup_1hour_5sensors_1day_ms"]), "прогон алгоритма на NumPy"],
            ["Агрегация raw -> 1day", str(perf["rollup_1day_5sensors_1day_ms"]), "прогон алгоритма на NumPy"],
        ],
        caption="Таблица 10 — Контрольный прогон алгоритма агрегации на модельных данных (5 датчиков, 1 сутки)"
    )
    add_para(doc, "В таблице 10 измерено время отдельного прохода NumPy по данным в памяти. Оно не включает передачу показаний, запись на диск и обслуживание индексов. Отдельный замер SQL-запроса на небольшой базе приведён ниже; производительность полного SQL-rollup на модельных 432 000 строках не измерялась. Для её оценки потребуются одинаковый набор данных, повторные прогоны и планы EXPLAIN (ANALYZE, BUFFERS).")
    add_para(doc, "После реализации проведён интеграционный прогон на локальном PostgreSQL 16: три теста проверили API, отсутствие дублирования и сохранность агрегата при неполном источнике на границе retention. Тесты запускаются командой python -m pytest -q tests/test_postgres_integration.py, создают отдельную временную базу и удаляют её после завершения.")
    add_para(doc, "Для полноты интегральной оценки подготовлен scripts/evaluate_score.py. Он объединяет расчётную экономию и ошибку модели с медианой пяти SQL-запросов и четырьмя проверками API. На демонстрационной базе с 3 617 сырыми записями медиана запроса составила 13,04 мс; при пороге 100 мс, MAPE минутного уровня 0,454603% и модельной экономии 99,73% нормированные значения равны 0,9973; 0,95454; 1,0000; 1,0000. Веса таблицы 3 дают Score ≈ 0,9849. Показатель объединяет модельные и локальные данные и не представляет собой сравнительный бенчмарк вариантов на одинаковом объёме истории.")

    add_numbered_subheading(doc, "2.7. Трудности при разработке и принятые решения")
    add_para(doc, "При написании кода выявились ситуации, для которых формального описания таблиц было недостаточно. Ниже приведены четыре из них вместе с решениями, зафиксированными в проекте.")
    diffs = [
        "Повторная доставка пакета. После обрыва связи клиент может отправить уже принятые пары (sensor_id, ts) ещё раз. Без проверки это увеличило бы sum_value и count. Ограничение UQ(sensor_id, ts) и вставка ON CONFLICT DO NOTHING обеспечивают однократное сохранение показания независимо от повторных попыток клиента.",
        "Неполные интервалы при свёртке. Проверка с удалением последней точки модельных суток оставляет в последнем часе 3 599 измерений. Среднее минутных средних равно 79,306729275 °C, а среднее исходных точек — 79,306619664 °C; разность составляет 0,000109611 °C. Взвешивание по count устраняет это смещение. Исходные значения последнего часа сохранены в measurements/partial_hour_source.csv, расчёт воспроизводится скриптом verify_report_calculations.py. В SQL используется SUM(avg_value * count)/SUM(count).",
        "Конфликт порядка rollup и retention. После удаления части источника повторный UPSERT мог заменить полный агрегат неполным. Исправление ограничивает пересчёт целыми бакетами внутри доступного срока исходных данных; бакет, пересекающий его границу, сохраняет ранее рассчитанные значения. run_rollup сначала строит уровни, затем удаляет устаревшие строки в одной транзакции. Тесты проверяют сохранность минутного и часового агрегатов. Бакеты за пределами окна источника не пересчитываются даже при позднем поступлении новых точек.",
        "Объём ответа для графика. Один датчик за сутки даёт 86 400 точек, и передача такого массива в JSON увеличивает трафик и нагрузку на браузер. GET /api/readings допускает фильтрацию по from/to и level, а также limit до 20 000 строк; при запросе raw за сутки ответ будет неполным. Поэтому для длинного диапазона следует выбирать агрегированный уровень либо реализовать постраничную выдачу."
    ]
    for d in diffs:
        add_list_item(doc, d)
    add_para(doc, "Срок хранения raw выбран равным семи дням как проектное допущение о периоде разбора событий. Ошибки восстановления в таблице 9 объясняют необходимость сохранять исходные точки, но из этих ошибок нельзя вывести именно семидневный срок. Для его уточнения нужны сведения о том, через какое время специалисты обычно обращаются к истории после обнаружения неисправности.")

    add_numbered_subheading(doc, "2.8. Предложенные меры по улучшению экологии данных")
    add_para(doc, "Моделирование дало оценку экономии, но сроки хранения и нагрузка на запросы подобраны без эксплуатационной статистики. Поэтому меры ниже сформулированы как шаги, которые проверяются уже на работающей системе.")
    measures = [
        "Пересматривать сроки хранения (7/90/730/3650 дней) по фактической частоте обращений к каждому уровню: если запросы к часовым агрегатам за прошлый год единичны, срок можно сократить, а при частых разборах аварий — продлить окно raw.",
        "Дополнить метрики хранения контролем качества: доля пропусков, число отброшенных дублей, смещение времени между датчиками и результат проверки срабатывания retention.",
        "Провести замер времени SQL-агрегации на стенде с PostgreSQL (EXPLAIN ANALYZE при 432 000 строк и индексах по (sensor_id, ts), (sensor_id, level, bucket_start)) и по результатам решить, нужно ли партиционирование raw по времени.",
        "Зафиксировать регламент интерпретации уровней: суточные и часовые средние применять для трендов и отчётности, но не для разбора единичных аномалий, где ошибка восстановления достигает 11 °C.",
        "Для промышленного контура заменить статический X-API-Key учётными записями с ролями, включить TLS и настроить резервное копирование с периодической проверкой восстановления.",
        "При росте числа датчиков вынести обработку в отдельный worker и рассмотреть TimescaleDB (hypertables, continuous aggregates), сохранив структуру таблиц и правила перехода между уровнями."
    ]
    for m in measures:
        add_list_item(doc, m)


def body_conclusion(doc, meas):
    add_heading_like(doc, "ЗАКЛЮЧЕНИЕ", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
                     indent_cm=0, caps=True, before=0, after=6, page_break_before=True)
    ssum = meas["storage_summary"]
    paras = [
        "В курсовой работе рассмотрена проблема хранения показаний датчиков промышленного предприятия. Была поставлена цель разработать систему с многоуровневым прореживанием, обеспечивающую сокращение объёма данных при сохранении их полезности для анализа.",
        "Сопоставление методов показало, что для последовательного построения уровней хранения нужны не только выбранные точки графика, но и статистика интервалов. Поэтому в основе системы лежит агрегация с сохранением суммы, количества, минимума и максимума. PostgreSQL позволяет связать эти записи со справочником датчиков и задавать ограничения целостности средствами самой базы.",
        "Результат разработки — сервер FastAPI, схема PostgreSQL и браузерный интерфейс с выбором периода и детализации. Приём показаний учитывает повторную доставку, а последовательность rollup связывает уровни raw, 1min, 1hour и 1day с разными сроками хранения. В работе приведены структура модулей, маршруты API и расчёт характеристик этой схемы.",
        f"Модель для пяти датчиков с частотой 1 Гц даёт расчётный объём {ssum['raw_only_10years_mb']} МиБ для хранения только raw за 10 лет и {ssum['multi_level_total_mb']} МиБ при выбранных сроках хранения (экономия {ssum['savings_pct']}%). На модельном температурном ряду MAPE минутного агрегата составила 0,4546%, часового — 0,4867%; при отдельных выбросах максимальная ошибка восстановления достигает 11 °C. Эти числа подтверждают пригодность агрегатов для трендов, но не для поиска кратковременных аварий.",
        "Расчёт подтверждает возможность существенно сократить архив за счёт изменения детализации с возрастом данных. Его границы определены синтетическим температурным рядом и условными размерами записей. Интеграционные тесты подтвердили базовые сценарии API и сохранность агрегатов на границе срока хранения; контрольный Score объединяет эти проверки с модельными числами. Для оценки масштабирования требуются замеры полного SQL-rollup и физических размеров таблиц на большем потоке. Основное направление оптимизации — обработка только изменившихся интервалов.",
    ]
    for t in paras:
        add_para(doc, t)


def body_references(doc):
    add_heading_like(doc, "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", size=14, bold=True,
                     align=WD_ALIGN_PARAGRAPH.CENTER, indent_cm=0, caps=True,
                     before=0, after=6, page_break_before=True)
    refs = [
        "Абашин, В. Г. Экология данных : монография / В. Г. Абашин. — М. : Мир науки, 2025. — 117 с. — ISBN 978-5-908044-08-0. — DOI 10.15862/46MNNPM25. — URL: https://izd-mn.com/PDF/46MNNPM25.pdf (дата обращения: 22.12.2026). — Загл. с экрана.",
        "PostgreSQL Global Development Group. PostgreSQL 16 Documentation [Электронный ресурс]. — URL: https://www.postgresql.org/docs/16/ (дата обращения: 22.12.2026). — Загл. с экрана.",
        "FastAPI. FastAPI Documentation [Электронный ресурс]. — URL: https://fastapi.tiangolo.com/ (дата обращения: 22.12.2026). — Загл. с экрана.",
        "SQLAlchemy. SQLAlchemy 2.0 Documentation [Электронный ресурс]. — URL: https://docs.sqlalchemy.org/ (дата обращения: 22.12.2026). — Загл. с экрана.",
        "Prometheus Authors. Prometheus Documentation. Storage [Электронный ресурс]. — URL: https://prometheus.io/docs/prometheus/latest/storage/ (дата обращения: 22.12.2026). — Загл. с экрана.",
        "InfluxData. InfluxDB Documentation. Downsample data [Электронный ресурс]. — URL: https://docs.influxdata.com/ (дата обращения: 22.12.2026). — Загл. с экрана.",
        "Timescale. TimescaleDB Documentation. Continuous aggregates [Электронный ресурс]. — URL: https://docs.timescale.com/ (дата обращения: 22.12.2026). — Загл. с экрана.",
        "Apache Software Foundation. Apache IoTDB Documentation [Электронный ресурс]. — URL: https://iotdb.apache.org/ (дата обращения: 22.12.2026). — Загл. с экрана.",
        "Steinarsson, S. Downsampling Time Series for Visual Representation : MSc thesis / Sveinn Steinarsson. — Reykjavik : Reykjavik University, 2013. — URL: https://skemman.is/handle/1946/15343 (дата обращения: 22.12.2026). — Загл. с экрана.",
        "OSIsoft. PI System: архивация и анализ данных промышленного предприятия [Электронный ресурс]. — URL: https://numen-intro.ru/chto-takoe-sistemy-historian/ (дата обращения: 22.12.2026). — Загл. с экрана.",
        "Microsoft. Обзор платформы Microsoft Fabric (Microsoft Learn) [Электронный ресурс]. — URL: https://learn.microsoft.com/ru-ru/fabric/real-time-intelligence/query-acceleration (дата обращения: 22.12.2026). — Загл. с экрана.",
        "Python Software Foundation. Python 3.12 Documentation [Электронный ресурс]. — URL: https://docs.python.org/3.12/ (дата обращения: 22.12.2026). — Загл. с экрана.",
    ]
    for i, ref in enumerate(refs, 1):
        p = doc.add_paragraph()
        set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent_cm=0, before=0, after=0, line_spacing=1.5)
        p.paragraph_format.left_indent = Cm(1.25)
        p.paragraph_format.hanging_indent = Cm(1.25)
        run = p.add_run(f"{i}. {ref}")
        set_run_font(run, size=14)


def body_appendix(doc):
    add_heading_like(doc, "ПРИЛОЖЕНИЕ", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
                     indent_cm=0, caps=True, before=0, after=6, page_break_before=True)
    add_para(doc, "Приложение А. Ссылка на репозиторий с кодом проекта", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0)
    add_para(doc, "Публичный репозиторий (заполните после публикации):", indent_cm=1.25)
    add_para(doc, "https://github.com/<USERNAME>/<REPO_NAME>", indent_cm=1.25)
    add_para(doc, "Примечание: замените <USERNAME>/<REPO_NAME> на реальное имя вашего репозитория GitHub/GitLab перед сдачей и публикацией, затем обновлите DOCX и PDF.", indent_cm=1.25)
    add_empty(doc, 1)
    add_para(doc, "Приложение Б. Структура проекта", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0)
    structure = [
        "sensor-storage-downsampling/ — корень проекта;",
        "src/app/main.py — точка входа FastAPI;",
        "src/app/models.py — ORM-модели;",
        "src/app/downsampling.py — логика rollup и retention;",
        "src/app/routers/ — API-маршруты;",
        "src/app/templates/ — HTML-шаблоны интерфейса;",
        "src/app/static/ — CSS и клиентские скрипты;",
        "measurements/measurement_results.json — результаты измерений;",
        "scripts/generate_measurements.py — сценарий моделирования;",
        "docs/poyasnitelnaya_zapiska.docx — пояснительная записка;",
        "docker-compose.yml, Dockerfile — конфигурация запуска."
    ]
    for s in structure:
        add_list_item(doc, s)
    add_empty(doc, 1)
    add_para(doc, "Приложение В. Запуск системы", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0)
    add_para(doc, "docker compose up --build", indent_cm=1.25)
    add_para(doc, "После запуска: веб-интерфейс — http://localhost:8000, документация API — http://localhost:8000/docs. Интеграционные тесты: docker compose exec app python -m pytest -q tests/test_postgres_integration.py.", indent_cm=1.25)
    add_empty(doc, 1)
    add_para(doc, "Приложение Г. Экранные формы работающей системы", bold=True, align=WD_ALIGN_PARAGRAPH.LEFT, indent_cm=0)
    for filename, caption in [
        ("dashboard.png", "Дашборд: количество датчиков и записей по уровням"),
        ("readings_hour.png", "Просмотр часовых агрегатов температуры"),
        ("metrics.png", "Статистика фактической базы и модельной экономии"),
    ]:
        add_picture(doc, os.path.join(ROOT, "docs", "screenshots", filename), width_mm=140)
        add_figure_caption(doc, caption)


def main():
    with open(MEAS, "r", encoding="utf-8") as f:
        meas = json.load(f)
    doc = setup_document()
    configure_page_numbers(doc)
    build_title_page(doc)
    build_toc(doc)
    body_intro(doc)
    body_ch1(doc)
    body_ch2(doc, meas)
    body_conclusion(doc, meas)
    body_references(doc)
    body_appendix(doc)

    os.makedirs(os.path.dirname(OUT_DOCX), exist_ok=True)
    doc.save(OUT_DOCX)
    print("saved", OUT_DOCX)


if __name__ == "__main__":
    main()
