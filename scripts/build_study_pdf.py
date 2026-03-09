#!/usr/bin/env python3
from __future__ import annotations

import argparse
import html
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from extract_questions import COURSE_ORDER, DEFAULT_OUTPUT_DIR, DIFFICULTY_ORDER


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_JSON_PATH = DEFAULT_OUTPUT_DIR / "questions.json"
DEFAULT_PDF_PATH = DEFAULT_OUTPUT_DIR / "2026년_제2회_도전골든별_학습용_정답제거.pdf"


def register_fonts() -> None:
    pdfmetrics.registerFont(UnicodeCIDFont("HYGothic-Medium"))


def build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "title",
            parent=base["Title"],
            fontName="HYGothic-Medium",
            fontSize=24,
            leading=30,
            textColor=colors.HexColor("#0F2744"),
            alignment=TA_CENTER,
            spaceAfter=10,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            parent=base["BodyText"],
            fontName="HYGothic-Medium",
            fontSize=11,
            leading=16,
            textColor=colors.HexColor("#53657D"),
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "course": ParagraphStyle(
            "course",
            parent=base["Heading1"],
            fontName="HYGothic-Medium",
            fontSize=18,
            leading=24,
            textColor=colors.HexColor("#1E4E79"),
            spaceAfter=8,
        ),
        "section": ParagraphStyle(
            "section",
            parent=base["Heading2"],
            fontName="HYGothic-Medium",
            fontSize=15,
            leading=20,
            textColor=colors.HexColor("#0F2744"),
            spaceBefore=8,
            spaceAfter=6,
        ),
        "difficulty": ParagraphStyle(
            "difficulty",
            parent=base["Heading3"],
            fontName="HYGothic-Medium",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#C46A11"),
            spaceBefore=6,
            spaceAfter=4,
        ),
        "question": ParagraphStyle(
            "question",
            parent=base["BodyText"],
            fontName="HYGothic-Medium",
            fontSize=9.4,
            leading=13.2,
            textColor=colors.HexColor("#102033"),
            alignment=TA_LEFT,
            spaceAfter=5,
        ),
        "note": ParagraphStyle(
            "note",
            parent=base["BodyText"],
            fontName="HYGothic-Medium",
            fontSize=8.3,
            leading=11.5,
            textColor=colors.HexColor("#6B7280"),
            leftIndent=10,
            spaceAfter=4,
        ),
        "meta": ParagraphStyle(
            "meta",
            parent=base["BodyText"],
            fontName="HYGothic-Medium",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#5A6573"),
            spaceAfter=2,
        ),
    }


def escape_with_breaks(text: str) -> str:
    return html.escape(text).replace("\n", "<br/>")


def draw_page_number(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"{canvas.getPageNumber()}")
    canvas.restoreState()


def group_questions(dataset: dict[str, Any]) -> dict[tuple[str, int], list[dict[str, Any]]]:
    grouped: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for question in dataset["questions"]:
        grouped[(question["course"], question["month"])].append(question)
    return grouped


def build_story(dataset: dict[str, Any]) -> list[Any]:
    styles = build_styles()
    grouped = group_questions(dataset)
    story: list[Any] = []

    story.append(Spacer(1, 26 * mm))
    story.append(Paragraph("2026년 제2회 도전골든별", styles["title"]))
    story.append(Paragraph("학습용 정답 제거 문제집", styles["title"]))
    story.append(Paragraph("원본 PDF에서 문제만 추출해 다시 편집한 버전입니다.", styles["subtitle"]))
    story.append(Paragraph("정답은 포함하지 않았으며, 학습앱 또는 별도 해설 데이터로 확인할 수 있습니다.", styles["subtitle"]))
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph(f"총 섹션 {dataset['metadata']['total_sections']}개 / 총 문항 {dataset['metadata']['total_questions']}개", styles["subtitle"]))
    story.append(PageBreak())

    current_course = None
    for section in sorted(dataset["sections"], key=lambda item: (item["course_rank"], item["month"])):
        section_questions = grouped.get((section["course"], section["month"]), [])
        if not section_questions:
            continue

        if current_course != section["course"]:
            if current_course is not None:
                story.append(PageBreak())
            current_course = section["course"]
            story.append(Paragraph(current_course, styles["course"]))
            story.append(Spacer(1, 2 * mm))

        story.append(Paragraph(f"{section['month']}월 {html.escape(section['title'])}", styles["section"]))
        story.append(
            Paragraph(
                f"문항 수: {section['question_count']} / 예상 수: {section['expected_total']}",
                styles["meta"],
            )
        )

        difficulty_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for question in section_questions:
            difficulty_groups[question["difficulty"]].append(question)

        for difficulty, difficulty_questions in sorted(
            difficulty_groups.items(),
            key=lambda item: DIFFICULTY_ORDER[item[0]],
        ):
            story.append(Spacer(1, 1 * mm))
            story.append(Paragraph(f"난이도 {difficulty} ({len(difficulty_questions)}문제)", styles["difficulty"]))
            for question in sorted(difficulty_questions, key=lambda item: item["question_number"]):
                for note in question.get("notes", []):
                    story.append(Paragraph(escape_with_breaks(note), styles["note"]))
                prompt = f"{question['question_number']}. {escape_with_breaks(question['prompt'])}"
                story.append(Paragraph(prompt, styles["question"]))

        story.append(Spacer(1, 5 * mm))

    return story


def load_dataset(json_path: Path) -> dict[str, Any]:
    return json.loads(json_path.read_text(encoding="utf-8"))


def build_pdf(dataset: dict[str, Any], output_path: Path) -> Path:
    register_fonts()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        title="2026년 제2회 도전골든별 학습용 정답 제거 문제집",
        author="Codex",
    )
    doc.build(build_story(dataset), onFirstPage=draw_page_number, onLaterPages=draw_page_number)
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="정답을 제거한 학습용 PDF를 생성합니다.")
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON_PATH, help="문항 JSON 경로")
    parser.add_argument("--output", type=Path, default=DEFAULT_PDF_PATH, help="출력 PDF 경로")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    json_path = args.json.resolve()
    output_path = args.output.resolve()

    if not json_path.exists():
        raise SystemExit(f"문항 JSON을 찾을 수 없습니다: {json_path}")

    dataset = load_dataset(json_path)
    built_path = build_pdf(dataset, output_path)
    print(built_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
