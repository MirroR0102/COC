"""经济回顾：表Ⅱ查档，七种分支，现金是加入而不是覆盖。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-eco-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-eco-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.economy import derive_economy, refresh_cash, resolve_economy_review, table_row  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def parse_sse(body: str) -> list[tuple[str, dict]]:
    found = []
    event = None
    data = None
    for line in body.splitlines():
        if line.startswith("event:"):
            event = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            data = json.loads(line.split(":", 1)[1].strip())
        elif line == "" and event is not None and data is not None:
            found.append((event, data))
            event = None
            data = None
    return found


def test_table() -> None:
    standard = table_row(41, "1920s")
    expect(standard["living_standard"] == "标准" and standard["cash"] == 82, standard)
    expect(standard["assets"] == 2050 and standard["spending_level"] == 10, standard)
    expect(table_row(34)["cash"] == 68, table_row(34))
    comfortable = table_row(57)
    expect(comfortable["living_standard"] == "小康" and comfortable["cash"] == 285, comfortable)
    expect(comfortable["assets"] == 28500 and comfortable["spending_level"] == 50, comfortable)
    penniless = table_row(0)
    expect(penniless["living_standard"] == "身无分文" and penniless["cash"] == 0.5 and penniless["assets"] == 0, penniless)
    rich = table_row(99)
    expect(rich["living_standard"] == "豪富" and rich["assets"] == 5000000 and rich["cash"] == 50000, rich)
    modern = table_row(41, "modern")
    expect(modern["cash"] == 1640 and modern["assets"] == 41000 and modern["spending_level"] == 200, modern)
    try:
        table_row(41, "1890")
    except ValueError:
        return
    raise SystemExit("非法时代应拒绝")


def test_branches() -> None:
    expect(refresh_cash(80, 34)["cash"] == 148, refresh_cash(80, 34))
    fresh = derive_economy(34)
    expect(fresh["cash"] == 68 and fresh["assets"] == 1700 and fresh["initialized"] is True, fresh)

    started = resolve_economy_review(credit=34, outcome="unchanged")
    expect(started["initialized"] is True and started["cash"] == 68 and started["assets"] == 1700, started)
    expect(started["pending"] is None, started)

    same = resolve_economy_review(credit=34, cash=80, assets=50, outcome="unchanged")
    expect(same["credit"] == 34 and same["assets"] == 50 and same["cash"] == 148, same)
    expect(same["rolls"] == [], same)

    rich = resolve_economy_review(credit=41, cash=0, assets=30000, outcome="struck_rich", queue=[4, 3, 9])
    expect(rich["credit"] == 57 and rich["rolls"] == [4, 3, 9], rich)
    expect(rich["assets"] == 30000 and rich["cash"] == 285, rich)
    expect(len(rich["rolls"]) >= 3, rich)

    short = resolve_economy_review(credit=41, cash=80, assets=1000, outcome="struck_rich", queue=[4])
    expect(short["credit"] == 41 and short["rolls"] == [] and short["cash"] == 162, short)

    up = resolve_economy_review(credit=41, cash=0, assets=2050, outcome="improved", queue=[5])
    expect(up["credit"] == 46 and up["credit_delta"] == 5 and up["assets"] == 2300, up)

    belt = resolve_economy_review(credit=41, cash=0, assets=2050, outcome="belt_tightening", queue=[7])
    expect(belt["credit"] == 34 and belt["assets"] == 1700 and belt["cash"] == 68, belt)

    sold = resolve_economy_review(credit=41, cash=80, assets=50, outcome="selling_assets", queue=[7])
    expect(sold["credit"] == 34 and sold["cash"] == 148 and sold["assets"] == 50, sold)
    expect(sold["rolls"] == [7] and sold["assets_reset"] is False, sold)

    kept = resolve_economy_review(credit=41, cash=100, assets=2000, outcome="selling_assets", queue=[7])
    expect(kept["credit"] == 41 and kept["rolls"] == [] and "不变" in kept["reason"], kept)

    hard = resolve_economy_review(credit=41, cash=0, assets=2050, outcome="hard_times", queue=[6, 4])
    expect(hard["credit"] == 31 and hard["rolls"] == [6, 4] and hard["economy_hard_times"] is True, hard)
    expect(hard["assets"] == 1550, hard)

    floor = resolve_economy_review(credit=8, cash=0, assets=80, outcome="hard_times", social_security=True, queue=[6, 6, 4])
    expect(floor["credit"] == 3 and floor["rolls"] == [6, 6, 4], floor)
    expect(floor["living_standard"] == "贫穷" and floor["assets"] == 30, floor)

    broke = resolve_economy_review(credit=41, cash=10, assets=2050, outcome="ruined", queue=[50])
    expect(broke["credit"] == 0 and broke["assets"] == 0 and broke["cash"] == 10.5, broke)
    expect(broke["living_standard"] == "身无分文", broke)

    zero = resolve_economy_review(credit=0, cash=0, assets=0, outcome="belt_tightening", queue=[9])
    expect(zero["credit"] == 0, zero)


def test_act_and_put() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={
            "name": "经济",
            "investigator": {
                "id": "调查员",
                "hp": 12,
                "max_hp": 12,
                "san": 40,
                "skills": [{"name": "信用评级", "label": "信用评级", "total": 41}],
                "skill_marks": ["图书馆使用"],
                "cash": 80,
                "assets": 50,
            },
        },
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    sold = client.post(
        "/api/game/act",
        json={
            "kind": "economy",
            "outcome": "selling_assets",
            "credit": 99,
            "cash": 1,
            "assets": 1,
            "queue": [7],
            "session_id": session_id,
            "llm": False,
            "click": True,
        },
    )
    expect(sold.status_code == 200, sold.text)
    events = parse_sse(sold.text)
    expect("pending_roll" not in [name for name, _ in events], events)
    vitals = next(data for name, data in events if name == "vitals")
    expect(vitals.get("credit") == 34 and vitals.get("cash") == 148 and vitals.get("assets") == 50, vitals)
    expect(vitals.get("skill_mark") in (None, ""), vitals)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    credit = next(item["total"] for item in sheet["skills"] if item["label"] == "信用评级")
    expect(credit == 34 and sheet["cash"] == 148 and sheet["assets"] == 50, sheet)
    expect(sheet["skill_marks"] == ["图书馆使用"] and sheet["san"] == 40, sheet)
    expect(sheet["living_standard"] == "标准" and sheet["spending_level"] == 10, sheet)

    raised = client.put(f"/api/sessions/{session_id}", json={"investigator": {"cash": 999}})
    expect(raised.status_code == 400, raised.text)
    assets = client.put(f"/api/sessions/{session_id}", json={"investigator": {"assets": 999}})
    expect(assets.status_code == 400, assets.text)
    skill = client.put(
        f"/api/sessions/{session_id}",
        json={"investigator": {"skills": [{"name": "信用评级", "total": 90}]}},
    )
    expect(skill.status_code == 400, skill.text)

    blank = client.post(
        "/api/sessions",
        json={
            "name": "初值",
            "investigator": {
                "id": "调查员",
                "hp": 12,
                "max_hp": 12,
                "san": 40,
                "skills": [{"name": "信用评级", "label": "信用评级", "total": 34}],
            },
        },
    )
    blank_id = blank.json()["id"]
    first = client.post(
        "/api/game/act",
        json={"kind": "economy", "outcome": "unchanged", "cash": 999, "session_id": blank_id, "llm": False},
    )
    expect(first.status_code == 200, first.text)
    opened = client.get(f"/api/sessions/{blank_id}").json()["investigator"]
    expect(opened["cash"] == 68 and opened["assets"] == 1700, opened)

    direct = client.post(
        "/api/rules/economy/review",
        json={"credit": 41, "cash": 80, "assets": 50, "outcome": "selling_assets", "queue": [7]},
    )
    expect(direct.status_code == 200 and direct.json()["cash"] == 148 and direct.json()["credit"] == 34, direct.text)
    derived = client.post("/api/rules/economy/derive", json={"credit": 34, "era": "1920s"})
    expect(derived.status_code == 200 and derived.json()["cash"] == 68 and derived.json()["assets"] == 1700, derived.text)


if __name__ == "__main__":
    test_table()
    test_branches()
    test_act_and_put()
    print("economy ok")
