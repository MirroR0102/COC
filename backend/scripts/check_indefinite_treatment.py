"""不定性疯狂的每月疗程。

对照 keeper/08「从不定性疯狂恢复」和 keeper/16 摘要表。
疗程百分骰、1D3 和 1D6 由引擎掷。脱离用的理智检定缺出目只暂停。
"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-treatment-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-treatment-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.insanity_treatment import (  # noqa: E402
    resolve_indefinite_recovery_check,
    resolve_indefinite_treatment_month,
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


def sheet(**overrides) -> dict:
    base = {
        "id": "调查员",
        "name": "试跑",
        "hp": 10,
        "max_hp": 12,
        "mp": 10,
        "san": 40,
        "underlying_insanity": True,
        "phobias": [{"id": "蜘蛛", "summary": "蜘蛛"}],
        "manias": [{"id": "洁癖", "summary": "洁癖"}],
    }
    base.update(overrides)
    return base


def open_session(client: TestClient, **overrides) -> str:
    created = client.post("/api/sessions", json={"name": "疗程", "investigator": sheet(**overrides)})
    expect(created.status_code == 200, f"建会话失败: {created.status_code} {created.text}")
    return created.json()["id"]


def act(client: TestClient, body: dict) -> list[tuple[str, dict]]:
    response = client.post("/api/game/act", json=body)
    expect(response.status_code == 200, f"疗程回合失败: {response.status_code} {response.text}")
    return parse_sse(response.text)


def test_private_success_uses_queue_for_gain() -> None:
    pooled = [40, 2]
    result = resolve_indefinite_treatment_month(care="private", current_san=40, queue=pooled)
    expect(result["branch"] == "success", f"01–95 应成功: {result}")
    expect(result["treatment_roll"] == 40, f"百分骰应来自 queue: {result}")
    expect(result["san_gain"] == 2 and result["san"] == 42, f"回复应是 queue 里的 1D3: {result}")
    expect(result["san_loss"] == 0 and result["needs_recovery_san_check"] is True, f"成功后还要理智检定: {result}")
    expect(result["pending"] is None and result["blocked_next_month"] is False, f"成功月不应暂停百分骰: {result}")
    expect(pooled == [], f"两枚引擎骰都应消耗: {pooled}")


def test_private_edges_and_harm() -> None:
    edge = resolve_indefinite_treatment_month(care="private", current_san=40, queue=[95, 1])
    expect(edge["branch"] == "success" and edge["san"] == 41, f"95 仍是私人护理成功: {edge}")
    harm = resolve_indefinite_treatment_month(care="private", current_san=40, queue=[96, 4])
    expect(harm["branch"] == "harm" and harm["san_loss"] == 4 and harm["san"] == 36, f"96–00 应失去 1D6: {harm}")
    expect(harm["blocked_next_month"] is True and harm["needs_recovery_san_check"] is False, f"拒绝治疗要挡下个月: {harm}")
    zero = resolve_indefinite_treatment_month(care="private", current_san=3, queue=[100, 6])
    expect(zero["san"] == 0 and zero["blocked_next_month"] is True, f"理智不能降到 0 以下: {zero}")


def test_recovery_check_waits_for_player() -> None:
    waiting = resolve_indefinite_recovery_check(42, None)
    expect(waiting["pending"]["kind"] == "理智" and waiting["recovered"] is False, f"缺出目不能提前脱离: {waiting}")
    cured = resolve_indefinite_recovery_check(42, 10)
    expect(cured["recovered"] is True and cured["pending"] is None, f"理智检定成功应脱离: {cured}")
    stay = resolve_indefinite_recovery_check(42, 90)
    expect(stay["recovered"] is False and stay["pending"] is None, f"理智检定失败仍潜在疯狂: {stay}")


def test_blocked_month_is_consumed_without_dice() -> None:
    pooled = [96, 6]
    skipped = resolve_indefinite_treatment_month(care="private", current_san=40, blocked_this_month=True, queue=pooled)
    expect(skipped["skipped"] is True and skipped["branch"] == "none", f"被挡的月份应空转: {skipped}")
    expect(skipped["san"] == 40 and skipped["san_gain"] == 0 and skipped["san_loss"] == 0, f"空转不加不减: {skipped}")
    expect(skipped["blocked_next_month"] is False and skipped["needs_recovery_san_check"] is False, f"阻挡应被这个月消耗: {skipped}")
    expect(pooled == [96, 6], f"空转不应掷骰: {pooled}")


def test_asylum_bands_and_threshold() -> None:
    low = resolve_indefinite_treatment_month(care="asylum", current_san=40, queue=[50, 3])
    expect(low["branch"] == "success" and low["san"] == 43, f"默认阈值 50 含 50: {low}")
    mid = resolve_indefinite_treatment_month(care="asylum", current_san=40, queue=[51])
    expect(mid["branch"] == "none" and mid["san"] == 40 and mid["needs_recovery_san_check"] is False, f"51–95 无疗效: {mid}")
    high = resolve_indefinite_treatment_month(care="asylum", current_san=40, queue=[96, 2])
    expect(high["branch"] == "harm" and high["san"] == 38 and high["blocked_next_month"] is True, f"96–00 收容也拒绝治疗: {high}")
    custom = resolve_indefinite_treatment_month(care="asylum", current_san=40, asylum_threshold=30, queue=[30, 1])
    expect(custom["branch"] == "success" and custom["asylum_threshold"] == 30, f"自定义阈值 30 仍成功: {custom}")
    over = resolve_indefinite_treatment_month(care="asylum", current_san=40, asylum_threshold=30, queue=[31])
    expect(over["branch"] == "none", f"31 应落在自定义阈值之外: {over}")
    clamped = resolve_indefinite_treatment_month(care="asylum", current_san=40, asylum_threshold=3, queue=[5, 1])
    expect(clamped["asylum_threshold"] == 5 and clamped["branch"] == "success", f"阈值应夹到 5: {clamped}")
    above = resolve_indefinite_treatment_month(care="asylum", current_san=40, asylum_threshold=99, queue=[95, 1])
    expect(above["asylum_threshold"] == 95 and above["branch"] == "success", f"阈值应夹到 95，95 仍算成功: {above}")


def test_psychoanalysis_replaces_percentile() -> None:
    pooled = [2]
    waiting = resolve_indefinite_treatment_month(care="private", current_san=40, psychoanalysis=40, queue=pooled)
    expect(waiting["pending"]["kind"] == "精神分析" and waiting["pending"]["value"] == 40, f"精神分析缺出目应暂停: {waiting}")
    expect(pooled == [2], f"精神分析还没出目时不应掷回复骰: {pooled}")
    success = resolve_indefinite_treatment_month(
        care="asylum",
        current_san=40,
        psychoanalysis=40,
        psychoanalysis_roll=40,
        queue=[2],
    )
    expect(success["branch"] == "success" and success["san"] == 42 and success["treatment_roll"] is None, f"技能成功应走回复: {success}")
    miss = resolve_indefinite_treatment_month(care="private", current_san=40, psychoanalysis=40, psychoanalysis_roll=50, queue=[6])
    expect(miss["branch"] == "none" and miss["san"] == 40, f"普通失败无疗效: {miss}")
    fumble = resolve_indefinite_treatment_month(care="private", current_san=40, psychoanalysis=40, psychoanalysis_roll=96, queue=[3])
    expect(fumble["branch"] == "harm" and fumble["san"] == 37 and fumble["blocked_next_month"] is True, f"大失败应失去 1D6 并结束这段治疗: {fumble}")


def test_direct_api() -> None:
    client = TestClient(app)
    found = client.post("/api/rules/sanity/treatment", json={"care": "private", "current": 40, "queue": [10, 1]})
    expect(found.status_code == 200, f"疗程接口失败: {found.status_code} {found.text}")
    body = found.json()
    expect(body["branch"] == "success" and body["san"] == 41 and body["needs_recovery_san_check"] is True, f"直连接口应返回月检: {body}")


def test_session_recovery_and_block() -> None:
    client = TestClient(app)
    session_id = open_session(client)
    pending = act(client, {"kind": "treatment", "care": "private", "session_id": session_id, "queue": [40, 2], "llm": False})
    names = [name for name, _ in pending]
    expect(names == ["pending_roll", "done"], f"缺脱离出目时只能暂停: {names}")
    data = pending[0][1]
    expect(data.get("phase") == "recovery" and data.get("san") == 42, f"暂停里应带上已回复的理智: {data}")
    expect(data.get("needs_recovery_san_check") is True, f"暂停应标明还要理智检定: {data}")
    stored = client.get(f"/api/sessions/{session_id}").json()
    expect(stored["investigator"]["underlying_insanity"] is True, "待掷不能提前清掉潜在疯狂")
    expect(stored["investigator"]["san"] == 40, f"待掷还不应改会话理智: {stored['investigator']['san']}")
    expect(stored["investigator"]["phobias"][0]["id"] == "蜘蛛", "疗程不应清恐惧症")

    cured = act(
        client,
        {
            "kind": "treatment",
            "phase": "recovery",
            "roll": 10,
            "care": "private",
            "session_id": session_id,
            "llm": False,
        },
    )
    cured_names = [name for name, _ in cured]
    expect("pending_roll" not in cured_names and "narration" in cured_names, f"给出目后应结算并叙事: {cured_names}")
    after = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(after["underlying_insanity"] is False and after["san"] == 42, f"脱离后应清标记并留下回复: {after}")
    expect(after.get("treatment_blocked_next") is not True, f"治愈应清掉阻挡: {after}")
    expect(after["phobias"][0]["id"] == "蜘蛛" and after["manias"][0]["id"] == "洁癖", f"治愈不清症状表: {after}")

    stayed_id = open_session(client, san=40)
    act(client, {"kind": "treatment", "care": "private", "session_id": stayed_id, "queue": [40, 2], "llm": False})
    act(client, {"kind": "treatment", "phase": "recovery", "roll": 90, "session_id": stayed_id, "llm": False})
    stayed = client.get(f"/api/sessions/{stayed_id}").json()["investigator"]
    expect(stayed["underlying_insanity"] is True and stayed["san"] == 42, f"检定失败应留下加值: {stayed}")

    harm_id = open_session(client, san=40)
    harm = act(client, {"kind": "treatment", "care": "private", "session_id": harm_id, "queue": [96, 4], "llm": False})
    expect(any(name == "narration" for name, _ in harm), f"拒绝治疗应直接叙事: {[name for name, _ in harm]}")
    harmed = client.get(f"/api/sessions/{harm_id}").json()["investigator"]
    expect(harmed["san"] == 36 and harmed["treatment_blocked_next"] is True, f"拒绝治疗应扣理智并挡下月: {harmed}")
    expect(harmed["underlying_insanity"] is True, "拒绝治疗不能当成治愈")

    skipped = act(client, {"kind": "treatment", "care": "private", "session_id": harm_id, "queue": [1, 1], "llm": False})
    text = next(data.get("text") or "" for name, data in skipped if name == "narration")
    expect("没有进展" in text, f"被挡的月份要说明原因: {text}")
    cleared = client.get(f"/api/sessions/{harm_id}").json()["investigator"]
    expect(cleared["san"] == 36 and cleared["treatment_blocked_next"] is False, f"空转应消耗阻挡且不加不减: {cleared}")


def test_indefinite_marks_session() -> None:
    client = TestClient(app)
    session_id = open_session(client, san=60, underlying_insanity=False, phobias=[], manias=[])
    events = act(
        client,
        {
            "kind": "sanity",
            "current": 60,
            "success": "1",
            "failure": "1D4+1",
            "roll": 90,
            "queue": [4],
            "day_start": 50,
            "lost_today": 6,
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(any(name == "vitals" and data.get("indefinite") is True for name, data in events), f"应写回不定性: {events}")
    investigator = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(investigator["underlying_insanity"] is True, f"不定性应打开潜在疯狂: {investigator}")
    expect(investigator["san"] == 55, f"理智应按损失写回: {investigator}")
    expect(investigator.get("san_lost_today") == 11 and investigator.get("san_day_start") == 50, f"日起始和今日已损应留下: {investigator}")


def main() -> None:
    test_private_success_uses_queue_for_gain()
    test_private_edges_and_harm()
    test_recovery_check_waits_for_player()
    test_blocked_month_is_consumed_without_dice()
    test_asylum_bands_and_threshold()
    test_psychoanalysis_replaces_percentile()
    test_direct_api()
    test_session_recovery_and_block()
    test_indefinite_marks_session()
    print("indefinite treatment ok")


if __name__ == "__main__":
    main()
