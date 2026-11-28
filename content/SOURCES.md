# Sources and credits

Edurism's maths content is **curated, not generated**. No question, answer or explanation is written by AI. The short concept labels on the map are shortened from the official standard text; the full official statement is shown with its source. This page credits where the content comes from and lists the licences we accept. Every concept, question and entry in `content/content.json` also carries its own `source` object (name, URL, licence, and whether it was adapted), as defined in `docs/DECISIONS.md` ("Data contract").

## Changes we make (read with every credit below)

CC BY and CC BY-SA require us to say when we changed a work. We change or annotate the sources in four ways:

1. **Machine translation.** German, Turkish, Spanish and any language translated on demand are machine translations (Amazon Bedrock) of the English source text. They are modifications of the original work, made by Edurism, checked in code (same numbers, same maths, same key terms, answer unchanged) and marked `machine` in `translation_status`. No person has reviewed them yet.
2. **Adapted items.** Where we changed a question or entry (for example a multi-part problem reduced to one part, data from a figure written out as text, units or a percent sign removed from the answer, or an answer computed because the source has no answer key), the item is marked `adapted: true` and `source.note` describes the change. **Every Illustrative Mathematics answer was computed and verified by code**, because IM's answer keys need a teacher login, so every IM item is `adapted: true`. Notation-only conversions (for example `\( \)` to `$ $`, currency `$` to `\$`) apply to all items. Items with `adapted: false` keep the source's wording; the English text of every item is marked `human` (written by the source's authors, not machine-translated).
4. **Alignment to standards.** Items are aligned to standards during curation. Most follow the standards the source lesson addresses; a few alignments are ours, and they are listed in `sources/QUESTIONS.md` ("Alignment by the curator").
3. **Short concept labels.** The label shown for each concept is our shortening of the official standard text. The standard text itself is kept verbatim in `source.statement` and shown with its source, and the concept's `source.adapted` is `false`.

## The concept map

**Math Coherence Map**, by **Student Achievement Partners**, via the **Learning Commons Knowledge Graph v1.17.0**.

- Dataset documentation: https://docs.learningcommons.org/knowledge-graph/datasets/math-coherence-map
- Exports: https://cdn.learningcommons.org/knowledge-graph/v1.17.0/exports/
- **Licences:** the learning progressions were released by Student Achievement Partners under **CC0**; the Knowledge Graph export is provided by Learning Commons under **CC BY 4.0**. Attribution, as the data states it: *"Knowledge Graph is provided by Learning Commons under the CC BY-4.0 license. Learning Commons received learning progressions under CC0 from Student Achievement Partners."*
- **Standards text:** the Common Core State Standards for Mathematics, provided by Common Good Learning Tools under **CC BY 4.0**: *"Common Core Mathematics standards provided by Common Good Learning Tools available at https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf."* Copyright notice: **Common Core State Standards © NGA Center and CCSSO** (National Governors Association Center for Best Practices and Council of Chief State School Officers).
- **What we use:** only the directional `buildsTowards` relationships ("proficiency in one supports success in the other") become prerequisites. We never add a link that isn't in the data, and we call them "builds towards" links, not strict prerequisites. How the subgraph was extracted, with exact counts: [`sources/README.md`](sources/README.md) (script: `backend/scripts/extract_graph.py`).

## Questions and entry problems

Every question and entry problem comes from a cited, openly licensed source page, opened and checked during curation (the URL is recorded). Two sources are used: Illustrative Mathematics curricula and the GSM8K dataset. The full list, item by item, with each item's URL, licence and changes, plus the counts: **[`sources/QUESTIONS.md`](sources/QUESTIONS.md)**. The counts in the app are those after pruning (see `docs/DECISIONS.md`, "Data contract").

- Answers: GSM8K answers come from the dataset's own answer key. Illustrative Mathematics answers were computed and verified in code (see "Changes we make").

### Illustrative Mathematics (CC BY 4.0)

Quoted from the page footers as shown in `sources/QUESTIONS.md`. Pages used: im.kendallhunt.com (first-edition curricula, not IM v.360).

- **IM 6–8 Math** (Grades 6, 7, 8): "IM 6–8 Math was originally developed by Open Up Resources and authored by Illustrative Mathematics®, and is copyright 2017-2019 by Open Up Resources. It is licensed under the Creative Commons Attribution 4.0 International License (CC BY 4.0). OUR's 6–8 Math Curriculum is available at https://openupresources.org/math-curriculum/. Adaptations and updates to IM 6–8 Math are copyright 2019 by Illustrative Mathematics, and are licensed under the Creative Commons Attribution 4.0 International License (CC BY 4.0)."
- **IM 9–12 Math, Geometry, Unit 8** (conditional probability): "© 2019 Illustrative Mathematics®. Licensed under the Creative Commons Attribution 4.0 license."
- **IM K–5 Math** (Grades 1 and 3): "© 2021 Illustrative Mathematics®. Licensed under the Creative Commons Attribution 4.0 license."
- **Trademark:** "The Illustrative Mathematics name and logo are not subject to the Creative Commons license and may not be used without the prior and express written consent of Illustrative Mathematics." We use the name only for attribution. Edurism is not affiliated with or endorsed by Illustrative Mathematics or Open Up Resources.

### GSM8K (MIT)

**GSM8K** (Grade School Math 8K), `main` config, by OpenAI: https://github.com/openai/grade-school-math. Licence: MIT License, "Copyright (c) 2021 OpenAI" (https://raw.githubusercontent.com/openai/grade-school-math/master/LICENSE). A dataset, not a curriculum: it supplies 3 items, including the area-of-rectangles entry problem. Answers come from the dataset's own answer key (`#### n`).

### Share-alike

No item in v2 is under CC BY-SA. If one is added, it is marked in `sources/QUESTIONS.md`, and share-alike applies to it and its translations.

## Licences we accept

Exactly these licence strings are allowed in v2 content, with `https` URLs only: `CC0`, `CC0 1.0`, `CC BY 3.0`, `CC BY 4.0`, `CC BY-SA 4.0`, `MIT`, `Public Domain`, `US Public Domain`.

| Accepted | Not accepted |
|---|---|
| CC0, CC0 1.0 | Anything **NC** (non-commercial) or **ND** (no derivatives) |
| CC BY 3.0, CC BY 4.0 | OpenStax (CC BY-NC-SA, and an explicit "no LLM ingestion" clause that conflicts with our AI translation) |
| CC BY-SA 4.0 (items marked) | Illustrative Mathematics **v.360** (CC BY-NC). IM's first edition / "IM K–12 Math" (CC BY 4.0) is accepted, checked page by page. |
| MIT | **IM Tasks** (tasks.illustrativemathematics.org) |
| Public Domain, US Public Domain | **EngageNY / Eureka Math** |
| | Eedi (no redistribution), Khan Academy, CK-12, ASSISTments |
| | PISA and TIMSS items (permission needed); the MATH / AoPS dataset |

Questions about a credit or a licence: open an issue in the repository.
