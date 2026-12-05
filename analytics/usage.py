"""Usage and value data for MIG solutions, shaped as a Power BI star schema (CSV + DAX measures)."""
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "powerbi"
SOLUTIONS = pd.DataFrame([
    {"solution_key": 1, "solution": "NDA Builder", "technology": "Document automation", "launched": "2026-03-02", "manual_minutes": 75, "assisted_minutes": 15},
    {"solution_key": 2, "solution": "Matter Intake", "technology": "Power Apps + Power Automate", "launched": "2026-04-13", "manual_minutes": 25, "assisted_minutes": 6},
    {"solution_key": 3, "solution": "Contract Q&A Agent", "technology": "AI agent", "launched": "2026-07-01", "manual_minutes": 12, "assisted_minutes": 2},
])
GROUPS = ["Corporate", "Banking", "Disputes", "Employment", "Real Estate", "IP & Technology"]
RATE_EUR = 180   # blended internal cost per hour, illustrative


def build(seed: int = 6) -> dict[str, pd.DataFrame]:
    rng = random.Random(seed)
    users = pd.DataFrame([{"user_key": i, "user": f"U{i:03d}", "practice_group": rng.choice(GROUPS),
                           "role": rng.choice(["Associate", "Associate", "Trainee", "Paralegal", "Partner"])} for i in range(1, 121)])
    days = pd.date_range("2026-03-02", "2026-11-30", freq="B")
    ev = []
    for d in days:
        for s in SOLUTIONS.itertuples():
            if d < pd.Timestamp(s.launched):
                continue
            age = (d - pd.Timestamp(s.launched)).days
            adoption = min(1.0, 0.25 + age / 150)                      # ramps up over ~5 months
            lam = {1: 9, 2: 6, 3: 22}[s.solution_key] * adoption * (1.35 if d.month == 11 else 1.0)
            for _ in range(np.random.default_rng(rng.randint(0, 1 << 30)).poisson(lam)):
                u = users.sample(1, random_state=rng.randint(0, 1 << 30)).iloc[0]
                ok = rng.random() > {1: 0.03, 2: 0.05, 3: 0.14}[s.solution_key]   # agent declines / failed generations
                ev.append({"date": d.date(), "solution_key": s.solution_key, "user_key": int(u.user_key), "succeeded": ok,
                           "minutes_saved": (s.manual_minutes - s.assisted_minutes) if ok else 0})
    fact = pd.DataFrame(ev)
    fact.insert(0, "event_id", range(1, len(fact) + 1))
    dim_date = pd.DataFrame({"date": pd.date_range("2026-01-01", "2026-12-31").date})
    dim_date["year"] = [d.year for d in dim_date.date]
    dim_date["month"] = [d.strftime("%Y-%m") for d in dim_date.date]
    dim_date["month_name"] = [d.strftime("%b") for d in dim_date.date]
    dim_date["is_business_day"] = [d.weekday() < 5 for d in dim_date.date]
    # support tickets raised against each solution (from the support mailbox, see support/triage.py)
    tickets = []
    for s in SOLUTIONS.itertuples():
        n = len(fact[fact.solution_key == s.solution_key])
        for _ in range(int(n * {1: 0.012, 2: 0.02, 3: 0.008}[s.solution_key])):
            d = rng.choice(list(fact[fact.solution_key == s.solution_key].date))
            tickets.append({"date": d, "solution_key": s.solution_key, "hours_to_resolve": round(rng.lognormvariate(1.2, 0.8), 1)})
    return {"fact_usage": fact, "dim_solution": SOLUTIONS, "dim_user": users, "dim_date": dim_date, "fact_ticket": pd.DataFrame(tickets)}


DAX = """// Measures for the MIG Solutions Usage & Value report. Model: fact_usage, fact_ticket -> dim_date, dim_solution, dim_user.
Uses := COUNTROWS ( fact_usage )
Successful Uses := CALCULATE ( [Uses], fact_usage[succeeded] = TRUE () )
Success Rate := DIVIDE ( [Successful Uses], [Uses] )
Active Users := DISTINCTCOUNT ( fact_usage[user_key] )
Hours Saved := DIVIDE ( SUM ( fact_usage[minutes_saved] ), 60 )
Value Saved (EUR) := [Hours Saved] * 180        // blended internal rate; agree the figure with Finance before showing clients
Uses per Active User := DIVIDE ( [Uses], [Active Users] )
Tickets := COUNTROWS ( fact_ticket )
Tickets per 100 Uses := DIVIDE ( [Tickets], [Uses] ) * 100
Median Hours to Resolve := MEDIAN ( fact_ticket[hours_to_resolve] )
Uses MoM % :=
VAR cur = [Uses]
VAR prev = CALCULATE ( [Uses], DATEADD ( dim_date[date], -1, MONTH ) )
RETURN DIVIDE ( cur - prev, prev )
Practice Groups Using := DISTINCTCOUNT ( dim_user[practice_group] )
"""


def summary(t: dict) -> pd.DataFrame:
    f = t["fact_usage"].merge(t["dim_solution"], on="solution_key")
    f["month"] = pd.to_datetime(f.date).dt.strftime("%Y-%m")
    m = f.groupby(["month", "solution"]).agg(uses=("event_id", "count"), active_users=("user_key", "nunique"),
                                             hours_saved=("minutes_saved", lambda s: s.sum() / 60)).reset_index()
    return m


def write() -> dict:
    t = build()
    OUT.mkdir(parents=True, exist_ok=True)
    for k, v in t.items():
        v.to_csv(OUT / f"{k}.csv", index=False)
    (OUT / "measures.dax").write_text(DAX)
    return t
