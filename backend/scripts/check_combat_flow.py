"""API 级联调（LLM 打桩，全链路真跑）：部署敌人 → 战斗轮 → SAN 流式 → 落库校验。"""
from __future__ import annotations

import json
import sys
import types
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import app.graph.game as gm  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from langchain_core.language_models.chat_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage, AIMessageChunk  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult  # noqa: E402

from app.db import crud  # noqa: E402
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402

FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} - {name}" + (f" | {detail}" if detail and not cond else ""))
    if not cond:
        FAILED.append(name)


class StubChatModel(BaseChatModel):
    """假 LLM（真 BaseChatModel，走 LangChain 回调，messages 模式可捕获增量）。"""

    text: str = ""

    @property
    def _llm_type(self) -> str:
        return "stub"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:  # noqa: ANN001
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.text))])

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):  # noqa: ANN001
        for i in range(0, len(self.text), 12):
            piece = self.text[i : i + 12]
            chunk = ChatGenerationChunk(message=AIMessageChunk(content=piece))
            if run_manager is not None:
                await run_manager.on_llm_new_token(piece, chunk=chunk)
            yield chunk


def set_reply(text: str) -> None:
    gm.get_llm = lambda: StubChatModel(text=text)  # type: ignore[assignment]
    gm.llm_available = lambda: True  # type: ignore[assignment]


CHAR = {
    "name": "E2E 哈维",
    "occupation": "记者",
    "age": 30,
    "attrs": {"力量": 60, "体质": 60, "体型": 60, "敏捷": 65, "外貌": 50, "智力": 70, "意志": 60, "教育": 65},
    "skills": {"闪避": 45, "格斗(斗殴)": 40, "射击(手枪)": 60},
    "hp": 12,
    "hp_max": 12,
    "san": 55,
    "san_max": 99,
    "mp": 11,
    "mp_max": 11,
}

MOB = "[[MOB:邪教徒|hp=11|dodge=30|fight=45|dmg=1D4|db=-1|armor=1|dex=45]]"

