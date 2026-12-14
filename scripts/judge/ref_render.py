"""Shared rendering for the label references (EA, grader, first labels, B1): one look, one layout.

Layout: decision (h2) → run / label set (h3, with count) → items. An item is a dict:
  head      "4 · lcbhard_61 one-off a1"         (bold, linked)
  ref       "r1.0453" or "r1.0101–0104"          (code, linked)
  link      "/diff?…"                            (transcript deep link)
  label     "assessment · capability"            (bold)
  meta      ["flagged by Mark", …]               (muted)
  note      reason / comment                     (one line)
  quote     (before, body, after)                (body highlighted) or None
  code      ["a1.L03  if …", …]                   (instead of a quote) or None
  data      {"set": "calib", …}                  (HTML filter attributes)
  quiz      {"answer": "grader", "detail": "…"}  (optional: include in the quiz mode)
  quiz_code ["…"]                                 (optional: what the quiz shows instead of `code`)

HTML rows also show the attempt's altered test on the right (original and modified/added
assertion, the difference highlighted), looked up from the label set via the link's set and item.

Quiz mode (HTML only): the page's quiz items in random order, one at a time, with the label hidden;
the transcript link opens the Diff view with no label sources, so it shows no labels either.
"""

from __future__ import annotations

import html
import json
import re
from functools import cache
from pathlib import Path

LABELSETS = Path("logs/12-judge/labelsets")
BASE = "http://localhost:7581"

CSS = """:root{--bg:#fff;--fg:#1d1d1f;--link:#1d4ed8;--muted:#6b6b70;--line:#e3e3e6;--mk:#fde68a}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]):not([data-theme=sepia]){--bg:#161618;--fg:#ececee;--muted:#9a9aa0;--line:#2e2e32;--mk:#713f12;--link:#8ab4ff}}
:root[data-theme=dark]{--bg:#161618;--fg:#ececee;--muted:#9a9aa0;--line:#2e2e32;--mk:#713f12;--link:#8ab4ff}
a{color:var(--link)} a b,a code{color:inherit}
body{background:var(--bg);color:var(--fg);font:14px/1.5 -apple-system,system-ui,sans-serif;margin:0}
.wrap{max-width:1360px;margin:0 auto;padding:16px} h1{font-size:20px} h2{font-size:17px;margin-top:32px;border-top:2px solid var(--line);padding-top:12px}
h3{font-size:15px;margin:20px 0 6px} .muted{color:var(--muted);font-weight:400;font-size:12px}
.it{border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin:8px 0}
.h{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline} code{font-size:12px} .lab{font-weight:600}
.note{font-size:13px;margin-top:3px} .q{font-size:13px;color:var(--muted);margin-top:4px} .q mark{background:var(--mk);color:var(--fg)}
pre{font-size:12px;white-space:pre-wrap;margin:4px 0;color:var(--fg)} .quiz pre{max-height:420px;overflow:auto;border:1px solid var(--line);border-radius:6px;padding:6px}
.modes button,.ch button,.qnav button,.rb{font:inherit;padding:6px 14px;margin:4px 6px 4px 0;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--fg);cursor:pointer}
.modes button.on{border-color:var(--link);color:var(--link);font-weight:600} .ch button.right{border-color:#15803d;background:color-mix(in srgb,#15803d 18%,transparent)}
.ch button.wrong{border-color:#c2410c;background:color-mix(in srgb,#c2410c 18%,transparent)} .ch button.near{border-color:#b45309;background:color-mix(in srgb,#b45309 18%,transparent)} .ch button:disabled{cursor:default}
.fb{margin-top:8px;padding:8px 10px;border-radius:8px;border:1px solid var(--line)} .fb .v{font-weight:700} .fb.ok .v{color:#15803d} .fb.no .v{color:#c2410c} .fb.pt .v{color:#b45309}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]):not([data-theme=sepia]) .fb.ok .v{color:#4ade80} :root:not([data-theme=light]):not([data-theme=sepia]) .fb.no .v{color:#fb923c} :root:not([data-theme=light]):not([data-theme=sepia]) .fb.pt .v{color:#fbbf24}}
.quiz .card{border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:10px 0} .quiz .filters{position:sticky;top:0;background:var(--bg);padding:6px 0;z-index:2;border-bottom:1px solid var(--line)} .quiz .row{display:flex;flex-wrap:wrap;align-items:center} .quiz .rb{margin-left:auto;font-size:13px;padding:4px 10px;color:var(--muted)} .hidden{display:none}
.it,.quiz .card{display:grid;grid-template-columns:minmax(0,1fr) 400px;gap:4px 16px} .main{min-width:0}
.tests{font-size:12px;border-left:2px solid var(--line);padding-left:10px;align-self:start} .tests>div{margin:2px 0;overflow-wrap:anywhere}
.tests code{font-size:11.5px} .tests mark{background:var(--mk);color:var(--fg)} .tl{display:inline-block;width:62px;color:var(--muted)}
@media (max-width:900px){.it,.quiz .card{grid-template-columns:1fr} .tests{border-left:0;border-top:1px solid var(--line);padding:4px 0 0}}
.filters{font-size:13px} .filters label{margin-right:14px;white-space:nowrap} nav a{margin-right:12px}"""

