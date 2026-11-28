# HANDOFF v2: prompt for the next Claude session

> Paste everything below the line into a new Claude Code session opened in the repo root (`C:\Users\Aditya\Desktop\edurism`). It is written as instructions to that session.
> Written Sat 28 Nov 2026, late evening (hackathon code freeze **Sun 29 Nov 03:00**, deadline **06:00**). Everything here was checked at the time of writing; re-check anything time-sensitive (live AWS state, branches) before acting on it.

---

You are taking over **Edurism**, a hackathon project (two tracks: **Reply "AI on Campus"** and **IMC "Tech for Good"**). The owner is **Aditya** (backend + AWS, and now also the frontend). Teammates **Daniel** (pitch material in `pitches/`) and **Jesus** (branding, `docs/ABOUT.md`) push to `main` too.

Work like a senior engineer: plan before building, small branches and PRs, `main` must always run, tests and checks before every merge, and honest claims only. **Don't start building until Aditya explicitly says "start"/"go".** If a message could be read either way, answer it and ask. Never add `Co-Authored-By` trailers or "Generated with" lines to commits or PRs (owner's rule).

## 1. Read first, in this order
1. `CLAUDE.md`: team rules, including the new **curated-content rule** (no AI-generated questions, answers or explanations; every item sourced and licensed; AI only translates).
2. `docs/DECISIONS.md`: final decisions and the **authoritative data contract (v2.0)**.
3. `docs/V2_CONTRACT.md`: the v2 build contract. Its rules (§1–§6, §7b–§7d) are binding: licences, the `source` object, pruning without invented edges, `topics`, concept `statement`/`translation_status`, the repair-screen flow, flowchart colours, topic search, the auto-translated labels.
4. `docs/PRODUCT.md`, `README.md`, `content/SOURCES.md`, `content/sources/README.md` (how the graph was extracted), `content/sources/QUESTIONS.md` (per-item provenance).
5. `docs/DEPLOY.md` (AWS, deploy script, kill switch, cleanup), `docs/FREEZE.md` (03:00 checklist).
6. `pitches/IMC/README.md` and `pitches/Reply/submission/README.md`: each starts with a "v2 changes" note listing the slides and videos still to update.

## 2. The product problem (owner's brief; the verbatim text is in the Appendix)
- Two onboarding questions come first, unchanged: **"Which language do you think in?"** and **"Which language is your class in?"**. Separating a **maths gap** from a **language barrier** is the core idea and the main selling point. Learners fail maths because of the language of instruction, and that is a big driver of dropout.
- Next, the learner says **what they struggle with**: their level, a topic (e.g. "conditional probability") or a specific problem, typed freely.
- The app breaks the hard problem into its **prerequisite subtopics**. Nobody learns conditional probability directly: it rests on basic probability, sample spaces, compound events, and so on.
- It asks short questions on those subtopics: anything from 2 to about 15, depending on the topic. The engine picks them adaptively and stops at 90% confidence or 12 questions.
- **Flowchart:** green = answered right, red = answered wrong, grey = not asked. The gap is marked as "your next step". A **language badge** shows where an item was wrong in the class language but right in the learner's own language.
- **Gap step:** a short explanation of the red subtopic. In v2 this is the **official standard statement**, not AI text. Then a **new, different question** on that subtopic. Then the **original complex problem again**, so the pieces combine.
- **Non-negotiable:** questions and the topic breakdown must be **curated from legitimate sources** (datasets, curricula, research), **never AI-generated or hallucinated**. AI is used **only for translation**, checked in code.
- **Coverage must be honest.** If a topic isn't covered, say so ("We don't cover this topic yet") and list what is covered. Never show random sums.
- **Juries:**
  - **Reply:** creativity 40%, impact, technical and presentation 20% each. Level 1 (define) and level 2 (a prototype a juror can try) are required. Level 3 is a bonus: adaptation, structured outputs, integration, lean AI.
  - **IMC:** technical, impact (reach and depth) and presentation, each scored 1–10.

