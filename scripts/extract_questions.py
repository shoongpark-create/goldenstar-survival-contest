#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_PDF_PATH = ROOT_DIR / "2026년 제2회 도전골든별_문제집.pdf"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "study_tools" / "generated"

COURSE_ORDER = {"체험과정": 0, "탐구과정": 1}
DIFFICULTY_ORDER = {"하": 0, "중": 1, "상": 2, "최상": 3}
ANSWER_TOKEN = "<<<ANSWER>>>"
ANSWER_MARKER_RE = re.compile(rf"\s*(?:{re.escape(ANSWER_TOKEN)}\s*(?:정답\s*:)?|정답\s*:)\s*")
SECTION_RE = re.compile(r"^(?P<month>\d{1,2})월\s+(?P<title>.+?)\s+(?P<course>체험과정|탐구과정)\s*$")
DIFFICULTY_RE = re.compile(r"^난이도\s*(?P<difficulty>하|중|상|최상)\s*:\s*(?P<count>\d+)문제\s*$")
QUESTION_START_RE = re.compile(r"^(?P<number>(?:[1-9]|1\d|2[0-5]))(?:\.\s*|\s+)(?P<body>.*)$")
RANGE_NOTE_RE = re.compile(r"^(?P<start>\d+)\s*~\s*(?P<end>\d+)번 문제\s*(?P<note>.+)?$")
FOOTER_RE = re.compile(r"^\d+\s+도전!\s*골든별\s*$")
PAGE_NUMBER_RE = re.compile(r"^\d+\s*$")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


@dataclass
class RangeNote:
    start: int
    end: int
    text: str

    def matches(self, number: int) -> bool:
        return self.start <= number <= self.end


@dataclass
class OpenQuestion:
    number: int
    prompt_lines: list[str] = field(default_factory=list)
    trailing_lines: list[str] = field(default_factory=list)
    answer: str = ""
    answered: bool = False


def run_pdftotext(pdf_path: Path) -> str:
    command = ["pdftotext", "-raw", str(pdf_path), "-"]
    try:
        completed = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
        )
    except FileNotFoundError as exc:
        raise SystemExit("`pdftotext` 명령을 찾을 수 없습니다. poppler가 필요합니다.") from exc
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.stderr.strip() or "pdftotext 실행에 실패했습니다.") from exc
    return completed.stdout


def normalize_text(raw_text: str) -> list[str]:
    text = raw_text.replace("\x1a", f" {ANSWER_TOKEN} ")
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")
    text = text.replace("\xa0", " ")
    text = CONTROL_CHAR_RE.sub("", text)
    lines: list[str] = []
    for line in text.split("\n"):
        compact = re.sub(r"\s+", " ", line).strip()
        if compact:
            lines.append(compact)
    return lines


def clean_prompt(lines: list[str]) -> str:
    cleaned: list[str] = []
    for line in lines:
        candidate = line.strip()
        if not candidate:
            continue
        if FOOTER_RE.match(candidate) or PAGE_NUMBER_RE.match(candidate):
            continue
        cleaned.append(candidate)
    prompt = "\n".join(cleaned)
    prompt = ANSWER_MARKER_RE.sub(" ", prompt)
    prompt = re.sub(r"\n{3,}", "\n\n", prompt).strip()
    return prompt


def clean_answer(answer: str) -> str:
    candidate = answer.strip()
    candidate = FOOTER_RE.sub("", candidate).strip()
    return candidate


def build_section_id(course: str, month: int) -> str:
    course_slug = "experience" if course == "체험과정" else "inquiry"
    return f"{course_slug}-{month:02d}"