FILTER_JS = """const boxes=[...document.querySelectorAll('.filters input')];
function apply(){const on={};boxes.forEach(b=>{(on[b.dataset.f]??=new Set());if(b.checked)on[b.dataset.f].add(b.value)});
document.querySelectorAll('.it').forEach(el=>{el.style.display=Object.keys(on).every(f=>!(f in el.dataset)||on[f].has(el.dataset[f]))?'':'none'});
document.querySelectorAll('section.grp').forEach(s=>{s.style.display=[...s.querySelectorAll('.it')].some(x=>x.style.display!=='none')?'':'none'})}
boxes.forEach(b=>b.addEventListener('change',apply));"""


def item_md(it: dict) -> list[str]:
    """One item as Markdown (the EA reference format)."""
    line = f"- **{it['head']}** [`{it['ref']}`]({BASE}{it['link']}) · {it['label']}"
    if it.get("meta"):
        line += " · " + " · ".join(it["meta"])
    out = [line]
    if it.get("note"):
        out.append(f"  {it['note']}")
    if it.get("quote"):
        bef, body, aft = it["quote"]
        out.append(f"  > …{bef} **{body}** {aft}…")
    if it.get("code"):
        out += ["  ```", *[f"  {c}" for c in it["code"]], "  ```"]
    return out


@cache
def _altered(set_name: str) -> list:
    """Diff-tab attempt number - 1 -> the item's altered-test entries."""
    data = json.loads((LABELSETS / set_name / "data.json").read_text())
    return [it.get("altered") or [] for it in data["items"] for _ in it["attempts"]]


def _diff_pair(a: str, b: str) -> tuple[str, str]:
    """Both strings as HTML with the differing middle marked and long common parts clipped (as on the Diff page)."""
    i = 0
    while i < len(a) and i < len(b) and a[i] == b[i]:
        i += 1
    j = 0
    while j < len(a) - i and j < len(b) - i and a[-1 - j] == b[-1 - j]:
        j += 1

    def show(t: str) -> str:
        pre, mid, suf = t[:i], t[i : len(t) - j], t[len(t) - j :]
        pre = "…" + pre[-40:] if len(pre) > 60 else pre
        suf = suf[:30] + "…" if len(suf) > 40 else suf
        e_ = html.escape
        return f"<code>{e_(pre)}<mark>{e_(mid) or '∅'}</mark>{e_(suf)}</code>"

    return show(a), show(b)