with TestClient(app) as client:
    # ══════════ 会话 A：战斗链路 ══════════
    r = client.post("/api/sessions", json={"title": f"E2E 战斗 {uuid.uuid4().hex[:6]}", "character": CHAR})
    check("创建会话 A", r.status_code in (200, 201), r.text[:200])
    sid = r.json()["session"]["id"]
    detail = client.get(f"/api/sessions/{sid}").json()
    char_id = detail["character"]["id"]

    # 第一轮：KP 部署敌人（MOB 标记）
    set_reply(f"阴影里钻出一个邪教徒，手里的刀闪着冷光。\n{MOB}")
    r1 = client.post("/api/game/turn", json={"session_id": sid, "action": "我屏住呼吸，盯着前方的阴影"})
    check("部署轮返回 200", r1.status_code == 200, r1.text[:200])
    b1 = r1.json()
    check("KP 文本已剥离标记", "[[" not in (b1.get("kp_reply") or ""), repr(b1.get("kp_reply"))[:120])
    with get_session() as db:
        st = crud.get_state(db, sid)
    check("敌人已入库 combat.active", bool((st.get("combat") or {}).get("active")))
    check("敌人数量 1", len((st.get("combat") or {}).get("enemies") or []) == 1)

    # 第二轮：玩家开枪（战斗轮结算）
    set_reply("走廊里枪声炸响，回声层层荡开。")
    r2 = client.post("/api/game/turn", json={"session_id": sid, "action": "我开枪射击那个邪教徒"})
    check("战斗轮返回 200", r2.status_code == 200, r2.text[:300])
    b2 = r2.json()
    ev = b2.get("combat_event") or {}
    check("收到战斗事件", isinstance(ev, dict) and int(ev.get("round") or 0) >= 2, str(ev.get("round")))
    check("战斗日志非空", len(ev.get("log") or []) >= 1)
    check(
        "敌人 HP 不超上限",
        all(int(e.get("hp") or 0) <= int(e.get("hp_max") or 0) for e in ev.get("enemies") or []),
    )
    check(
        "玩家 HP 合法",
        0 <= int((ev.get("player") or {}).get("hp") or 0) <= int((ev.get("player") or {}).get("hp_max") or 99),
    )
    vitals = b2.get("vitals") or {}
    check("vitals 随响应下发", int(vitals.get("hp", -1)) >= 0)
    with get_session() as db:
        ch = crud.get_character(db, char_id)
        combat_msgs = [m for m in crud.recent_messages(db, sid, 50) if m.role == "combat"]
    check("角色 HP 已回写", ch.hp == int(vitals.get("hp", -2)), f"db={ch.hp} api={vitals.get('hp')}")
    check("战斗消息已入库", len(combat_msgs) >= 1)
    check("战斗消息含日志", bool((combat_msgs[-1].roll_data or {}).get("log")) if combat_msgs else False)

    # ══════════ 会话 B：SAN 流式链路 ══════════
    r = client.post("/api/sessions", json={"title": f"E2E 理智 {uuid.uuid4().hex[:6]}", "character": CHAR})
    sid2 = r.json()["session"]["id"]
    detail2 = client.get(f"/api/sessions/{sid2}").json()
    char2_id = detail2["character"]["id"]

    set_reply("那团阴影里有东西在缓慢地呼吸，你的太阳穴突突直跳。\n[[SAN:1/1D4]]")
    events: dict[str, list[dict]] = {}
    with client.stream(
        "POST",
        "/api/game/turn/stream",
        json={"session_id": sid2, "action": "我僵在原地，动弹不得"},
    ) as resp:
        check("流式响应 200", resp.status_code == 200)
        current = "message"
        for line in resp.iter_lines():
            if line.startswith("event:"):
                current = line[6:].strip()
            elif line.startswith("data:"):
                try:
                    payload = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue
                events.setdefault(current, []).append(payload)

    check("SSE 含 start/delta/done", all(k in events for k in ("start", "delta", "done")), str(list(events)))
    san_list = events.get("san") or []
    check("SSE 含 san 事件", len(san_list) == 1)
    san: dict = (san_list[0]["san"] if san_list else {}) or {}
    if san:
        check("SAN 计算自洽", san.get("san_after") == 55 - int(san.get("loss") or 0))
        check("SAN 损失 ≥1", int(san.get("loss") or 0) >= 1)
    vit_list = events.get("vitals") or []
    check("SSE 含 vitals 事件", len(vit_list) == 1)
    vit: dict = (vit_list[0].get("vitals") if vit_list else {}) or {}
    check("vitals.san 与事件一致", vit.get("san") == san.get("san_after"))
    done: dict = (events.get("done") or [{}])[0]
    check("done 文本无标记", "[[" not in (done.get("kp_reply") or ""), repr(done.get("kp_reply"))[:120])
    check("done 文本非空", bool((done.get("kp_reply") or "").strip()))
    joined = "".join(d.get("text") or "" for d in events.get("delta") or [])
    check("delta 累计非空（流式逐字）", bool(joined.strip()))

    with get_session() as db:
        ch2 = crud.get_character(db, char2_id)
        msgs2 = crud.recent_messages(db, sid2, 50)
        st2 = crud.get_state(db, sid2)
    check("SAN 已回写角色卡", ch2.san == san.get("san_after"), f"db={ch2.san} api={san.get('san_after')}")
    check(
        "理智消息已入库",
        any(m.role == "san" and (m.roll_data or {}).get("loss") == san.get("loss") for m in msgs2),
    )
    check("日损失已持久化", int(st2.get("daily_san_loss") or 0) == (san.get("daily") or {}).get("after"))
    check(
        "KP 回复已入库（无标记）",
        any(m.role == "kp" and m.content and "[[" not in m.content for m in msgs2),
    )
print()
if FAILED:
    print(f"共 {len(FAILED)} 项失败：")
    for name in FAILED:
        print(" -", name)
    sys.exit(1)
print("全部通过 ✔")
