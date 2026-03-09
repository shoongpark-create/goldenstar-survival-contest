const data = window.GOLDENSTAR_DATA;

const storageKeys = {
  stats: "goldenstar-study-stats",
  history: "goldenstar-study-history",
  wrong: "goldenstar-study-wrong",
  notes: "goldenstar-study-notes",
};

const state = {
  currentQuestion: null,
  currentQuestionGraded: false,
  stats: loadJson(storageKeys.stats, { seen: 0, correct: 0, wrong: 0 }),
  history: loadJson(storageKeys.history, []),
  wrongIds: new Set(loadJson(storageKeys.wrong, [])),
  notes: loadJson(storageKeys.notes, {}),
};

const elements = {
  courseFilter: document.querySelector("#courseFilter"),
  monthFilter: document.querySelector("#monthFilter"),
  difficultyFilter: document.querySelector("#difficultyFilter"),
  modeFilter: document.querySelector("#modeFilter"),
  searchInput: document.querySelector("#searchInput"),
  scopeLabel: document.querySelector("#scopeLabel"),
  questionTitle: document.querySelector("#questionTitle"),
  questionBadge: document.querySelector("#questionBadge"),
  questionNotes: document.querySelector("#questionNotes"),
  questionPrompt: document.querySelector("#questionPrompt"),
  answerInput: document.querySelector("#answerInput"),
  feedback: document.querySelector("#feedback"),
  answerReveal: document.querySelector("#answerReveal"),
  studyNoteInput: document.querySelector("#studyNoteInput"),
  seenCount: document.querySelector("#seenCount"),
  correctCount: document.querySelector("#correctCount"),
  wrongCount: document.querySelector("#wrongCount"),
  accuracyRate: document.querySelector("#accuracyRate"),
  historyList: document.querySelector("#historyList"),
  savedNotesList: document.querySelector("#savedNotesList"),
  nextQuestionButton: document.querySelector("#nextQuestionButton"),
  anotherQuestionButton: document.querySelector("#anotherQuestionButton"),
  checkAnswerButton: document.querySelector("#checkAnswerButton"),
  revealAnswerButton: document.querySelector("#revealAnswerButton"),
  resetStatsButton: document.querySelector("#resetStatsButton"),
  saveNoteButton: document.querySelector("#saveNoteButton"),
};

bootstrap();

function bootstrap() {
  populateFilters();
  bindEvents();
  renderStats();
  renderSavedNotes();
  renderEmptyState("범위를 고른 뒤 랜덤 문제를 받으면 학습을 시작할 수 있습니다.");
  renderScopeLabel();
}

function loadJson(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (error) {
    return fallback;
  }
}

function saveJson(key, value) {
  window.localStorage.setItem(key, JSON.stringify(value));
}

function populateFilters() {
  setOptions(elements.courseFilter, [
    ["all", "전체 과정"],
    ...unique(data.questions.map((item) => item.course)).map((value) => [value, value]),
  ]);
  setOptions(elements.monthFilter, [
    ["all", "전체 월"],
    ...unique(data.questions.map((item) => item.month))
      .sort((a, b) => a - b)
      .map((value) => [String(value), `${value}월`]),
  ]);
  setOptions(elements.difficultyFilter, [
    ["all", "전체 난이도"],
    ["하", "하"],
    ["중", "중"],
    ["상", "상"],
    ["최상", "최상"],
  ]);
}

function bindEvents() {
  [
    elements.courseFilter,
    elements.monthFilter,
    elements.difficultyFilter,
    elements.modeFilter,
  ].forEach((element) => {
    element.addEventListener("change", renderScopeLabel);
  });

  elements.searchInput.addEventListener("input", renderScopeLabel);
  elements.nextQuestionButton.addEventListener("click", () => pickQuestion());
  elements.anotherQuestionButton.addEventListener("click", () => pickQuestion());
  elements.revealAnswerButton.addEventListener("click", revealAnswer);
  elements.checkAnswerButton.addEventListener("click", checkAnswer);
  elements.resetStatsButton.addEventListener("click", resetStats);
  elements.saveNoteButton.addEventListener("click", saveStudyNote);
  elements.answerInput.addEventListener("keydown", handleAnswerKeydown);
}

function setOptions(target, entries) {
  target.innerHTML = entries
    .map(([value, label]) => `<option value="${value}">${label}</option>`)
    .join("");
}

function unique(values) {
  return [...new Set(values)];
}

