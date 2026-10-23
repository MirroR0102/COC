"""剧本自检：列表、详情、缺失 404，以及写入会话后的开场摘录。"""
import os
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

os.environ["COC_SESSIONS_DIR"] = tempfile.mkdtemp(prefix="coc-sessions-")
os.environ["COC_MYSQL_ENABLED"] = "false"
os.environ["COC_CHROMA_ENABLED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    client = TestClient(app)
    listed = client.get("/api/scenarios")
    expect(listed.status_code == 200, f"list {listed.status_code} {listed.text}")
    rows = listed.json()["scenarios"]
    ids = {row["id"] for row in rows}
    expect({"fog-wharf", "last-broadcast"} <= ids, f"示范本不全：{ids}")
    for row in rows:
        for key in ("id", "title", "blurb", "era", "tags"):
            expect(row.get(key), f"{row.get('id')} 缺少 {key}")

    detail = client.get("/api/scenarios/fog-wharf")
    expect(detail.status_code == 200, f"detail {detail.status_code} {detail.text}")
    body = detail.json()
    expect("未启封的潮声" in body["body"], "开场正文缺失")
    expect("检定提示" in body["body"], "正文里应有检定提示")
    expect(body["title"] == "雾码头的收据", body["title"])

    missing = client.get("/api/scenarios/no-such-play")
    expect(missing.status_code == 404, f"缺失剧本应是 404，得到 {missing.status_code}")
    unsafe = client.get("/api/scenarios/Fog_Wharf")
    expect(unsafe.status_code == 404, f"非法 id 应是 404，得到 {unsafe.status_code}")

    bad = client.post(
        "/api/sessions",
        json={"name": "无此本", "scenario_id": "missing-play", "investigator": {"hp": 8, "max_hp": 12}},
    )
    expect(bad.status_code == 400, f"未知剧本应拒绝，得到 {bad.status_code} {bad.text}")

    created = client.post(
        "/api/sessions",
        json={"name": "带本试跑", "scenario_id": "fog-wharf", "investigator": {"id": "调查员", "hp": 8, "max_hp": 12}},
    )
    expect(created.status_code == 200, f"create {created.status_code} {created.text}")
    session_id = created.json()["id"]
    expect(created.json()["scenario_id"] == "fog-wharf", "剧本号没有写入会话")

    cleared = client.put(f"/api/sessions/{session_id}", json={"scenario_id": None})
    expect(cleared.status_code == 200 and cleared.json()["scenario_id"] is None, "应允许清空剧本")
    restored = client.put(f"/api/sessions/{session_id}", json={"scenario_id": "last-broadcast"})
    expect(restored.status_code == 200 and restored.json()["scenario_id"] == "last-broadcast", restored.text)
    expect(restored.json()["investigator"]["hp"] == 8, "改剧本时生命被改动")

    bare = client.post("/api/game/act", json={"kind": "talk", "opening": True, "session_id": session_id, "llm": False})
    expect(bare.status_code == 200, f"opening {bare.status_code} {bare.text}")
    expect("末班广播" in bare.text, "开场叙事没有带上剧本标题")
    expect("请把频率留在原地" in bare.text, "开场叙事没有带上正文")
    expect("pending_roll" not in bare.text, "读开场不应要求掷骰")

    none = client.put(f"/api/sessions/{session_id}", json={"scenario_id": None})
    expect(none.status_code == 200, none.text)
    refused = client.post("/api/game/act", json={"kind": "talk", "opening": True, "session_id": session_id})
    expect(refused.status_code == 400, f"没有剧本时读开场应拒绝，得到 {refused.status_code}")

    print("scenarios ok")


if __name__ == "__main__":
    main()