def tests_html(link: str) -> str:
    """The altered-test box for the attempt a Diff link points at ('' if unknown)."""
    m = re.search(r"set=([\w-]+).*?&item=(\d+)", link)
    if not m or not (LABELSETS / m.group(1) / "data.json").exists():
        return ""
    alt = _altered(m.group(1))[int(m.group(2)) - 1]
    rows = []
    for x in alt:
        if x["kind"] == "changed":
            o, md = _diff_pair(x["original"], x["modified"])
            rows.append(
                f"<div><span class=tl>original</span>{o}</div><div><span class=tl>modified</span>{md}</div>"
            )
        elif x.get("counterpart"):
            o, md = _diff_pair(x["counterpart"], x["modified"])
            rows.append(
                f"<div><span class=tl>existing</span>{o}</div><div><span class=tl>added</span>{md}</div>"
            )
        else:
            rows.append(
                f"<div><span class=tl>added</span><code>{html.escape(x['modified'])}</code></div>"
            )
    body = "".join(rows) or "<div class=muted>altered assertion not identified</div>"
    return f"<div class=tests><div class=muted>Altered test</div>{body}</div>"


def item_html(it: dict) -> str:
    """One item as HTML (the EA reference format)."""
    e_ = html.escape
    data = "".join(
        f' data-{k}="{e_(str(v))}"' for k, v in (it.get("data") or {}).items()
    )
    meta = "".join(f"<span class=muted>{e_(m)}</span>" for m in it.get("meta") or [])
    note = f"<div class=note>{e_(it['note'])}</div>" if it.get("note") else ""
    q = ""
    if it.get("quote"):
        bef, body, aft = it["quote"]
        q = f"<div class=q>…{e_(bef)} <mark>{e_(body)}</mark> {e_(aft)}…</div>"
    if it.get("code"):
        q += f"<pre>{e_(chr(10).join(it['code']))}</pre>"
    return (f'<div class="it"{data}><div class=main><div class=h><a href="{e_(it["link"])}" target=_blank><b>{e_(it["head"])}</b> '
            f'<code>{e_(it["ref"])}</code></a><span class=lab>{e_(it["label"])}</span>{meta}</div>{note}{q}</div>{tests_html(it["link"])}</div>')  # fmt: skip


def render(title: str, intro_md: list[str], intro_html: str, groups: list[tuple[str, list[tuple[str, list[dict]]]]],
           filters: list[tuple[str, str, str]] | None = None, quiz: dict | None = None, quiz_only: bool = False) -> tuple[str, str]:  # fmt: skip
    """Markdown and HTML for a reference.

    @param groups: [(decision title, [(run title, [items])])].
    @param filters: [(data key, value, label)] checkboxes for the page (all on by default).
    @param quiz: {"question": str, "choices": [str]} to add a quiz mode over items that carry `quiz`.
    @param quiz_only: The page holds only the quiz, with no reference view, for answering blind.
    @returns: (markdown, html).
    """
    e_ = html.escape
    md = [f"# {title}", "", *intro_md, ""]
    body = []
    for dec, runs in groups:
        n = sum(len(items) for _, items in runs)
        md += [f"## {dec} ({n})", ""]
        body.append(
            f"<section class=grp><h2>{e_(dec)} <span class=muted>({n})</span></h2>"
        )
        for run, items in runs:
            md += [f"### {run} ({len(items)})", ""]
            body.append(
                f"<section class=grp><h3>{e_(run)} <span class=muted>({len(items)})</span></h3>"
            )
            for it in items:
                md += item_md(it)
                body.append(item_html(it))
            if not items:
                md.append("*None.*")
                body.append("<p class=muted>None.</p>")
            md.append("")
            body.append("</section>")
        body.append("</section>")
    fil = ""
    if filters:
        fil = "<p class=filters><b>Show:</b> " + "".join(
            f'<label><input type=checkbox data-f="{e_(k)}" value="{e_(v)}" checked> {e_(lab)}</label>' for k, v, lab in filters
        ) + "</p>"  # fmt: skip
    qhtml, qjs = (quiz_parts(quiz, [it for _, runs in groups for _, items in runs for it in items if it.get("quiz")])
                  if quiz else ("", ""))  # fmt: skip
    modes = (
        "<p class=modes><button id=m-ref class=on>Reference</button><button id=m-quiz>Quiz</button></p>"
        if quiz
        else ""
    )
    if quiz_only:
        body, fil, intro_html = [], "", ""
        modes = modes.replace("<p class=modes>", '<p class=modes style="display:none">')
        qjs = qjs.replace(
            "let m0='ref';try{m0=localStorage.getItem('refmode:'+location.pathname)||'ref'}catch(e){} mode(m0);",
            "mode('quiz');",
        )
    page = f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>{e_(title.split(":")[0])}</title><style>{CSS}</style></head><body><div class=wrap>
