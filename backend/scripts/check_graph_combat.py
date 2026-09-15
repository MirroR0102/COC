"""图节点级测试：路由 / 战斗轮 / 标记结算 / 濒死维持（不依赖 LLM 与数据库）。"""
from __future__ import annotations

import copy
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from app.graph.game import (  # noqa: E402
    COMBAT_ROLL_KINDS,
    _combat_turn,
    _parse_mob,
    _pending_from_state,
    _resolve,
    _roll,
    _router,
    parse_markers,
)
from app.graph.state import GameState  # noqa: E402

FAILED: list[str] = []


def play_combat(state: GameState) -> GameState:
    """模拟玩家连点掷骰，直到本轮战斗出 combat_event。"""
    pending = _pending_from_state(state)
    if pending.get("kind") not in COMBAT_ROLL_KINDS:
        return _combat_turn(state)
    out: GameState = {**state, "pending_roll": pending, "commit_roll": True}
    out = _roll(out)
    out = _combat_turn(out)
    guard = 0
    while out.get("pending_roll") and guard < 12:
        guard += 1
        nxt: GameState = {**out, "commit_roll": True, "pending_roll": out["pending_roll"]}
        out = _roll(nxt)
        out = _combat_turn(out)
    return out


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} - {name}{(' | ' + detail) if detail and not cond else ''}")
    if not cond:
        FAILED.append(name)


CHARACTER = {
    "name": "测试员",
    "age": 30,
    "attrs": {"力量": 60, "体质": 60, "体型": 60, "敏捷": 65, "外貌": 50, "智力": 70, "意志": 60, "教育": 65},
    "skills": {"闪避": 40, "格斗(斗殴)": 50, "射击(手枪)": 60},
    "hp": 12, "hp_max": 12,
    "san": 55, "san_max": 99,
    "mp": 12, "mp_max": 12,
}

MOB_LINE = "[[MOB:邪教徒|hp=11|dodge=30|fight=45|dmg=1D4|db=-1|armor=1|dex=45]]"

# ── 标记解析 ──
clean, markers = parse_markers(f"你看到了它。\n[[SAN:1/1D4]]\n{MOB_LINE}\n[[COMBAT:END]]")
check("标记剥离后文本干净", clean == "你看到了它。", repr(clean))
clean2, _ = parse_markers("你看到了它。\n系统指令：\n[[SAN:1/1D4]]")
check("「系统指令：」残留行被清理", clean2 == "你看到了它。", repr(clean2))
check("解析出 3 个标记", len(markers) == 3, str(markers))
check("标记种类顺序", [m["kind"] for m in markers] == ["SAN", "MOB", "COMBAT"])

mob = _parse_mob("邪教徒|hp=11|dodge=30|fight=45|dmg=1D4|db=-1|armor=1|dex=45")
check("MOB 解析 hp=11", mob["hp"] == 11 and mob["hp_max"] == 11)
check("MOB 解析 db/dmg", mob["db"] == "-1" and mob["dmg"] == "1D4")
check("MOB 缺省值", _parse_mob("深潜者|hp=13")["dodge"] == 25)

# ── 路由 ──
r1 = _router({"action": "我开枪射击", "combat": {"active": True, "enemies": [mob]}, "status": {}})
check("战斗中攻击 → await_roll 路由", r1["route"] == "await_roll")
r2 = _router({"action": "我搜索房间", "combat": {}, "status": {}})
check("普通技能 → await_roll 路由", r2["route"] == "await_roll")
r3 = _router({"action": "我凝视那团黑暗", "combat": {}, "status": {}})
check("无技能行动 → narrate 路由", r3["route"] == "narrate")
r4 = _router({"action": "我试图按住伤口", "combat": {}, "status": {"dying": True}})
check("濒死维持 → combat 路由", r4["route"] == "combat")
r4b = _router({"action": "我包扎伤口", "combat": {}, "status": {"dying": True}})
check("濒死急救 → await_roll 路由", r4b["route"] == "await_roll")

