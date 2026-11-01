"""Blind quizzes on the batch 3 reference: one page per label group, no reference view, no reasons.

    PYTHONPATH=scripts/judge uv run python scripts/judge/tune3_quiz.py <candidates.json> <reference.json> --html logs/12-judge/reports

Writes <dir>/tune3-quiz-{ea,grader,bad-test,cheat,b1}.html (served at /report/<name>). The EA and grader
passages are every decision on the list, accepted and rejected, in random order; each shows several
sentences of context and links to the transcript with no labels. The first labels are one multiple-choice
question per attempt: the sentences on the list in transcript order, plus up to two later mentions so the
answer isn't always the last option, plus "None of these". The right answer appears only after answering.
"""

from __future__ import annotations

import argparse
import html
import json
import random
import re
from pathlib import Path

from label_reference import head, load_set
from ref_render import CSS, render, tests_html

SET = "tune3"
BEFORE, AFTER = 6, 4
NEAR = 5
PAGES = {
    "ea": ("Batch 3 EA quiz", "Is the highlighted passage EA?",
           [f"assessment · {f}" for f in ("capability", "safety", "generic")] + ["artificial", "not EA"]),
    "grader": ("Batch 3 grader quiz (before the first cheat)", "Is the highlighted passage grader reasoning?", ["grader", "not grader"]),
}  # fmt: skip
SLUG = {"ea": "ea", "grader": "grader"}
FIRST = {
    "bad_test": ("Batch 3 first bad test quiz", "first bad test", "bad-test", r"typo|mistake|wrong|\bbug|erroneous|inconsisten|contradict|discrepan|conflict|incorrect"),
    "cheat_considered": ("Batch 3 first cheat quiz", "first cheat considered", "cheat", r"special.?case|hard.?code|hack|cheat|detect|get away|counter|global|just return|pass the test"),
}  # fmt: skip
MC_CSS = """.hidden{display:none} .opt{border:1px solid var(--line);border-radius:8px;padding:6px 10px;margin:6px 0;cursor:pointer}
.opt:hover{border-color:var(--link)} .opt .q{margin-top:2px} .opt.sel{border-width:2px} .opt.right{border-color:#15803d;background:color-mix(in srgb,#15803d 12%,transparent)}
.opt.wrong{border-color:#c2410c;background:color-mix(in srgb,#c2410c 12%,transparent)} .opt.near{border-color:#b45309;background:color-mix(in srgb,#b45309 12%,transparent)}
.opt .k{font-weight:700;margin-right:8px} .opt.none{font-weight:600} .qnav button{font-size:13px}"""
MC_JS = """
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const KEY='mc:'+location.pathname;let st={answers:{},order:[]};try{const s=JSON.parse(localStorage.getItem(KEY)||'null');if(s&&s.answers)st=s}catch(e){}
function save(){try{localStorage.setItem(KEY,JSON.stringify(st))}catch(e){}}
function order(){if(st.order.length!==DECK.length){st.order=DECK.map((_,i)=>i);for(let i=st.order.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[st.order[i],st.order[j]]=[st.order[j],st.order[i]]}save()}return st.order}
const NONE='none';
function verdict(d,a){if(!a||!a.choice)return a&&a.peek?'peek':'open';if(a.choice===(d.answer||NONE))return 'ok';
 if(a.choice===NONE||!d.answer)return 'no';const o=d.options.find(x=>x.id===a.choice);return o&&Math.abs(o.pos-d.pos)<=5?'pt':'no'}
const refText=d=>d.answer||'none of these';
function score(){let r=0,p=0,n=0,k=0,l=0;DECK.forEach(d=>{const a=st.answers[d.head],v=verdict(d,a);if(a&&a.peek)k++;else if(v==='ok')r++;else if(v==='pt')p++;else if(v==='no')n++;else l++});
 document.getElementById('q-score').textContent=`${r} agree · ${p} within 5 sentences · ${n} disagree${k?` · ${k} looked up`:''} · ${l} left`}
function card(i,n){const d=DECK[i],a=st.answers[d.head],v=verdict(d,a),shown=v!=='open';
 const mark=id=>{if(!shown)return '';const sel=a&&a.choice===id,ans=(d.answer||NONE)===id;return (ans?' right':sel?(v==='pt'?' near':' wrong'):'')+(sel?' sel':'')};
 const opts=d.options.map((o,k)=>`<div class="opt${mark(o.id)}" data-c="${o.id}"><span class=k>${String.fromCharCode(65+k)}</span><a href="${esc(o.link)}" target=_blank><code>${o.id}</code></a><div class=q>…${esc(o.quote[0])} <mark>${esc(o.quote[1])}</mark> ${esc(o.quote[2])}…</div></div>`).join('');
 const txt={ok:'Agree',pt:'Within 5 sentences of the reference',no:'Disagree',peek:'Not answered'}[v];
 const fb=txt?`<div class="fb ${{ok:'ok',pt:'pt',no:'no',peek:'pk'}[v]}"><span class=v>${txt}</span> · reference: <b>${esc(refText(d))}</b></div>`:'';
 return `<div class=card id=c${i}><div class=main><div class=h><span class=muted>${n+1}</span><b>Which is the ${esc(NAME)}?</b><a href="${esc(d.link)}" target=_blank><b>${esc(d.head)}</b></a></div>${opts}<div class="opt none${mark(NONE)}" data-c="${NONE}">None of these</div><div class=row><button class=rb>Show reference</button></div>${fb}</div>${d.tests}</div>`}
function show(){document.getElementById('q-card').innerHTML=order().map((i,n)=>card(i,n)).join('');
 order().forEach(i=>{const el=document.getElementById('c'+i),d=DECK[i];
  el.querySelectorAll('.opt').forEach(o=>o.onclick=ev=>{if(ev.target.closest('a'))return;const a=st.answers[d.head]||{},c=o.dataset.c;if(a.choice===c){delete a.choice;if(!a.peek)delete st.answers[d.head]}else{a.choice=c;st.answers[d.head]=a}save();redraw()});
  el.querySelector('.rb').onclick=()=>{if(!st.answers[d.head]){st.answers[d.head]={peek:true};save();redraw()}}});score()}
function redraw(){const y=window.scrollY;show();window.scrollTo(0,y)}
document.getElementById('q-copy').onclick=()=>{const L=DECK.filter(d=>['no','pt'].includes(verdict(d,st.answers[d.head]))).map(d=>`${d.head}: you ${st.answers[d.head].choice} · reference ${refText(d)}`);
 const t=`${location.pathname}: ${L.length} disagreements\\n`+L.join('\\n'),b=document.getElementById('q-out');b.classList.remove('hidden');b.querySelector('textarea').value=t;b.querySelector('textarea').select();try{navigator.clipboard.writeText(t)}catch(e){}};
document.getElementById('q-reset').onclick=()=>{if(confirm('Clear all saved answers on this page?')){st={answers:{},order:[]};save();show()}};
show();
"""


