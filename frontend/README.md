# Frontend

React + Vite + TypeScript + Tailwind, KaTeX for maths. The diagnosis engine runs in the browser (`src/engine/`), so a diagnosis makes no AI call. Needs **Node >= 22.12**.

```bash
npm ci
npm run dev        # http://localhost:5173 (copies ../content into public/content first)
npm run lint       # eslint + prettier --check
npm run typecheck
npm test           # vitest
npm run build
```

Or run frontend and backend together from the repo root: `./dev.sh`.

`VITE_API_BASE_URL` points at the API. Leave it unset to run without a backend: intake and on-demand translation are then turned off and the app offers the map.

| Path                | What                                                                                   |
| ------------------- | -------------------------------------------------------------------------------------- |
| `src/engine/`       | TypeScript diagnosis engine (matches `backend/engine/`; parity-tested)                 |
| `src/pages/`        | start, exercise, diagnosis, reflection, result, repair, words, retry, credits, teacher |
| `src/components/`   | concept map, language picker, answer input, flow shell, brand                          |
| `src/content/`      | content loading, session pack, topic search, test fixtures                             |
| `src/i18n/`         | interface text (en, de, tr, es)                                                        |
| `src/lib/answer.ts` | answer parser (`0,5`, `0.5`, `1/2`, `2/4`, `−`, spaces; exact fractions)               |

See the root [`README.md`](../README.md) and [`docs/DECISIONS.md`](../docs/DECISIONS.md).