def parse_questions(lines: list[str]) -> dict[str, Any]:
    sections: list[dict[str, Any]] = []
    section_lookup: dict[str, dict[str, Any]] = {}
    questions: list[dict[str, Any]] = []
    warnings: list[str] = []

    current_section: Optional[dict[str, Any]] = None
    current_difficulty: Optional[str] = None
    current_question: Optional[OpenQuestion] = None
    active_range_notes: list[RangeNote] = []
    question_index = 0
    last_question_number = 0

    def finalize_question(reason: str) -> None:
        nonlocal current_question, question_index, active_range_notes, last_question_number
        if current_question is None:
            return
        if current_section is None or current_difficulty is None:
            warnings.append(f"문항 컨텍스트 누락: number={current_question.number}, reason={reason}")
            current_question = None
            return

        prompt = clean_prompt(current_question.prompt_lines + current_question.trailing_lines)
        answer = clean_answer(current_question.answer)
        if not prompt:
            warnings.append(
                f"질문 텍스트 비어 있음: {current_section['month']}월 {current_section['course']} {current_difficulty} {current_question.number}번"
            )
        if not answer:
            warnings.append(
                f"정답 비어 있음: {current_section['month']}월 {current_section['course']} {current_difficulty} {current_question.number}번"
            )

        applicable_notes = [note.text for note in active_range_notes if note.matches(current_question.number)]
        active_range_notes = [note for note in active_range_notes if note.end > current_question.number]

        question_index += 1
        question_id = f"Q{question_index:04d}"
        question = {
            "id": question_id,
            "course": current_section["course"],
            "course_rank": COURSE_ORDER[current_section["course"]],
            "month": current_section["month"],
            "title": current_section["title"],
            "section_id": current_section["id"],
            "difficulty": current_difficulty,
            "difficulty_rank": DIFFICULTY_ORDER[current_difficulty],
            "question_number": current_question.number,
            "prompt": prompt,
            "answer": answer,
            "notes": applicable_notes,
        }
        questions.append(question)
        current_section["actual_counts"][current_difficulty] += 1
        current_section["question_ids"].append(question_id)
        last_question_number = max(last_question_number, current_question.number)
        current_question = None

    for line in lines:
        if FOOTER_RE.match(line) or PAGE_NUMBER_RE.match(line):
            continue

        section_match = SECTION_RE.match(line)
        if section_match:
            finalize_question("new-section")
            month = int(section_match.group("month"))
            title = section_match.group("title").strip()
            course = section_match.group("course")
            section_id = build_section_id(course, month)
            current_section = {
                "id": section_id,
                "month": month,
                "title": title,
                "course": course,
                "course_rank": COURSE_ORDER[course],
                "expected_counts": {},
                "actual_counts": defaultdict(int),
                "question_ids": [],
            }
            sections.append(current_section)
            section_lookup[section_id] = current_section
            current_difficulty = None
            active_range_notes = []
            last_question_number = 0
            continue

        if current_section is None:
            continue

        difficulty_match = DIFFICULTY_RE.match(line)
        if difficulty_match:
            finalize_question("new-difficulty")
            current_difficulty = difficulty_match.group("difficulty")
            current_section["expected_counts"][current_difficulty] = int(difficulty_match.group("count"))
            active_range_notes = []
            last_question_number = 0
            continue

        range_note_match = RANGE_NOTE_RE.match(line)
        if range_note_match and current_difficulty is not None:
            finalize_question("range-note")
            note_text = line
            active_range_notes.append(
                RangeNote(
                    start=int(range_note_match.group("start")),
                    end=int(range_note_match.group("end")),
                    text=note_text,
                )
            )
            continue

        if current_difficulty is None:
            continue

        question_start_match = QUESTION_START_RE.match(line)
        if question_start_match:
            question_number = int(question_start_match.group("number"))
            if question_number <= last_question_number:
                question_start_match = None
            else:
                finalize_question("next-question")
                current_question = OpenQuestion(number=question_number)
                body = question_start_match.group("body").strip()
                if body:
                    parts = ANSWER_MARKER_RE.split(body, maxsplit=1)
                    if len(parts) == 2:
                        prompt_part, answer_part = parts
                        if prompt_part.strip():
                            current_question.prompt_lines.append(prompt_part.strip())
                        current_question.answer = answer_part.strip()
                        current_question.answered = True
                    else:
                        current_question.prompt_lines.append(body)
                continue

        if current_question is None:
            continue

        parts = ANSWER_MARKER_RE.split(line, maxsplit=1)
        if len(parts) == 2 and not current_question.answered:
            prompt_part, answer_part = parts
            if prompt_part.strip():
                current_question.prompt_lines.append(prompt_part.strip())
            current_question.answer = answer_part.strip()
            current_question.answered = True
            continue

        if current_question.answered:
            current_question.trailing_lines.append(line)
        else:
            current_question.prompt_lines.append(line)

    finalize_question("end-of-file")

    for section in sections:
        actual_counts = dict(section["actual_counts"])
        expected_counts = section["expected_counts"]
        for difficulty, expected_count in expected_counts.items():
            actual_count = actual_counts.get(difficulty, 0)
            if actual_count != expected_count:
                warnings.append(
                    f"카운트 불일치: {section['month']}월 {section['title']} {section['course']} {difficulty} "
                    f"expected={expected_count} actual={actual_count}"
                )
        section["actual_counts"] = actual_counts
        section["question_count"] = len(section["question_ids"])
        section["expected_total"] = sum(expected_counts.values())

    metadata = build_metadata(sections, questions, warnings)
    return {
        "metadata": metadata,
        "sections": sections,
        "questions": questions,
        "warnings": warnings,
    }


