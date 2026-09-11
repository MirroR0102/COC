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
    kp_reply: str                             # KP 本轮旁白
    phase: str                                # narrate | roll | combat | end
