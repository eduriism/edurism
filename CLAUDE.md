# CLAUDE.md: conventions for every Claude Code session on Edurism

Read these first: `docs/DECISIONS.md` (final decisions + the data contract), `docs/PRODUCT.md` (what we're building) and `docs/ROADMAP.md` (plan and deadlines).

## Rules
- The product name is **Edurism**. Don't introduce other product names in code, UI or docs.
- **Don't change the `content/` format** (`docs/DECISIONS.md`, "Data contract v3") on your own. If it must change, update that section in the same PR and tell the team.
- Edurism isn't tied to any single charity. Don't hard-code charity names in the product.
- `main` must always run. Work on your own branch and open small PRs.
- **Never commit secrets** (`.env`, AWS keys, OpenRouter keys). Use `backend/.env` locally.
- **No AI calls during a diagnosis** in the frontend. Learner-triggered AI calls: `POST /intake` (once, before the diagnosis, ids checked against the graph in code, text never logged) and `POST /translate` for unprepared languages (cached).
- **AI-written content is allowed, never AI-decided answers.** Questions are generated offline (`backend/pipeline/v3/`): code computes every answer with sympy, a second AI pass must solve it to the same value, and `pipeline/v3/lint.py` rejects long, visual or multi-part items. Licences go in the source registry (`graph.json` `sources`), shown only on `/credits`.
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
