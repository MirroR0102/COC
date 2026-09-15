"""LangGraph 共享状态定义。"""
from typing import Annotated, Any, TypedDict
import operator


class GameState(TypedDict, total=False):
    session_id: str
    scenario_id: str | None                   # 本局绑定的剧本（RAG 检索按它过滤）
    character: dict[str, Any]                 # 角色卡（技能值来源）
    history: Annotated[list[dict[str, str]], operator.add]  # {"role","content"}
    action: str                               # 玩家本轮行动
    needs_roll: bool                          # 路由节点判定结果
    roll: dict[str, Any] | None               # 规则引擎产出的检定结果
    pending_roll: dict[str, Any] | None       # 等待玩家点击掷骰 {skill, target, action}
    commit_roll: bool                         # 玩家已确认掷骰，走 roll → narrate
    kp_reply: str                             # KP 本轮旁白
    phase: str                                # narrate | roll | combat | await_roll | end
    # ── 战斗 / 理智 / 状态（v0.3 新增）──
    route: str                                # combat | roll | await_roll | narrate
    combat: dict[str, Any] | None             # 战斗状态 {active, round, enemies[], status}
    combat_event: dict[str, Any] | None       # 本轮战斗结算结果（前端战斗卡）
    combat_brief: str                         # 给 KP 的战斗简报（敌我状态）
    status: dict[str, Any] | None             # {dying, unconscious, dead, escaped}
    daily_san_loss: int                       # 本日累计 SAN 损失（不定性疯狂阈值用）
    san_event: dict[str, Any] | None          # 本轮理智事件结果
    markers: list[dict[str, Any]]             # KP 输出里的系统标记（[[SAN:..]] 等）
    sys_notes: list[str]                      # 历史系统结算注记（检定/战斗/理智，供 KP 参考）
    action_blocked_by_insanity: bool          # 临时疯狂压制了本轮复杂行动