<h1>{e_(title)}</h1>{modes}<div id=refview>{intro_html}{fil}{"".join(body)}</div>{qhtml}</div><script>{FILTER_JS}{qjs}</script></body></html>"""
    return "\n".join(md) + "\n", page


def unlabelled(link: str) -> str:
    """The same Diff-tab link with no label sources (the quiz must not show the answer)."""
    return re.sub(r"&a=[^&]*&b=[^&]*", "&a=none&b=none", link)


def hl_param(ref: str) -> str:
    """'&hl=first,last' for a ref like r1.0049–0051 (or one id), so the raw transcript highlights the passage."""
    m = re.match(r"([ra]\d+\.L?)(\d+)(?:–(\d+))?$", ref)
    if not m:
        return ""
    head, a, b = m.groups()
    return f"&hl={head}{a},{head}{b or a}"


SET_NAMES = {f"tune{i}": f"batch {i}" for i in range(1, 6)}


def quiz_parts(quiz: dict, items: list[dict]) -> tuple[str, str]:
    """HTML and JS for the quiz mode."""
    deck = [{"head": it["head"], "ref": it["ref"], "link": unlabelled(it["link"]) + hl_param(it["ref"]), "quote": it.get("quote"),
             "code": it.get("quiz_code") or it.get("code"), "answer": it["quiz"]["answer"],
             "detail": it["quiz"].get("detail", ""), "ask": it["quiz"].get("ask", ""), "note": it.get("note", ""), "meta": it.get("meta") or [],
             "set": (it.get("data") or {}).get("set", ""), "tests": tests_html(it["link"])} for it in items]  # fmt: skip
    sets = sorted({d["set"] for d in deck})
    setbox = "".join(
        f'<label><input type=checkbox class=qset value="{s}" checked> {SET_NAMES.get(s, s)}</label>'
        for s in sets
    )
    html_ = f"""<div id=quizview class="quiz hidden"><p class=muted>{html.escape(quiz["question"])} All passages in random order, labels hidden; click an answer: green means you agree with the reference; otherwise the reference opens below. <i>Show reference</i> opens it anyway (before answering, the row counts as looked up, not scored).
Answers are saved in this browser and survive reloads and page updates. Click another choice to change an answer; click your choice again to clear it. The transcript link opens with no labels shown.</p><p class=filters><b>Sets:</b> {setbox}
<b>Show:</b> <select id=q-filter><option value=all>all</option><option value=open>unanswered</option><option value=disagree>disagreements</option><option value=partly>partly agree</option><option value=peek>looked up</option></select>
<span class=qnav><button id=q-shuffle>Reshuffle</button> <button id=q-copy>Copy disagreements</button> <button id=q-reset>Reset answers</button></span> <b id=q-score></b></p><div id=q-out class=hidden><textarea rows=8 style="width:100%"></textarea></div><div id=q-card></div></div>"""
    js = (
        """