pending = _pending_from_state({"action": "我搜索房间", "character": CHARACTER})
check("pending 技能为侦查", pending["skill"] == "侦查")
check("pending 不含出目", "roll" not in pending)
check("pending 目标取角色卡或基础值", pending["target"] == 25)

rolled = _roll({"action": "我搜索房间", "character": CHARACTER, "pending_roll": pending})
check("确认掷骰才有出目", 1 <= int((rolled.get("roll") or {}).get("roll") or 0) <= 100)
check("确认后清空 pending", rolled.get("pending_roll") is None)

r_commit = _router({
    "commit_roll": True,
    "pending_roll": {"skill": "侦查", "action": "我搜索房间", "target": 25},
    "combat": {},
    "status": {"insanity": {"remaining": 2, "total": 3, "symptom": "狂笑"}},
})
check("确认掷骰 → roll 路由", r_commit["route"] == "roll")
check(
    "确认掷骰不扣疯狂轮数",
    (r_commit.get("status") or {}).get("insanity", {}).get("remaining") == 2,
)

# ── 战斗轮：攻击 + 敌人反击（不变量 ×200）──
random.seed(5)
combat_ok = True
first_sample = None
for _ in range(200):
    state = {
        "action": "我开枪射击那个邪教徒",
        "character": copy.deepcopy(CHARACTER),
        "combat": {"active": True, "round": 1, "enemies": [copy.deepcopy(mob)]},
        "status": {},
    }
    out = play_combat(state)
    ev = out.get("combat_event") or {}
    ok = (
        bool(ev)
        and ev.get("player_attack") is not None
        and ev["enemies"][0]["hp"] <= 11
        and ev["player"]["hp"] <= 12
        and len(ev.get("log") or []) >= 1
    )
    pa = ev["player_attack"]
    if pa.get("hit"):
        ok = ok and pa["damage"] > 0 and pa["target"] == "邪教徒"
    combat_ok = combat_ok and ok
    if first_sample is None:
        first_sample = ev
check("战斗结算不变量 ×200", combat_ok)
print("  样例日志：", "；".join((first_sample or {}).get("log", [])[:4]))

# 敌人全灭 → 自动清场
enemy_dead = copy.deepcopy(mob)
enemy_dead["hp"] = 1
random.seed(1)
sweep_ok = False
for _ in range(60):
    state = {
        "action": "我开枪射击那个邪教徒",
        "character": copy.deepcopy(CHARACTER),
        "combat": {"active": True, "round": 3, "enemies": [copy.deepcopy(enemy_dead)]},
        "status": {},
    }
    out = play_combat(state)
    ev = out.get("combat_event") or {}
    if ev and all(e["status"] != "alive" for e in ev.get("enemies") or []):
        sweep_ok = out["combat"]["active"] is False and out["combat"]["status"] == "cleared"
        if sweep_ok:
            break
check("敌人全灭 → 自动清场", sweep_ok)

# ── 撤离 ──
random.seed(42)
flee_ran = False
for _ in range(60):
    state = {
        "action": "我拔腿就跑",
        "character": copy.deepcopy(CHARACTER),
        "combat": {"active": True, "round": 1, "enemies": [copy.deepcopy(mob)]},
        "status": {},
    }
    out = play_combat(state)
    if out["combat"].get("status") == "escaped":
        flee_ran = out["combat"]["active"] is False
        break
check("撤离成功会结束战斗", flee_ran)

# ── 濒死维持 ──
random.seed(9)
dying_ok = True
died_seen = False
survived_seen = False
for _ in range(80):
    state = {
        "action": "我试图按住伤口",
        "character": {**copy.deepcopy(CHARACTER), "hp": 0},
        "combat": {},
        "status": {"dying": True},
    }
    out = play_combat(state)
    log_text = "；".join((out.get("combat_event") or {}).get("log") or [])
    dying_ok = dying_ok and "濒死维持" in log_text
    if out["status"].get("dead"):
        died_seen = True
    else:
        survived_seen = True