function getFilteredQuestions() {
  const course = elements.courseFilter.value;
  const month = elements.monthFilter.value;
  const difficulty = elements.difficultyFilter.value;
  const query = elements.searchInput.value.trim().toLowerCase();
  const mode = elements.modeFilter.value;

  return data.questions.filter((question) => {
    if (course !== "all" && question.course !== course) return false;
    if (month !== "all" && String(question.month) !== month) return false;
    if (difficulty !== "all" && question.difficulty !== difficulty) return false;
    if (mode === "wrong" && !state.wrongIds.has(question.id)) return false;
    if (!query) return true;
    const haystack = `${question.title} ${question.prompt}`.toLowerCase();
    return haystack.includes(query);
  });
}

function renderScopeLabel() {
  const filtered = getFilteredQuestions();
  elements.scopeLabel.textContent = filtered.length
    ? `${filtered.length}문제가 현재 범위에 포함됩니다.`
    : "현재 조건에 맞는 문제가 없습니다.";
  updateActionState(filtered.length);
}

function pickQuestion() {
  const filtered = getFilteredQuestions();
  if (!filtered.length) {
    renderEmptyState("현재 조건에 맞는 문제가 없습니다. 필터를 다시 조정하세요.");
    return;
  }

  let next = filtered[Math.floor(Math.random() * filtered.length)];
  if (state.currentQuestion && filtered.length > 1) {
    while (next.id === state.currentQuestion.id) {
      next = filtered[Math.floor(Math.random() * filtered.length)];
    }
  }

  state.currentQuestion = next;
  state.currentQuestionGraded = false;
  elements.answerInput.value = "";
  elements.feedback.className = "feedback hidden";
  elements.feedback.textContent = "";
  elements.answerReveal.className = "answer-reveal hidden";
  elements.answerReveal.innerHTML = "";
  renderQuestion();
  updateActionState(filtered.length);
  focusAnswerInput();
}

function renderQuestion() {
  const question = state.currentQuestion;
  if (!question) return;

  elements.questionTitle.textContent = `${question.month}월 ${question.title}`;
  elements.questionBadge.textContent = `${question.course} · 난이도 ${question.difficulty}`;
  elements.questionPrompt.textContent = question.prompt;
  elements.questionNotes.innerHTML = (question.notes || [])
    .map((note) => `<p>${escapeHtml(note)}</p>`)
    .join("");
  const questionLabel =
    question.course === "체험과정"
      ? `체험 ${question.month}월 ${question.question_number}번`
      : `탐구 ${question.month}월 ${question.question_number}번`;
  elements.questionTitle.textContent = `${question.month}월 ${question.title} · ${questionLabel}`;
  elements.studyNoteInput.value = state.notes[question.id] || "";
}

function renderEmptyState(message) {
  state.currentQuestion = null;
  state.currentQuestionGraded = false;
  elements.questionTitle.textContent = "문제를 불러오세요";
  elements.questionBadge.textContent = "대기 중";
  elements.questionNotes.innerHTML = "";
  elements.questionPrompt.textContent = message;
  elements.answerInput.value = "";
  elements.studyNoteInput.value = "";
  elements.feedback.className = "feedback hidden";
  elements.feedback.textContent = "";
  elements.answerReveal.className = "answer-reveal hidden";
  elements.answerReveal.innerHTML = "";
  updateActionState();
}

function normalizeAnswer(value) {
  return value
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[“”"'`]/g, "")
    .replace(/[()\[\]{}]/g, "")
    .replace(/[.,:;!?]/g, "")
    .replace(/[·•]/g, "")
    .replace(/\s+/g, "");
}

function checkAnswer() {
  if (!state.currentQuestion || state.currentQuestionGraded) return;
  const userAnswer = elements.answerInput.value.trim();
  if (!userAnswer) {
    showFeedback("답안을 먼저 입력하세요.", "wrong");
    focusAnswerInput();
    return;
  }

  const correct = isAnswerCorrect(userAnswer, state.currentQuestion.answer);
  state.currentQuestionGraded = true;
  updateStats(correct, userAnswer);

  if (correct) {
    showFeedback("정답입니다. 같은 범위에서 다음 문제로 넘어가세요.", "correct");
    state.wrongIds.delete(state.currentQuestion.id);
  } else {
    showFeedback("오답입니다. 아래 모범답안을 확인하세요.", "wrong");
    state.wrongIds.add(state.currentQuestion.id);
    revealAnswer();
  }

  persistState();
  renderStats();
  updateActionState();
}

function revealAnswer() {
  if (!state.currentQuestion) return;
  elements.answerReveal.className = "answer-reveal";
  elements.answerReveal.innerHTML = `
    <strong>모범답안</strong><br />
    ${escapeHtml(state.currentQuestion.answer)}
  `;
}

function showFeedback(message, variant) {
  elements.feedback.className = `feedback ${variant}`;
  elements.feedback.textContent = message;
}

function handleAnswerKeydown(event) {
  if (event.key !== "Enter" || (!event.ctrlKey && !event.metaKey)) return;
  event.preventDefault();
  if (!elements.checkAnswerButton.disabled) {
    checkAnswer();
  }
}

function isAnswerCorrect(userAnswer, answer) {
  const normalizedUserAnswer = normalizeAnswer(userAnswer);
  return getAcceptedAnswers(answer).some((candidate) => normalizeAnswer(candidate) === normalizedUserAnswer);
}

function getAcceptedAnswers(answer) {
  const trimmedAnswer = answer.trim();
  const acceptedAnswers = new Set([trimmedAnswer]);
  const withoutReference = trimmedAnswer
    .replace(/\s*\((?:참고|참조)[^)]*\)\s*$/u, "")
    .replace(/\s*(?:참고|참조)\s*[:.].*$/u, "")
    .trim();

  if (withoutReference && withoutReference !== trimmedAnswer) {
    acceptedAnswers.add(withoutReference);
  }

  return [...acceptedAnswers];
}