def build_metadata(
    sections: list[dict[str, Any]],
    questions: list[dict[str, Any]],
    warnings: list[str],
) -> dict[str, Any]:
    course_counts = Counter(question["course"] for question in questions)
    difficulty_counts = Counter(question["difficulty"] for question in questions)
    return {
        "title": "2026년 제2회 도전골든별 문제집",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_sections": len(sections),
        "total_questions": len(questions),
        "course_counts": dict(course_counts),
        "difficulty_counts": dict(difficulty_counts),
        "warning_count": len(warnings),
    }


def write_outputs(dataset: dict[str, Any], source_pdf: Path, output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    dataset["metadata"]["source_pdf"] = str(source_pdf)

    json_path = output_dir / "questions.json"
    js_path = output_dir / "questions.js"
    analysis_path = output_dir / "analysis.md"

    json_text = json.dumps(dataset, ensure_ascii=False, indent=2)
    json_path.write_text(json_text, encoding="utf-8")
    js_path.write_text(f"window.GOLDENSTAR_DATA = {json.dumps(dataset, ensure_ascii=False)};\n", encoding="utf-8")
    analysis_path.write_text(build_analysis_markdown(dataset), encoding="utf-8")

    return {"json": json_path, "js": js_path, "analysis": analysis_path}


def build_analysis_markdown(dataset: dict[str, Any]) -> str:
    metadata = dataset["metadata"]
    lines = [
        "# 도전골든별 PDF 분석 결과",
        "",
        f"- 생성 시각: {metadata['generated_at']}",
        f"- 원본 PDF: `{metadata['source_pdf']}`",
        f"- 섹션 수: {metadata['total_sections']}",
        f"- 문항 수: {metadata['total_questions']}",
        f"- 경고 수: {metadata['warning_count']}",
        "",
        "## 과정별 문항 수",
        "",
    ]
    for course, count in sorted(metadata["course_counts"].items(), key=lambda item: COURSE_ORDER[item[0]]):
        lines.append(f"- {course}: {count}")

    lines.extend(
        [
            "",
            "## 난이도별 문항 수",
            "",
        ]
    )
    for difficulty, count in sorted(metadata["difficulty_counts"].items(), key=lambda item: DIFFICULTY_ORDER[item[0]]):
        lines.append(f"- {difficulty}: {count}")

    lines.extend(
        [
            "",
            "## 섹션별 카운트",
            "",
            "| 과정 | 월 | 주제 | 예상 | 실제 |",
            "|---|---:|---|---:|---:|",
        ]
    )
    for section in sorted(dataset["sections"], key=lambda item: (item["course_rank"], item["month"])):
        lines.append(
            f"| {section['course']} | {section['month']} | {section['title']} | "
            f"{section['expected_total']} | {section['question_count']} |"
        )

    lines.extend(["", "## 경고", ""])
    if dataset["warnings"]:
        for warning in dataset["warnings"][:50]:
            lines.append(f"- {warning}")
        if len(dataset["warnings"]) > 50:
            lines.append(f"- ... 외 {len(dataset['warnings']) - 50}건")
    else:
        lines.append("- 없음")

    lines.append("")
    return "\n".join(lines)


def build_dataset(source_pdf: Path) -> dict[str, Any]:
    raw_text = run_pdftotext(source_pdf)
    lines = normalize_text(raw_text)
    return parse_questions(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="도전골든별 PDF에서 문항/정답을 추출합니다.")
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF_PATH, help="원본 PDF 경로")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="산출물 디렉터리")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    pdf_path = args.pdf.resolve()
    output_dir = args.output_dir.resolve()

    if not pdf_path.exists():
        raise SystemExit(f"PDF를 찾을 수 없습니다: {pdf_path}")

    dataset = build_dataset(pdf_path)
    paths = write_outputs(dataset, pdf_path, output_dir)

    print(
        json.dumps(
            {
                "total_questions": dataset["metadata"]["total_questions"],
                "warning_count": dataset["metadata"]["warning_count"],
                "json": str(paths["json"]),
                "js": str(paths["js"]),
                "analysis": str(paths["analysis"]),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