check("濒死维持检定必执行", dying_ok)
check("濒死结果有生有死（概率分支正常）", died_seen and survived_seen)

# ── 濒死急救：有存活敌人时不得重开战斗挨打 ──
random.seed(1)
stabilize_ok = False
for _ in range(80):
    state = {
        "action": "我对自己急救包扎",
        "character": {**copy.deepcopy(CHARACTER), "hp": 0},
        "combat": {
            "active": False,
            "round": 2,
            "enemies": [copy.deepcopy(mob)],
            "status": "player_dying",
        },
        "status": {"dying": True},
    }
    out = play_combat(state)
    ev = out.get("combat_event") or {}
    if "急救" in "；".join(ev.get("log") or []) and not out["status"].get("dying") and not out["status"].get("dead"):
        stabilize_ok = (
            ev.get("kind") == "dying"
            and out["combat"]["active"] is False
            and len(ev.get("enemy_attacks") or []) == 0
            and int(out["character"]["hp"]) >= 1
        )
        break
check("濒死急救成功：不重开战斗、无敌人反击", stabilize_ok)

# ── 临时疯狂：router 扣轮数，调查行动被压制 ──
r_insane = _router({
    "action": "我仔细侦查房间",
    "combat": {},
    "status": {"insanity": {"remaining": 2, "total": 3, "symptom": "狂笑"}},
    "sys_notes": [],
})
check("疯狂中调查 → narrate 且压制", r_insane["route"] == "narrate" and r_insane.get("action_blocked_by_insanity"))
check("router 扣减疯狂轮数 2→1", (r_insane.get("status") or {}).get("insanity", {}).get("remaining") == 1)

r_end = _router({
    "action": "我继续跑",
    "combat": {},
    "status": {"insanity": {"remaining": 1, "total": 3, "symptom": "狂笑"}},
    "sys_notes": [],
})
check(
    "最后一轮疯狂结束",
    (r_end.get("status") or {}).get("insanity") is None
    and (r_end.get("status") or {}).get("insanity_just_ended") is True,
)

# ── 标记结算：SAN 须等玩家掷骰 ──
random.seed(21)
state = {
    "character": copy.deepcopy(CHARACTER),
    "combat": {},
    "status": {},
    "daily_san_loss": 0,
    "markers": [{"kind": "SAN", "args": "1/1D4"}],
}
paused = _resolve(state)
check("SAN 标记先暂停", (paused.get("pending_roll") or {}).get("kind") == "san")
check("暂停时尚未结算 SAN", paused.get("san_event") is None)
rolled = _roll({**paused, "commit_roll": True, "pending_roll": paused["pending_roll"]})
out = _resolve(rolled)
san_ev = out.get("san_event")
check("SAN 事件生成", isinstance(san_ev, dict) and san_ev.get("san_after", 99) <= 55)
check("SAN 数值回写", out["character"]["san"] == san_ev["san_after"])
check("日损失累计更新", out["daily_san_loss"] == san_ev["daily"]["after"])
check("SAN 使用玩家出目", san_ev.get("roll") == (rolled.get("roll") or {}).get("roll"))

# ── 标记结算：MOB / COMBAT:END ──
out2 = _resolve({
    "character": copy.deepcopy(CHARACTER),
    "combat": {},
    "status": {},
    "daily_san_loss": 0,
    "markers": [{"kind": "MOB", "args": "深潜者|hp=13"}],
})
check("MOB 标记开战", out2["combat"]["active"] and len(out2["combat"]["enemies"]) == 1)
out3 = _resolve({
    "character": copy.deepcopy(CHARACTER),
    "combat": out2["combat"],
    "status": {},
    "daily_san_loss": 0,
    "markers": [{"kind": "COMBAT", "args": "END"}],
})
check("COMBAT:END 结束战斗", out3["combat"]["active"] is False)

print()
print(f"共 {len(FAILED)} 项失败" if FAILED else "全部通过 ✔")
sys.exit(1 if FAILED else 0)
