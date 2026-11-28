# Architecture, data and prompts

Design as in `docs/BUILD_PLAN.md`. **[Confirm with the devs what is deployed and delete what isn't.]**

## Diagram

```mermaid
flowchart LR
  subgraph Browser["Student's browser (works offline once loaded)"]
    UI["React app<br/>screens, answer parser"]
    ENG["Diagnosis engine (TypeScript)<br/>Bayes + expected information gain"]
    CONTENT["content.json<br/>map, questions, translations"]
    UI --> ENG
    CONTENT --> ENG
  end
  subgraph AWS["AWS, eu-west-1"]
    API["FastAPI on Lambda<br/>POST /translate"]
    BR["Amazon Bedrock<br/>structured output"]
    DDB["DynamoDB<br/>translation cache"]
    API --> DDB
    API --> BR
  end
  UI -- "only for a language not prepared yet" --> API
  subgraph Offline["Before any session (content pipeline)"]
    SRC["Curated sources<br/>expert graph + openly licensed questions"]
    TR["Translate<br/>(Bedrock, forced tool schema)"]
    VAL["Validate: JSON schema, sources + sympy<br/>same numbers and answer in every language"]
    SRC --> TR --> VAL --> CONTENT
  end
```

Hosting: S3 + CloudFront (frontend); the API on Lambda + HTTP API, deployed by `infra/deploy.py`. The Python reference engine and benchmark live in `backend/`; a parity test checks that the TypeScript and Python engines give identical results on 20 fixed cases.

## Data

- No accounts, no names. The session lives in the browser's memory and `sessionStorage`.
- Only question text is sent to the model, never a student's answer. Logs record route, status, cache hit, latency and tokens, never answers.
- Bedrock runs in an EU region (`eu-west-1`, Ireland).

## Structured outputs (Level 3 property)

- **Output structure:** the only model output is a translation: `text` and `key_terms`, forced into a tool schema. The questions themselves are curated: `id`, `concept`, `answer`, `answer_type` (`integer` | `decimal` | `fraction`), `text` per language, `key_terms`, and a `source` object (name, URL, licence) (`docs/DECISIONS.md`, data contract v2.0).
- **Validation:** JSON schema; referential checks (concepts and prerequisites exist, no cycles); sympy checks that the stored answer is correct and that every language version has the same numbers and answer; key-term ids all present.
- **Invalid output:** one retry, then rejected (`422`); the app falls back to the class language and keeps going.
- **Tests:** [list the tests: missing field, wrong type, unsupported `answer_type`, changed number in a translation].

## Adaptation (Level 3 property)

Every question depends on all previous answers: the engine asks the one with the highest expected information gain. The same failed exercise leads two students down different paths (video 1: a language verdict in [N] questions; video 2: a maths root, the official standard and one practice question).

## Prompts overview

[Paste each prompt from `backend/pipeline/` with its purpose, model, the schema it is forced into, and its validation.] *(v2: no prompt generates questions; question generation was removed.)*

| Prompt | Purpose | Model | Output schema | Validated by |
|---|---|---|---|---|
| [translate_content] | translate text and key terms | [model id] | `{text, key_terms}` | same numbers, same key-term ids, answer unchanged |
| [llm_baseline] | a language model acting as the diagnoser (comparison only) | [model id] | `{action, question_id, lang}` or `{action:"final", root, language_barrier}` | schema |

## Screenshots

[Add: onboarding, a question in the class language, the same in the student's language, the language verdict, the maths result on the map, the gap step, the teacher view (sample data).]