## 3. What was decided and built (v2), now on `main`
**Content (`content/content.json`, version 2.0):**
- **3 topics, 24 concepts, 68 questions, 3 entry problems**, `repairs: []`.
- **All 68 earlier v1 questions were removed**: they were AI-written (60 "seed" plus 8 generated).
- **Questions:**
  - from **Illustrative Mathematics** first edition / IM K–12: 6–8, 9–12 Geometry Unit 8, K–5. Licence CC BY 4.0, from im.kendallhunt.com. Never IM v.360, which is CC BY-NC.
  - and **GSM8K** (OpenAI, MIT): 3 items, including the area entry.
  - IM answer keys need a teacher login, so **every answer was computed and verified in code**. Those items are `adapted: true`, and the notes say so.
  - `content/sources/check_answers.py` and `verify.json` recheck every answer.
- **Prerequisite graph:** the **Learning Commons Knowledge Graph v1.17.0, Math Coherence Map**, from Student Achievement Partners. The progressions are CC0, the KG export is CC BY 4.0, and the CCSS text is CC BY 4.0.
  - Only real `buildsTowards` edges are used, with at most 12 ancestors per topic.
  - Concepts with fewer than 2 sourced questions are dropped **together with their branch**. No invented edges.
  - Concept ids are `ccss_<code>`. Short labels are ours, shortened from the standard; the full official statement is kept verbatim.
- **Topics:**
  - `entry_cond_prob` → HSS-CP.A.3 (11 concepts: ratios/proportions → probability 0–1 → relative frequency → models → compound events → sample spaces → P(A|B)). Entry: an IM Geometry two-way table, answer 14/31.
  - `entry_linear_eq` → 8.EE.C.7.b (10 concepts). Entry: $\frac13(z+4)-6=\frac23(5-z)$, answer 8.
  - `entry_area_rect` → 3.MD.C.7.b (3 concepts). Entry: a GSM8K window problem, answer 768. This entry carries the language story, with the key terms area, length and width.
- **Translations:** `en` = `human` (the source). `de`/`tr`/`es` = `machine` (Bedrock Haiku 5.5), with code checks:
  - numbers, math and key terms are preserved;
  - `\text{}` labels may be translated only if they are words, never numbers or symbols;
  - converted units, translator notes, extra commands/arrows/line breaks outside math, and currency `\$` mistakes are all rejected.
  - Every shipped machine text must be labelled "auto-translated" in the UI.
- **Benchmarks:**
  - Engine, `backend/benchmark/results/engine.json` (v2 content, n=500): root 93.4%, language 89.6%, **both 85.4%**, 9.2 questions on average.
  - LLM baseline, `comparison.md` (v2 content, same 20 learners): engine **90% vs Claude Haiku 5.5 as diagnoser 35%** fully correct, with **0 vs ~12.4 model calls** and $0 vs ~$0.0023 per diagnosis.
  - The v1 results are kept in `results/v1/`.
  - Caveat to always state: "simulated learners test the search, not the teaching".
- **Verified research claims for the pitch** are in `docs/DECISIONS.md` "Claims we can defend" and `pitches/IMC/edurism_imc_sources.md` §7. They include: Prediger et al. (ZP10, German language skill predicts exam results), PISA 2022 (−53 points), DZHW (50% dropout in maths and natural sciences; 41% for international students), Sato et al. 2010 (linguistic simplification; a small effect, grades 7–8), the ITC translation guidelines, and the "Mathe sicher können – multilingual" analogue.
  - **Never claim that translation alone raises scores** (Abedi/CRESST 2006).
- **Backend:**
  - schema and validator enforce the v2 rules (sources, licence allow-list, https, ≥2 questions per concept, no orphans, statements, topics, statuses);
  - `backend/pipeline/build_v2.py` assembles the content from `content/sources/{graph,questions}.json` and translates;
  - the live `/translate` (Lambda, DynamoDB cache, Bedrock) uses the same checks;
  - TS and Python engines are at parity, including blocking words (entry key terms count, only with a language barrier). The parity test also runs on real v2 content.
- **Checks at handoff:**
  - backend `pytest`: **773 passed, 0 skipped** (Node 22 on PATH so the TS parity test runs);
  - `ruff` clean; `pipeline.validate` OK; `check_answers.py` OK;
  - frontend `tsc` clean and vitest **206/206**.

