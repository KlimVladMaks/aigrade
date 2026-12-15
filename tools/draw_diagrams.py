#!/usr/bin/env python3
"""Отрисовка схем AIGrade (use case, state, ER, component) в PNG.

Скрипт использует Pillow и системные шрифты DejaVu. Запуск:
    python tools/draw_diagrams.py
Результат сохраняется в docs/img/.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "img"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
NAVY = (31, 59, 87)
INK = (20, 20, 20)
GREY = (95, 105, 115)
LIGHT = (238, 244, 250)
PALE = (247, 251, 255)
WHITE = (255, 255, 255)
ERROR = (122, 31, 31)
SCALE = 2


class Diagram:
    def __init__(self, width: int, height: int):
        self.w = width
        self.h = height
        self.img = Image.new("RGB", (width * SCALE, height * SCALE), WHITE)
        self.d = ImageDraw.Draw(self.img)
        self._fonts: dict[tuple[int, bool, str], ImageFont.FreeTypeFont] = {}

    def _font(self, size: float, bold: bool = False, font: str = FONT_REG):
        key = (int(round(size * SCALE)), bold, font)
        if key not in self._fonts:
            path = font
            if bold:
                if font == FONT_REG:
                    path = FONT_BOLD
                elif font == FONT_MONO:
                    path = FONT_MONO_BOLD
            self._fonts[key] = ImageFont.truetype(path, key[0])
        return self._fonts[key]

    def _xy(self, p):
        return int(round(p[0] * SCALE)), int(round(p[1] * SCALE))

    def wrap(self, text: str, size: float, bold: bool, max_width: float,
             font: str = FONT_REG) -> list[str]:
        f = self._font(size, bold, font)
        lines: list[str] = []
        for raw in text.split("\n"):
            words = raw.split()
            if not words:
                lines.append("")
                continue
            current = words[0]
            for word in words[1:]:
                candidate = current + " " + word
                if f.getlength(candidate) <= max_width * SCALE:
                    current = candidate
                else:
                    lines.append(current)
                    current = word
            lines.append(current)
        return lines

    def text(self, x, y, text, size=20, bold=False, color=INK,
             anchor="la", font=FONT_REG):
        f = self._font(size, bold, font)
        self.d.text(self._xy((x, y)), text, font=f, fill=color, anchor=anchor)

    def center_text(self, box, text, size=20, bold=False, color=INK,
                    line_height=None, font=FONT_REG):
        x1, y1, x2, y2 = box
        lines = self.wrap(text, size, bold, (x2 - x1) - 12, font)
        if line_height is None:
            line_height = size * 1.25
        total = line_height * len(lines)
        y = (y1 + y2) / 2 - total / 2 + line_height / 2
        for line in lines:
            self.text((x1 + x2) / 2, y, line, size, bold, color,
                      anchor="mm", font=font)
            y += line_height

    def rect(self, x1, y1, x2, y2, fill=WHITE, outline=NAVY, width=2):
        self.d.rectangle([self._xy((x1, y1)), self._xy((x2, y2))],
                         fill=fill, outline=outline, width=int(width * SCALE))

    def rrect(self, x1, y1, x2, y2, fill=WHITE, outline=NAVY, width=2, radius=10):
        self.d.rounded_rectangle([self._xy((x1, y1)), self._xy((x2, y2))],
                                 radius=radius * SCALE, fill=fill, outline=outline,
                                 width=int(width * SCALE))

    def oval(self, cx, cy, w, h, fill=WHITE, outline=NAVY, stroke=2):
        self.d.ellipse([self._xy((cx - w / 2, cy - h / 2)),
                        self._xy((cx + w / 2, cy + h / 2))],
                       fill=fill, outline=outline, width=int(stroke * SCALE))

    def diamond(self, cx, cy, w, h, fill=WHITE, outline=NAVY, stroke=2):
        pts = [(cx, cy - h / 2), (cx + w / 2, cy),
               (cx, cy + h / 2), (cx - w / 2, cy)]
        self.d.polygon([self._xy(p) for p in pts], fill=fill, outline=outline,
                       width=int(stroke * SCALE))

    def line(self, points, color=NAVY, width=2):
        self.d.line([self._xy(p) for p in points], fill=color,
                    width=int(width * SCALE), joint="curve")

    def arrow(self, points, color=NAVY, width=2, head=12):
        pts = list(points)
        self.line(pts, color, width)
        p1, p2 = pts[-2], pts[-1]
        angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        left = (p2[0] - head * math.cos(angle - math.pi / 6),
                p2[1] - head * math.sin(angle - math.pi / 6))
        right = (p2[0] - head * math.cos(angle + math.pi / 6),
                 p2[1] - head * math.sin(angle + math.pi / 6))
        self.d.polygon([self._xy(p2), self._xy(left), self._xy(right)], fill=color)

    def label(self, x, y, text, size=16, color=GREY, anchor="mm", bold=False):
        f = self._font(size, bold)
        bbox = self.d.textbbox(self._xy((x, y)), text, font=f, anchor=anchor)
        pad = 2 * SCALE
        self.d.rectangle([bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad],
                         fill=WHITE)
        self.text(x, y, text, size, bold, color, anchor=anchor)

    def save(self, name: str):
        out = OUT_DIR / name
        final = self.img.resize((self.w, self.h), Image.LANCZOS)
        final.save(out, "PNG")
        print("saved", out)


# ---------------------------------------------------------------------------
# 1. Диаграмма вариантов использования
# ---------------------------------------------------------------------------

def draw_use_case():
    d = Diagram(1350, 830)
    # граница системы и заголовок
    d.rect(300, 50, 1070, 800, fill=PALE, outline=NAVY, width=2)
    d.center_text((300, 55, 1070, 95), "AIGrade", size=22, bold=True)

    y_centers_1 = [140, 260, 380, 500, 620]
    names_1 = ["Регистрация и вход", "Просмотр доступных тем", "Запуск попытки",
               "Ответы на вопросы", "Просмотр результата"]
    y_centers_2 = [140, 260, 380, 500, 620, 740]
    names_2 = ["Управление темами", "Просмотр попыток",
               "Подтверждение и корректировка оценки",
               "Выдача дополнительных попыток",
               "Настройка языковой модели",
               "Резервное копирование и журналирование"]

    # линии связей рисуем до овалов
    for y in y_centers_1:
        d.line([(150, 380), (405, y)], color=GREY, width=1)
    for y in y_centers_2[:4]:
        d.line([(1210, 320), (1040, y)], color=GREY, width=1)
    for y in y_centers_2[4:]:
        d.line([(1210, 660), (1040, y)], color=GREY, width=1)

    for y, name in zip(y_centers_1, names_1):
        d.oval(555, y, 300, 66, fill=WHITE, outline=NAVY, stroke=2)
        d.center_text((405, y - 33, 705, y + 33), name, size=20)
    for y, name in zip(y_centers_2, names_2):
        d.oval(880, y, 320, 66, fill=WHITE, outline=NAVY, stroke=2)
        d.center_text((720, y - 33, 1040, y + 33), name, size=20)

    # акторы
    def actor(cx, cy, name):
        d.oval(cx, cy - 46, 30, 30, fill=WHITE, outline=NAVY, stroke=2)
        d.line([(cx, cy - 31), (cx, cy + 2)], color=NAVY, width=2)
        d.line([(cx - 28, cy - 17), (cx + 28, cy - 17)], color=NAVY, width=2)
        d.line([(cx, cy + 2), (cx - 22, cy + 34)], color=NAVY, width=2)
        d.line([(cx, cy + 2), (cx + 22, cy + 34)], color=NAVY, width=2)
        d.center_text((cx - 100, cy + 40, cx + 100, cy + 76), name, size=20, bold=True)

    actor(120, 380, "Студент")
    actor(1250, 320, "Преподаватель")
    actor(1250, 660, "Администратор")
    # контур системы поверх линий
    d.rect(300, 50, 1070, 800, fill=None, outline=NAVY, width=2)
    d.center_text((300, 55, 1070, 95), "AIGrade", size=22, bold=True)
    d.save("use-case.png")


# ---------------------------------------------------------------------------
# 2. Диаграмма состояний попытки
# ---------------------------------------------------------------------------

def draw_state():
    d = Diagram(1500, 760)
    y1, y2 = 150, 560

    def state(cx, cy, text, w=270, h=78):
        d.rrect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2,
                fill=LIGHT, outline=NAVY, width=2, radius=14)
        d.center_text((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2),
                      text, size=19, bold=True, font=FONT_MONO)
        return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)

    x_created, x_q, x_ans = 330, 720, 1110
    state(x_created, y1, "created")
    state(x_q, y1, "questions_generated")
    state(x_ans, y1, "answers_submitted")
    state(x_ans, y2, "ai_evaluated")
    state(690, y2, "teacher_reviewed")

    # начальное и конечное состояния
    d.oval(80, y1, 32, 32, fill=NAVY, outline=NAVY, stroke=1)
    d.oval(260, y2, 48, 48, fill=WHITE, outline=NAVY, stroke=3)
    d.oval(260, y2, 28, 28, fill=NAVY, outline=NAVY, stroke=1)

    d.arrow([(96, y1), (190, y1)], head=10)
    d.arrow([(465, y1), (580, y1)], head=10)
    d.label(522, 95, "вопросы сгенерированы", size=15)
    d.arrow([(855, y1), (970, y1)], head=10)
    d.label(912, 95, "ответы отправлены", size=15)
    d.arrow([(1110, y1 + 39), (1110, y2 - 39)], head=10)
    d.label(1120, 360, "оценка получена", size=15, anchor="lm")
    d.arrow([(975, y2), (830, y2)], head=10)
    d.label(900, 522, "проверено преподавателем", size=15)
    d.arrow([(555, y2), (288, y2)], head=10)
    d.label(420, 522, "завершено", size=15)

    # самопереходы (ошибки)
    d.arrow([(270, y1 - 39), (270, 62), (390, 62), (390, y1 - 39)],
            color=ERROR, width=1, head=9)
    d.label(330, 45, "ошибка генерации: повтор", size=14, color=ERROR)
    d.arrow([(1245, y1 - 12), (1340, y1 - 12), (1340, y1 + 18), (1245, y1 + 18)],
            color=ERROR, width=1, head=9)
    d.label(1330, 205, "ошибка оценки: повтор", size=14, color=ERROR)
    d.save("state-attempt.png")


# ---------------------------------------------------------------------------
# 3. ER-диаграмма (ключевые атрибуты)
# ---------------------------------------------------------------------------

def draw_er():
    d = Diagram(1320, 780)
    entities = {
        "USER": (40, 30, 270, [
            "id (PK)", "isu (UK)", "full_name", "role", "password_hash"]),
        "ATTEMPT": (500, 30, 300, [
            "id (PK)", "topic_id (FK)", "student_id (FK)", "status",
            "final_total_score", "ai_summary"]),
        "ATTEMPT_QUESTION": (930, 30, 330, [
            "id (PK)", "attempt_id (FK)", "position", "question_text",
            "answer_text", "auto_score", "teacher_score"]),
        "TOPIC": (40, 430, 270, [
            "id (PK)", "teacher_id (FK)", "title", "llm_instruction",
            "attempts_limit", "is_active"]),
        "ATTEMPT_ALLOWANCE": (500, 520, 320, [
            "id (PK)", "topic_id (FK)", "student_id (FK)", "extra_attempts",
            "issued_by"]),
    }
    boxes = {}
    attr_h, header_h, pad = 24, 36, 12
    for name, (x, y, w, attrs) in entities.items():
        h = header_h + attr_h * len(attrs) + pad
        boxes[name] = (x, y, x + w, y + h)
        d.rrect(x, y, x + w, y + h, fill=WHITE, outline=NAVY, width=2, radius=8)
        d.rrect(x, y, x + w, y + header_h, fill=LIGHT, outline=NAVY, width=2, radius=8)
        d.center_text((x, y, x + w, y + header_h), name, size=20, bold=True)
        for i, attr in enumerate(attrs):
            d.text(x + 12, y + header_h + 8 + i * attr_h, attr, size=18)

    # связи
    # USER -> TOPIC
    d.line([(175, boxes["USER"][3]), (175, boxes["TOPIC"][1])], width=2)
    d.label(190, boxes["USER"][3] + 18, "1", size=16)
    d.label(190, boxes["TOPIC"][1] - 18, "N", size=16)
    # USER -> ATTEMPT
    d.line([(boxes["USER"][2], 100), (boxes["ATTEMPT"][0], 100)], width=2)
    d.label(boxes["USER"][2] + 20, 86, "1", size=16)
    d.label(boxes["ATTEMPT"][0] - 20, 86, "N", size=16)
    # TOPIC -> ATTEMPT (ортогональная трасса)
    d.line([(boxes["TOPIC"][2], 470), (400, 470), (400, 160),
            (boxes["ATTEMPT"][0], 160)], width=2)
    d.label(boxes["TOPIC"][2] + 18, 456, "1", size=16)
    d.label(boxes["ATTEMPT"][0] - 20, 146, "N", size=16)
    # ATTEMPT -> ATTEMPT_QUESTION
    d.line([(boxes["ATTEMPT"][2], 100), (boxes["ATTEMPT_QUESTION"][0], 100)], width=2)
    d.label(boxes["ATTEMPT"][2] + 20, 86, "1", size=16)
    d.label(boxes["ATTEMPT_QUESTION"][0] - 20, 86, "N", size=16)
    # TOPIC -> ATTEMPT_ALLOWANCE
    d.line([(boxes["TOPIC"][2], 540), (boxes["ATTEMPT_ALLOWANCE"][0], 540)], width=2)
    d.label(boxes["TOPIC"][2] + 18, 526, "1", size=16)
    d.label(boxes["ATTEMPT_ALLOWANCE"][0] - 20, 526, "N", size=16)
    # USER -> ATTEMPT_ALLOWANCE (обход слева и снизу)
    d.line([(boxes["USER"][0], 100), (20, 100), (20, 720), (660, 720),
            (660, boxes["ATTEMPT_ALLOWANCE"][3])], width=2)
    d.label(boxes["USER"][0] - 12, 86, "1", size=16)
    d.label(680, 720, "N", size=16)
    d.save("er.png")


# ---------------------------------------------------------------------------
# 4. Диаграмма компонентов
# ---------------------------------------------------------------------------

def draw_component():
    d = Diagram(1300, 560)
    # контейнеры
    d.rrect(20, 40, 330, 300, fill=PALE, outline=NAVY, width=1, radius=10)
    d.text(34, 52, "Клиентский компьютер", size=17, bold=True)
    d.rrect(360, 40, 930, 500, fill=PALE, outline=NAVY, width=1, radius=10)
    d.text(374, 52, "Сервер", size=17, bold=True)
    d.rrect(970, 40, 1280, 500, fill=PALE, outline=NAVY, width=1, radius=10)
    d.text(984, 52, "Внешний сервис", size=17, bold=True)

    def comp(x1, y1, x2, y2, text):
        d.rrect(x1, y1, x2, y2, fill=WHITE, outline=NAVY, width=2, radius=8)
        d.center_text((x1, y1, x2, y2), text, size=18)

    comp(50, 130, 300, 200, "Веб-приложение\nVue 3 (Vuetify)")
    comp(400, 120, 600, 190, "Nginx\n(reverse proxy)")
    comp(400, 270, 600, 350, "Django REST API")
    comp(650, 120, 870, 190, "JWT-аутентификация")
    comp(400, 410, 600, 480, "PostgreSQL 16")
    comp(1000, 270, 1250, 350, "YandexGPT API")

    d.arrow([(300, 165), (400, 165)], head=10)
    d.label(350, 148, "HTTPS / JSON", size=14)
    d.arrow([(500, 190), (500, 270)], head=10)
    d.arrow([(500, 350), (500, 410)], head=10)
    d.arrow([(600, 310), (1000, 310)], head=10)
    d.label(800, 293, "HTTPS / JSON", size=14)
    d.arrow([(580, 270), (580, 230), (760, 230), (760, 190)], head=10)
    d.label(660, 245, "JWT", size=14)
    d.save("component.png")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    draw_use_case()
    draw_state()
    draw_er()
    draw_component()


if __name__ == "__main__":
    main()
