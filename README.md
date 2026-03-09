# Golden Star Study Tools

도전골든별 출전 준비용 개인 프로젝트입니다. 문제집 PDF를 분석해서 아래 산출물을 만듭니다.

- `generated/questions.json`: 구조화된 문항/정답 데이터
- `generated/questions.js`: 로컬 HTML 앱에서 바로 쓸 수 있는 데이터
- `generated/analysis.md`: 섹션별 문항 수와 파싱 경고
- `generated/2026년_제2회_도전골든별_학습용_정답제거.pdf`: 정답 제거판 PDF

## 실행

```bash
cd goldenstar-survival-contest
python3 scripts/build_all.py
```

## 개별 실행

```bash
python3 scripts/extract_questions.py
python3 scripts/build_study_pdf.py
```

## 학습 앱

브라우저에서 아래 파일을 열면 됩니다.

`app/index.html`

데이터는 `study_tools/generated/questions.js`를 직접 읽기 때문에 별도 빌드 과정이 없습니다.

## 저장소 구성

- `app/`: 정답 확인, 오답 누적, 메모 저장이 가능한 정적 학습앱
- `generated/`: 문제 데이터, 분석 리포트, 정답 제거 PDF
- `scripts/`: PDF 추출과 생성 자동화 스크립트
- `index.html`: 배포용 랜딩 페이지
- `site.css`: 랜딩 페이지 스타일

## GitHub Pages 배포

이 저장소는 정적 사이트이므로 GitHub Pages로 바로 배포할 수 있습니다.

1. 저장소 루트에 앱 파일들과 `.github/workflows/deploy-pages.yml`을 커밋합니다.
2. GitHub 저장소의 `Settings > Pages`에서 `Build and deployment`를 `GitHub Actions`로 둡니다.
3. `main` 브랜치에 푸시하거나 `Deploy Study Tools` 워크플로를 수동 실행합니다.
4. 배포 후 루트 URL에서 랜딩 페이지가 열리고, 학습앱은 `/app/` 경로에서 접근할 수 있습니다.

## 참고

- 기본 입력 PDF 경로는 저장소 루트의 `2026년 제2회 도전골든별_문제집.pdf`입니다.
- 다른 위치의 PDF를 사용할 때는 `--pdf /path/to/file.pdf` 옵션을 넘기면 됩니다.
