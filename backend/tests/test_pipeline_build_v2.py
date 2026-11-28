"""v2 build (pipeline/build_v2.py): tiny staging fixtures, Bedrock stubbed, real validator."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from pipeline import build_v2 as b2
from pipeline.bedrock import StubBedrockClient
from pipeline.validate import validate_content

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "content" / "schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
KG = {
    "name": "Learning Commons Knowledge Graph",
    "url": "https://example.org/kg",
    "license": "CC BY 4.0",
    "adapted": False,
}


def concept(letter, prereqs=()):
    return {
        "id": f"ccss_{letter}",
        "code": letter.upper(),
        "name_en": f"Topic {letter.upper()}",
        "statement": f"Official text of standard {letter.upper()}.",
        "layer": 0,
        "prereqs": [f"ccss_{p}" for p in prereqs],
        "source": {**KG, "note": "label shortened from the standard text"},
    }


def src(n=1):
    return {
        "name": f"Open textbook, problem {n}",
        "url": f"https://example.org/p{n}",
        "license": "CC BY 4.0",
        "adapted": False,
    }


def question(qid, answer, text, terms=()):
    return {
        "id": qid,
        "concept": qid.rsplit("_", 1)[0],
        "text_en": text,
        "answer": answer,
        "answer_type": "fraction" if "/" in answer else "integer",
        "key_terms": [{"id": t, "text_en": t} for t in terms],
        "source": src(),
    }


def staging():
    """a -> b -> c -> d and a -> d; f -> b; e alone. b has one question, so b is dropped, and
    f (which reached d only through b) and e (no route) go too. Kept: a, c, d.

    Every English text has fewer than 5 distinct prose words of 4+ letters: fake_model "translates"
    by prefixing the language, and the untranslated check (app.text_checks) only judges longer
    texts."""
    graph = {
        "source": KG,
        "topics": [
            {"entry_id": "entry_d", "target": "ccss_d", "title_en": "Equations",
             "aliases_en": ["equation", "solve for x"]},
            {"entry_id": "entry_missing", "target": "ccss_a", "title_en": "Area",
             "aliases_en": ["area"]},
        ],
        "concepts": [
            concept("a"), concept("e"), concept("f"), concept("b", "af"), concept("c", "b"),
            concept("d", "ca"),
        ],
        "edges_used": [["ccss_a", "ccss_b"], ["ccss_f", "ccss_b"], ["ccss_b", "ccss_c"],
                       ["ccss_c", "ccss_d"], ["ccss_a", "ccss_d"]],
    }  # fmt: skip
    staged = {
        "questions": [
            question("ccss_a_1", "6", "Find the area of a 2 by 3 rectangle.", ["area"]),
            question("ccss_a_2", "12", "Find the area of a 3 by 4 rectangle.", ["area"]),
            question("ccss_b_1", "5", "Solve x + 1 = 6."),
            question("ccss_c_1", "1/2", "Toss a coin: probability of heads?"),
            question("ccss_c_2", "1/6", "Roll a die. Find the probability of a 6."),
            question("ccss_d_2", "3", "Solve the equation 2x + 1 = 7.", ["equation"]),
            question("ccss_d_1", "4", "Solve the equation 3x = 12.", ["equation"]),
            question("ccss_e_1", "7", "What is 3 + 4?"),
            question("ccss_e_2", "8", "What is 4 + 4?"),
            question("ccss_f_1", "9", "What is 3 times 3?"),
            question("ccss_f_2", "10", "What is 5 times 2?"),
        ],
        "entries": [
            {
                "id": "entry_d",
                "concept": "ccss_d",
                "persona": "learner",
                "class_language": "de",
                "text_en": "Solve the equation 5x - 3 = 12.",
                "answer": "3",
                "answer_type": "integer",
                "key_terms": [{"id": "equation", "text_en": "equation"}],
                "source": src(9),
            }
        ],
    }  # fmt: skip
    return graph, staged


# --------------------------------------------------------------------------- assembly


def test_assemble_prunes_without_inventing_edges():
    content, report = b2.assemble(*staging())
    assert content["version"] == "2.0" and content["repairs"] == []
    by_id = {c["id"]: c for c in content["concepts"]}
    assert list(by_id) == ["ccss_a", "ccss_c", "ccss_d"]  # by layer, then graph order
    assert by_id["ccss_c"]["prereqs"] == []  # its only prereq b was dropped; no a -> c edge
    assert by_id["ccss_d"]["prereqs"] == ["ccss_c", "ccss_a"]
    assert [by_id[c]["layer"] for c in by_id] == [0, 0, 1]
    assert report.thin == ["ccss_b (1 questions)"]
    assert report.off_route == ["ccss_e", "ccss_f"]
    assert report.dropped_questions == ["ccss_b_1", "ccss_e_1", "ccss_e_2", "ccss_f_1", "ccss_f_2"]
    edges = {(p, c["id"]) for c in content["concepts"] for p in c["prereqs"]}
    assert edges <= {tuple(e) for e in staging()[0]["edges_used"]}


def test_assemble_keeps_text_sources_and_marks_english_as_source_text():
    graph, staged = staging()
    content, _ = b2.assemble(graph, staged)
    q = next(q for q in content["questions"] if q["id"] == "ccss_a_1")
    assert q["text"] == {"en": staged["questions"][0]["text_en"]}
    assert q["key_terms"] == [{"id": "area", "text": {"en": "area"}}]
    assert q["translation_status"] == {"en": "human"}
    assert q["source"] == src()
    c = content["concepts"][0]
    assert c["name"] == {"en": "Topic A"}
    assert c["statement"] == {"en": "Official text of standard A."}
    assert c["source"]["code"] == "A" and c["source"]["statement"] == c["statement"]["en"]
    assert c["translation_status"] == {"en": "human"}
    e = content["entries"][0]
    assert e["class_language"] == "de" and e["answer"] == "3" and e["source"] == src(9)
    assert [q["id"] for q in content["questions"]] == [
        "ccss_a_1", "ccss_a_2", "ccss_c_1", "ccss_c_2", "ccss_d_2", "ccss_d_1",
    ]  # fmt: skip
    assert content["topics"] == [
        {
            "entry_id": "entry_d",
            "title": {"en": "Equations"},
            "aliases": {"en": ["equation", "solve for x"]},
            "translation_status": {"en": "human"},
        }
    ]
    assert staged == staging()[1]  # inputs untouched


def test_topic_without_entry_is_left_out():
    _, report = b2.assemble(*staging())
    assert report.dropped_topics == ["entry_missing"]


def test_entry_must_target_its_topic():
    graph, staged = staging()
    graph["topics"][0]["target"] = "ccss_c"
    with pytest.raises(b2.BuildError, match="topic target"):
        b2.assemble(graph, staged)
    graph["topics"][0]["fallback_target"] = "ccss_d"
    b2.assemble(graph, staged)


def test_on_routes_only_walks_kept_concepts():
    prereqs = {"a": [], "b": ["a"], "c": ["b"], "d": ["c", "a"]}
    assert b2.on_routes(prereqs, {"a", "c", "d"}, {"d"}) == {"a", "c", "d"}
    assert b2.on_routes(prereqs, {"a", "b", "d"}, {"d"}) == {"a", "d"}
    assert b2.on_routes(prereqs, {"a", "b", "c"}, {"d"}) == set()


def test_layers_are_longest_paths():
    assert b2.layers({"a": [], "b": ["a"], "c": ["a", "b"]}) == {"a": 0, "b": 1, "c": 2}
    with pytest.raises(b2.BuildError, match="cycle"):
        b2.layers({"a": ["b"], "b": ["a"]})


def test_entry_on_a_thin_concept_is_an_error():
    graph, staged = staging()
    staged["entries"][0]["concept"] = "ccss_b"
    graph["topics"][0]["target"] = "ccss_b"
    with pytest.raises(b2.BuildError, match="entry_d"):
        b2.assemble(graph, staged)


def test_entry_needs_an_answer():
    graph, staged = staging()
    del staged["entries"][0]["answer"]
    with pytest.raises(b2.BuildError, match="answer"):
        b2.assemble(graph, staged)


def test_prereq_not_in_the_graph_data_is_an_error():
    graph, staged = staging()
    graph["concepts"][-1]["prereqs"].append("ccss_e")
    with pytest.raises(b2.BuildError, match="not in edges_used"):
        b2.assemble(graph, staged)


def test_unknown_concept_and_missing_source_are_errors():
    graph, staged = staging()
    staged["questions"][0]["concept"] = "ccss_x"
    with pytest.raises(b2.BuildError, match="unknown concept"):
        b2.assemble(graph, staged)
    graph, staged = staging()
    del staged["questions"][0]["source"]
    with pytest.raises(b2.BuildError, match="no source"):
        b2.assemble(graph, staged)


def test_key_term_must_occur_in_the_english_text():
    graph, staged = staging()
    staged["questions"][0]["key_terms"] = [{"id": "width", "text_en": "width"}]
    with pytest.raises(b2.BuildError, match="does not occur"):
        b2.assemble(graph, staged)


def test_assembled_english_content_validates_apart_from_the_entry_language():
    content, _ = b2.assemble(*staging())
    errors = validate_content(content, SCHEMA)
    assert errors == ["[entry entry_d] no text in its class language 'de'"]
    content["entries"][0]["class_language"] = "en"
    assert validate_content(content, SCHEMA) == []


def test_split_aliases():
    assert b2.split_aliases("- Gleichung\n\n* x lösen\nGleichung\n  P(A|B) ") == [
        "Gleichung",
        "x lösen",
        "P(A|B)",
    ]


# --------------------------------------------------------------------------- translation

BLOCK = re.compile(r"(?:Question|Topic name|Standard|Search words):\n(.*?)\n\n", re.S)


def _prompt_parts(prompt: str) -> tuple[list[str], str, dict[str, str]]:
    langs = re.findall(r"\(([a-z]{2})\)", prompt.splitlines()[0].split("into:")[1])
    text = BLOCK.search(prompt).group(1)
    terms = {}
    if "Key terms" in prompt:
        block = prompt.split("Key terms")[1].split("Required")[0]
        terms = dict(re.findall(r"^- ([a-z_]+): (.+)$", block, re.M))
    return langs, text, terms


def fake_model(bad: dict[str, int] | None = None):
    """Prefixes the source with the language; `bad` = {lang: times} returns a wrong number."""
    bad = dict(bad or {})

    def responder(request):
        langs, text, terms = _prompt_parts(request["messages"][0]["content"][0]["text"])
        out = []
        for lang in langs:
            t = f"{lang.upper()}: {text}"
            if bad.get(lang):
                bad[lang] -= 1
                t += " 99"
            terms_out = [{"id": k, "text": v} for k, v in terms.items()]
            out.append({"lang": lang, "text": t, "key_terms": terms_out})
        return {"translations": out}

    return responder


def write_staging(tmp_path: Path, graph=None, staged=None) -> list[str]:
    g, s = staging()
    (tmp_path / "graph.json").write_text(json.dumps(graph or g), encoding="utf-8")
    (tmp_path / "questions.json").write_text(json.dumps(staged or s), encoding="utf-8")
    return [
        "--graph", str(tmp_path / "graph.json"),
        "--questions", str(tmp_path / "questions.json"),
        "--out", str(tmp_path / "content.json"),
        "--out-dir", str(tmp_path / "out"),
        "--schema", str(SCHEMA_PATH),
        "--model-id", "eu.example.model-v1:0",
    ]  # fmt: skip


def prompts(client) -> list[str]:
    return [c["messages"][0]["content"][0]["text"] for c in client.calls]


def test_build_translates_everything_a_learner_reads(tmp_path):
    args = write_staging(tmp_path)
    client = StubBedrockClient(fake_model())
    assert b2.main(args, client=client) == 0
    content = json.loads((tmp_path / "content.json").read_text(encoding="utf-8"))
    assert validate_content(content, SCHEMA) == []
    # 6 questions + 1 entry + 3 x (name + statement) + topic title + topic aliases
    assert len(client.calls) == 15
    status = {"de": "machine", "en": "human", "tr": "machine", "es": "machine"}
    for item in content["questions"] + content["entries"]:
        assert list(item["text"]) == ["de", "en", "tr", "es"]
        assert item["translation_status"] == status
        assert item["text"]["de"] == "DE: " + item["text"]["en"]
        for term in item.get("key_terms", []):
            assert list(term["text"]) == ["de", "en", "tr", "es"]
    c = content["concepts"][0]
    assert c["name"] == {"de": "DE: Topic A", "en": "Topic A", "tr": "TR: Topic A",
                         "es": "ES: Topic A"}  # fmt: skip
    assert c["statement"]["tr"] == "TR: Official text of standard A."
    assert c["translation_status"] == status
    (topic,) = content["topics"]
    assert topic["title"]["es"] == "ES: Equations"
    assert topic["aliases"]["de"] == ["DE: equation", "solve for x"]
    assert topic["translation_status"] == status
    kinds = [p.split(" from ")[0] for p in prompts(client)]
    assert kinds.count("Translate this name of a school maths topic") == 4  # 3 names + title
    assert kinds.count("Translate this official school maths standard (a learning goal") == 3
    assert kinds.count("Translate these search words for one school maths topic") == 1
    de = json.loads((tmp_path / "out" / "translations" / "de.json").read_text(encoding="utf-8"))
    assert {"name:ccss_a", "statement:ccss_a", "topic:entry_d", "aliases:entry_d"} <= set(
        de["items"]
    )
    assert all(r["model_id"] == "eu.example.model-v1:0" for r in de["items"].values())


def test_rebuild_uses_the_cache_and_retranslates_only_changed_text(tmp_path):
    args = write_staging(tmp_path)
    assert b2.main(args, client=StubBedrockClient(fake_model())) == 0
    first = (tmp_path / "content.json").read_bytes()

    again = StubBedrockClient(fake_model())
    assert b2.main(args, client=again) == 0
    assert again.calls == []
    assert (tmp_path / "content.json").read_bytes() == first

    graph, staged = staging()
    staged["questions"][1]["text_en"] = "Find the area of a 4 by 3 rectangle."
    write_staging(tmp_path, graph, staged)
    changed = StubBedrockClient(fake_model())
    assert b2.main(args, client=changed) == 0
    assert len(changed.calls) == 1
    content = json.loads((tmp_path / "content.json").read_text(encoding="utf-8"))
    q = next(q for q in content["questions"] if q["id"] == "ccss_a_2")
    assert q["text"]["tr"] == "TR: Find the area of a 4 by 3 rectangle."


def test_rejected_translation_is_retried_once_with_reasons(tmp_path):
    args = write_staging(tmp_path)
    client = StubBedrockClient(fake_model(bad={"tr": 1}))
    assert b2.main(args, client=client) == 0
    retry = prompts(client)[1]
    assert "rejected" in retry and "(tr)" in retry.splitlines()[0]
    assert "(de)" not in retry.splitlines()[0]


def test_missing_class_language_translation_refuses_to_write(tmp_path, capsys):
    args = write_staging(tmp_path)
    client = StubBedrockClient(fake_model(bad={"de": 1000}))
    assert b2.main(args, client=client) == 1
    assert not (tmp_path / "content.json").exists()
    assert "no text in its class language 'de'" in capsys.readouterr().err


def test_missing_other_language_still_writes_and_exits_2(tmp_path):
    args = write_staging(tmp_path)
    client = StubBedrockClient(fake_model(bad={"es": 1000}))
    assert b2.main(args, client=client) == 2
    content = json.loads((tmp_path / "content.json").read_text(encoding="utf-8"))
    assert all("es" not in q["text"] and "de" in q["text"] for q in content["questions"])
    assert all("es" not in c["name"] for c in content["concepts"])
    assert validate_content(content, SCHEMA) == []


def test_dry_run_and_no_translate_make_no_calls(tmp_path):
    args = write_staging(tmp_path)
    client = StubBedrockClient(fake_model())
    assert b2.main([*args, "--dry-run"], client=client) == 1  # untranslated entry: invalid
    assert client.calls == [] and not (tmp_path / "content.json").exists()
    assert b2.main([*args, "--no-translate", "--langs", "en"], client=client) == 1
    assert client.calls == []


def test_bad_staging_file_is_reported(tmp_path, capsys):
    args = write_staging(tmp_path)
    (tmp_path / "graph.json").write_text("{", encoding="utf-8")
    assert b2.main(args, client=StubBedrockClient(fake_model())) == 1
    assert "can't assemble" in capsys.readouterr().err


def test_assembly_is_deterministic():
    graph, staged = staging()
    a, _ = b2.assemble(copy.deepcopy(graph), copy.deepcopy(staged))
    b, _ = b2.assemble(graph, staged)
    assert a == b


BS = chr(92)
TABLE = (
    "The table shows snacks. $"
    + BS
    + "begin{array}{l|c} & "
    + BS
    + "text{apple} "
    + BS
    + BS
    + " "
    + BS
    + "text{class A} & 4 "
    + BS
    + "end{array}$ Probability?"
)


def test_worded_labels_and_label_fixer():
    assert b2.worded_labels(TABLE) == ["apple", "class A"]
    job = b2._job("q_1", "handwritten", TABLE, {})
    label_job = b2._job("labels:q_1", "labels", "apple" + chr(10) + "class A", {})
    cache = {"de": {"labels:q_1": {"source_hash": label_job.hash, "key_terms": {},
                                   "text": "Apfel" + chr(10) + "Klasse A"}}}  # fmt: skip
    fix = b2.label_fixer(cache)
    model = TABLE.replace("The table shows snacks.", "Die Tabelle.")
    fixed = fix(job, "de", model)
    assert BS + "text{Apfel}" in fixed and BS + "text{Klasse A}" in fixed and "& 4" in fixed
    assert fix(job, "tr", model) == model  # no label translation cached for tr
    cache["de"]["labels:q_1"]["text"] = "Apfel"  # line count differs: leave the text alone
    assert fix(job, "de", model) == model


def test_build_translates_table_labels(tmp_path):
    graph, staged = staging()
    staged["questions"][3]["text_en"] = TABLE
    staged["questions"][3]["answer"] = "1/2"
    args = write_staging(tmp_path, graph, staged)

    def responder(request):
        prompt = request["messages"][0]["content"][0]["text"]
        if prompt.startswith("Translate these labels"):
            langs, text, _ = _prompt_parts(prompt.replace("Labels:", "Search words:"))
            out = [{"lang": lang, "text": text.replace("apple", lang + "-apple"),
                    "key_terms": []} for lang in langs]  # fmt: skip
            return {"translations": out}
        return fake_model()(request)

    client = StubBedrockClient(responder)
    assert b2.main(args, client=client) == 0
    content = json.loads((tmp_path / "content.json").read_text(encoding="utf-8"))
    q = next(q for q in content["questions"] if q["id"] == "ccss_c_1")
    assert BS + "text{de-apple}" in q["text"]["de"]
    assert BS + "text{apple}" in q["text"]["en"]


def test_reply_without_key_terms_gets_the_glossary_words():
    from pipeline import translate_content as tc

    job = b2._job("q_1", "handwritten", "Solve the equation x = 1.", {"equation": "equation"})
    raw = {"lang": "de", "text": "Löse die Gleichung x = 1."}
    filled = tc._fill_missing_terms(raw, job, {"equation": "Gleichung"})
    assert filled["key_terms"] == [{"id": "equation", "text": "Gleichung"}]
    assert tc._fill_missing_terms(raw, job, {}) is raw  # no glossary word: stays rejected