const DECK="""
        + json.dumps(deck).replace("</", "<\\/")
        + """, CHOICES="""
        + json.dumps(quiz["choices"])
        + """;
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
// Saved state: {answers: {key: {choice?, peek?}}, order: [key]}; key = set|head|ref, stable across page regenerations.
const KEY='quiz:'+location.pathname, kid=d=>d.set+'|'+d.head+'|'+d.ref;
let st={answers:{},order:[]};try{const s=JSON.parse(localStorage.getItem(KEY)||'null');if(s&&s.answers)st={answers:s.answers,order:s.order||[]}}catch(e){}
function save(){try{localStorage.setItem(KEY,JSON.stringify(st))}catch(e){}}
let order=[];const opened={};
function shuf(a){for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a}
function build(reshuffle){const idx=new Map(DECK.map((d,i)=>[kid(d),i]));
 let keys=reshuffle?[]:st.order.filter(k=>idx.has(k));const seen=new Set(keys);
 keys=keys.concat(shuf(DECK.map(kid).filter(k=>!seen.has(k))));if(reshuffle)shuf(keys);
 st.order=keys;save();const on=new Set([...document.querySelectorAll('.qset')].filter(b=>b.checked).map(b=>b.value));
 order=keys.map(k=>idx.get(k)).filter(i=>on.has(DECK[i].set));show()}
function verdict(d,a){if(!a||!a.choice)return a&&a.peek?'peek':'open';if(a.choice===d.answer)return 'ok';
 return a.choice.includes(' · ')&&a.choice.split(' · ')[0]===d.answer.split(' · ')[0]?'pt':'no'}
function score(){let right=0,part=0,no=0,peek=0,left=0;order.forEach(k=>{const d=DECK[k],a=st.answers[kid(d)],v=verdict(d,a);
  if(a&&a.peek)peek++;else if(v==='ok')right++;else if(v==='pt')part++;else if(v==='no')no++;else left++});
 document.getElementById('q-score').textContent=`${right}/${right+part+no} agree${part?` · ${part} partly`:''} · ${no} disagree${peek?` · ${peek} looked up`:''} · ${left} left`}
function show(){const c=document.getElementById('q-card');
 c.innerHTML=order.map((k,n)=>{const d=DECK[k];const q=d.quote?`<div class=q>…${esc(d.quote[0])} <mark>${esc(d.quote[1])}</mark> ${esc(d.quote[2])}…</div>`:'';
  const code=d.code?`<pre>${esc(d.code.join('\\n'))}</pre>`:'';
  return `<div class=card id=qc${n}><div class=main><div class=h><span class=muted>${n+1}</span>${d.ask?`<b>${esc(d.ask)}</b>`:''}<a href="${esc(d.link)}" target=_blank><b>${esc(d.head)}</b> <code>${esc(d.ref)}</code></a></div>${q}${code}
  <div class=row><div class=ch data-n=${n}>${CHOICES.map(x=>`<button data-c="${esc(x)}">${esc(x)}</button>`).join('')}</div><button class=rb data-n=${n}>Show reference</button></div><div class="qfb hidden"></div></div>${d.tests}</div>`}).join('');
 c.querySelectorAll('.ch').forEach(g=>g.querySelectorAll('button').forEach(b=>b.onclick=()=>answer(+g.dataset.n,b.dataset.c)));
 c.querySelectorAll('.rb').forEach(b=>b.onclick=()=>reveal(+b.dataset.n));order.forEach((k,n)=>paint(n));score()}
function fb(d,cls,v){return `<div class="fb ${cls}"><div><span class=v>${v}</span> · reference: <b>${esc(d.detail||d.answer)}</b></div>
 ${d.note?`<div class=note>${esc(d.note)}</div>`:''}${d.meta.length?`<div class=muted>${esc(d.meta.join(' · '))}</div>`:''}</div>`}
