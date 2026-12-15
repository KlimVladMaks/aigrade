#!/usr/bin/env python3
"""Сборка всех DOCX-документов проекта AIGrade.

Использование:
    python tools/build_all.py [--only tz,pz,pmi,rp2,code,report] [--out DIR] [--keep-pdf]
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from docgen import (DocRenderer, convert_and_read_pages, docx_to_pdf,  # noqa: E402
                    pdf_pages_text)

AUTHORS = [
    "Фёдоров Даниил, ПроектДок 1.3",
    "Клименко Богдан, ПроектДок 1.3",
    "Клименков Владислав, ПроектДок 1.1",
]
TEACHER = "к.п.н., доцент ФПИн Валитова Ю.О."

DOCS = {
    "tz": {
        "src": REPO_ROOT / "docs/02-tz.md",
        "out": Path("Приложения/AIGrade.ТЗ-2026.docx"),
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
        "src": REPO_ROOT / "docs/03-pz.md",
        "out": Path("Приложения/AIGrade.ПЗ-2026.docx"),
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
        "src": REPO_ROOT / "docs/05-pmi.md",
        "out": Path("Приложения/AIGrade.ПМИ-2026.docx"),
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
        "src": REPO_ROOT / "docs/06-rp2.md",
        "out": Path("Приложения/AIGrade.РП2-2026.docx"),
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
        "src": REPO_ROOT / "docs/04-code.md",
        "out": Path("Приложения/AIGrade.Код-2026.docx"),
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
        "out": Path("Отчёт_по_проекту_AIGrade.docx"),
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


def build_one(key: str, out_dir: Path, keep_pdf: bool) -> None:
    meta = DOCS[key]
    src = meta["src"]
    if not src.exists():
        raise FileNotFoundError(f"Нет исходника {src} (документ {key})")
    tmp = Path(tempfile.mkdtemp(prefix=f"docbuild_{key}_"))
    output_path = out_dir / meta["out"]
    output_path.parent.mkdir(parents=True, exist_ok=True)

    page_map: dict[int, int] = {}
    final_pdf = None
    for attempt in range(1, 5):
        renderer = DocRenderer(meta, src, REPO_ROOT)
        renderer.prepare()
        tmp_docx = tmp / f"{key}.docx"
        renderer.build(page_map, tmp_docx, add_tokens=True)
        detected = convert_and_read_pages(tmp_docx, renderer._headings, tmp)
        if detected == page_map:
            # финальная сборка — без служебных маркеров заголовков
            final_renderer = DocRenderer(meta, src, REPO_ROOT)
            final_renderer.prepare()
            final_renderer.build(page_map, output_path, add_tokens=False)
            final_pdf = docx_to_pdf(output_path, tmp)
            # страниц должно быть столько же, сколько в прогоне с маркерами
            token_pdf = tmp / f"{key}.pdf"
            n_final = len(pdf_pages_text(final_pdf))
            n_token = len(pdf_pages_text(token_pdf))
            if n_final != n_token:
                raise RuntimeError(
                    f"[{key}] число страниц изменилось после удаления маркеров: "
                    f"{n_token} -> {n_final}")
            print(f"[{key}] готово (итераций {attempt}), заголовков: {len(final_renderer._headings)}")
            break
        page_map = detected
    else:
        raise RuntimeError(f"Не удалось стабилизировать содержание для {key}")
    if keep_pdf:
        pdf_out = output_path.parent / "PDF"
        pdf_out.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(final_pdf, pdf_out / (output_path.stem + ".pdf"))
    shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="Список ключей через запятую")
    parser.add_argument("--out", default=str(REPO_ROOT.parent / "Итоговая_работа"))
    parser.add_argument("--keep-pdf", action="store_true")
    args = parser.parse_args()
    keys = [k.strip() for k in args.only.split(",") if k.strip()] or list(DOCS)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    for key in keys:
        if key not in DOCS:
            raise SystemExit(f"Неизвестный ключ: {key}")
        build_one(key, out_dir, args.keep_pdf)


if __name__ == "__main__":
    main()
