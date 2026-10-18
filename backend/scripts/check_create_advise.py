"""建卡顾问默认不调用模型，也不代替技能分配。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.api import create as create_api  # noqa: E402
from app.create.advise import advise_character  # noqa: E402
from app.main import app  # noqa: E402
from app.rules.occupations import list_occupations  # noqa: E402
from app.scenarios.loader import list_scenarios  # noqa: E402


def expect(condition: bool, message) -> None:
    if not condition:
        raise SystemExit(message)


class EmptyKey:
    openai_api_key = ""
    openai_base_url = "http://127.0.0.1:9"
    openai_model = "none"


def main() -> None:
    client = TestClient(app)
    plain = client.post("/api/create/advise", json={"kind": "name", "era": "1920年代"})
    body = plain.json()
    expect(plain.status_code == 200 and body["llm_used"] is False and body["suggestion"], plain.text)
    expect("roll" not in body and "skills" not in body and "occupation_spent" not in body, body)
    expect(body["suggestions"] and all(isinstance(item, str) for item in body["suggestions"]), body)

    explained = advise_character(
        {
            "kind": "explain",
            "llm": False,
            "context": {"step": "attributes", "stats": {"STR": 40}, "roll": 12, "skills": [{"total": 50}]},
        }
    )
    expect(explained["llm_used"] is False and "STR40" in explained["suggestion"], explained)
    expect("roll" not in explained and "skills" not in explained, explained)

    tips = advise_character(
        {
            "kind": "occupation_tips",
            "context": {"occupation": {"name": "记者", "credit": [9, 30]}, "occupation_pool": 60, "interest_pool": 24},
        }
    )
    expect("提交仍以规则引擎为准" in tips["suggestion"] and "9–30" in tips["suggestion"], tips)
    expect(tips["llm_used"] is False, tips)

    jobs = {row["id"] for row in list_occupations()}
    suggested = advise_character({"kind": "occupation_suggest", "context": {"stats": {"EDU": 80, "APP": 40}}})
    expect(suggested["suggestions"] and set(suggested["suggestions"]) <= jobs, suggested["suggestions"])

    catalog = {row["id"] for row in list_scenarios()}
    scenarios = client.post("/api/create/advise", json={"kind": "scenario_suggest"})
    picked = scenarios.json()
    expect(scenarios.status_code == 200 and set(picked["suggestions"]) <= catalog and picked["llm_used"] is False, scenarios.text)

    original = create_api.get_settings
    create_api.get_settings = lambda: EmptyKey()
    try:
        blocked = client.post("/api/create/advise", json={"kind": "backstory", "llm": True, "context": {"age": 30}})
    finally:
        create_api.get_settings = original
    missed = blocked.json()
    expect(blocked.status_code == 200 and missed["llm_used"] is False and "未配置密钥" in missed["llm_note"], blocked.text)
    expect(missed["suggestion"] and "roll" not in missed, missed)

    bad = client.post("/api/create/advise", json={"kind": "roll"})
    expect(bad.status_code == 400, bad.text)

    print("create advise ok")


if __name__ == "__main__":
    main()
