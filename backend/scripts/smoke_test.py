"""后端冒烟测试：服务启动后执行 `python scripts/smoke_test.py`。

覆盖：health 自检 → 新建存档（含角色卡）→ 单轮跑团 → 读回历史。
"""
import json

import httpx

BASE = "http://127.0.0.1:8000"


def main() -> None:
    health = httpx.get(f"{BASE}/api/health", timeout=10).json()
    print("HEALTH:", json.dumps(health, ensure_ascii=False))

    created = httpx.post(
        f"{BASE}/api/sessions",
        json={
            "title": "迷雾中的灯塔",
            "scenario": "迷雾中的灯塔",
            "chapter": "第 1 章 · 阿卡姆",
            "character": {
                "name": "爱德华·卡特",
                "occupation": "私家侦探",
                "attrs": {"力量": 50, "敏捷": 65},
                "skills": {"侦查": 50, "聆听": 40},
                "hp": 12,
                "hp_max": 12,
                "san": 55,
                "san_max": 60,
                "mp": 10,
                "mp_max": 10,
            },
        },
        timeout=30,
    ).json()
    sess = created["session"]
    sid = sess["id"]
    print(f"CREATED: {sid} | {sess['title']} | 角色 {(sess.get('character') or {}).get('name')}")

    turn = httpx.post(
        f"{BASE}/api/game/turn",
        json={"session_id": sid, "action": "我仔细侦查房门"},
        timeout=180,
    ).json()
    print("TURN session_id:", turn.get("session_id"))
    print("AWAITING:", turn.get("awaiting_roll"), json.dumps(turn.get("pending_roll"), ensure_ascii=False))
    print("KP (call for roll):", (turn.get("kp_reply") or "")[:120])

    rolled = httpx.post(
        f"{BASE}/api/game/roll",
        json={"session_id": sid},
        timeout=180,
    ).json()
    print("ROLL:", json.dumps(rolled.get("roll"), ensure_ascii=False))
    print("KP:", (rolled.get("kp_reply") or "")[:120])

    detail = httpx.get(f"{BASE}/api/sessions/{sid}", timeout=30).json()
    msgs = detail["messages"]
    print(f"HISTORY({len(msgs)}):", [(m["role"], (m["content"] or "")[:16]) for m in msgs])

    lst = httpx.get(f"{BASE}/api/sessions", timeout=30).json()
    print("SESSION_COUNT:", len(lst["items"]))


if __name__ == "__main__":
    main()
