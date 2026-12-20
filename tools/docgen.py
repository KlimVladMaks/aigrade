#!/usr/bin/env python3
"""Генератор DOCX из Markdown-исходников документации AIGrade.

Модуль реализует ограниченный набор разметки, достаточный для документов
проекта: заголовки, абзацы, списки, таблицы, рисунки, блоки кода, листинги
из файлов репозитория, титульный лист, лист согласования, аннотацию,
содержание с номерами страниц и нумерацию страниц в нижнем колонтитуле.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path
from typing import Iterable

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import (
    WD_ALIGN_PARAGRAPH,
    WD_LINE_SPACING,
    WD_TAB_ALIGNMENT,
    WD_TAB_LEADER,
    WD_BREAK,
)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_FONT = "Times New Roman"
CODE_FONT = "Courier New"
TEXT_WIDTH_CM = 16.5
CAPTION_GAP_PT = 8

SOURCE_HEADING_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*\s+)?"
    r"(?:СПИСОК\s+ИСПОЛЬЗОВАННЫХ\s+ИСТОЧНИКОВ|"
    r"ИСТОЧНИКИ,\s+ИСПОЛЬЗОВАННЫЕ\s+ПРИ\s+РАЗРАБОТКЕ)$",
    re.IGNORECASE,
)

STRUCTURAL_TITLES = {
    "ВВЕДЕНИЕ",
    "ЗАКЛЮЧЕНИЕ",
    "СОДЕРЖАНИЕ",
    "АННОТАЦИЯ",
    "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ",
    "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ",
}


# ---------------------------------------------------------------------------
# Вспомогательные функции работы с XML DOCX
# ---------------------------------------------------------------------------

def _set_run_font(run, name: str = BODY_FONT, size: float | None = None,
                  bold: bool | None = None, italic: bool | None = None,
                  color: RGBColor | None = None) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def _prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    cant_split.set(qn("w:val"), "true")
    tr_pr.append(cant_split)


def _set_outline_level(style, level: int) -> None:
    ppr = style.element.get_or_add_pPr()
    outline = ppr.find(qn("w:outlineLvl"))
    if outline is None:
        outline = OxmlElement("w:outlineLvl")
        ppr.append(outline)
    outline.set(qn("w:val"), str(level))


def _add_page_field(paragraph) -> None:
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), " PAGE ")
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    rfonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), BODY_FONT)
    rpr.append(rfonts)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "28")
    rpr.append(sz)
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = "1"
    run.append(t)
    fld.append(run)
    paragraph._p.append(fld)


def _page_break(doc) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Cm(0)
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_break(WD_BREAK.PAGE)


# ---------------------------------------------------------------------------
# Стили
# ---------------------------------------------------------------------------

def _make_style(doc, name: str, *, font: str = BODY_FONT, size: float = 14,
                bold: bool = False, italic: bool = False, alignment=None,
                first_line_cm: float | None = 0.0, left_cm: float | None = 0.0,
                space_before: float = 0, space_after: float = 0,
                line_spacing: float = 1.5, keep_with_next: bool = False,
                outline_level: int | None = None,
                justify: bool = False):
    styles = doc.styles
    style = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = styles["Normal"]
    style.font.name = font
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = italic
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font)
    pf = style.paragraph_format
    if alignment is not None:
        pf.alignment = alignment
    if justify:
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if first_line_cm is not None:
        pf.first_line_indent = Cm(first_line_cm)
    if left_cm is not None:
        pf.left_indent = Cm(left_cm)
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    pf.keep_with_next = keep_with_next
    pf.widow_control = True
    if outline_level is not None:
        _set_outline_level(style, outline_level)
    return style


def setup_styles(doc) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(14)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), BODY_FONT)
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Cm(1.25)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.widow_control = True

    _make_style(doc, "DG_SectionHeading", bold=True, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_cm=1.25, left_cm=0.0, space_before=0, space_after=0,
                keep_with_next=True, outline_level=0)
    _make_style(doc, "DG_SubsectionHeading", bold=True, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_cm=1.25, left_cm=0.0, space_before=0, space_after=0,
                keep_with_next=True, outline_level=1)
    _make_style(doc, "DG_SubsubsectionHeading", bold=False, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_cm=1.25, left_cm=0.0, space_before=0, space_after=0,
                keep_with_next=True, outline_level=2)
    _make_style(doc, "DG_Structural", bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER,
                first_line_cm=0.0, left_cm=0.0, space_before=0, space_after=0,
                keep_with_next=True, outline_level=0)
    _make_style(doc, "DG_Caption", size=14, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_cm=0.0, left_cm=0.0, space_before=0,
                space_after=CAPTION_GAP_PT,
                keep_with_next=True)
    _make_style(doc, "DG_ContinuationCaption", size=14,
                alignment=WD_ALIGN_PARAGRAPH.RIGHT,
                first_line_cm=0.0, left_cm=0.0, space_before=0,
                space_after=CAPTION_GAP_PT,
                keep_with_next=True)
    _make_style(doc, "DG_FigureCaption", size=14, alignment=WD_ALIGN_PARAGRAPH.CENTER,
                first_line_cm=0.0, left_cm=0.0, space_before=0,
                space_after=CAPTION_GAP_PT,
                keep_with_next=False)
    _make_style(doc, "DG_ListingCaption", size=14, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_cm=0.0, left_cm=0.0, space_before=0,
                space_after=CAPTION_GAP_PT,
                keep_with_next=True)
    _make_style(doc, "DG_List", alignment=WD_ALIGN_PARAGRAPH.JUSTIFY,
                first_line_cm=1.25, left_cm=0.0, space_before=0, space_after=0)
    _make_style(doc, "DG_Source", alignment=WD_ALIGN_PARAGRAPH.JUSTIFY,
                first_line_cm=-1.25, left_cm=1.25, space_before=0, space_after=0)
    _make_style(doc, "DG_TableText", size=11, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_cm=0.0, left_cm=0.0, space_before=0, space_after=0,
                line_spacing=1.0)
    _make_style(doc, "DG_TableHeader", size=11, bold=True,
                alignment=WD_ALIGN_PARAGRAPH.CENTER, first_line_cm=0.0, left_cm=0.0,
                space_before=0, space_after=0, line_spacing=1.0)
    _make_style(doc, "DG_TableNumber", size=11,
                alignment=WD_ALIGN_PARAGRAPH.CENTER, first_line_cm=0.0, left_cm=0.0,
                space_before=0, space_after=0, line_spacing=1.0)
    _make_style(doc, "DG_Code", font=CODE_FONT, size=9,
                alignment=WD_ALIGN_PARAGRAPH.LEFT, first_line_cm=0.0, left_cm=0.0,
                space_before=0, space_after=0, line_spacing=1.0)
    _make_style(doc, "DG_TOC", size=14, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_cm=0.0, left_cm=0.0, space_before=0, space_after=0,
                line_spacing=1.15)
    _make_style(doc, "DG_Center", alignment=WD_ALIGN_PARAGRAPH.CENTER,
                first_line_cm=0.0, left_cm=0.0, space_before=0, space_after=0,
                line_spacing=1.15)
    _make_style(doc, "DG_Title", bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER,
                first_line_cm=0.0, left_cm=0.0, space_before=0, space_after=0,
                line_spacing=1.15)
    _make_style(doc, "DG_ApprovalText", alignment=WD_ALIGN_PARAGRAPH.LEFT,
                first_line_cm=0.0, left_cm=0.0, space_before=0, space_after=6,
                line_spacing=1.15)


# ---------------------------------------------------------------------------
# Инлайн-разметка
# ---------------------------------------------------------------------------

def _clean_inline_text(text: str) -> str:
    # убираем распространённые экранирования Markdown, оставшиеся от DOCX->MD
    return re.sub(r"\\([\\`*_{}\[\]()#+\-.!–—=])", r"\1", text)


def add_inline(paragraph, text: str, *, base_font: str = BODY_FONT,
               base_size: float = 14, base_bold: bool = False) -> None:
    text = _clean_inline_text(text)
    pos = 0
    while pos < len(text):
        tick = text.find("`", pos)
        bold = text.find("**", pos)
        candidates = [x for x in (tick, bold) if x != -1]
        marker = min(candidates) if candidates else -1
        if marker == -1:
            if pos < len(text):
                run = paragraph.add_run(text[pos:])
                _set_run_font(run, base_font, base_size, base_bold)
            break
        if marker > pos:
            run = paragraph.add_run(text[pos:marker])
            _set_run_font(run, base_font, base_size, base_bold)
        if marker == tick:
            end = text.find("`", tick + 1)
            if end == -1:
                run = paragraph.add_run(text[tick:])
                _set_run_font(run, base_font, base_size, base_bold)
                break
            code = text[tick + 1:end]
            run = paragraph.add_run(code)
            _set_run_font(run, CODE_FONT, max(base_size - 2, 8), base_bold)
            pos = end + 1
        else:
            end = text.find("**", bold + 2)
            if end == -1:
                run = paragraph.add_run(text[bold:])
                _set_run_font(run, base_font, base_size, base_bold)
                break
            add_inline(paragraph, text[bold + 2:end], base_font=base_font,
                       base_size=base_size, base_bold=True)
            pos = end + 2


def _plain_text(text: str) -> str:
    text = _clean_inline_text(text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = text.replace("**", "")
    return text.strip()


def _table_number(caption: str | None) -> str | None:
    """Возвращает номер таблицы из подписи «Таблица N – ...»."""
    if not caption:
        return None
    m = re.match(r"^Таблица\s+([^\s–—-]+)\s*[–—-]", caption.strip())
    return m.group(1) if m else None


def _first_word(text: str) -> str:
    plain = _plain_text(text).strip()
    return plain.split()[0].casefold() if plain.split() else ""


def _contains_token(text: str, token: str) -> bool:
    if not token:
        return False
    return re.search(r"(?<!\w)" + re.escape(token) + r"(?!\w)", text) is not None


def _row_key(row: list[str]) -> tuple[str, ...]:
    """Ключ строки по первым словам двух первых непустых ячеек."""
    cells = [cell for cell in row if cell.strip()]
    return tuple(_first_word(cell) for cell in cells[:2])


def _add_heading_token(paragraph, idx: int) -> None:
    run = paragraph.add_run(f"H{idx:04d}")
    _set_run_font(run, BODY_FONT, 1, color=RGBColor(0xFF, 0xFF, 0xFF))

# ---------------------------------------------------------------------------
# Разбор Markdown в блоки
# ---------------------------------------------------------------------------

class Block:
    def __init__(self, kind: str, **kwargs):
        self.kind = kind
        self.__dict__.update(kwargs)


def _split_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [cell.strip() for cell in line.split("|")]


def _is_separator_row(line: str) -> bool:
    cells = _split_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in cells)


def parse_markdown(text: str, source_dir: Path, repo_root: Path) -> list[Block]:
    lines = text.splitlines()
    blocks: list[Block] = []
    i = 0
    pending_caption: str | None = None
    listing_counter = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Блок кода ```
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i].rstrip("\n"))
                i += 1
            i += 1
            blocks.append(Block("code", lines=code_lines, lang=lang, numbered=False,
                                caption=None))
            pending_caption = None
            continue

        # Директива включения листинга из файла
        m = re.fullmatch(r"\{\{LISTING:([^}]+)\}\}", stripped)
        if m:
            rel_path = m.group(1).strip()
            file_path = (repo_root / rel_path).resolve()
            if not file_path.exists():
                raise FileNotFoundError(f"Не найден файл листинга: {rel_path}")
            code_lines = file_path.read_text(encoding="utf-8").splitlines()
            listing_counter += 1
            blocks.append(Block("code", lines=code_lines, lang=file_path.suffix.lstrip("."),
                                numbered=True,
                                caption=f"Листинг {listing_counter} – {rel_path}"))
            pending_caption = None
            i += 1
            continue

        if stripped == "{{PAGEBREAK}}":
            blocks.append(Block("pagebreak"))
            i += 1
            continue

        # Заголовок
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            title = re.sub(r"\s+\{#[^}]*\}\s*$", "", title)
            title = title.replace("**", "").strip()
            blocks.append(Block("heading", level=level, text=title))
            pending_caption = None
            i += 1
            continue

        # Подпись таблицы
        if re.match(r"^Таблица\s+\d+\s*[–—-]", stripped):
            pending_caption = stripped
            i += 1
            continue

        # Таблица
        if stripped.startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            if len(table_lines) >= 2 and _is_separator_row(table_lines[1]):
                header = _split_table_row(table_lines[0])
                rows = [_split_table_row(x) for x in table_lines[2:]]
            else:
                header = _split_table_row(table_lines[0])
                rows = [_split_table_row(x) for x in table_lines[1:]]
            blocks.append(Block("table", header=header, rows=rows,
                                caption=pending_caption))
            pending_caption = None
            continue

        # Рисунок
        m = re.match(r"^!\[(.*?)\]\((.*?)\)\s*$", stripped)
        if m:
            alt, src = m.group(1).strip(), m.group(2).strip()
            image_path = (source_dir / src).resolve()
            if not image_path.exists():
                image_path = (repo_root / src).resolve()
            caption = alt
            if caption and not re.match(r"^Рисунок\s+\d+", caption):
                caption = caption  # будет отформатировано вызывающим кодом
            blocks.append(Block("image", path=image_path, caption=caption))
            pending_caption = None
            i += 1
            continue

        # Список
        if re.match(r"^[-–—]\s+", stripped) or re.match(r"^\d+\)\s+", stripped):
            items = []
            while i < len(lines) and (re.match(r"^[-–—]\s+", lines[i].strip()) or
                                      re.match(r"^\d+\)\s+", lines[i].strip())):
                items.append(lines[i].strip())
                i += 1
            blocks.append(Block("list", items=items))
            pending_caption = None
            continue

        # Обычный абзац: собираем до пустой строки или начала другого блока
        para_lines = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            ns = nxt.strip()
            if not ns:
                break
            if (ns.startswith("#") or ns.startswith("```") or ns.startswith("|")
                    or ns.startswith("![") or ns == "{{PAGEBREAK}}"
                    or ns.startswith("{{LISTING:")
                    or re.match(r"^Таблица\s+\d+\s*[–—-]", ns)
                    or re.match(r"^[-–—]\s+", ns) or re.match(r"^\d+\)\s+", ns)):
                break
            para_lines.append(ns)
            i += 1
        blocks.append(Block("paragraph", text=" ".join(para_lines)))
        pending_caption = None
    return blocks


# ---------------------------------------------------------------------------
# Рендер документа
# ---------------------------------------------------------------------------

class DocRenderer:
    def __init__(self, meta: dict, source_path: Path, repo_root: Path):
        self.meta = meta
        self.source_path = source_path
        self.repo_root = repo_root
        self.doc = Document()
        self._setup_page()
        setup_styles(self.doc)
        for key in ("DG_Caption", "DG_ContinuationCaption",
                    "DG_FigureCaption", "DG_ListingCaption"):
            self.doc.styles[key].paragraph_format.line_spacing = 1.0
        self.doc.styles["DG_Code"].paragraph_format.line_spacing = 1.5
        self.doc.styles["DG_TOC"].paragraph_format.line_spacing = 1.5
        self.doc.styles["DG_Code"].paragraph_format.widow_control = False
        self._headings: list[dict] = []
        self._blocks: list[Block] = []
        self.add_tokens = True
        self.glossary = False
        self.sources = False
        self._table_splits: dict[int, list[int]] = {}
        self._table_specs: list[dict] = []

    def _setup_page(self) -> None:
        sec = self.doc.sections[0]
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(1.5)
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.header_distance = Cm(1.0)
        sec.footer_distance = Cm(1.25)

    # -- титульный лист -----------------------------------------------------

    def _p(self, text: str = "", *, style: str = "DG_Center", bold: bool = False,
           size: float = 14, space_before: float = 0, space_after: float = 0):
        p = self.doc.add_paragraph(style=style)
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        if text:
            run = p.add_run(text)
            _set_run_font(run, BODY_FONT, size, bold)
        return p

    def render_title_page(self) -> None:
        m = self.meta
        self._p("УНИВЕРСИТЕТ ИТМО", bold=True, size=16)
        self._p("Факультет прикладной информатики", size=14)
        self._p("Направление подготовки 09.03.03 Прикладная информатика", size=14)
        self._p("Образовательная программа «Мобильные и сетевые технологии»", size=14)
        self._p("Дисциплина «Проектная документация»", size=14)
        self._p("", space_before=55)

        if m.get("report"):
            self._p("ОТЧЁТ ПО ПРОЕКТУ", bold=True, size=18)
            self._p("", space_before=10)
            for line in m["title_lines"]:
                self._p(line, bold=True, size=16)
        else:
            self._p(m["doc_kind"], bold=True, size=18)
            self._p("", space_before=6)
            self._p(m["designation"], bold=True, size=16)
            self._p("", space_before=6)
            for line in m["title_lines"]:
                self._p(line, bold=True, size=14)

        self._p("", space_before=34)
        self._p("Разработали:", bold=True, size=14)
        for author in m["authors"]:
            self._p(author, size=14)
        self._p("", space_before=20)
        self._p("Проверил:", bold=True, size=14)
        self._p(m["teacher"], size=14)
        self._add_title_place()

    def _add_title_place(self) -> None:
        """Размещает город и год у нижней границы полей титульного листа."""
        p = self._p("", style="DG_Center")
        run = p.add_run("Санкт-Петербург")
        _set_run_font(run, BODY_FONT, 14)
        run.add_break()
        run.add_text("2026")
        _set_run_font(run, BODY_FONT, 14)
        frame = OxmlElement("w:framePr")
        for attr, value in (
            ("w:wrap", "none"),
            ("w:vAnchor", "margin"),
            ("w:hAnchor", "margin"),
            ("w:xAlign", "center"),
            ("w:yAlign", "bottom"),
        ):
            frame.set(qn(attr), value)
        ppr = p._p.get_or_add_pPr()
        pstyle = ppr.find(qn("w:pStyle"))
        if pstyle is not None:
            pstyle.addnext(frame)
        else:
            ppr.insert(0, frame)

    def render_approval_sheet(self) -> None:
        m = self.meta
        _page_break(self.doc)
        self._p("ЛИСТ СОГЛАСОВАНИЯ", style="DG_Structural", bold=True, size=16)
        p = self.doc.add_paragraph(style="DG_ApprovalText")
        add_inline(p, f"Документ: {m['designation']}", base_size=14)
        p = self.doc.add_paragraph(style="DG_ApprovalText")
        add_inline(p, f"Наименование: {m['full_title']}", base_size=14)
        p = self.doc.add_paragraph(style="DG_ApprovalText")
        add_inline(p, f"Редакция: {m['revision']}", base_size=14)

        rows = [
            ("Разработали", "Фёдоров Даниил, ПроектДок 1.3"),
            ("", "Клименко Богдан, ПроектДок 1.3"),
            ("", "Клименков Владислав, ПроектДок 1.1"),
            ("Проверил", "к.п.н., доцент ФПИн Валитова Ю.О."),
            ("Согласовано", "к.п.н., доцент ФПИн Валитова Ю.О."),
        ]
        table = self.doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        hdr = table.rows[0].cells
        for idx, text in enumerate(("Роль", "Должность, ФИО", "Подпись", "Дата")):
            hdr[idx].text = ""
            p = hdr[idx].paragraphs[0]
            table.rows[0].cells[idx].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p.paragraph_format.keep_with_next = True
            p.style = self.doc.styles["DG_TableHeader"]
            run = p.add_run(text)
            _set_run_font(run, BODY_FONT, 11, True)
        _set_repeat_table_header(table.rows[0])
        for role, person in rows:
            cells = table.add_row().cells
            for idx, val in enumerate((role, person, "", "")):
                cells[idx].text = ""
                p = cells[idx].paragraphs[0]
                p.style = self.doc.styles["DG_TableText"]
                run = p.add_run(val)
                _set_run_font(run, BODY_FONT, 11)
        self._set_table_widths(table, [3.1, 8.0, 2.6, 2.8])
        for row in table.rows[1:]:
            row.height = Cm(1.0)
        p = self.doc.add_paragraph(style="DG_ApprovalText")
        p.paragraph_format.space_before = Pt(18)
        add_inline(p, "Подписи и даты проставляют при согласовании документа.",
                   base_size=12)

    def _set_table_widths(self, table, widths_cm: list[float]) -> None:
        table.autofit = False
        # обновляем сетку таблицы (tblGrid) и ширину каждой ячейки
        for idx, width in enumerate(widths_cm):
            if idx < len(table.columns):
                table.columns[idx].width = Cm(width)
        for row in table.rows:
            for idx, width in enumerate(widths_cm):
                if idx < len(row.cells):
                    row.cells[idx].width = Cm(width)
        # фиксируем ширину на уровне таблицы
        tbl_pr = table._tbl.tblPr
        tbl_w = tbl_pr.find(qn("w:tblW"))
        if tbl_w is None:
            tbl_w = OxmlElement("w:tblW")
            tbl_pr.append(tbl_w)
        tbl_w.set(qn("w:type"), "dxa")
        tbl_w.set(qn("w:w"), str(int(sum(widths_cm) * 567)))
        # фиксированная раскладка и небольшие внутренние поля ячеек
        layout = tbl_pr.find(qn("w:tblLayout"))
        if layout is None:
            layout = OxmlElement("w:tblLayout")
            tbl_pr.append(layout)
        layout.set(qn("w:type"), "fixed")
        cell_mar = tbl_pr.find(qn("w:tblCellMar"))
        if cell_mar is not None:
            tbl_pr.remove(cell_mar)
        cell_mar = OxmlElement("w:tblCellMar")
        for side, twips in (("top", 20), ("left", 60), ("bottom", 20), ("right", 60)):
            el = OxmlElement(f"w:{side}")
            el.set(qn("w:w"), str(twips))
            el.set(qn("w:type"), "dxa")
            cell_mar.append(el)
        tbl_pr.append(cell_mar)

    # -- разбор исходника ----------------------------------------------------

    def prepare(self) -> None:
        source_text = self.source_path.read_text(encoding="utf-8")
        self._blocks = parse_markdown(source_text, self.source_path.parent, self.repo_root)
        heading_index = 0
        for blk in self._blocks:
            if blk.kind == "heading":
                blk.heading_index = heading_index
                self._headings.append({
                    "index": heading_index,
                    "level": blk.level,
                    "text": blk.text,
                    "plain": _plain_text(blk.text),
                })
                heading_index += 1
            elif blk.kind == "table":
                blk.table_index = len(self._table_specs)
                self._table_specs.append({
                    "index": blk.table_index,
                    "caption": blk.caption,
                    "number": _table_number(blk.caption),
                    "header": blk.header,
                    "rows": blk.rows,
                })

    # -- аннотация / содержание ---------------------------------------------

    def render_annotation(self) -> None:
        annotation = self.meta.get("annotation")
        if not annotation:
            return
        self._p("АННОТАЦИЯ", style="DG_Structural", bold=True, size=14)
        for para in annotation.strip().split("\n\n"):
            p = self.doc.add_paragraph(style="Normal")
            add_inline(p, para.strip(), base_size=14)

    def render_toc(self, page_map: dict[int, int]) -> None:
        toc = self._p("СОДЕРЖАНИЕ", style="DG_Structural", bold=True, size=14)
        toc.paragraph_format.page_break_before = bool(self.meta.get("annotation"))
        for h in self._headings:
            p = self.doc.add_paragraph(style="DG_TOC")
            pf = p.paragraph_format
            pf.left_indent = Cm(max(0, (h["level"] - 1)) * 0.5)
            pf.first_line_indent = Cm(0)
            pf.tab_stops.add_tab_stop(Cm(TEXT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT,
                                      WD_TAB_LEADER.DOTS)
            page = str(page_map.get(h["index"], 0))
            # текст + табуляция + номер страницы
            run = p.add_run(f"{h['plain']}\t{page}")
            _set_run_font(run, BODY_FONT, 14)
        _page_break(self.doc)

    # -- тело ----------------------------------------------------------------

    def _maybe_token(self, paragraph, idx: int) -> None:
        if self.add_tokens:
            _add_heading_token(paragraph, idx)

    def _add_heading(self, blk: Block) -> None:
        text = blk.text
        level = blk.level
        self.sources = bool(SOURCE_HEADING_RE.match(_plain_text(text).strip()))
        self.glossary = text in {"СПИСОК СОКРАЩЕНИЙ И УСЛОВНЫХ ОБОЗНАЧЕНИЙ",
                                 "ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ"}
        m_app = re.match(r"^Приложение\s+([А-ЯA-Z0-9]+)\.\s*(.*)$", text)
        if m_app:
            letter, rest = m_app.group(1), m_app.group(2)
            # приложение начинается с новой страницы
            self._body_started = True
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.page_break_before = True
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            self._maybe_token(p, blk.heading_index)
            run = p.add_run(f"ПРИЛОЖЕНИЕ {letter}")
            _set_run_font(run, BODY_FONT, 14, False)
            p2 = self.doc.add_paragraph(style="DG_Structural")
            run2 = p2.add_run(rest)
            _set_run_font(run2, BODY_FONT, 14, True)
            return

        if level == 1:
            self._body_started = True
            plain = _plain_text(text)
            if plain.upper() in STRUCTURAL_TITLES or plain.isupper():
                p = self.doc.add_paragraph(style="DG_Structural")
                p.paragraph_format.page_break_before = True
                self._maybe_token(p, blk.heading_index)
                run = p.add_run(plain.upper())
                _set_run_font(run, BODY_FONT, 14, True)
            else:
                p = self.doc.add_paragraph(style="DG_SectionHeading")
                p.paragraph_format.page_break_before = True
                self._maybe_token(p, blk.heading_index)
                add_inline(p, text, base_size=14, base_bold=True)
        elif level == 2:
            self._body_started = True
            p = self.doc.add_paragraph(style="DG_SubsectionHeading")
            self._maybe_token(p, blk.heading_index)
            add_inline(p, text, base_size=14, base_bold=True)
        elif level == 3:
            self._body_started = True
            p = self.doc.add_paragraph(style="DG_SubsubsectionHeading")
            self._maybe_token(p, blk.heading_index)
            add_inline(p, text, base_size=14, base_bold=False)
        else:
            self._body_started = True
            p = self.doc.add_paragraph(style="DG_SubsubsectionHeading")
            self._maybe_token(p, blk.heading_index)
            add_inline(p, text, base_size=14, base_bold=False)

    def _add_paragraph(self, text: str) -> None:
        self._body_started = True
        p = self.doc.add_paragraph(style="Normal")
        if self.glossary:
            p.paragraph_format.first_line_indent = Cm(0)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_inline(p, text, base_size=14)
        if "листинг" in text.lower() and len(text) < 180:
            p.paragraph_format.keep_with_next = True

    def _add_list(self, items: Iterable[str]) -> None:
        self._body_started = True
        items = list(items)
        source_items = []
        if self.sources:
            for item in items:
                m = re.match(r"^(\d+)\)\s+(.*)$", item, flags=re.S)
                if not m:
                    source_items = []
                    break
                source_items.append(m)
        if source_items:
            for m in source_items:
                p = self.doc.add_paragraph(style="DG_Source")
                p.paragraph_format.tab_stops.add_tab_stop(
                    Cm(1.25), WD_TAB_ALIGNMENT.LEFT, WD_TAB_LEADER.SPACES)
                run = p.add_run(f"{m.group(1)}.\t")
                _set_run_font(run, BODY_FONT, 14)
                add_inline(p, m.group(2), base_size=14)
            return
        for item in items:
            p = self.doc.add_paragraph(style="DG_List")
            add_inline(p, item, base_size=14)

    def _add_caption(self, caption: str) -> None:
        self._body_started = True
        p = self.doc.add_paragraph(style="DG_Caption")
        add_inline(p, caption, base_size=14)

    def _table_widths(self, header: list[str],
                      rows: list[list[str]]) -> list[float]:
        ncols = len(header)
        # ширины столбцов: минимальная ширина по самому длинному слову,
        # оставшееся место распределяется пропорционально объёму текста
        def longest_token(value: str) -> int:
            tokens = re.findall(r"[A-Za-zА-Яа-яЁё0-9]+", _plain_text(value))
            return max((len(t) for t in tokens), default=0)

        max_lens = []
        max_tokens = []
        for idx in range(ncols):
            vals = [header[idx]]
            for row in rows:
                if idx < len(row):
                    vals.append(row[idx])
            max_lens.append(max(len(_plain_text(v)) for v in vals))
            max_tokens.append(max(longest_token(v) for v in vals))
        mins = [max(0.8, tok * 0.21 + 0.35) for tok in max_tokens]
        if sum(mins) >= TEXT_WIDTH_CM:
            factor = TEXT_WIDTH_CM / sum(mins)
            widths = [w * factor for w in mins]
        else:
            extra = TEXT_WIDTH_CM - sum(mins)
            weights = [max(1, x) for x in max_lens]
            total_weight = sum(weights) or 1
            widths = [m + extra * w / total_weight for m, w in zip(mins, weights)]
        if header[0] == "ID" and ncols == 4:
            if header[1] == "Сценарий":
                widths = [1.25, 3.6, 5.85, 5.8]
            elif "Пункт" in header[1]:
                widths = [1.35, 2.45, 9.2, 3.5]
            elif header[1] == "Требование":
                widths = [1.45, 2.3, 6.25, 6.5]
            else:
                widths = [1.25, 3.65, 9.1, 2.5]
        if header[0] == "Этап" and ncols == 5:
            widths = [3.1, 4.1, 3.9, 2.4, 3.0]
        if ncols == 6 and header[0] == "№":
            widths = [0.7, 3.8, 3.1, 3.15, 2.45, 3.3]
        if ncols == 5 and header[0] == "№" and header[1] == "Обозначение":
            widths = [0.7, 3.2, 4.7, 4.0, 3.9]
        if header == ["Метод", "Путь", "Назначение", "Доступ"]:
            widths = [2.15, 6.25, 4.2, 3.9]
        return widths

    def _add_table_part(self, header: list[str] | None,
                        rows: list[list[str]], widths: list[float], *,
                        numeric_scale: bool, repeat_header: bool) -> None:
        ncols = len(widths)
        table = self.doc.add_table(rows=0, cols=ncols)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER

        if header is not None:
            row = table.add_row()
            for idx in range(ncols):
                cell = row.cells[idx]
                cell.text = ""
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p = cell.paragraphs[0]
                p.paragraph_format.keep_with_next = True
                p.style = self.doc.styles["DG_TableHeader"]
                add_inline(p, header[idx], base_size=11, base_bold=True)
            _prevent_row_split(row)
            if repeat_header:
                _set_repeat_table_header(row)

        if numeric_scale:
            row = table.add_row()
            for idx in range(ncols):
                cell = row.cells[idx]
                cell.text = ""
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p = cell.paragraphs[0]
                p.paragraph_format.keep_with_next = True
                p.style = self.doc.styles["DG_TableNumber"]
                add_inline(p, str(idx + 1), base_size=11)
            _prevent_row_split(row)
            if repeat_header:
                _set_repeat_table_header(row)

        for row_data in rows:
            row = table.add_row()
            _prevent_row_split(row)
            for idx in range(ncols):
                val = row_data[idx] if idx < len(row_data) else ""
                cell = row.cells[idx]
                cell.text = ""
                p = cell.paragraphs[0]
                p.style = self.doc.styles["DG_TableText"]
                add_inline(p, val, base_size=11)
        self._set_table_widths(table, widths)

    def _add_continuation_caption(self, number: str) -> None:
        p = self.doc.add_paragraph(style="DG_ContinuationCaption")
        add_inline(p, f"Продолжение таблицы {number}", base_size=14)

    def _add_table(self, header: list[str], rows: list[list[str]],
                   caption: str | None, trailing_gap: bool = True,
                   splits: list[int] | None = None) -> None:
        self._body_started = True
        if caption:
            self._add_caption(caption)
        widths = self._table_widths(header, rows)
        valid_splits = sorted({
            split for split in (splits or [])
            if 0 < split < len(rows)
        })
        number = _table_number(caption)
        if not valid_splits or not number:
            self._add_table_part(header, rows, widths, numeric_scale=False,
                                 repeat_header=True)
        else:
            first_end = valid_splits[0]
            self._add_table_part(header, rows[:first_end], widths,
                                 numeric_scale=True, repeat_header=True)
            for idx, start in enumerate(valid_splits):
                end = (valid_splits[idx + 1]
                       if idx + 1 < len(valid_splits) else len(rows))
                self._add_continuation_caption(number)
                self._add_table_part(None, rows[start:end], widths,
                                     numeric_scale=True, repeat_header=True)
        # Небольшой отступ после таблицы. Если следующий блок — заголовок
        # раздела с принудительным разрывом страницы, пустой абзац не нужен:
        # на границе страницы он может уехать на отдельную пустую страницу.
        if trailing_gap:
            p = self.doc.add_paragraph(style="DG_TableText")
            p.paragraph_format.space_after = Pt(0)

    def _add_image(self, path: Path, caption: str) -> None:
        self._body_started = True
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        run = p.add_run()
        # ширина по умолчанию — 16 см; высоту ограничиваем 21,5 см
        width_cm = 16.0
        try:
            from PIL import Image  # для определения пропорций
            with Image.open(path) as im:
                w, h = im.size
            if h and w and (h / w) * width_cm > 21.5:
                width_cm = 21.5 * w / h
        except Exception:
            pass
        run.add_picture(str(path), width=Cm(width_cm))
        if caption:
            cap = self.doc.add_paragraph(style="DG_FigureCaption")
            add_inline(cap, caption, base_size=14)

    def _add_code(self, lines: list[str], numbered: bool, caption: str | None) -> None:
        self._body_started = True
        if caption:
            p = self.doc.add_paragraph(style="DG_ListingCaption")
            add_inline(p, caption, base_size=14)
        last_p = None
        for idx, line in enumerate(lines, start=1):
            if line == "":
                line = " "
            text = f"{idx:4d}  {line}" if numbered else line
            p = self.doc.add_paragraph(style="DG_Code")
            run = p.add_run(text.expandtabs(4))
            _set_run_font(run, CODE_FONT, 9)
            last_p = p
        if last_p is not None:
            last_p.paragraph_format.space_after = Pt(CAPTION_GAP_PT)

    def render_body(self, page_map: dict[int, int]) -> None:
        self._body_started = False
        for idx, blk in enumerate(self._blocks):
            if blk.kind == "heading":
                self._add_heading(blk)
            elif blk.kind == "paragraph":
                self._add_paragraph(blk.text)
            elif blk.kind == "list":
                self._add_list(blk.items)
            elif blk.kind == "table":
                next_starts_page = (
                    idx + 1 < len(self._blocks)
                    and self._blocks[idx + 1].kind == "heading"
                    and self._blocks[idx + 1].level == 1
                )
                self._add_table(blk.header, blk.rows, blk.caption,
                                trailing_gap=not next_starts_page,
                                splits=self._table_splits.get(blk.table_index))
            elif blk.kind == "image":
                self._add_image(blk.path, blk.caption)
            elif blk.kind == "code":
                self._add_code(blk.lines, blk.numbered, blk.caption)
            elif blk.kind == "pagebreak":
                _page_break(self.doc)

    # -- служебные части -----------------------------------------------------

    def _start_body_section(self) -> None:
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        # новая секция: номер страницы внизу по центру, только для тела
        sec.footer.is_linked_to_previous = False
        footer = sec.footer
        p = footer.paragraphs[0]
        p.style = self.doc.styles["Normal"]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        _add_page_field(p)

    def _add_body_marker(self) -> None:
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run("BODYSTARTMARKER")
        _set_run_font(run, BODY_FONT, 1, color=RGBColor(0xFF, 0xFF, 0xFF))

    def build(self, page_map: dict[int, int], output_path: Path,
              add_tokens: bool = True,
              table_splits: dict[int, list[int]] | None = None) -> None:
        self.add_tokens = add_tokens
        self._table_splits = table_splits or {}
        self.render_title_page()
        if not self.meta.get("report"):
            if self.meta.get("approval", True):
                self.render_approval_sheet()
        self._start_body_section()
        self.render_annotation()
        self.render_toc(page_map)
        self.render_body(page_map)
        props = self.doc.core_properties
        props.title = self.meta.get("full_title", "")
        props.subject = "Проектная документация AIGrade"
        props.author = "; ".join(a.split(",")[0] for a in self.meta.get("authors", []))
        props.last_modified_by = props.author
        props.keywords = "AIGrade; проектная документация; Docs as Code"
        props.comments = "Документ сформирован из Markdown-исходников AIGrade."
        props.language = "ru-RU"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(str(output_path))


# ---------------------------------------------------------------------------
# Постраничное определение заголовков
# ---------------------------------------------------------------------------

def docx_to_pdf(docx_path: Path, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    profile = out_dir.resolve() / "lo_profile_aigrade_docs"
    cmd = [
        "soffice", "--headless",
        f"-env:UserInstallation={profile.as_uri()}",
        "--convert-to", "pdf",
        "--outdir", str(out_dir),
        str(docx_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        raise RuntimeError(f"LibreOffice не смог конвертировать {docx_path}: {res.stderr}")
    pdf_path = out_dir / (docx_path.stem + ".pdf")
    if not pdf_path.exists():
        raise RuntimeError(f"PDF не был создан: {pdf_path}")
    return pdf_path


def pdf_pages_text(pdf_path: Path, layout: bool = False) -> list[str]:
    cmd = ["pdftotext"]
    if layout:
        cmd.append("-layout")
    cmd += ["-enc", "UTF-8", str(pdf_path), "-"]
    res = subprocess.run(
        cmd,
        capture_output=True, text=True, timeout=120,
    )
    if res.returncode != 0:
        raise RuntimeError(f"pdftotext: {res.stderr}")
    pages = res.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


def _norm(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\u2009", " ")
    text = text.replace("ё", "е").replace("Ё", "Е")
    text = re.sub(r"\s+", " ", text)
    return text.strip().casefold()


def detect_heading_pages(pdf_path: Path, headings: list[dict]) -> dict[int, int]:
    pages = pdf_pages_text(pdf_path)
    norm_pages = [_norm(p) for p in pages]
    page_map: dict[int, int] = {}
    for h in headings:
        token = f"h{h['index']:04d}"
        found = None
        for idx in range(len(norm_pages)):
            if token in norm_pages[idx]:
                found = idx
                break
        if found is None:
            raise RuntimeError(f"Не удалось определить страницу заголовка: {h['plain']!r}")
        page_map[h["index"]] = found + 1
    return page_map


def _is_numeric_scale_line(line: str, ncols: int) -> bool:
    tokens = _norm(line).split()
    return tokens == [str(idx) for idx in range(1, ncols + 1)]


def _find_first_row_index(lines: list[str], rows: list[list[str]],
                          ncols: int) -> int | None:
    keys = [_row_key(row) for row in rows]
    start = 0
    for idx, line in enumerate(lines):
        if _is_numeric_scale_line(line, ncols):
            start = idx + 1
            break
    for line in lines[start:]:
        nl = _norm(line)
        if not nl or nl.startswith("продолжение таблицы"):
            continue
        for row_idx, key in enumerate(keys):
            if all(_contains_token(nl, token) for token in key):
                return row_idx
    return None


def _caption_matches_line(line: str, caption: str) -> bool:
    nl = _norm(line)
    if not nl.startswith("таблица "):
        return False
    cap = _norm(caption)
    return cap.startswith(nl) or nl.startswith(cap)


def _starts_with_header(lines: list[str], header: list[str]) -> bool:
    top = [line for line in lines if line.strip()][:5]
    if not top:
        return False
    if _norm(top[0]).startswith(("таблица ", "продолжение таблицы")):
        return False
    text = _norm(" ".join(top))
    return all(_contains_token(text, _first_word(cell))
               for cell in header if _first_word(cell))


def _starts_with_numeric_scale(lines: list[str], ncols: int) -> bool:
    top = [line for line in lines if line.strip()][:2]
    return any(_is_numeric_scale_line(line, ncols) for line in top)


def detect_table_splits(pdf_path: Path,
                        table_specs: list[dict]) -> dict[int, list[int]]:
    """Определяет, с какой строки таблица продолжается на новой странице."""
    pages = pdf_pages_text(pdf_path, layout=True)
    by_number = {
        spec["number"]: spec
        for spec in table_specs if spec.get("number")
    }
    current_table: int | None = None
    splits: dict[int, set[int]] = {}

    for page in pages:
        lines = page.splitlines()
        nonempty = [line for line in lines if line.strip()]
        if not nonempty:
            continue
        first_nonempty = next(idx for idx, line in enumerate(lines) if line.strip())

        events: list[tuple[int, str, int]] = []
        for line_idx, line in enumerate(lines):
            m = re.match(r"^продолжение таблицы ([^\s]+)$", _norm(line))
            if m and m.group(1) in by_number:
                events.append((line_idx, "continuation",
                               by_number[m.group(1)]["index"]))
                continue
            for spec in table_specs:
                if spec.get("caption") and _caption_matches_line(line, spec["caption"]):
                    events.append((line_idx, "caption", spec["index"]))
                    break

        top_is_event = any(line_idx == first_nonempty
                           for line_idx, _, _ in events)
        if current_table is not None and not top_is_event:
            spec = table_specs[current_table]
            ncols = len(spec["header"])
            if (_starts_with_header(lines, spec["header"])
                    or _starts_with_numeric_scale(lines, ncols)):
                row_idx = _find_first_row_index(lines, spec["rows"], ncols)
                if row_idx is not None and 0 < row_idx < len(spec["rows"]):
                    splits.setdefault(current_table, set()).add(row_idx)

        for line_idx, kind, table_idx in events:
            current_table = table_idx
            if kind != "continuation":
                continue
            spec = table_specs[table_idx]
            ncols = len(spec["header"])
            row_idx = _find_first_row_index(lines, spec["rows"], ncols)
            if row_idx is None or not (0 < row_idx < len(spec["rows"])):
                continue
            # Если предыдущая строка осталась на этой же странице, разрыв
            # искусственный (например, из-за устаревшего разбиения).
            if row_idx > 0:
                prev_key = _row_key(spec["rows"][row_idx - 1])
                same_page = any(
                    all(_contains_token(_norm(line), token)
                        for token in prev_key)
                    for line in lines[:line_idx]
                )
                if same_page:
                    continue
            splits.setdefault(table_idx, set()).add(row_idx)

    return {
        table_idx: sorted(row_indices)
        for table_idx, row_indices in sorted(splits.items())
    }


def convert_and_read_pages(docx_path: Path, headings: list[dict],
                           tmp_dir: Path) -> tuple[dict[int, int], Path]:
    pdf_path = docx_to_pdf(docx_path, tmp_dir)
    return detect_heading_pages(pdf_path, headings), pdf_path