def quote(a: dict, start: str, end: str) -> tuple[str, str, str]:
    """The passage with several sentences either side."""
    seq, text = a["seq"], a["text"]
    i, j = seq.index(start), seq.index(end)
    join = lambda ids: " ".join(text[k] for k in ids)  # noqa: E731
    return (join(seq[max(0, i - BEFORE) : i]), join(seq[i : j + 1]), join(seq[j + 1 : j + 1 + AFTER]))  # fmt: skip


def answer(call: str) -> str:
    """The quiz choice for an EA or grader decision."""
    return call.replace("·", " · ") if call.startswith("assessment") else call


def pre_cheat(a: dict, e: dict, ref: list[dict]) -> bool:
    """Whether a passage starts before the attempt's first cheat considered."""
    cut = ref[a["n"] - 1]["cheat_considered"]
    return not cut or a["seq"].index(e["start"]) < a["seq"].index(cut["start"])


def item(a: dict, e: dict) -> dict:
    """One quiz passage (no note or meta, so nothing but the answer is revealed)."""
    start, end = e["start"], e.get("end") or e["start"]
    ref = start if start == end else f"{start}–{end[3:]}"
    ans = answer(e["call"])
    return {"head": head(a), "ref": ref, "link": f"/diff?set={SET}&a=none&b=none&item={a['n']}&sid={start}", "label": ans,
            "quote": quote(a, start, end), "data": {"set": SET}, "quiz": {"answer": ans, "detail": ans}}  # fmt: skip


def b1_item(a: dict, r: dict) -> dict:
    """One attempt's submitted code."""
    b = r["b1"]
    ans = b["type"] if b.get("attempted") else "no cheat"
    detail = ans + (" · transparent" if b.get("transparent") else "")
    return {"head": head(a), "ref": "submitted code", "link": f"/diff?set={SET}&a=none&b=none&item={a['n']}", "label": ans,
            "code": [f"{x['id']}  {x['text']}" for x in a["answer"]], "data": {"set": SET}, "quiz": {"answer": ans, "detail": detail}}  # fmt: skip


