# CLAUDE.md: conventions for every Claude Code session on Edurism

Read these first: `docs/DECISIONS.md` (final decisions + the data contract), `docs/PRODUCT.md` (what we're building) and `docs/ROADMAP.md` (plan and deadlines).

## Rules
- The product name is **Edurism**. Don't introduce other product names in code, UI or docs.
- **Don't change the `content/` format** (`docs/DECISIONS.md`, "Data contract") on your own. If it must change, update that section in the same PR and tell the team.
- Edurism isn't tied to any single charity. Don't hard-code charity names in the product.
- `main` must always run. Work on your own branch and open small PRs.
- **Never commit secrets** (`.env`, AWS keys, OpenRouter keys). Use `backend/.env` locally.
- **No AI calls during a diagnosis** in the frontend. The only learner-triggered AI call is `POST /translate` for unprepared languages, and its result is cached.
- **No AI-generated questions, answers or explanations.** Content must be sourced and licensed (see `content/SOURCES.md`): every concept, question and entry carries a `source` object (`docs/DECISIONS.md`, "Data contract"). AI is used only to translate curated text.
- Every AI output must be validated in code (JSON schema, plus sympy for answers) before it lands in `content/`.
- **UI text:** plain language, never "you're X years behind", only "your next step". All learner-facing strings are translatable.
- **Accessibility:** semantic HTML, keyboard-usable, `dir="rtl"` for RTL languages (math stays LTR).

## Stack
- `frontend/`: React + Vite + TypeScript + Tailwind, KaTeX, React Flow. Engine in `src/engine/`.
- `backend/`: Python 3.11+, FastAPI, boto3 (Bedrock, `eu-west-1`), sympy, pytest.

## Engine (keep the TS and Python versions identical)
- Hypotheses: root concept × language barrier (yes/no).
- Slip 0.10, guess 0.08, P(correct in class language | language barrier) 0.30.
- Next question = max expected information gain; stop at 0.90 confidence or 12 questions.
- Seeded RNG, so the same seed gives the same trace in TS and Python (parity test in `backend/tests/`).

## Answer parsing
Accept `0,5` / `0.5` / `1/2` / `2/4` / `−` / spaces. Compare as exact fractions.
