# Architecture, data and prompts

As deployed per `docs/DEPLOY.md` (AWS, eu-west-1), with the start flow from the frontend redesign: `/start` and `POST /intake`.

## Diagram

```mermaid
flowchart LR
  subgraph Browser["Student's browser"]
    UI["React app<br/>screens, answer parser"]
    ENG["Diagnosis engine (TypeScript)<br/>Bayes + expected information gain"]
    CONTENT["content.json<br/>map, questions, translations"]
    UI --> ENG
    CONTENT --> ENG
  end
  subgraph AWS["AWS, eu-west-1 (Ireland)"]
    API["FastAPI on Lambda + HTTP API<br/>POST /intake · POST /translate"]
    BR["Amazon Bedrock (EU inference profile)<br/>structured output"]
    DDB["DynamoDB<br/>translation cache"]
    API --> DDB
    API --> BR
  end
  UI -- "once, before the diagnosis: the typed problem" --> API
  UI -- "only for a language not prepared yet" --> API
  subgraph Offline["Before any session (content pipeline)"]
    GEN["Generate questions<br/>(Bedrock, forced tool schema)"]
    VAL["Validate: JSON schema + sympy<br/>same answer and numbers in every language"]
    GEN --> VAL --> CONTENT
  end
```

Hosting: S3 + CloudFront (frontend), Lambda + HTTP API (backend), all in eu-west-1, deployed with `infra/deploy.py` (boto3). The Python reference engine and benchmark live in `backend/`; a parity test checks that the TypeScript and Python engines give identical traces on 20 fixed cases.

## Data

- No accounts, no names. The session lives in the browser's memory and `sessionStorage`.
- The student's answers never leave the browser. What goes to the model: the problem the student types (once, to pick the starting exercise; `/intake` never logs it) and our own question text (to translate it).
- Logs record route, status, cache hit, latency and tokens, never answers.
- The translation cache stores question id, language and text only.

## Structured outputs (Level 3 property)

- **Reading the typed problem (`POST /intake`):** the model returns, through a forced tool, the id of one starting exercise we have, or a reason (`no_topic`, `too_vague`). Code rejects any id that isn't in `content.json`; the frontend shows a plain message for `422 no_topic` / `too_vague`, and offers the example exercises on any other failure or after 15 s.
- **Questions:** each has `id`, `concept`, `answer`, `answer_type` (`integer` | `decimal` | `fraction`), `text` per language, `key_terms`, `mistakes` (`docs/DECISIONS.md`, data contract). Generated ones also carry a `solution_expr` that sympy evaluates and must equal the answer.
- **Translations:** return `text` and `key_terms`; rejected unless the numbers, the `$…$` maths and the key-term ids match the source, and the answer isn't leaked.
- **Invalid output:** one retry, then rejected (`422`); the app falls back to the class language (translation) or the examples (placing) and keeps going.
- **Tests:** offline, with a stubbed Bedrock client: `backend/tests/test_pipeline_generate.py`, `test_pipeline_translate.py`, `test_validate.py`, `test_app_live_translator.py`, `test_translation_check_cases.py`, and the `/intake` tests (backend) and `frontend/src/api/intake.test.ts` (one test per response type).

## Adaptation (Level 3 property)

Every question depends on all previous answers: the engine asks the one with the highest expected information gain. The same typed exercise leads two students down different paths: video 1, a language verdict in 11 questions (92%); video 2, the root *adding fractions* in 8 questions (95%) and a repair path.

## Prompts overview

| Prompt | Purpose | Model | Output schema | Validated by |
|---|---|---|---|---|
| `backend/pipeline/prompts/generate_*.txt` | Diagnosis questions per concept | `eu.anthropic.claude-haiku-5-5` | question object (`pipeline/schemas.py`) | schema, answer parser, sympy on `solution_expr`, text checks |
| `backend/pipeline/prompts/translate_*.txt` | Translate text and key terms (offline and live `/translate`) | same | `{text, key_terms}` | same numbers, same `$…$`, same key-term ids, no leaked answer |
| `/intake` prompt [path in `backend/`] | Read the typed problem and pick the starting exercise | same | `{entry_id}` or `{reason}` | `entry_id` exists in `content.json` |
| `backend/benchmark/llm_baseline.py` (prompt `a7-v1`) | A language model acting as the diagnoser (comparison only) | same | `{action, question_id, lang}` or `{action:"final", root, language_barrier}` | schema + legal-move check |

## Screenshots

[Add: the landing page, the `/start` screen with a typed problem, a question in the class language, the same in the student's language, the language verdict with the words, the maths result on the map, the repair path, the “not covered” screen, the teacher view (sample data).]
