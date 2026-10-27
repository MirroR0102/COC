"""神话书：泛读、精读、学法术。哈维例和会话写回都钉在这里。不做施法。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-tome-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-tome-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.mythos_tomes import (  # noqa: E402
    builtin_tome,
    resolve_learn_spell,
    resolve_tome_reference,
    resolve_tome_skim,
    resolve_tome_study,
)

IBON = "ibon_en_incomplete"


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


def fails(fn, message: str, **kwargs) -> None:
    try:
        fn(**kwargs)
    except ValueError as exc:
        expect(message in str(exc), str(exc))
        return
    raise SystemExit(f"应拒绝：{message}")


def mythos_of(sheet: dict) -> int | None:
    for skill in sheet.get("skills") or []:
        label = skill.get("label") or skill.get("name")
        if label == "克苏鲁神话":
            return skill.get("total")
    return None


def test_rules() -> None:
    sample = builtin_tome(IBON)
    expect(sample is not None, "样例")
    assert sample is not None
    expect(sample["title"] == "伊波恩之书（英文残本）" and sample["san_loss"] == "2D4", sample)
    expect(sample["cmi"] == 3 and sample["cmf"] == 8 and sample["mythos_rating"] == 33, sample)
    expect(sample["study_weeks"] == 32 and sample["spell_hints"] == ["时空门创建术", "刀具附魔术"], sample)
    other = builtin_tome("azathoth_and_others")
    expect(other is not None and other["san_loss"] == "1D4" and other["spell_hints"] == [], other)

    cheated = resolve_tome_skim(
        tome={"tome_id": IBON, "cmi": 1, "cmf": 1},
        mythos=0,
        san=70,
        san_max=99,
        language_value=50,
        roll=20,
        queue=[2, 4],
    )
    expect(cheated["mythos"] == 3 and cheated["san"] == 64 and cheated["san_max"] == 96, cheated)
    expect(cheated["skimmed"] is True and cheated["mythos_delta"] == 3, cheated)
    book = cheated["tomes"][0]
    expect(book["cmi"] == 3 and book["skimmed"] is True, book)

    missed = resolve_tome_skim(
        tome_id=IBON,
        mythos=0,
        san=70,
        san_max=99,
        language_value=50,
        roll=100,
        queue=[9, 9],
    )
    expect(missed["success"] is False and missed["mythos"] == 0 and missed["san"] == 70, missed)
    expect(missed["san_max"] == 99 and missed["tomes"][0]["skimmed"] is False, missed)

    quiet = resolve_tome_skim(
        tome_id=IBON,
        mythos=0,
        san=70,
        san_max=99,
        skip_read_check=True,
        believer=False,
        queue=[9, 9],
    )
    expect(quiet["mythos"] == 3 and quiet["san"] == 70 and quiet["san_max"] == 96, quiet)
    expect(quiet["san_loss"] == 0, quiet)
    fails(resolve_tome_skim, "已经泛读", tome_id=IBON, tomes=quiet["tomes"], mythos=3, san=70, skip_read_check=True)

    held = resolve_tome_skim(tome_id=IBON, mythos=0, san=70, skip_read_check=True, queue=[2, 4])
    fails(
        resolve_tome_skim,
        "同一时段",
        tome_id="azathoth_and_others",
        tomes=held["tomes"],
        tome_study_active=held["tome_study_active"],
        mythos=held["mythos"],
        san=held["san"],
        san_max=held["san_max"],
        skip_read_check=True,
    )
    switched = resolve_tome_skim(
        tome_id="azathoth_and_others",
        tomes=held["tomes"],
        tome_study_active=held["tome_study_active"],
        mythos=held["mythos"],
        san=held["san"],
        san_max=held["san_max"],
        skip_read_check=True,
        abandon=True,
        queue=[1],
    )
    expect(switched["tome_id"] == "azathoth_and_others" and switched["mythos"] == 4, switched)
    ibon = next(item for item in switched["tomes"] if item["tome_id"] == IBON)
    expect(ibon["skimmed"] is True, switched["tomes"])

    fails(resolve_tome_study, "要先泛读", tome_id=IBON, mythos=0, san=70)
    studied = resolve_tome_study(
        tome={"tome_id": IBON, "cmf": 0},
        tomes=cheated["tomes"],
        mythos=3,
        san=64,
        san_max=96,
        queue=[1, 2],
    )
    expect(studied["mythos"] == 11 and studied["san"] == 61 and studied["weeks"] == 32, studied)
    expect(studied["study_count"] == 1 and studied["san_max"] == 88, studied)
    expect("英语" in studied["skill_marks"], studied)
    again = resolve_tome_study(tome_id=IBON, tomes=studied["tomes"], mythos=11, san=61, san_max=88, study_pass=2, queue=[1, 1])
    expect(again["weeks"] == 64 and again["mythos"] == 19, again)
    fails(resolve_tome_study, "不符", tome_id=IBON, tomes=studied["tomes"], mythos=11, san=61, san_max=88, study_pass=1)

    high = resolve_tome_skim(tome_id=IBON, mythos=30, san=60, skip_read_check=True, queue=[1, 1])
    full = resolve_tome_study(tome_id=IBON, tomes=high["tomes"], mythos=33, san=high["san"], san_max=high["san_max"], queue=[1, 1])
    expect(full["mythos"] == 36 and full["mythos_delta"] == 3, full)

    waiting = resolve_tome_skim(tome_id=IBON, mythos=0, san=70, language_value=50)
    expect(waiting["pending"]["kind"] == "阅读" and "mythos" not in waiting, waiting)
    spell_wait = resolve_learn_spell(
        tome_id=IBON,
        tomes=cheated["tomes"],
        spell_name="时空门创建术",
        intelligence=80,
        san=64,
    )
    expect(spell_wait["pending"]["kind"] == "学法术" and "weeks" not in spell_wait, spell_wait)

    learned = resolve_learn_spell(
        tome_id=IBON,
        tomes=cheated["tomes"],
        spell_name="时空门创建术",
        intelligence=80,
        roll=30,
        san=64,
        san_max=96,
        mythos=3,
        queue=[3, 3],
    )
    expect(learned["success"] is True and learned["spells"] == ["时空门创建术"] and learned["weeks"] == 6, learned)
    expect(learned["san"] == 64 and learned["mythos"] == 3, learned)
    missed_spell = resolve_learn_spell(
        tome_id=IBON,
        tomes=cheated["tomes"],
        spell_name="时空门创建术",
        intelligence=80,
        roll=90,
        san=64,
        san_max=96,
        mythos=3,
        queue=[1, 1],
    )
    expect(missed_spell["success"] is False and missed_spell["spells"] == [] and missed_spell["san"] == 64, missed_spell)
    expect(missed_spell["weeks"] == 2, missed_spell)
    fails(
        resolve_learn_spell,
        "没有提示",
        tome_id=IBON,
        tomes=cheated["tomes"],
        spell_name="召唤",
        intelligence=80,
        roll=1,
    )
    named = resolve_learn_spell(
        tome_id=IBON,
        tomes=cheated["tomes"],
        spell_name="召唤",
        intelligence=80,
        roll=1,
        allow_any_spell=True,
        weeks=2,
        san=64,
    )
    expect(named["spells"] == ["召唤"] and named["san"] == 64, named)
    fails(resolve_tome_reference, "要先精读", tome_id=IBON, tomes=cheated["tomes"], roll=10)
    looked = resolve_tome_reference(tome_id=IBON, tomes=studied["tomes"], roll=10, queue=[2])
    expect(looked["found"] is True and looked["hours"] == 2 and "mythos" not in looked, looked)


def test_session() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={
            "name": "哈维",
            "investigator": {
                "id": "哈维",
                "hp": 12,
                "max_hp": 12,
                "san": 70,
                "stats": {"INT": 80},
                "skills": [{"name": "英语", "label": "英语", "total": 50}],
            },
        },
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]

    paused = client.post(
        "/api/game/act",
        json={"kind": "tome_skim", "tome_id": IBON, "session_id": session_id, "llm": False},
    )
    expect(paused.status_code == 200, paused.text)
    pending = next(data for name, data in parse_sse(paused.text) if name == "pending_roll")
    expect(pending.get("kind") == "阅读", pending)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(sheet["san"] == 70 and mythos_of(sheet) is None and sheet.get("tomes", []) == [], sheet)

    skimmed = client.post(
        "/api/game/act",
        json={
            "kind": "tome_skim",
            "tome_id": IBON,
            "cmi": 1,
            "roll": 20,
            "queue": [2, 4],
            "mythos": 90,
            "san": 10,
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(skimmed.status_code == 200, skimmed.text)
    events = parse_sse(skimmed.text)
    expect("pending_roll" not in [name for name, _ in events], events)
    narration = next(data["text"] for name, data in events if name == "narration")
    expect("0 到 3" in narration and "最大理智 96" in narration, narration)
    vitals = next(data for name, data in events if name == "vitals")
    expect(vitals["san"] == 64 and vitals["san_max"] == 96 and vitals["mythos"] == 3, vitals)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(mythos_of(sheet) == 3 and sheet["san"] == 64 and sheet["san_max"] == 96, sheet)
    expect(sheet["tomes"][0]["skimmed"] is True and sheet["tomes"][0]["cmi"] == 3, sheet)
    expect(sheet["tome_study_active"] == IBON, sheet)

    again = client.post(
        "/api/game/act",
        json={"kind": "tome_skim", "tome_id": IBON, "roll": 1, "session_id": session_id, "llm": False},
    )
    expect(again.status_code == 400 and "已经泛读" in again.text, again.text)

    other = client.post(
        "/api/game/act",
        json={"kind": "tome_skim", "tome_id": "azathoth_and_others", "skip_read_check": True, "session_id": session_id, "llm": False},
    )
    expect(other.status_code == 400 and "同一时段" in other.text, other.text)

    studied = client.post(
        "/api/game/act",
        json={"kind": "tome_study", "tome_id": IBON, "cmf": 0, "study_pass": 9, "queue": [1, 2], "session_id": session_id, "llm": False},
    )
    expect(studied.status_code == 200, studied.text)
    narration = next(data["text"] for name, data in parse_sse(studied.text) if name == "narration")
    expect("32 周" in narration and "3 到 11" in narration, narration)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(mythos_of(sheet) == 11 and sheet["san"] == 61 and sheet["tomes"][0]["study_count"] == 1, sheet)
    expect("英语" in sheet["skill_marks"], sheet)

    learned = client.post(
        "/api/game/act",
        json={
            "kind": "learn_spell",
            "tome_id": IBON,
            "spell_name": "时空门创建术",
            "roll": 30,
            "queue": [3, 3],
            "spells": ["伪造"],
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(learned.status_code == 200, learned.text)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(sheet["spells"] == ["时空门创建术"] and sheet["san"] == 61, sheet)

    forged = client.post(
        "/api/game/act",
        json={
            "kind": "learn_spell",
            "tome_id": IBON,
            "spell_name": "召唤",
            "roll": 1,
            "allow_any_spell": True,
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(forged.status_code == 400 and "没有提示" in forged.text, forged.text)

    raised = client.put(
        f"/api/sessions/{session_id}",
        json={"investigator": {"skills": [{"name": "克苏鲁神话", "label": "克苏鲁神话", "total": 99}], "san": 99}},
    )
    expect(raised.status_code == 400, raised.text)
    spells = client.put(f"/api/sessions/{session_id}", json={"investigator": {"spells": ["凭空学会"]}})
    expect(spells.status_code == 400 and "法术" in spells.text, spells.text)
    books = client.put(
        f"/api/sessions/{session_id}",
        json={"investigator": {"tomes": [{"tome_id": IBON, "skimmed": False, "study_count": 0}]}},
    )
    expect(books.status_code == 400 and "神话书" in books.text, books.text)
    cap = client.put(f"/api/sessions/{session_id}", json={"investigator": {"san_max": 99}})
    expect(cap.status_code == 400, cap.text)
    notes = client.put(f"/api/sessions/{session_id}", json={"notes": "只改备注"})
    expect(notes.status_code == 200, notes.text)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(mythos_of(sheet) == 11 and sheet["spells"] == ["时空门创建术"] and sheet["san_max"] == 88, sheet)

    helper = client.post(
        "/api/sessions",
        json={
            "name": "自救",
            "investigator": {
                "id": "自救",
                "hp": 12,
                "max_hp": 12,
                "san": 95,
                "san_max": 96,
                "skills": [{"name": "克苏鲁神话", "label": "克苏鲁神话", "total": 3}],
            },
        },
    )
    helper_id = helper.json()["id"]
    helped = client.post(
        "/api/game/act",
        json={
            "kind": "self_help",
            "anchor": "教堂",
            "roll": 1,
            "queue": [6],
            "mythos": 0,
            "san_max": 99,
            "current": 10,
            "session_id": helper_id,
            "llm": False,
        },
    )
    expect(helped.status_code == 200, helped.text)
    helped_sheet = client.get(f"/api/sessions/{helper_id}").json()["investigator"]
    expect(helped_sheet["san"] == 96 and mythos_of(helped_sheet) == 3, helped_sheet)

    direct = client.post(
        "/api/rules/tomes/skim",
        json={"tome_id": IBON, "mythos": 0, "san": 70, "language_value": 50, "roll": 20, "queue": [2, 4]},
    )
    expect(direct.status_code == 200 and direct.json()["san"] == 64 and direct.json()["mythos"] == 3, direct.text)
    studied = client.post(
        "/api/rules/tomes/study",
        json={"tome_id": IBON, "tomes": direct.json()["tomes"], "mythos": 3, "san": 64, "san_max": 96, "queue": [1, 2]},
    )
    expect(studied.status_code == 200 and studied.json()["mythos"] == 11 and studied.json()["weeks"] == 32, studied.text)
    spell = client.post(
        "/api/rules/tomes/learn-spell",
        json={
            "tome_id": IBON,
            "tomes": direct.json()["tomes"],
            "spell_name": "刀具附魔术",
            "intelligence": 50,
            "roll": 25,
            "queue": [2, 2],
            "san": 64,
        },
    )
    expect(spell.status_code == 200 and spell.json()["spells"] == ["刀具附魔术"] and spell.json()["weeks"] == 4, spell.text)


if __name__ == "__main__":
    test_rules()
    test_session()
    print("mythos tomes ok")
