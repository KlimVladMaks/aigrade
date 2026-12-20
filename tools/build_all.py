#!/usr/bin/env python3
"""Сборка PDF-документов проекта AIGrade из Markdown-исходников.

Итоговым форматом документов комплекта является PDF. Промежуточный
DOCX-макет не входит в поставку; при необходимости DOCX-версии можно
сохранить в отдельный каталог флагом --keep-docx.

Использование:
    python tools/build_all.py [--only tz,pz,pmi,rp2,code,report] [--out DIR]
                              [--keep-docx] [--docx-out DIR]
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from docgen import (DocRenderer, convert_and_read_pages,  # noqa: E402
                    detect_table_splits, docx_to_pdf, pdf_pages_text)

AUTHORS = [
    "Фёдоров Даниил, ПроектДок 1.3",
    "Клименко Богдан, ПроектДок 1.3",
    "Клименков Владислав, ПроектДок 1.1",
]
TEACHER = "к.п.н., доцент ФПИн Валитова Ю.О."

DOCS = {
    "tz": {
        "revision": "1.0 от 15.12.2026",
        "src": REPO_ROOT / "docs/02-tz.md",
        "out": Path("Приложения/AIGrade.ТЗ-2026.pdf"),
        "designation": "AIGrade.ТЗ-2026",
        "doc_kind": "ТЕХНИЧЕСКОЕ ЗАДАНИЕ",
        "title_lines": ["на создание автоматизированной системы",
                        "«ИИ-сервис для оценки знаний студентов»"],
        "full_title": "Техническое задание на создание автоматизированной системы "
                      "«ИИ-сервис для оценки знаний студентов»",
        "authors": AUTHORS,
        "teacher": TEACHER,
        "approval": True,
        "report": False,
        "annotation": None,
    },
    "pz": {
        "revision": "2 от 05.12.2026",
        "src": REPO_ROOT / "docs/03-pz.md",
        "out": Path("Приложения/AIGrade.ПЗ-2026.pdf"),
        "designation": "AIGrade.ПЗ-2026",
        "doc_kind": "ПОЯСНИТЕЛЬНАЯ ЗАПИСКА",
        "title_lines": ["к автоматизированной системе",
                        "«ИИ-сервис для оценки знаний студентов»"],
        "full_title": "Пояснительная записка к автоматизированной системе "
                      "«ИИ-сервис для оценки знаний студентов»",
        "authors": AUTHORS,
        "teacher": TEACHER,
        "approval": True,
        "report": False,
        "annotation": None,
    },
    "pmi": {
        "revision": "1.0 от 25.10.2026",
        "src": REPO_ROOT / "docs/05-pmi.md",
        "out": Path("Приложения/AIGrade.ПМИ-2026.pdf"),
        "designation": "AIGrade.ПМИ-2026",
        "doc_kind": "ПРОГРАММА И МЕТОДИКА ИСПЫТАНИЙ",
        "title_lines": ["автоматизированной системы",
                        "«ИИ-сервис для оценки знаний студентов»"],
        "full_title": "Программа и методика испытаний автоматизированной системы "
                      "«ИИ-сервис для оценки знаний студентов»",
        "authors": AUTHORS,
        "teacher": TEACHER,
        "approval": True,
        "report": False,
        "annotation": None,
    },
    "rp2": {
        "revision": "1.1 от 08.12.2026",
        "src": REPO_ROOT / "docs/06-rp2.md",
        "out": Path("Приложения/AIGrade.РП2-2026.pdf"),
        "designation": "AIGrade.РП2-2026",
        "doc_kind": "РУКОВОДСТВО ПОЛЬЗОВАТЕЛЯ",
        "title_lines": ["Часть 2. Студент"],
        "full_title": "Руководство пользователя. Часть 2. Студент",
        "authors": AUTHORS,
        "teacher": TEACHER,
        "approval": True,
        "report": False,
        "annotation": (
            "Документ описывает работу студента с сервисом «ИИ-сервис для оценки "
            "знаний студентов» (AIGrade): регистрацию и вход, выбор лабораторной работы, "
            "прохождение опроса из двух открытых вопросов, получение результата "
            "автоматической проверки и действия в нештатных ситуациях. Документ "
            "предназначен для студентов, проходящих опрос, и не требует специальной "
            "технической подготовки."
        ),
    },
    "code": {
        "revision": "1.0 от 15.12.2026",
        "src": REPO_ROOT / "docs/04-code.md",
        "out": Path("Приложения/AIGrade.Код-2026.pdf"),
        "designation": "AIGrade.Код-2026",
        "doc_kind": "ДОКУМЕНТИРОВАННЫЙ ПРОГРАММНЫЙ КОД",
        "title_lines": ["автоматизированной системы",
                        "«ИИ-сервис для оценки знаний студентов»"],
        "full_title": "Документированный программный код автоматизированной системы "
                      "«ИИ-сервис для оценки знаний студентов»",
        "authors": AUTHORS,
        "teacher": TEACHER,
        "approval": True,
        "report": False,
        "annotation": (
            "Документ содержит описание структуры и листинги исходного кода "
            "прототипа автоматизированной системы AIGrade (веб-сервис для генерации "
            "вопросов и предварительной оценки ответов студентов). Приведены сведения "
            "о назначении программы, архитектуре, модулях, ключевых алгоритмах и "
            "соответствии проектной документации. Полные листинги исходного кода "
            "приведены в приложении А."
        ),
    },
    "report": {
        "src": REPO_ROOT / "docs/07-report.md",
        "out": Path("Отчёт_по_проекту_AIGrade.pdf"),
        "designation": "",
        "doc_kind": "",
        "title_lines": ["Документационное сопровождение", "программного средства AIGrade"],
        "full_title": "Отчёт по проекту «Документационное сопровождение программного "
                      "средства AIGrade»",
        "authors": AUTHORS,
        "teacher": TEACHER,
        "approval": False,
        "report": True,
        "annotation": None,
    },
}


def build_one(key: str, out_dir: Path, docx_dir: Path | None) -> None:
    meta = DOCS[key]
    src = meta["src"]
    if not src.exists():
        raise FileNotFoundError(f"Нет исходника {src} (документ {key})")
    tmp = Path(tempfile.mkdtemp(prefix=f"docbuild_{key}_"))
    output_path = out_dir / meta["out"]
    output_path.parent.mkdir(parents=True, exist_ok=True)

    page_map: dict[int, int] = {}
    table_splits: dict[int, list[int]] = {}
    for attempt in range(1, 9):
        renderer = DocRenderer(meta, src, REPO_ROOT)
        renderer.prepare()
        tmp_docx = tmp / f"{key}.docx"
        renderer.build(page_map, tmp_docx, add_tokens=True,
                       table_splits=table_splits)
        detected, token_pdf = convert_and_read_pages(
            tmp_docx, renderer._headings, tmp)
        detected_splits = detect_table_splits(token_pdf, renderer._table_specs)
        if detected == page_map and detected_splits == table_splits:
            # финальная сборка — без служебных маркеров заголовков
            final_renderer = DocRenderer(meta, src, REPO_ROOT)
            final_renderer.prepare()
            final_docx = tmp / f"{key}_final.docx"
            final_renderer.build(page_map, final_docx, add_tokens=False,
                                 table_splits=table_splits)
            final_pdf = docx_to_pdf(final_docx, tmp)
            # страниц должно быть столько же, сколько в прогоне с маркерами
            n_final = len(pdf_pages_text(final_pdf))
            n_token = len(pdf_pages_text(token_pdf))
            if n_final != n_token:
                raise RuntimeError(
                    f"[{key}] число страниц изменилось после удаления маркеров: "
                    f"{n_token} -> {n_final}")
            final_splits = detect_table_splits(
                final_pdf, final_renderer._table_specs)
            if final_splits != table_splits:
                raise RuntimeError(
                    f"[{key}] разбиение таблиц изменилось после удаления "
                    f"маркеров: {table_splits} -> {final_splits}")
            output_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(final_pdf, output_path)
            if docx_dir is not None:
                docx_path = docx_dir / meta["out"].with_suffix(".docx")
                docx_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(final_docx, docx_path)
                print(f"[{key}] DOCX сохранён: {docx_path}")
            print(f"[{key}] готово (итераций {attempt}), заголовков: "
                  f"{len(final_renderer._headings)} -> {output_path}")
            break
        page_map = detected
        table_splits = detected_splits
    else:
        raise RuntimeError(
            f"Не удалось стабилизировать содержание и разбиение таблиц "
            f"для {key}")
    shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="Список ключей через запятую")
    parser.add_argument("--out", default=str(REPO_ROOT.parent / "Итоговая_работа"))
    parser.add_argument("--keep-docx", action="store_true",
                        help="Дополнительно сохранить DOCX-версии в отдельный каталог")
    parser.add_argument("--docx-out", default="",
                        help="Каталог для DOCX при --keep-docx "
                             "(по умолчанию <out>_DOCX)")
    args = parser.parse_args()
    keys = [k.strip() for k in args.only.split(",") if k.strip()] or list(DOCS)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    docx_dir = None
    if args.keep_docx:
        docx_dir = (Path(args.docx_out) if args.docx_out
                    else out_dir.parent / f"{out_dir.name}_DOCX")
    for key in keys:
        if key not in DOCS:
            raise SystemExit(f"Неизвестный ключ: {key}")
        build_one(key, out_dir, docx_dir)


if __name__ == "__main__":
    main()
