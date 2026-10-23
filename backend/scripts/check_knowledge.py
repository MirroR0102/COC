"""条文检索自检。不调用外网模型，不改规则结算。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.knowledge.search import search_knowledge  # noqa: E402
from app.main import app  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def top_paths(query: str, limit: int = 5) -> list[str]:
    found = search_knowledge(query, limit=limit)
    expect(found["ready"], f"{query} 未就绪：{found['error']}")
    expect(found["results"], f"{query} 没有结果")
    return [item["path"] for item in found["results"]]


def main() -> None:
    madness = top_paths("临时疯狂")
    expect(any("keeper/08-sanity" in path for path in madness[:3]), f"临时疯狂 未命中理智章：{madness}")
    damage = top_paths("伤害加值")
    expect(
        any(name in path for path in damage[:3] for name in ("keeper/06-combat", "keeper/03-creating")),
        f"伤害加值 未命中战斗或建卡：{damage}",
    )
    skills = top_paths("本职技能")
    expect(
        any(name in path for path in skills[:5] for name in ("keeper/03-creating", "investigator/04-occupations")),
        f"本职技能 未命中职业或建卡：{skills}",
    )
    maneuvers = top_paths("战技")
    expect(any("keeper/06-combat" in path for path in maneuvers[:3]), f"战技 未命中战斗章：{maneuvers}")

    missing = search_knowledge("临时疯狂", root=Path("Z:/coc-rulebook-missing"))
    expect(missing["ready"] is False and missing["results"] == [], f"缺失目录应为空：{missing}")

    client = TestClient(app)
    health = client.get("/api/health")
    expect(health.status_code == 200, f"health {health.status_code}")
    body = health.json()
    expect(body.get("stage") == "playable", f"stage 被改掉：{body.get('stage')}")
    knowledge = body.get("knowledge") or {}
    expect(knowledge.get("ready") is True and knowledge.get("files", 0) >= 28, f"索引未就绪：{knowledge}")

    searched = client.get("/api/knowledge/search", params={"q": "临时疯狂", "limit": 3, "source": "keeper"})
    expect(searched.status_code == 200, f"search {searched.status_code} {searched.text}")
    rows = searched.json()["results"]
    expect(rows and "keeper/08-sanity" in rows[0]["path"], f"接口未返回理智章：{rows}")
    expect(all(row["source"] == "keeper" for row in rows), "source=keeper 混入了别的书")

    bad = client.get("/api/knowledge/search", params={"q": "战技", "source": "nope"})
    expect(bad.status_code == 400, f"非法 source 应是 400，得到 {bad.status_code}")

    asked = client.post("/api/knowledge/ask", json={"q": "伤害加值", "llm": False, "limit": 3})
    expect(asked.status_code == 200, f"ask {asked.status_code} {asked.text}")
    answer = asked.json()
    expect(answer["llm_used"] is False, "默认请求不应声称调用了模型")
    expect("未调用模型" in answer["answer"], f"摘要不像固定模板：{answer['answer']}")
    expect(answer["results"], "ask 没有附上引用")
    print("knowledge ok")


if __name__ == "__main__":
    main()
