"""背景编辑：玩家只能改自己的六种条目。锁定项、恐惧和关键连接不能靠 PUT 绕过。"""
import json
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-bg-")
os.environ["COC_USERS_DIR"] = tempfile.mkdtemp(prefix="coc-bg-users-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.background import apply_background_edit, normalize_entries  # noqa: E402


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


def fails(message: str, **kwargs) -> None:
    try:
        apply_background_edit(**kwargs)
    except ValueError as exc:
        expect(message in str(exc), str(exc))
        return
    raise SystemExit(f"应拒绝：{message}")


def test_rules() -> None:
    expect(normalize_entries(None) == [], "空表")
    added = apply_background_edit(op="add", category="traits", text="沉默寡言")
    expect(added["pending"] is None and added["background_entries"][0]["text"] == "沉默寡言", added)
    expect(added["background_entries"][0]["source"] == "player" and added["background_entries"][0]["locked"] is False, added)
    fails("背景种类不存在", op="add", category="nobility", text="贵族")
    fails("这种背景不能由玩家填写", op="add", category="wounds_scars", text="旧伤")
    fails("精神分析", op="add", category="phobias_manias", text="怕水")

    scar = apply_background_edit(op="keeper_add", category="wounds_scars", text="左颊旧疤", actor="keeper")
    scar_id = scar["entry_id"]
    held = scar["background_entries"]
    fails("锁定", op="update", entries=held, entry_id=scar_id, text="疤消失了")
    fails("锁定", op="delete", entries=held, entry_id=scar_id)
    expect(apply_background_edit(op="update", entries=held, entry_id=scar_id, text="疤消失了") if False else held[0]["text"] == "左颊旧疤", held)

    fear = apply_background_edit(op="keeper_add", category="phobias_manias", text="深海恐惧", actor="keeper", entries=held)
    fails("精神分析", op="delete", entries=fear["background_entries"], entry_id=fear["entry_id"])
    fails("玩家不能追加守秘人条目", op="keeper_add", category="encounters", text="见过深潜者")

    player = apply_background_edit(op="add", category="beliefs", text="教堂")
    entry_id = player["entry_id"]
    linked = apply_background_edit(op="set_key", entries=player["background_entries"], entry_id=entry_id)
    expect(linked["key_connection"] == "教堂" and linked["key_connection_entry_id"] == entry_id, linked)
    renamed = apply_background_edit(
        op="update",
        entries=linked["background_entries"],
        entry_id=entry_id,
        text="海边教堂",
        key_connection=linked["key_connection"],
        key_connection_entry_id=linked["key_connection_entry_id"],
    )
    expect(renamed["key_connection"] == "海边教堂", renamed)
    removed = apply_background_edit(
        op="delete",
        entries=renamed["background_entries"],
        entry_id=entry_id,
        key_connection=renamed["key_connection"],
        key_connection_entry_id=renamed["key_connection_entry_id"],
    )
    expect(removed["background_entries"] == [] and removed["key_connection"] is None, removed)
    cleared = apply_background_edit(op="set_key", entries=player["background_entries"], entry_id=entry_id)
    blank = apply_background_edit(
        op="clear_key",
        entries=cleared["background_entries"],
        key_connection=cleared["key_connection"],
        key_connection_entry_id=cleared["key_connection_entry_id"],
    )
    expect(blank["key_connection"] is None and blank["key_connection_entry_id"] is None, blank)


def test_session() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/sessions",
        json={
            "name": "背景",
            "investigator": {
                "id": "调查员",
                "hp": 12,
                "max_hp": 12,
                "san": 40,
                "key_connection": "旧连接",
                "phobias": [{"id": "怕水", "summary": "怕水"}],
                "background_entries": [
                    {"id": "be_9", "category": "wounds_scars", "text": "左颊旧疤", "source": "keeper", "locked": True},
                    {"id": "be_1", "category": "traits", "text": "沉默", "source": "player", "locked": False},
                ],
            },
        },
    )
    expect(created.status_code == 200, created.text)
    session_id = created.json()["id"]
    sheet = created.json()["investigator"]
    expect(sheet["key_connection"] == "旧连接" and len(sheet["background_entries"]) == 2, sheet)

    added = client.post(
        "/api/game/act",
        json={
            "kind": "background",
            "op": "add",
            "category": "significant_people",
            "text": "妹妹",
            "entries": [],
            "session_id": session_id,
            "llm": False,
            "click": True,
        },
    )
    expect(added.status_code == 200, added.text)
    events = parse_sse(added.text)
    expect("pending_roll" not in [name for name, _ in events], events)
    vitals = next(data for name, data in events if name == "vitals")
    texts = [item["text"] for item in vitals["background_entries"]]
    expect("妹妹" in texts and "左颊旧疤" in texts, vitals)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    sister = next(item for item in sheet["background_entries"] if item["text"] == "妹妹")

    locked = client.post(
        "/api/game/act",
        json={"kind": "background", "op": "delete", "entry_id": "be_9", "session_id": session_id, "llm": False},
    )
    expect(locked.status_code == 400 and "锁定" in locked.text, locked.text)
    phobia = client.post(
        "/api/game/act",
        json={
            "kind": "background",
            "op": "keeper_add",
            "category": "phobias_manias",
            "text": "怕水",
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(phobia.status_code == 400 and "守秘人" in phobia.text, phobia.text)

    marked = client.post(
        "/api/game/act",
        json={"kind": "background", "op": "set_key", "entry_id": sister["id"], "session_id": session_id, "llm": False},
    )
    expect(marked.status_code == 200, marked.text)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(sheet["key_connection"] == "妹妹" and sheet["key_connection_entry_id"] == sister["id"], sheet)
    expect(sheet["phobias"][0]["id"] == "怕水", sheet)

    helped = client.post(
        "/api/game/act",
        json={
            "kind": "self_help",
            "anchor": "教堂",
            "use_key_connection": True,
            "key_connection": "伪造",
            "session_id": session_id,
            "llm": False,
        },
    )
    expect(helped.status_code == 200, helped.text)
    pending = next(data for name, data in parse_sse(helped.text) if name == "pending_roll")
    expect(pending.get("bonus_dice") == 1, pending)

    wiped = client.put(
        f"/api/sessions/{session_id}",
        json={"investigator": {"background_entries": [sister], "key_connection": "别人", "phobias": []}},
    )
    expect(wiped.status_code == 400, wiped.text)
    notes = client.put(f"/api/sessions/{session_id}", json={"notes": "只改备注"})
    expect(notes.status_code == 200, notes.text)
    sheet = client.get(f"/api/sessions/{session_id}").json()["investigator"]
    expect(any(item["id"] == "be_9" for item in sheet["background_entries"]), sheet)
    expect(sheet["key_connection"] == "妹妹" and sheet["phobias"][0]["id"] == "怕水", sheet)

    bare = client.post(
        "/api/sessions",
        json={"name": "旧档", "investigator": {"id": "调查员", "hp": 12, "max_hp": 12, "san": 40, "key_connection": "仍在"}},
    )
    bare_id = bare.json()["id"]
    expect(bare.json()["investigator"].get("background_entries", []) == [], bare.text)
    first = client.post(
        "/api/game/act",
        json={"kind": "background", "op": "add", "category": "appearance", "text": "灰大衣", "session_id": bare_id, "llm": False},
    )
    expect(first.status_code == 200, first.text)
    opened = client.get(f"/api/sessions/{bare_id}").json()["investigator"]
    expect(opened["background_entries"][0]["text"] == "灰大衣" and opened["key_connection"] == "仍在", opened)

    direct = client.post("/api/rules/background", json={"op": "add", "category": "traits", "text": "谨慎"})
    expect(direct.status_code == 200 and direct.json()["background_entries"][0]["locked"] is False, direct.text)


if __name__ == "__main__":
    test_rules()
    test_session()
    print("background ok")