function updateStats(correct, userAnswer) {
  state.stats.seen += 1;
  if (correct) {
    state.stats.correct += 1;
  } else {
    state.stats.wrong += 1;
  }

  state.history.unshift({
    id: state.currentQuestion.id,
    title: state.currentQuestion.title,
    answer: state.currentQuestion.answer,
    userAnswer,
    correct,
    month: state.currentQuestion.month,
  });
  state.history = state.history.slice(0, 12);
}

function renderStats() {
  const { seen, correct, wrong } = state.stats;
  const accuracy = seen ? Math.round((correct / seen) * 100) : 0;
  elements.seenCount.textContent = String(seen);
  elements.correctCount.textContent = String(correct);
  elements.wrongCount.textContent = String(wrong);
  elements.accuracyRate.textContent = `${accuracy}%`;
  elements.historyList.innerHTML = state.history.length
    ? state.history
        .map(
          (item) => `
            <li>
              <strong>${item.correct ? "정답" : "오답"}</strong>
              ${item.month}월 ${escapeHtml(item.title)}<br />
              입력: ${escapeHtml(item.userAnswer)}
            </li>
          `
        )
        .join("")
    : "<li>아직 풀이 기록이 없습니다.</li>";
}

function saveStudyNote() {
  if (!state.currentQuestion) return;
  const note = elements.studyNoteInput.value.trim();
  if (note) {
    state.notes[state.currentQuestion.id] = note;
  } else {
    delete state.notes[state.currentQuestion.id];
  }
  persistState();
  renderSavedNotes();
}

function renderSavedNotes() {
  const noteEntries = Object.entries(state.notes)
    .map(([id, note]) => {
      const question = data.questions.find((item) => item.id === id);
      return question ? { question, note } : null;
    })
    .filter(Boolean)
    .slice(0, 12);

  elements.savedNotesList.innerHTML = noteEntries.length
    ? noteEntries
        .map(
          ({ question, note }) => `
            <li>
              <strong>${question.month}월 ${escapeHtml(question.title)}</strong><br />
              ${escapeHtml(note)}
            </li>
          `
        )
        .join("")
    : "<li>저장된 메모가 없습니다.</li>";
}

function resetStats() {
  if (
    !window.confirm("학습 통계, 최근 기록, 오답 목록을 초기화할까요? 저장된 메모는 유지됩니다.")
  ) {
    return;
  }
  state.stats = { seen: 0, correct: 0, wrong: 0 };
  state.history = [];
  state.wrongIds = new Set();
  persistState();
  renderStats();
  renderScopeLabel();
}

function persistState() {
  saveJson(storageKeys.stats, state.stats);
  saveJson(storageKeys.history, state.history);
  saveJson(storageKeys.wrong, [...state.wrongIds]);
  saveJson(storageKeys.notes, state.notes);
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function updateActionState(filteredCount = getFilteredQuestions().length) {
  const hasQuestion = Boolean(state.currentQuestion);
  elements.nextQuestionButton.disabled = filteredCount === 0;
  elements.anotherQuestionButton.disabled = !hasQuestion || filteredCount === 0;
  elements.checkAnswerButton.disabled = !hasQuestion || state.currentQuestionGraded;
  elements.revealAnswerButton.disabled = !hasQuestion;
  elements.saveNoteButton.disabled = !hasQuestion;
  elements.answerInput.disabled = !hasQuestion || state.currentQuestionGraded;
  elements.studyNoteInput.disabled = !hasQuestion;
}

function focusAnswerInput() {
  if (elements.answerInput.disabled) return;
  elements.answerInput.focus({ preventScroll: true });
}
