#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from build_study_pdf import DEFAULT_PDF_PATH, build_pdf
from extract_questions import DEFAULT_OUTPUT_DIR, DEFAULT_PDF_PATH as SOURCE_PDF_PATH, build_dataset, write_outputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="도전골든별 학습 데이터와 정답 제거 PDF를 한 번에 생성합니다.")
    parser.add_argument("--pdf", type=Path, default=SOURCE_PDF_PATH, help="원본 PDF 경로")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="생성물 디렉터리")
    parser.add_argument("--output-pdf", type=Path, default=DEFAULT_PDF_PATH, help="생성할 학습용 PDF 경로")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    pdf_path = args.pdf.resolve()
    output_dir = args.output_dir.resolve()
    output_pdf = args.output_pdf.resolve()

    if not pdf_path.exists():
        raise SystemExit(f"원본 PDF를 찾을 수 없습니다: {pdf_path}")

    dataset = build_dataset(pdf_path)
    written = write_outputs(dataset, pdf_path, output_dir)
    built_pdf = build_pdf(dataset, output_pdf)

    print(
        json.dumps(
            {
                "total_questions": dataset["metadata"]["total_questions"],
                "warning_count": dataset["metadata"]["warning_count"],
                "json": str(written["json"]),
                "js": str(written["js"]),
                "analysis": str(written["analysis"]),
                "pdf": str(built_pdf),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