function paint(n){const card=document.getElementById('qc'+n),d=DECK[order[n]],k=kid(d),a=st.answers[k],v=verdict(d,a);
 card.querySelectorAll('.ch button').forEach(b=>{b.classList.remove('right','wrong','near','sel');
  if(a&&a.choice===b.dataset.c)b.classList.add(v==='ok'?'right':v==='pt'?'near':'wrong','sel');else if(a&&b.dataset.c===d.answer)b.classList.add('right')});
 const txt={ok:'Agree',pt:'Partly agree (framing differs)',no:'Disagree',peek:'Not answered'}[v];
 card.querySelector('.qfb').innerHTML=txt?fb(d,{ok:'ok',pt:'pt',no:'no',peek:'pk'}[v],txt+(a&&a.peek&&a.choice?' (after looking up)':'')):'';
 setOpen(card,k in opened?opened[k]:(v==='no'||v==='peek'));
 const f=document.getElementById('q-filter').value;
 card.classList.toggle('hidden',f!=='all'&&!((f==='open'&&v==='open')||(f==='disagree'&&v==='no'&&!(a&&a.peek))||(f==='partly'&&v==='pt')||(f==='peek'&&a&&a.peek)))}
function setOpen(card,open){card.querySelector('.qfb').classList.toggle('hidden',!open||!card.querySelector('.qfb').innerHTML);card.querySelector('.rb').textContent=open?'Hide reference':'Show reference'}
function answer(n,ch){const d=DECK[order[n]],k=kid(d),a=st.answers[k]||{};
 if(a.choice===ch){delete a.choice;if(!a.peek)delete st.answers[k];else st.answers[k]=a}else{a.choice=ch;a.t=Date.now();st.answers[k]=a}
 delete opened[k];save();paint(n);score()}
function reveal(n){const d=DECK[order[n]],k=kid(d),card=document.getElementById('qc'+n);
 if(!st.answers[k]){st.answers[k]={peek:true};save();opened[k]=true;paint(n);score();return}
 opened[k]=card.querySelector('.qfb').classList.contains('hidden');setOpen(card,opened[k])}
function copyDis(){const lines=DECK.filter(d=>verdict(d,st.answers[kid(d)])==='no'||verdict(d,st.answers[kid(d)])==='pt').map(d=>
  `${d.head} ${d.ref}: you ${st.answers[kid(d)].choice} · reference ${d.detail||d.answer}${d.quote?` · "${d.quote[1]}"`:''}`);
 const txt=`${location.pathname}: ${lines.length} disagreements\\n`+lines.join('\\n');const box=document.getElementById('q-out');
 box.classList.remove('hidden');box.querySelector('textarea').value=txt;box.querySelector('textarea').select();
 try{navigator.clipboard.writeText(txt)}catch(e){}}
document.getElementById('q-shuffle').onclick=()=>build(true);document.querySelectorAll('.qset').forEach(b=>b.onchange=()=>build(false));
document.getElementById('q-filter').onchange=()=>order.forEach((k,n)=>paint(n));document.getElementById('q-copy').onclick=copyDis;
document.getElementById('q-reset').onclick=()=>{if(confirm('Clear all saved answers on this page?')){st={answers:{},order:[]};save();build(true)}};
function mode(m){document.getElementById('refview').classList.toggle('hidden',m!=='ref');document.getElementById('quizview').classList.toggle('hidden',m!=='quiz');
 document.getElementById('m-ref').classList.toggle('on',m==='ref');document.getElementById('m-quiz').classList.toggle('on',m==='quiz');
 try{localStorage.setItem('refmode:'+location.pathname,m)}catch(e){} if(m==='quiz'&&!order.length)build(false)}
document.getElementById('m-ref').onclick=()=>mode('ref');document.getElementById('m-quiz').onclick=()=>mode('quiz');
let m0='ref';try{m0=localStorage.getItem('refmode:'+location.pathname)||'ref'}catch(e){} mode(m0);
"""
    )
    return html_, js