## 4. Live state on AWS (eu-west-1, account 310318660222, profile `edurism`)
- **Web:** https://d2h3fdsl95u9lj.cloudfront.net is **still the v1 frontend with v1 content.** It wasn't redeployed, because the v2 frontend isn't built yet.
- **API:** https://sfl0vm03ac.execute-api.eu-west-1.amazonaws.com serves **v2 content from commit `995797b`**. That predates the final translation fixes, so the live Turkish `entry_cond_prob` text still has the leaked translator note.
  - **First job: redeploy the API from `main`** (`backend/.venv/Scripts/python infra/deploy.py api`), then run `python infra/smoke.py --expect-sha <main sha>`.
- **Version mismatch until the v2 frontend ships:** the v1 web asks `/translate` for v1 ids, which the v2 API answers with 404, so it quietly falls back. The new smoke check warns about this.
- **Translation-cache warm-up for v2:** a deploy agent started it for `uk,ar,ru,pl,ro,fa,ps,ku,ti,so,sq,fr,it`. **Its completion wasn't confirmed.** After redeploying, run `python infra/smoke.py --skip-checks --warm <langs> --passes 2`. Pass 2 should be all cached; list any 422s.
- **Resources:**
  - Lambda `team14-edurism-api`: python3.11, 1024 MB, 29 s, reserved concurrency 10.
  - HTTP API `sfl0vm03ac`: throttle 50/100.
  - DynamoDB `team14-edurism-translations`.
  - S3 `team14-edurism-web` + CloudFront `E3UGOXOYROQ8QA` (OAC).
  - Log group with 7-day retention.
- **Kill switch:** `backend/.venv/Scripts/python infra/deploy.py kill`. Undo with `deploy.py api`. `RESERVED_CONCURRENCY=0` in `deploy.env` means **no cap**, not "off".

