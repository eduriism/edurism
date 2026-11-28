"""Re-check the four pitch demo routes against a content.json with the shipped engine.

Usage: python3 -B pitches/tools/check_video_routes.py [path/to/content.json]
Prints one markdown table per video (what to type, right/wrong) and the verdict,
and flags any difference from the routes written in pitches/*/demo-videos.md.
"""
import copy, json, re, sys
REPO = str(__import__("pathlib").Path(__file__).resolve().parents[2])
sys.path.insert(0, REPO + '/backend')
from engine.engine import Engine, is_mastered, prereq_closures

path = sys.argv[1] if len(sys.argv) > 1 else REPO + '/content/content.json'
content = json.load(open(path, encoding='utf-8'))
Q = {q['id']: q for q in content['questions']}
cl = prereq_closures(content)

def plain(t):
    t = re.sub(r'\\frac\{([^{}]*)\}\{([^{}]*)\}', r'\1/\2', t)
    return t.replace('$', '').replace('\\cdot', '·').replace('\\square', '□').replace('^3', '³').replace('\\', '')

def wrong_answer(q):
    m = q.get('mistakes') or []
    return m[0]['answer'] if m else '(any wrong)'

# Persona rules (same as in demo-videos.md)
def lang_persona_tr(q, lang_tag, txt):   # IMC 1: word problems in Turkish fail
    return not (lang_tag == 'class' and q['concept'] == 'area_rect_word')
def lang_persona_suppose(q, lang_tag, txt):   # Reply 1: English "Suppose…" fails
    return not (lang_tag == 'class' and txt.strip().startswith('Suppose'))
def math_persona(root):
    return lambda q, lang_tag, txt: is_mastered(q['concept'], root, cl)

VIDEOS = [
    ('IMC 1 · language', 'area_rect_word', 'en', 'tr', lang_persona_tr, ('language', None, 7, 94)),
    ('IMC 2 · maths (1F)', 'frac_add', 'en', 'tr', math_persona('frac_add'), ('concept', 'frac_add', 6, 95)),
    ('Reply 1 · language', 'deriv_quotient', 'es', 'en', lang_persona_suppose, ('language', None, 11, 92)),
    ('Reply 2 · maths', 'deriv_quotient', 'es', 'en', math_persona('frac_add'), ('concept', 'frac_add', 8, 95)),
]

problems = 0
for name, concept, think, cls, persona, expected in VIDEOS:
    c = copy.deepcopy(content)
    c['entries'].append({'id': 'entry_check', 'persona': 'x', 'concept': concept,
                         'class_language': cls, 'text': {cls: 'x'}})
    e = Engine(c, 'entry_check', think, cls, 2026)
    print(f'\n### {name} (think {think}, class {cls}, entry concept {concept})\n')
    print('| # | Asked in | Question | Type | Result |\n|---|---|---|---|---|')
    i = 0
    while (a := e.next()) is not None:
        i += 1
        q = Q[a.question_id]
        lang = cls if a.lang == 'class' else think
        txt = q['text'].get(lang, '??')
        ok = persona(q, a.lang, txt)
        e.answer(a, ok)
        print(f"| {i} | {lang} | {plain(txt)} | `{q['answer'] if ok else wrong_answer(q)}` | {'right' if ok else 'wrong'} |")
    r = e.result()
    pct = round(r.confidence * 100)
    print(f'\nVerdict: {r.outcome}, root {r.root}, {pct}%, {r.questions_asked} questions, words {r.blocking_term_ids}')
    if (r.outcome, r.root, r.questions_asked, pct) != expected:
        problems += 1
        print(f'**CHANGED** vs the pitch: expected {expected}. Update demo-videos.md, script.md and the slide notes.')
    elif not r.blocking_term_ids and r.outcome == 'language':
        print('**WARNING**: language verdict with no words on the words screen (add key terms).')
print(f'\n{len(VIDEOS) - problems} of {len(VIDEOS)} routes match the pitch.')
