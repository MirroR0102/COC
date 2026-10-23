"""精神分析消除一条恐惧或躁狂。两次都成功才删除，不加 1D3。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-cure-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-cure-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.psycho_cure import resolve_psycho_cure  # noqa: E402
from app.rules.symptom_penalty import symptom_penalty_dice  # noqa: E402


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


PHOBIAS = [{"id": "洗澡", "summary": "洗澡恐惧症"}]


def test_rules() -> None:
    queue = [3]
    pending = resolve_psycho_cure(psychoanalysis=55, san=45, target_kind="phobia", target_id="洗澡", phobias=PHOBIAS, queue=queue)
    expect(pending["pending"]["phase"] == "psychoanalysis" and pending["san_gain"] == 0, pending)
    expect(queue == [3], "精神分析待掷不能消耗 1D6")

    nxt = resolve_psycho_cure(
        psychoanalysis=55,
        san=45,
        target_kind="phobia",
        target_id="洗澡",
        phobias=PHOBIAS,
        psychoanalysis_roll=20,
        queue=queue,
    )
    expect(nxt["pending"]["phase"] == "symptom_san" and nxt["removed"] is False, nxt)
    expect(queue == [3], "分析成功不能加 1D3，也不能提前掷损失")

    done = resolve_psycho_cure(
        psychoanalysis=55,
        san=45,
        target_kind="phobia",
        target_id="洗澡",
        phobias=PHOBIAS,
        psychoanalysis_roll=20,
        roll=30,
        phase="symptom_san",
        queue=queue,
    )
    expect(done["removed"] is True and done["san"] == 45 and done["san_gain"] == 0, done)
    expect(queue == [3], queue)

    missed = resolve_psycho_cure(
        psychoanalysis=50, san=45, target_kind="phobia", target_id="洗澡", phobias=PHOBIAS, psychoanalysis_roll=80, queue=[4]
    )
    expect(missed["pending"] is None and missed["removed"] is False and missed["san"] == 45, missed)
    expect([4] == [4], missed)

    fumble = resolve_psycho_cure(
        psychoanalysis=40, san=50, target_kind="mania", target_id="收集", manias=[{"id": "收集"}], psychoanalysis_roll=96, queue=[4]
    )
    expect(fumble["san"] == 46 and fumble["psycho_relation_broken"] is True and fumble["removed"] is False, fumble)

    patient = resolve_psycho_cure(
        psychoanalysis=55,
        san=40,
        target_kind="phobia",
        target_id="洗澡",
        phobias=PHOBIAS,
        psychoanalysis_roll=20,
        roll=96,
        phase="symptom_san",
        queue=[2],
    )
    expect(patient["removed"] is False and patient["san"] == 38, patient)


def test_act_removes_and_penalty_stops() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={
            "name": "消症",
            "investigator": {
                "id": "调查员",
                "hp": 12,
                "max_hp": 12,
                "san": 45,
                "underlying_insanity": True,
                "phobias": PHOBIAS,
            },
        },
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    before = symptom_penalty_dice(phobias=PHOBIAS, underlying_insanity=True, facing_phobia_trigger=True, kind="skill")
    expect(before["extra_penalty"] == 1, before)

    first = client.post(
        "/api/game/act",
        json={
            "kind": "psycho_cure",
            "psychoanalysis": 55,
            "target_kind": "phobia",
            "target_id": "洗澡",
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(first.status_code == 200, first.text)
    first_events = parse_sse(first.text)
    expect([name for name, _ in first_events] == ["pending_roll", "done"], first_events)
    expect(first_events[0][1].get("phase") == "psychoanalysis", first_events[0][1])
    expect(client.get(f"/api/sessions/{session_id}").json()["investigator"]["phobias"][0]["id"] == "洗澡", "待掷不能删症状")

    second = client.post(
        "/api/game/act",
        json={
            "kind": "psycho_cure",
            "psychoanalysis": 55,
            "psychoanalysis_roll": 20,
            "target_kind": "phobia",
            "target_id": "洗澡",
            "session_id": session_id,
            "llm": False,
            "queue": [3],
        },
    )
    expect(second.status_code == 200, second.text)
    second_events = parse_sse(second.text)
    expect(any(name == "pending_roll" and data.get("phase") == "symptom_san" for name, data in second_events), second_events)
    expect("narration" not in [name for name, _ in second_events], second_events)

    third = client.post(
        "/api/game/act",
        json={
            "kind": "psycho_cure",
            "phase": "symptom_san",
            "roll": 30,
            "target_kind": "phobia",
            "target_id": "洗澡",
            "session_id": session_id,
            "llm": False,
            "queue": [3],
        },
    )
    expect(third.status_code == 200, third.text)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(sheet["phobias"] == [] and sheet["san"] == 45, sheet)
    after = symptom_penalty_dice(phobias=sheet["phobias"], underlying_insanity=True, facing_phobia_trigger=True, kind="skill")
    expect(after["extra_penalty"] == 0, after)

    kept = client.put(f"/api/sessions/{session_id}", json={"investigator": {"phobias": [], "san": 90}})
    expect(kept.status_code == 400, kept.text)


if __name__ == "__main__":
    test_rules()
    test_act_removes_and_penalty_stops()
    print("psycho cure ok")
