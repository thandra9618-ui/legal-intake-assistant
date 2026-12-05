"""Build the browser interview (one self-contained HTML file) and the Python/JS parity vectors."""
import json
import random
from pathlib import Path

from docgen import engine as E

ROOT = Path(__file__).resolve().parent.parent


def random_answers(t: dict, rng: random.Random) -> dict:
    a = {}
    for q in t["questions"]:
        if rng.random() < 0.06:
            continue                                   # leave some unanswered to exercise defaults and required checks
        if q["type"] == "choice":
            a[q["id"]] = rng.choice(q["options"])
        elif q["type"] == "bool":
            a[q["id"]] = rng.random() < 0.5
        elif q["type"] == "number":
            a[q["id"]] = rng.randint(q.get("min", 1) - 1, q.get("max", 10) + 1) if rng.random() < 0.1 else rng.randint(q.get("min", 1), q.get("max", 10))
        elif q["type"] == "date":
            a[q["id"]] = f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
        else:
            a[q["id"]] = "" if rng.random() < 0.03 else rng.choice(["Corrib Foods Holdings Ltd", "Lagan Robotics Ltd", "A. Byrne", "Foyle Data Ltd"])
    return a


def vectors(n: int = 400, seed: int = 1) -> list[dict]:
    t, rng, out = E.load_template(), random.Random(seed), []
    for _ in range(n):
        a = random_answers(t, rng)
        d = E.assemble(t, a)
        out.append({"answers": a, "ok": d["ok"], "visible": [q["id"] for q in E.visible_questions(t, a)],
                    "clauses": [c["id"] for c in d.get("clauses", [])], "text": [c["text"] for c in d.get("clauses", [])],
                    "errors": d.get("errors", [])})
    return out


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>NDA Builder</title><style>
:root{--ink:#191919;--muted:#666;--line:#e3e3e3;--bg:#f7f7f5;--card:#fff;--accent:#1f4e79;--err:#b3261e}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--ink:#eee;--muted:#aaa;--line:#333;--bg:#161616;--card:#1f1f1f;--accent:#8fb8e8;--err:#ff8a80}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{padding:20px 16px 8px;max-width:1200px;margin:auto}h1{font-size:20px;margin:0}header p{margin:4px 0 0;color:var(--muted);font-size:13px}
main{display:grid;grid-template-columns:minmax(0,420px) minmax(0,1fr);gap:16px;max-width:1200px;margin:auto;padding:12px 16px 40px}
@media (max-width:820px){main{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
label{display:block;font-size:13px;font-weight:600;margin:12px 0 4px}input,select{width:100%;padding:8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);font:inherit}
input[type=checkbox]{width:auto;margin-right:6px}.chk{display:flex;align-items:center;font-weight:600;font-size:13px;margin:12px 0 4px}
.errors{color:var(--err);font-size:13px;margin:12px 0 0;padding-left:18px}.doc h2{font-size:15px;margin:16px 0 4px;color:var(--accent)}
.doc h1{font-size:18px;text-align:center;margin:0 0 8px}.doc p{margin:0}.meta{font-size:12px;color:var(--muted);margin-top:16px}
button{margin-top:16px;padding:8px 14px;border-radius:6px;border:1px solid var(--accent);background:var(--accent);color:var(--card);font:inherit;cursor:pointer}
</style></head><body>
<header><h1>NDA Builder</h1><p>Answer the questions; clauses appear and disappear as you go. Template __VERSION__ &middot; fictional firm, sample wording, not legal advice.</p></header>
<main><section class="card"><form id="f"></form><ul class="errors" id="errs"></ul><button type="button" id="ex">Load example</button> <button type="button" id="dl">Download answers (JSON)</button></section>
<section class="card doc" id="doc" aria-live="polite"></section></main>
<script>__LOGIC__</script>
<script>
const T = __TEMPLATE__;
const answers = {};
const form = document.getElementById("f");
function field(q) {
  const v = answers[q.id];
  if (q.type === "bool") return `<label class="chk"><input type="checkbox" data-id="${q.id}" ${v ? "checked" : ""}>${q.label}</label>`;
  let input;
  if (q.type === "choice") input = `<select data-id="${q.id}"><option value="">(default)</option>${q.options.map(o => `<option ${v === o ? "selected" : ""}>${o}</option>`).join("")}</select>`;
  else input = `<input data-id="${q.id}" placeholder="${q.default ?? ""}" type="${q.type === "number" ? "number" : q.type === "date" ? "date" : "text"}" value="${v ?? ""}" ${q.min !== undefined ? `min="${q.min}" max="${q.max}"` : ""}>`;
  return `<label for="${q.id}">${q.label}${q.required ? " *" : ""}</label>${input}`;
}
function esc(s) { return String(s).replace(/[&<>]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[c])); }
function render() {
  const r = NDALogic.assemble(T, answers);
  const vis = new Set(r.visible);
  form.innerHTML = T.questions.filter(q => vis.has(q.id)).map(field).join("");
  document.getElementById("errs").innerHTML = (r.errors || []).map(e => `<li>${esc(e)}</li>`).join("");
  const doc = document.getElementById("doc");
  doc.innerHTML = r.ok ? `<h1>${esc(T.name)}</h1>` + r.clauses.map((c, i) => `<h2>${i + 1}. ${esc(c.title)}</h2><p>${esc(c.text)}</p>`).join("") + `<p class="meta">${T.id} v${T.version}</p>`
    : `<p class="meta">The draft appears when the required answers are complete and valid.</p>`;
}
form.addEventListener("change", e => {
  const el = e.target, id = el.dataset.id;
  if (!id) return;
  const q = T.questions.find(x => x.id === id);
  if (q.type === "bool") answers[id] = el.checked;
  else if (el.value === "") delete answers[id];
  else answers[id] = q.type === "number" ? parseInt(el.value, 10) : el.value;
  render();
});
document.getElementById("dl").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify({template: T.id, version: T.version, answers}, null, 2)], {type: "application/json"}));
  a.download = "nda_answers.json"; a.click();
};
const EXAMPLE = {client_name: "Corrib Foods Holdings Ltd", party_name: "Brightwater Capital LLC", party_jurisdiction: "New York", nda_type: "one-way",
  direction: "client discloses", purpose: "evaluating a potential M&A transaction", standstill: true, effective_date: "2026-12-07",
  signatory_name: "Dan Ruiz", signatory_title: "Partner"};
document.getElementById("ex").onclick = () => { Object.keys(answers).forEach(k => delete answers[k]); Object.assign(answers, EXAMPLE); render(); };
if (location.hash === "#example") Object.assign(answers, EXAMPLE);
render();
</script></body></html>"""


def main():
    t = E.load_template()
    (ROOT / "web" / "template.json").write_text(json.dumps(t, indent=1))
    page = PAGE.replace("__LOGIC__", (ROOT / "web" / "logic.js").read_text()).replace("__TEMPLATE__", json.dumps(t)).replace("__VERSION__", f"{t['id']} v{t['version']}")
    (ROOT / "outputs" / "nda_builder.html").write_text(page, encoding="utf-8")
    (ROOT / "tests" / "parity_vectors.json").write_text(json.dumps(vectors()))
    print("built web interview and parity vectors")


if __name__ == "__main__":
    main()
