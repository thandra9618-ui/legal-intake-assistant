"""Interview logic and assembly: which questions show, defaults, validation, computed fields, clause selection."""
import hashlib
import json
import re
from pathlib import Path

import yaml

from docgen.expr import evaluate, names

ROOT = Path(__file__).resolve().parent.parent
FIELD = re.compile(r"\{\{\s*(\w+)\s*\}\}")
ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def show(v) -> str:
    """How a value appears in the document: ISO dates as '1 December 2026'."""
    m = ISO.match(str(v))
    return f"{int(m.group(3))} {MONTHS[int(m.group(2)) - 1]} {m.group(1)}" if m else str(v)


def load_template(name: str = "nda") -> dict:
    return yaml.safe_load((ROOT / "templates" / name / "template.yaml").read_text())


def lint(t: dict) -> list[str]:
    """Static checks a template author runs before release."""
    issues, qids = [], [q["id"] for q in t["questions"]]
    known = set(qids) | set(t.get("computed", {})) | {"firm"}
    if len(qids) != len(set(qids)):
        issues.append("duplicate question ids")
    for q in t["questions"]:
        if "show_if" in q:
            unknown = names(q["show_if"]) - known
            issues += [f"{q['id']}: show_if uses unknown field '{u}'" for u in unknown]
            later = [n for n in names(q["show_if"]) if n in qids and qids.index(n) > qids.index(q["id"])]
            issues += [f"{q['id']}: show_if depends on later question '{n}'" for n in later]
    for c in t["clauses"]:
        texts = [v["text"] for v in c.get("variants", [])] or [c["text"]]
        for tx in texts:
            issues += [f"clause {c['id']}: unknown field '{f}'" for f in FIELD.findall(tx) if f not in known]
        for expr in [c.get("include_if")] + [v.get("when") for v in c.get("variants", [])]:
            if expr:
                issues += [f"clause {c['id']}: condition uses unknown field '{u}'" for u in names(expr) - known]
    return issues


def visible_questions(t: dict, answers: dict) -> list[dict]:
    env = {"firm": t["firm"]}
    shown = []
    for q in t["questions"]:
        if "show_if" in q and not evaluate(q["show_if"], env):
            continue
        shown.append(q)
        env[q["id"]] = answers.get(q["id"], default_for(q, env))
    return shown


def default_for(q: dict, env: dict):
    if "default_from" in q:
        return q["default_from"]["map"].get(env.get(q["default_from"]["field"]))
    return q.get("default")


def resolve(t: dict, answers: dict) -> tuple[dict, list[str]]:
    """Answers + defaults for visible questions only (hidden answers are dropped), then validations and computed fields."""
    env, errors = {"firm": t["firm"]}, []
    for q in t["questions"]:
        if "show_if" in q and not evaluate(q["show_if"], env):
            env[q["id"]] = None
            continue
        v = answers.get(q["id"], default_for(q, env))
        if q.get("required") and v in (None, ""):
            errors.append(f"'{q['label']}' is required")
        if q["type"] == "number" and v is not None:
            v = int(v)
            if not q.get("min", v) <= v <= q.get("max", v):
                errors.append(f"'{q['label']}' must be between {q['min']} and {q['max']}")
        if q["type"] == "choice" and v is not None and v not in q["options"]:
            errors.append(f"'{q['label']}': '{v}' is not an option")
        env[q["id"]] = v
    for val in t.get("validations", []):
        if not evaluate(val["rule"], env):
            errors.append(val["message"])
    for k, expr in t.get("computed", {}).items():
        env[k] = evaluate(expr, env)
    return env, errors


def assemble(t: dict, answers: dict) -> dict:
    env, errors = resolve(t, answers)
    if errors:
        return {"ok": False, "errors": errors}
    clauses = []
    for c in t["clauses"]:
        if "include_if" in c and not evaluate(c["include_if"], env):
            continue
        text = c.get("text")
        for v in c.get("variants", []):
            if evaluate(v["when"], env):
                text = v["text"]
                break
        clauses.append({"id": c["id"], "title": c["title"], "text": FIELD.sub(lambda m: show(env[m.group(1)]), text)})
    digest = hashlib.sha256(json.dumps({k: v for k, v in answers.items()}, sort_keys=True, default=str).encode()).hexdigest()[:10]
    return {"ok": True, "template": t["id"], "version": t["version"], "title": t["name"], "env": env, "clauses": clauses, "answers_hash": digest}


def as_text(doc: dict) -> str:
    lines = [doc["title"].upper(), ""]
    for i, c in enumerate(doc["clauses"], 1):
        lines += [f"{i}. {c['title']}", c["text"], ""]
    lines.append(f"[{doc['template']} v{doc['version']} | answers {doc['answers_hash']}]")
    return "\n".join(lines)
