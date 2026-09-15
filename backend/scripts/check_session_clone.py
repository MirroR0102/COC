"""开局角色绑定：character_id 克隆 + session 副本不进建卡库列表。"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from app.db import crud  # noqa: E402
from app.db.session import get_session  # noqa: E402

FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} - {name}{(' | ' + detail) if detail and not cond else ''}")
    if not cond:
        FAILED.append(name)


db = get_session()
try:
    user = crud.ensure_demo_user(db)
    template = crud.create_character(
        db,
        user.id,
        {
            "name": f"模板员-{uuid.uuid4().hex[:6]}",
            "occupation": "记者",
            "age": 28,
            "attrs": {"力量": 50, "体质": 60, "体型": 50, "敏捷": 70, "外貌": 55, "智力": 70, "意志": 60, "教育": 70, "幸运": 50},
            "skills": {"侦查": 50},
            "hp": 8,
            "hp_max": 11,
            "san": 40,
            "san_max": 60,
            "mp": 5,
            "mp_max": 12,
            "origin": "manual",
        },
    )
    check("建卡库角色 origin=manual", template.origin == "manual")

    before = {c.id for c in crud.list_characters(db, user.id)}
    check("模板出现在建卡库列表", template.id in before)

    sid = str(uuid.uuid4())
    gs = crud.create_session(
        db,
        user_id=user.id,
        session_id=sid,
        title="克隆测试",
        character_id=template.id,
    )
    check("会话绑定了角色", gs.character_id is not None and gs.character_id != template.id)

    clone = crud.get_character(db, gs.character_id)
    check("局内副本存在", clone is not None)
    assert clone is not None
    check("局内副本 origin=session", clone.origin == "session")
    check("局内副本满血开局", clone.hp == clone.hp_max == 11)
    check("局内副本满理智开局", clone.san == clone.san_max == 60)
    check("局内副本满魔法开局", clone.mp == clone.mp_max == 12)
    check("模板数值未被改动", template.hp == 8 and template.san == 40)

    after = {c.id for c in crud.list_characters(db, user.id)}
    check("建卡库仍只有模板、不含副本", template.id in after and clone.id not in after)

    all_ids = {c.id for c in crud.list_characters(db, user.id, include_session=True)}
    check("include_session 能看到副本", clone.id in all_ids)

    # 删存档应顺带清掉局内副本
    clone_id = clone.id
    crud.delete_session(db, sid)
    check("删存档后副本消失", crud.get_character(db, clone_id) is None)
    check("删存档后模板仍在", crud.get_character(db, template.id) is not None)

    # 清理
    crud.delete_character(db, template.id)
finally:
    db.close()

if FAILED:
    print(f"\n失败 {len(FAILED)} 项：{', '.join(FAILED)}")
    sys.exit(1)
print("\n全部通过 ✔")
