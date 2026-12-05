"""Build everything: NDA outputs, intake flow runs, contract review + agent eval, usage data, support triage, dashboard."""
import base64
import html
import io
import json
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from agent import corpus, extract, qa
from analytics import usage
from docgen import build_web, engine as E, release, word
from intake import flow
from support import triage

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
COL = {"NDA Builder": "#257de0", "Matter Intake": "#f47230", "Contract Q&A Agent": "#00b894"}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def png(fig):
    b = io.BytesIO()
    fig.savefig(b, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(b.getvalue()).decode()


def style(ax, title):
    ax.set_title(title, loc="left", fontsize=11, color=INK, fontweight="bold")
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)


def table(df, n=15):
    d = df.head(n)
    h = "".join(f"<th>{html.escape(str(c))}</th>" for c in d.columns)
    b = "".join("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in r) + "</tr>" for r in d.itertuples(index=False))
    return f"<div class='tw'><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>"


def main():
    OUT.mkdir(exist_ok=True)
    # 1. document automation
    t = E.load_template()
    assert not E.lint(t), E.lint(t)
    for name, ans in release.CASES.items():
        word.agreement_docx(E.assemble(t, ans), OUT / f"NDA_{name}.docx")
    word.cover_letter_template(OUT / "CoverLetter_PowerAutomate_template.docx")
    build_web.main()
    golden = release.check()
    # 2. intake flow
    runs = flow.main()["runs"]
    # 3. contracts
    corpus.write()
    rv = extract.run()
    truth = json.loads((ROOT / "data" / "contracts_truth.json").read_text())
    agent = qa.ContractQA()
    std, hard = qa.evaluate(agent, qa.eval_set(truth)), qa.evaluate(agent, qa.hard_set(truth))
    # 4. usage, 5. support
    u = usage.write()
    mail = triage.mailbox()
    acc = triage.accuracy(mail)

    f = u["fact_usage"].merge(u["dim_solution"], on="solution_key").merge(u["dim_user"], on="user_key")
    f["month"] = pd.to_datetime(f.date).dt.strftime("%Y-%m")
    m = f.groupby(["month", "solution"]).agg(uses=("event_id", "count"), hours=("minutes_saved", lambda s: s.sum() / 60)).reset_index()
    charts = {}
    fig, ax = plt.subplots(figsize=(6, 3))
    months = sorted(m.month.unique())
    for s, g in m.groupby("solution"):
        ax.plot([months.index(x) for x in g.month], g.uses, color=COL[s], lw=2, marker="o", ms=3, label=s)
    ax.set_xticks(range(len(months)), [pd.Timestamp(x).strftime("%b") for x in months])
    ax.legend(fontsize=7, frameon=False)
    style(ax, "Uses per month by solution")
    charts["uses"] = png(fig)
    hrs = m.groupby("month").hours.sum()
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.bar(pd.to_datetime(hrs.index).strftime("%b"), hrs.values, color="#257de0", width=0.6)
    ax.annotate(f"{hrs.iloc[-1]:,.0f} h", (len(hrs) - 1, hrs.iloc[-1]), ha="center", va="bottom", fontsize=8)
    style(ax, "Lawyer hours saved per month (all solutions)")
    charts["hours"] = png(fig)
    pg = f.groupby("practice_group").user_key.nunique().sort_values()
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.barh(pg.index, pg.values, color="#257de0", height=0.6)
    style(ax, "Active users by practice group (Mar-Nov)")
    ax.grid(axis="x", color=GRID)
    ax.grid(axis="y", visible=False)
    charts["groups"] = png(fig)

    tickets = len(u["fact_ticket"])
    hours = f.minutes_saved.sum() / 60
    tiles = {"Uses (Mar-Nov)": f"{len(f):,}", "Active users": f"{f.user_key.nunique()} of {len(u['dim_user'])}",
             "Hours saved": f"{hours:,.0f}", "Value saved (illustrative)": f"€{hours * usage.RATE_EUR:,.0f}",
             "Success rate": f"{f.succeeded.mean():.1%}", "Tickets per 100 uses": f"{100 * tickets / len(f):.1f}"}
    tl = "".join(f"<div class='tile'><div class='lab'>{k}</div><div class='val'>{v}</div></div>" for k, v in tiles.items())
    img = lambda k: f"<img alt='{k}' src='data:image/png;base64,{charts[k]}'>"
    flow_df = pd.DataFrame([{"request": r["request_id"], "outcome": r["outcome"], "approver": r.get("approver", ""), "reason": r.get("reason", ""),
                             "conflict hits": r.get("conflict_hits", 0), "failed step": next((f"{s['step']}: {s.get('error', '')}" for s in r["steps"] if s["status"] == "Failed"), "")}
                            for r in runs])
    find = pd.DataFrame(rv["findings"])
    nongreen = find[find.rag != "Green"].sort_values("rag", key=lambda s: s.map({"Red": 0, "Amber": 1}))
    agent_tbl = pd.DataFrame([
        {"test set": "Standard questions", "questions": std["n"], "answered correctly with right citation": f"{std['answerable_pass']:.0%}",
         "correct refusals": f"{std['correct_refusals']:.0%}", "false refusals": f"{std['false_refusals']:.0%}"},
        {"test set": "Paraphrased (how lawyers ask)", "questions": hard["n"], "answered correctly with right citation": f"{hard['answerable_pass']:.0%}",
         "correct refusals": "n/a", "false refusals": f"{hard['false_refusals']:.0%}"}])
    sup = mail.groupby(["category", "priority"]).size().unstack(fill_value=0).reset_index()
    body = f"""<header><h1>MIG solutions - usage, value and operations</h1>
<p>Harland &amp; Reid LLP (fictional) &middot; NDA Builder, Matter Intake, Contract Q&amp;A Agent &middot; synthetic data</p></header>
<section class='tiles'>{tl}</section>
<section class='grid'><div class='card'>{img('uses')}</div><div class='card'>{img('hours')}<p class='note'>Hours saved = (manual minutes - assisted minutes) per successful use, from timed walkthroughs. Value uses an illustrative €{usage.RATE_EUR}/h; agree the rate with Finance before showing clients.</p></div>
<div class='card'>{img('groups')}</div>
<div class='card'><h3>Contract Q&amp;A agent - test results</h3>{table(agent_tbl)}<p class='note'>The keyword topic gate never gives a wrong answer, but declines every paraphrased question. That is the case for moving retrieval to semantic search or generative answers, with this test set as the gate.</p></div></section>
<h2>Matter intake flow - last {len(runs)} runs</h2>{table(flow_df, 40)}
<h2>Contract review vs playbook - findings that need attention ({len(nongreen)} of {len(find)} checks)</h2>{table(nongreen[['contract','rule','value','rag','note']], 25)}
<h2>Support mailbox - {len(mail)} tickets by category and priority</h2>{table(sup)}
<p class='note'>Template release check: {'all golden outputs match' if not golden else '; '.join(golden)}. Triage rules route {acc['accuracy']:.0%} of the labelled sample correctly (measured on the sample used to tune them).</p>
<footer>All firms, clients, people and figures are synthetic. Sample contract wording only, not legal advice.</footer>"""
    css = """:root{--ink:#191919;--muted:#666;--line:#e6e6e6;--bg:#fafafa;--card:#fff}*{box-sizing:border-box}
body{margin:0 auto;max-width:1180px;padding:24px 16px;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--ink);background:var(--bg)}
h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:28px 0 8px}h3{font-size:13px;margin:0 0 8px}header p{color:var(--muted);font-size:13px;margin:0 0 16px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px}.tile{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
.lab{font-size:11px;color:var(--muted)}.val{font-size:18px;font-weight:600;margin-top:2px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:12px;margin-top:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}.card img{width:100%;height:auto}.note{font-size:12px;color:var(--muted);margin:6px 0 0}
.tw{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:8px}table{border-collapse:collapse;width:100%;font-size:12px}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}th{background:#f3f3f3}footer{color:var(--muted);font-size:11px;margin-top:28px}"""
    (OUT / "solutions_dashboard.html").write_text(f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>MIG Solutions Dashboard</title><style>{css}</style></head><body>{body}</body></html>", encoding="utf-8")
    pd.DataFrame(rv["extracted"]).to_csv(OUT / "contract_review_table.csv", index=False)
    find.to_csv(OUT / "contract_playbook_findings.csv", index=False)
    mail.to_csv(OUT / "support_mailbox_triaged.csv", index=False)
    pd.concat([std["rows"].assign(set="standard"), hard["rows"].assign(set="paraphrased")]).to_csv(OUT / "agent_eval_results.csv", index=False)
    res = {"golden": golden, "flow": dict(Counter(r["outcome"] for r in runs)), "approvers": dict(Counter(r.get("approver") for r in runs)),
           "extraction_accuracy": rv["accuracy"], "rag": dict(Counter(x["rag"] for x in rv["findings"])),
           "agent_standard": {k: v for k, v in std.items() if k != "rows"}, "agent_paraphrased": {k: v for k, v in hard.items() if k != "rows"},
           "usage": {"uses": len(f), "active_users": int(f.user_key.nunique()), "hours_saved": round(hours), "tickets": tickets},
           "triage_accuracy": acc["accuracy"]}
    (OUT / "results.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
