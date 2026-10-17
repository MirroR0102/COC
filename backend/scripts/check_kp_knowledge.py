"""KP 叙事检索自检。

待掷时不查书。结算之后的固定叙事可以带一两句摘录。
摘录不改成功等级。规则库缺失时仍用原来的固定句子。
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import app.graph.game as kp  # noqa: E402
from app.graph.game import narration_messages, run_turn  # noqa: E402
from app.knowledge.search import search_knowledge  # noqa: E402


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def narration_event(events: list[dict]) -> dict:
    found = [item for item in events if item.get("event") == "narration"]
    expect(len(found) == 1, found)
    data = found[0].get("data")
    expect(isinstance(data, dict), found[0])
    return data


def test_pending_does_not_search() -> None:
    calls = {"n": 0}

    def forbid(*_args, **_kwargs):
        calls["n"] += 1
        raise SystemExit("pending 不应检索")

    original = kp.search_knowledge
    kp.search_knowledge = forbid
    try:
        pending = run_turn({"kind": "skill", "value": 55, "difficulty": "常规"})
    finally:
        kp.search_knowledge = original
    expect(calls["n"] == 0, calls)
    expect(pending["narration"] == "", pending["narration"])
    expect(all(item.get("event") != "narration" for item in pending["events"]), pending["events"])
    expect("refs" not in str(pending["events"]), pending["events"])


def test_skill_success_cites_without_changing_level() -> None:
    done = run_turn({"kind": "skill", "value": 55, "difficulty": "常规", "roll": 40})
    expect(done["resolution"]["level"] == "常规成功", done["resolution"])
    expect(done["resolution"]["roll"] == 40, done["resolution"])
    expect(done["resolution"].get("damage") is None, done["resolution"])
    data = narration_event(done["events"])
    refs = data.get("refs") or []
    expect(1 <= len(refs) <= 2, refs)
    expect(all(len(str(item.get("excerpt") or "")) <= 80 for item in refs), refs)
    expect(any("05-game-system" in str(item.get("path")) for item in refs), refs)
    expect("骰子落定，这一下是常规成功。" in done["narration"], done["narration"])
    expect("参考" in done["narration"], done["narration"])
    expect(done["narration"].count("参考") <= 2, done["narration"])
    print("--- skill narration ---")
    print(done["narration"])
    print("--- refs ---")
    print(refs)


def test_missing_library_still_narrates() -> None:
    def missing(query: str, **kwargs):
        return search_knowledge(
            query,
            limit=kwargs.get("limit", 3),
            source=kwargs.get("source", "keeper"),
            root=Path("Z:/coc-rulebook-missing"),
        )

    original = kp.search_knowledge
    kp.search_knowledge = missing
    try:
        done = run_turn({"kind": "skill", "value": 55, "difficulty": "常规", "roll": 40})
    finally:
        kp.search_knowledge = original
    expect(done["narration"] == "骰子落定，这一下是常规成功。", done["narration"])
    expect(done["resolution"]["level"] == "常规成功", done["resolution"])
    data = narration_event(done["events"])
    expect(not data.get("refs"), data)


def test_search_error_still_narrates() -> None:
    def broken(*_args, **_kwargs):
        raise OSError("规则库不可读")

    original = kp.search_knowledge
    kp.search_knowledge = broken
    try:
        done = run_turn({"kind": "skill", "value": 55, "roll": 40})
    finally:
        kp.search_knowledge = original
    expect(done["narration"] == "骰子落定，这一下是常规成功。", done["narration"])


def test_messages_keep_resolution_and_excerpts() -> None:
    refs = [{"heading": "5.2 技能检定", "excerpt": "常规成功是指小于等于技能值。"}]
    messages = narration_messages(
        {"level": "常规成功", "roll": 40, "success": True},
        {"kind": "skill", "_refs": refs},
    )
    system = messages[0]["content"]
    user = messages[1]["content"]
    expect("不要改结算里的数字" in system, system)
    expect("常规成功" in user and "40" in user, user)
    expect("5.2 技能检定" in user, user)


def main() -> None:
    test_pending_does_not_search()
    test_skill_success_cites_without_changing_level()
    test_missing_library_still_narrates()
    test_search_error_still_narrates()
    test_messages_keep_resolution_and_excerpts()
    print("kp knowledge ok")


if __name__ == "__main__":
    main()