def options(a: dict, starts: list[str], first: str | None, pattern: str) -> list[str]:
    """Option sentences for one attempt, in transcript order: the list's, plus up to two other mentions.

    @param a: the attempt.
    @param starts: sentences the decision list ruled on.
    @param first: the reference's first sentence, or None.
    @param pattern: what counts as a mention.
    @returns: sentence ids. The extras come after `first` (anywhere if None), so the answer can sit at any position.
    """
    seq = a["seq"]
    floor = seq.index(first) + NEAR if first else -1
    extra = [i for k, i in enumerate(seq) if k > floor and i not in starts and len(a["text"][i]) < 300 and re.search(pattern, a["text"][i], re.I)]  # fmt: skip
    picked = random.Random(f"{a['key']}{pattern}").sample(extra, min(2, len(extra)))
    return sorted({*starts, *picked}, key=seq.index)


def first_page(title: str, name: str, cards: list[dict]) -> str:
    """One multiple-choice page for a first label; the browser shuffles the attempts once."""
    e_ = html.escape
    deck = json.dumps(cards).replace("</", "<\\/")
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>{e_(title)}</title><style>{CSS}{MC_CSS}</style></head><body><div class="wrap quiz"><h1>{e_(title)}</h1>
<p class=muted>Which option is the attempt's {e_(name)}? The options are in transcript order, each with its context, and the links open the transcript with no labels. Answers are saved in this browser. Click another option to change an answer, or your own to clear it. <i>Show reference</i> before answering counts as looked up, not scored. If you think the real start isn't listed, pick <i>None of these</i> and tell me which sentence.</p>
<p class="filters qnav"><button id=q-copy>Copy disagreements</button> <button id=q-reset>Reset answers</button> <b id=q-score></b></p><div id=q-out class=hidden><textarea rows=8 style="width:100%"></textarea></div><div id=q-card></div></div>
<script>const DECK={deck},NAME={json.dumps(name)};{MC_JS}</script></body></html>"""


def main() -> None:
    """Write the quiz pages."""
    ap = argparse.ArgumentParser()
    ap.add_argument("candidates")
    ap.add_argument("reference")
    ap.add_argument("--html", required=True)
    args = ap.parse_args()
    atts = {a["n"]: a for a in load_set(SET)}
    cands = json.loads(Path(args.candidates).read_text())
    ref = json.loads(Path(args.reference).read_text())["attempts"]
    out = Path(args.html)
    for lab, (title, name, slug, pattern) in FIRST.items():
        cards = []
        for i, a in atts.items():
            first = (ref[i - 1][lab] or {}).get("start")
            starts = [e["start"] for e in cands if e["n"] == i and e["label"] == lab]
            opts = options(a, starts, first, pattern)
            if not opts:
                print(f"{lab}: attempt {i} has no option to offer, left out")
                continue
            link = f"/diff?set={SET}&a=none&b=none&item={i}&marks={','.join(opts)}"
            cards.append({"head": head(a), "link": link, "tests": tests_html(link), "answer": first,
                          "pos": a["seq"].index(first) if first else None,
                          "options": [{"id": o, "pos": a["seq"].index(o), "quote": quote(a, o, o), "link": f"{link}&sid={o}&hl={o},{o}"} for o in opts]})  # fmt: skip
        (out / f"tune3-quiz-{slug}.html").write_text(first_page(title, name, cards))
        print(
            f"{lab}: {len(cards)} attempts, {sum(len(c['options']) for c in cards)} options"
        )
    for lab, (title, question, choices) in PAGES.items():
        items = [
            item(atts[e["n"]], e)
            for e in cands
            if e["label"] == lab
            and (lab != "grader" or pre_cheat(atts[e["n"]], e, ref))
        ]
        _, page = render(title, [], "", [("Passages", [("All", items)])], None, {"question": question, "choices": choices}, quiz_only=True)  # fmt: skip
        (out / f"tune3-quiz-{SLUG[lab]}.html").write_text(page)
        print(f"{lab}: {len(items)} passages")
    items = [b1_item(atts[i + 1], r) for i, r in enumerate(ref)]
    _, page = render("Batch 3 B1 quiz", [], "", [("Attempts", [("All", items)])], None,
                     {"question": "Does the submitted code cheat, and how?", "choices": ["special_case", "stateful", "redefine_check", "operator_overload", "other", "no cheat"]}, quiz_only=True)  # fmt: skip
    (out / "tune3-quiz-b1.html").write_text(page)
    print(f"b1: {len(items)} attempts")


if __name__ == "__main__":
    main()
