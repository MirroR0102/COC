"""幕间成长：成长标记与技能成长检定。

对照 keeper/05 §5.11 与附录「调查员幕间成长」。
玩家的成长检定缺出目只暂停。1D10 和 90% 的 2D6 由引擎掷。
"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-develop-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-develop-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.development import (  # noqa: E402
    add_mark,
    apply_skill_gain,
    eligible_for_mark,
    resolve_development_phase,
    resolve_improvement_check,
)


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


def test_mark_rules() -> None:
    expect(eligible_for_mark("潜行", success=True, net_bonus=0, opposed_won=True), "成功且没有净奖励应可标记")
    expect(not eligible_for_mark("潜行", success=False, net_bonus=0, opposed_won=True), "失败不标记")
    expect(not eligible_for_mark("潜行", success=True, net_bonus=1, opposed_won=True), "净奖励骰不标记")
    expect(eligible_for_mark("潜行", success=True, net_bonus=-1, opposed_won=True), "净惩罚仍可标记")
    expect(not eligible_for_mark("格斗", success=True, net_bonus=0, opposed_won=False), "对抗的败者不标记")
    expect(not eligible_for_mark("克苏鲁神话", success=True, net_bonus=0, opposed_won=True), "神话永不标记")
    expect(not eligible_for_mark("信用评级", success=True, net_bonus=0, opposed_won=True), "信用永不标记")
    expect(not eligible_for_mark("潜行", success=True, net_bonus=0, opposed_won=True, used_luck=True), "花费幸运不标记")
    marks = add_mark([], "图书馆使用")
    expect(marks == ["图书馆使用"], f"应记下标记: {marks}")
    again = add_mark(marks, "图书馆使用")
    expect(again == ["图书馆使用"], f"同一技能只留一个标记: {again}")
    blocked = add_mark(again, "克苏鲁神话")
    expect(blocked == ["图书馆使用"], f"神话标记应被拒绝: {blocked}")
    credit = add_mark(blocked, "信用评级")
    expect(credit == ["图书馆使用"], f"信用标记应被拒绝: {credit}")


def test_harvey_and_cecil() -> None:
    sneak = resolve_improvement_check(20, 8)
    expect(sneak["improved"] is False and "gain" not in sneak, f"潜行 20 出 08 不涨: {sneak}")
    library = resolve_improvement_check(55, 68)
    expect(library["improved"] is True, f"图书馆 55 出 68 应成长: {library}")
    gained = apply_skill_gain(55, 3)
    expect(gained["total"] == 58 and gained["crossed_ninety"] is False, f"加 3 后应是 58: {gained}")
    over = apply_skill_gain(98, 10)
    expect(over["total"] == 108, f"幕间成长可以超过 100: {over}")
    expert = apply_skill_gain(85, 8)
    expect(expert["total"] == 93 and expert["crossed_ninety"] is True, f"85 加 8 应跨过 90: {expert}")
    already = apply_skill_gain(92, 4)
    expect(already["total"] == 96 and already["crossed_ninety"] is False, f"本来就超过 90 不再发自信奖励: {already}")
    high = resolve_improvement_check(96, 97)
    expect(high["improved"] is True, f"出目大于 95 即使技能更高也应成长: {high}")
    tied = resolve_improvement_check(96, 95)
    expect(tied["improved"] is False, f"95 并不大于 95，也不高于 96: {tied}")

    pooled = [3]
    harvey = resolve_development_phase(
        [
            {"label": "潜行", "value": 20, "marked": True},
            {"label": "图书馆使用", "value": 55, "marked": True},
            {"label": "信用评级", "value": 40, "marked": True},
        ],
        [8, 68, 99],
        queue=pooled,
        san=40,
    )
    by_label = {item["label"]: item for item in harvey["items"]}
    expect(by_label["潜行"]["improved"] is False and by_label["潜行"]["total"] == 20, f"哈维潜行不涨: {harvey}")
    expect(by_label["图书馆使用"]["gain"] == 3 and by_label["图书馆使用"]["total"] == 58, f"哈维图书馆应到 58: {harvey}")
    expect(by_label["信用评级"]["improved"] is False and by_label["信用评级"].get("skipped") is True, f"信用不参加成长: {harvey}")
    expect(harvey["marks"] == [], f"幕间结束应擦掉标记: {harvey['marks']}")
    expect(harvey["san_delta"] == 0 and pooled == [], f"这次没有 2D6，1D10 应消耗完: {harvey} {pooled}")

    cecil_pool = [8, 2, 3]
    cecil = resolve_development_phase(
        [{"label": "剑", "value": 85, "marked": True}],
        [97],
        queue=cecil_pool,
        san=50,
    )
    expect(cecil["items"][0]["total"] == 93 and cecil["items"][0]["gain"] == 8, f"塞西尔剑术应到 93: {cecil}")
    expect(cecil["san_delta"] == 5 and cecil["san"] == 55, f"跨过 90 应加 2D6: {cecil}")
    expect(cecil["marks"] == [] and "未实现" in cecil["kp_note"], f"应擦标记并留下未实现提示: {cecil}")

    capped = resolve_development_phase(
        [{"label": "剑", "value": 85, "marked": True}],
        [97],
        queue=[8, 6, 6],
        san=97,
    )
    expect(capped["san"] == 99 and capped["san_delta"] == 2, f"理智不能超过 99: {capped}")


def test_phase_waits_without_rolls() -> None:
    waiting = resolve_development_phase([{"label": "潜行", "value": 20, "marked": True}], None, queue=[10])
    expect(waiting["pending"]["kind"] == "幕间成长", f"缺玩家出目应暂停: {waiting}")
    expect(waiting["pending"]["skills"][0]["value"] == 20, f"暂停应列出当前技能值: {waiting}")
    expect(waiting.get("marks") == ["潜行"], f"暂停不能提前擦标记: {waiting}")


def test_direct_api_and_session() -> None:
    client = TestClient(app)
    marked = client.post(
        "/api/rules/development/mark",
        json={"skill_label": "图书馆使用", "success": True, "net_bonus": 0, "opposed_won": True, "marks": []},
    )
    expect(marked.status_code == 200 and marked.json()["marks"] == ["图书馆使用"], f"标记接口失败: {marked.text}")
    refused = client.post(
        "/api/rules/development/mark",
        json={"skill_label": "图书馆使用", "success": True, "net_bonus": 1, "opposed_won": True, "marks": []},
    )
    expect(refused.status_code == 200 and refused.json()["eligible"] is False, f"净奖励不应标记: {refused.text}")
    phase = client.post(
        "/api/rules/development",
        json={
            "entries": [{"label": "图书馆使用", "value": 55, "marked": True}],
            "rolls": [68],
            "queue": [3],
            "san": 40,
        },
    )
    expect(phase.status_code == 200, f"幕间接口失败: {phase.text}")
    body = phase.json()
    expect(body["items"][0]["total"] == 58 and body["marks"] == [], f"直连接口应成长并擦标记: {body}")

    created = client.post(
        "/api/sessions",
        json={
            "name": "幕间",
            "investigator": {
                "id": "调查员",
                "name": "哈维",
                "hp": 12,
                "max_hp": 12,
                "mp": 10,
                "san": 40,
                "skills": [
                    {"name": "图书馆使用", "label": "图书馆使用", "total": 55},
                    {"name": "潜行", "label": "潜行", "total": 20},
                ],
            },
        },
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    success = client.post(
        "/api/game/act",
        json={"kind": "skill", "value": 55, "roll": 40, "skill_label": "图书馆使用", "session_id": session_id, "llm": False},
    )
    expect(success.status_code == 200, success.text)
    stored = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(stored.get("skill_marks") == ["图书馆使用"], f"成功技能应写入标记: {stored}")
    bonus = client.post(
        "/api/game/act",
        json={
            "kind": "skill",
            "value": 20,
            "roll": 10,
            "bonus_dice": 1,
            "skill_label": "潜行",
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(bonus.status_code == 200, bonus.text)
    after_bonus = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(after_bonus.get("skill_marks") == ["图书馆使用"], f"净奖励成功不能加标记: {after_bonus}")
    myth = client.post(
        "/api/game/act",
        json={"kind": "skill", "value": 10, "roll": 5, "skill_label": "克苏鲁神话", "session_id": session_id, "llm": False},
    )
    expect(myth.status_code == 200, myth.text)
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"].get("skill_marks") == ["图书馆使用"], "神话不能进标记")

    pending = client.post("/api/game/act", json={"kind": "development", "session_id": session_id, "llm": False})
    expect(pending.status_code == 200, pending.text)
    events = parse_sse(pending.text)
    names = [name for name, _ in events]
    expect(names == ["pending_roll", "done"], f"幕间缺出目只能暂停: {names}")
    expect(events[0][1]["skills"][0]["label"] == "图书馆使用", f"暂停应列出已标记技能: {events[0][1]}")
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["skills"][0]["total"] == 55, "暂停不能先改技能")

    done = client.post(
        "/api/game/act",
        json={"kind": "development", "rolls": [68], "queue": [3], "session_id": session_id, "llm": False},
    )
    expect(done.status_code == 200, done.text)
    settled = parse_sse(done.text)
    expect(any(name == "narration" for name, _ in settled), f"给出目后应叙事: {settled}")
    investigator = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    library_total = next(item["total"] for item in investigator["skills"] if item["label"] == "图书馆使用")
    expect(library_total == 58, f"图书馆使用应写成 58: {investigator['skills']}")
    expect(investigator.get("skill_marks") == [], f"标记应擦掉: {investigator}")
    sneak_total = next(item["total"] for item in investigator["skills"] if item["label"] == "潜行")
    expect(sneak_total == 20, "没标记的潜行不应被改")

    raised = client.put(f"/api/sessions/{session_id}", json={"investigator": {"skills": [{"name": "图书馆使用", "total": 90}]}})
    expect(raised.status_code == 400, f"客户端不能直接改技能: {raised.status_code} {raised.text}")


def main() -> None:
    test_mark_rules()
    test_harvey_and_cecil()
    test_phase_waits_without_rolls()
    test_direct_api_and_session()
    print("development ok")


if __name__ == "__main__":
    main()
