"""Generates the three report diagrams with Cyrillic-capable font (Arial).
Run: python scripts/generate_figures.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "figures")
FONT = r"C:\Windows\Fonts\arial.ttf"
FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"

BG = "#FFFFFF"
BOX = "#EAF1F8"
BOX2 = "#F4F7FB"
BORDER = "#2C4A6E"
TEXT = "#14243A"
ARROW = "#2C4A6E"
ACCENT = "#1F6E8C"


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def center_text(draw, box, text, fnt, fill=TEXT):
    x0, y0, x1, y1 = box
    bb = draw.textbbox((0, 0), text, font=fnt)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    draw.text((x0 + (x1 - x0 - w) / 2 - bb[0], y0 + (y1 - y0 - h) / 2 - bb[1]),
              text, font=fnt, fill=fill)


def box(draw, rect, title, lines=(), fill=BOX, border=BORDER, title_size=19, line_size=15):
    draw.rounded_rectangle(rect, radius=10, fill=fill, outline=border, width=2)
    x0, y0, x1, y1 = rect
    if lines:
        center_text(draw, (x0, y0 + 8, x1, y0 + 8 + title_size + 6), title, font(title_size, True))
        y = y0 + 14 + title_size + 6
        for ln in lines:
            center_text(draw, (x0 + 8, y, x1 - 8, y + line_size + 8), ln, font(line_size))
            y += line_size + 10
    else:
        center_text(draw, rect, title, font(title_size, True))


def arrow(draw, p1, p2, label=None, label_pos=None):
    draw.line([p1, p2], fill=ARROW, width=3)
    import math
    ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    L = 12
    for a in (ang + 2.6, ang - 2.6):
        draw.line([p2, (p2[0] + L * math.cos(a), p2[1] + L * math.sin(a))], fill=ARROW, width=3)
    if label:
        lx, ly = label_pos if label_pos else ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 - 20)
        bb = draw.textbbox((0, 0), label, font=font(14))
        w = bb[2] - bb[0]
        draw.text((lx - w / 2, ly), label, font=font(14), fill=ACCENT)


def fig1():
    im = Image.new("RGB", (1200, 700), BG)
    d = ImageDraw.Draw(im)
    d.text((40, 24), "Архитектура системы хранения показаний датчиков", font=font(20, True), fill=TEXT)

    box(d, (40, 100, 280, 240), "Клиент (браузер)",
        ["HTML / CSS / JavaScript", "Chart.js, формы выбора", "дашборд, графики, метрики"])
    box(d, (380, 100, 760, 260), "Сервер FastAPI",
        ["Маршруты /api/sensors, /api/readings,", "/api/rollup/run, /api/stats/storage",
         "Валидация Pydantic, ключ X-API-Key", "Jinja2-шаблоны интерфейса"])
    box(d, (870, 100, 1160, 320), "PostgreSQL 16",
        ["sensors — справочник", "readings_raw — сырые", "readings_rollup — уровни",
         "rollup_state — состояния"], fill="#E6F4EA", border="#2E7D4F")

    arrow(d, (280, 170), (380, 170), "HTTP / JSON")
    arrow(d, (760, 180), (870, 180), "SQL (asyncpg)")
    arrow(d, (870, 250), (760, 250), "SELECT")

    box(d, (380, 400, 760, 540), "Фоновый планировщик",
        ["rollup_scheduler", "raw → 1min → 1hour → 1day", "apply_retention (удаление)"],
        fill=BOX2, border=ACCENT)
    arrow(d, (760, 440), (870, 300), "GROUP BY / UPSERT / DELETE", (845, 355))
    arrow(d, (570, 260), (570, 400), "запуск по расписанию", (690, 320))

    box(d, (40, 400, 280, 540), "Источник данных",
        ["Датчики цеха", "1 измерение/с", "POST /api/readings"], fill=BOX2)
    arrow(d, (280, 470), (380, 230), "пакетная отправка", (275, 300))

    d.text((40, 620), "Потоки: запись показаний → агрегация по уровням → удаление устаревших строк → выдача данных в интерфейс",
           font=font(15), fill=TEXT)
    im.save(os.path.join(OUT, "fig1_architecture.png"))


def fig2():
    im = Image.new("RGB", (1200, 520), BG)
    d = ImageDraw.Draw(im)
    d.text((40, 24), "Многоуровневое прореживание и сроки хранения", font=font(20, True), fill=TEXT)
    stages = [
        ("raw", "1 с", "7 дней", "86 400 точек/сутки", 40),
        ("1min", "60 с", "90 дней", "1 440 точек/сутки", 330),
        ("1hour", "3 600 с", "730 дней", "24 точки/сутки", 620),
        ("1day", "86 400 с", "3 650 дней", "1 точка/сутки", 910),
    ]
    for title, interval, retention, pts, x in stages:
        box(d, (x, 120, x + 250, 310), title,
            ["интервал: " + interval, "хранение: " + retention, pts,
             "ts, value" if title == "raw" else "avg/min/max/sum/count"],
            fill=BOX if title != "raw" else "#E6F4EA", border=BORDER if title != "raw" else "#2E7D4F",
            title_size=22, line_size=15)
    for i in range(3):
        x = stages[i][4] + 250
        arrow(d, (x + 4, 215), (stages[i + 1][4] - 4, 215))
    d.text((40, 360), "Каждый переход уменьшает число строк в 60 раз (raw→1min), 60 раз (1min→1hour) и 24 раза (1hour→1day).",
           font=font(16), fill=TEXT)
    d.text((40, 400), "Retention удаляет только строки, вышедшие за срок хранения соответствующего уровня; последовательность: rollup → retention.",
           font=font(16), fill=TEXT)
    im.save(os.path.join(OUT, "fig2_downsampling.png"))


def fig3():
    im = Image.new("RGB", (1200, 520), BG)
    d = ImageDraw.Draw(im)
    d.text((40, 20), "Схема базы данных системы", font=font(20, True), fill=TEXT)
    box(d, (40, 90, 310, 330), "sensors",
        ["id (PK)", "name (UNIQUE)", "type, unit", "location, description", "created_at"],
        title_size=20, line_size=15)
    box(d, (390, 90, 730, 360), "readings_raw",
        ["id (PK)", "sensor_id (FK)", "ts (TIMESTAMPTZ)", "value (DOUBLE)", "created_at",
         "UQ(sensor_id, ts)", "IX(sensor_id, ts)"], title_size=20, line_size=15)
    box(d, (810, 90, 1160, 410), "readings_rollup",
        ["id (PK)", "sensor_id (FK)", "level (1min/1hour/1day)", "bucket_start",
         "avg_value, min_value", "max_value, sum_value", "count",
         "UQ(sensor_id, level, bucket_start)"], title_size=20, line_size=14)
    box(d, (390, 376, 730, 468), "rollup_state",
        ["sensor_id, source_level, target_level", "last_bucket_start"], title_size=17, line_size=13, fill=BOX2)
    arrow(d, (310, 200), (390, 200), "1 : N")
    d.line([(175, 90), (175, 65), (985, 65)], fill=ARROW, width=3)
    arrow(d, (985, 65), (985, 90))
    center_text(d, (380, 40, 740, 65), "sensors → readings_rollup  (1 : N)", font(14))
    d.text((40, 482), "Связи: readings_raw.sensor_id и readings_rollup.sensor_id → sensors.id",
           font=font(15), fill=TEXT)
    im.save(os.path.join(OUT, "fig3_schema.png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fig1()
    fig3()
    fig2()
    print("figures_ok")