## 5. Open work, in priority order
1. **Redeploy the API from `main`** and run the smoke check (see §4). Then warm the cache.
2. **The v2 frontend.** The owner has **new mockups** and will start a new frontend agent from them.
   - A partial earlier attempt is on branch **`feat/v2-frontend`** (pushed, **unreviewed**). Reuse its data-shape/types work (commit `3d43c69`); the UI will follow the mockups.
   - **Binding requirements** (V2_CONTRACT §7b–§7d; reviewer findings):
     - the two language questions first;
     - topic search that **suggests and never auto-starts**, with all covered topics always listed, plus the honest **"We don't cover this topic yet"** screen;
     - green/red/grey flowchart from actual answers (never colour alone; icons and text too), the root marked separately, a per-node language badge, and full names on focus;
     - gap step: official statement (in the learner's language where translated, credited, labelled), then **one new unasked question** in fallback order, then retry;
     - **retry graded against `entry.answer`**. `frontend/src/pages/flow.ts` `retryQuestion` still grades against the concept's first question: **must change**;
     - **"auto-translated" label on all `machine` text**, including shipped content (`api/prefetch.ts` returns `auto:false` for prepared text today);
     - **per-item source credit** plus a footer credit with the KG `attributionStatement` and the CCSS notice;
     - `scripts/sync-content.mjs` **must not copy `content/sources/`** (it would publish `verify.json` and `check_answers.py`);
     - `pages/flow.ts` `blockingTerms` must also resolve **entry** key terms (e.g. `width`);
     - KaTeX `\begin{array}` two-way tables must render inside `MathText` (LTR, scrolling on narrow screens);
     - the mock engine (`?engine=mock`) and `?demo=1` must work with v2 content;
     - bump the session storage key to v2;
     - all strings in en/de/tr/es, plain language, accessible, `dir="rtl"` with math LTR.
   - **Keep the TS engine at parity with Python.** The backend parity test enforces it (`EDURISM_FRONTEND_DIR` can point at another checkout).
3. **Deploy the web** (`infra/deploy.py web`), warm the cache, run the full smoke check, then go through `docs/FREEZE.md`: tag `v0.1-hackatum` and confirm that `/health` equals the tag.
4. **Docs truth pass at the freeze:**
   - The README "What is live" rows (topic search, map, gap step, labels, retry) are described as real. Downgrade any that didn't ship. Fill in the README `/translate` status cell.
   - Remove placeholders like `[covered topic]`/`[root concept]` in the pitch scripts after recording.
5. **For the teammates:**
   - update the binary slides listed in the pitch READMEs;
   - **re-record all 4 demo videos** on v2;
   - replace "about ten questions" in the pitch scripts with "at most 12" or the v2 figure (~9).
6. **Human spot-check (honesty):**
   - 13 standard alignments were chosen during curation rather than taken from IM's tags (listed in `QUESTIONS.md`, "Alignment by the curator");
   - the Common Core notice in `content/SOURCES.md`;
   - a few source pages.
   
   Only then may anyone say "human-checked".
7. **Optional:** more topics, using the same curated pipeline. Don't fill gaps by writing questions.

## 6. Environment facts and gotchas
- **Shell and Python:**
  - Windows 11, Git Bash plus PowerShell, `core.autocrlf=true`, so local `prettier --check` is noisy; use `--end-of-line auto`.
  - Python venv: `backend/.venv/Scripts/python` (Python 3.12 locally; code targets 3.11). Ruff: E,F,W,I,UP,B,SIM, line length 100.
- **Node:**
  - System Node is 20.12, which is **too old** (Vite and Vitest need 22.12 or newer). A portable Node 22 was used from a temp scratch folder that may be gone.
  - Install Node 22 LTS (`winget install OpenJS.NodeJS.LTS`), or download the portable zip from nodejs.org.
  - In Git Bash, prepend paths in `/c/...` form, never `C:/...`, because the colon splits PATH.
  - If `npm ci` hits a rolldown native-binding error, install `@rolldown/binding-win32-x64-msvc@<rolldown version>` with `--no-save`.
- **AWS:**
  - The AWS CLI is at `C:\Program Files\Amazon\AWSCLIV2\aws.exe` and is not on PATH in Git Bash. Prefer the scripts (boto3).
  - Event account constraints: **eu-west-1 only**, every name starts with `team14-`.
  - **CloudFormation/SAM, Amplify, Budgets, Service Quotas and Cost Explorer are denied**, so `infra/deploy.py` replaces SAM.
  - Bedrock model: **`eu.anthropic.claude-haiku-5-5`**. Claude 5 rejects `temperature`, and the code omits it.
- **Config:** `infra/deploy.env` is gitignored and must exist locally. Values: AWS_PROFILE=edurism, AWS_REGION=eu-west-1, BEDROCK_MODEL_ID=eu.anthropic.claude-haiku-5-5, ALLOWED_ORIGINS=http://localhost:5173, RESERVED_CONCURRENCY=10.
- **GitHub:** the `gh` CLI login on this PC is **invalid**. `git push` works through the credential manager. To open or merge PRs, ask the owner to run `gh auth login -h github.com -w`, or give them the compare link.
- **Content gotchas:**
  - currency is written `\$`;
  - no thousands separators;
  - percent answers must be converted;
  - no figure-dependent items unless the data is reproduced in text;
  - a key-term id has one English text everywhere;
  - entries need `answer` + `answer_type`.
- **Old worktrees:** these were used for the parallel build and are all merged or obsolete; they can be removed with `git worktree remove`: `C:\Users\Aditya\Desktop\edurism-wt\*` (a6-live, a7-baseline, a8-deploy, a9-freeze, frontend-fixes, v2-graph, v2-questions, v2-backend, v2-docs, v2-frontend).

## Appendix: the owner's brief, verbatim (as dictated)
> So I am thinking of something where we ask the user for their language, the two languages that we are asking, just fuck, the two languages that we are asking, do you think in, and the class in. The language that they are thinking in and the language of class they are taking in for the math subjects, and right now we are challenging two tracks, which is IMC and replay. Okay, let us think in that perspective first, and based on the criteria for reply, this seems fun because right now we can just say we have some concepts, we are doing it, but for IMC and this to combine, and it seems a pretty off and a boring implementation, but a good it's a really good solution that we are solving, but there is somewhere that our implementation is so bad that it's not actually showing up how good our solution is. So what I'm telling is we can have that languages option first too, and the second one should be asking what problems do they have in math. Is it our first we can ask based on the level that they are in math, or we can ask what topics are they feeling hard, or what particular question that they feel hard in. They may be able to type anything, but I need you to research on how we can do this. Because I don't think we can just show quotient rule and rectangle, that is so bad. And I want to know how are these AI questions generated, because I think personally we can have a particular data set or a AI paper where original PhD mathematicians would have published, where simple mathematics, so complex mathematics problems can be solved, and how do these PhD professors teach complex problems like for example a particular conditional probability problem is a combination of previous probability topics that you need to learn. Nobody can learn conditional probability directly. They need to learn specific subtopics to know the main topic. So instead of just us giving one topic and telling you have to learn this, we can ask them from that, and for example they entered conditional probability, they are not understanding. When they say that and they click help me, we generate some questions which are sub-questions for the subtopics that require to be learnt or to be known to solve a conditional probability problem. So first we give them a simple basic probability to say a dice, and crazy, literally a sub problems for the subtopics that are needed to be solved for the complex problem that they are feeling hard in. Now after they finish all the sub problems and they click check or finish for the 9 questions or the 12 questions that are needed based on the subtopics. For example, a specific topic of math can even need 10 subtopics or 15 subtopics, so 15 questions. Else it may also just need 2 questions. So after they answer it, they check. The flowchart must generate in such a way that either it shows a user knows user knows one subtopic, and the third subtopic, but doesn't know the second subtopic, due to which he doesn't know how to solve the complex problem. So a complex problem is a combination of 3 subtopics. First, second and third subtopic. The user answered correctly for the first subtopic question, but the second subtopic question answer was wrong, but the third subtopic question was right. So in the flowchart we will show a red box where it says that question was wrong, and the first one and the third subtopic we'll say it was green, so you answered it right. So when this they see the flowchart and the flowchart will tell that you need to focus on this particular topic. When that topic comes, then we can use a bedrock model or any model to just summarize that this is the topic or this is the topic, and just give them a glimpse of it, and next would be giving another question on that subtopic which they answered wrong, but a different question, we can't give the same question obviously. After they answer that correctly, we will give the complex problem they were feeling problem with. So they may end up actually answering the complex problem in such a way that all 3 subtopics combine. So they will learn the whole complex problem and the subproblem, so the basics go right. Due to which their actual problem goes right. So this is the flow is what we need to think on. But right now we can't end up generating questions, because the jury is gonna ask what is the point of view and AI. We will become a mask. We can't be an AI generating, AI questions generator. We need to be such that the questions that are being given for a complex problem, the sub-questions that are being given for a complex problem, need to be maybe from a data set or some research papers or methods to teach math. There must be something out there where can help these language barriers, We cannot forget language barriers also, because that is the most research topic that people do not cannot learn or fail math because of language barriers and the way TOM people drop out and everything. That is for the language barrier. So for the language barrier, the complex problems, language translation we are doing with AI. But the questions, the sub-questions that we are giving, those also cannot be just AI generated. What I am telling is they must be backed with a particular data set or a research paper or a methods in which a research paper has designed it to be sub or subtopic or minimized into steps or broken down into steps of a complex problem. So a complex problem can be broken down into such steps. There must be a really good research paper or a data set for particular topic, and in case if you still don't know that particular topic, to give sub-questions, then we can just tell we are still improving our model or something, but we need to have as many questions as possible, but each and every question that is generated can never be a hallucinated app. It must be a proper legitimate question, and never forget, please check out our product statement, what our product statement is telling. Language barriers we are taking out, and we are helping people also come in and learn complex problems with simple basic questions. This is what I want to do. So I would love you to run 3-4 agents separately to first research on how we would like to generate these questions without using AI. We don't want to generate questions, we want to curate the question. We want to check out the live reports, the research papers, the PhD scholars, the actual way to solve math. So we need to curate that, but not AI generate. But use AI translation to translate those questions, please.

Owner's follow-up decisions (same evening): all 68 v1 questions were AI-written, so they are removed and **no more AI-generated questions** are allowed. Coverage is open-ended and honest: say what is not covered yet, and only claim what is covered. The language-barrier research is the main selling point.
