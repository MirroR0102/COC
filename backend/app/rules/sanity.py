"""COC7 理智（SAN）系统（v1）：检定、损失、疯狂触发与恢复。

已核对口径（与规则书 / 官方授权实现一致）：
- 理智检定：D100 ≤ 当前 SAN 为成功；损失规格写作「成功/失败」，如 "1/1D4"、"0/1D2"；
- 单次损失 ≥ 5：立即做智力（INT）检定——**成功者「理解了所见之物」→ 临时疯狂**
  （1D10 轮/分钟），失败则心智拒绝理解、暂不陷入疯狂；
- 一个游戏日内累计损失 ≥ ⌊当前 SAN ÷ 5⌋：陷入**不定性疯狂**
  （日阈值口径与官方授权实现一致：Math.floor(san/5)）；
- 恢复（v1 简化）：不定性疯狂疗程结束时 +1D10 SAN（可对照规则书治疗章节细化）。

本模块不做任何 IO —— 数值由这里算，叙事交给 LLM，状态落库交给调用方。
"""
from __future__ import annotations

import random
from typing import Any

from app.rules.dice import roll_expr, skill_check

BOUT_THRESHOLD = 5  # 单次 SAN 损失触发临时疯狂的阈值

# COC7 临时疯狂发作表现（简化表；官方 PDF 到位后可换成完整 1D10 表）
BOUT_SYMPTOMS: list[str] = [
    "歇斯底里地大笑或哭泣，无法正常交谈",
    "狂奔逃窜，不顾周围环境与危险",
    "瘫坐在地，目光呆滞，对外界几乎无反应",
    "语无伦次地喃喃自语，反复念叨刚才所见",
    "攻击最近的活物或物件（敌我不分）",
    "失去短期记忆，不记得刚才发生了什么",
    "产生强烈幻觉，把普通事物看成恐怖存在",
    "身体僵直发抖，说不出完整的句子",
]


def pick_bout_symptom() -> str:
    """随机抽一条临时疯狂表现。"""
    return random.choice(BOUT_SYMPTOMS)



def split_loss_spec(spec: str) -> tuple[str, str]:
    """拆分「成功/失败」损失规格；只写一个表达式时两者相同。"""
    text = str(spec or "").strip()
    if not text:
        raise ValueError("损失规格为空")
    if "/" in text:
        success_part, failure_part = text.split("/", 1)
        return success_part.strip(), failure_part.strip()
    return text, text


def sanity_check(
    current_san: int,
    spec: str,
    bonus_dice: int = 0,
    penalty_dice: int = 0,
    *,
    forced_roll: int | None = None,
) -> dict[str, Any]:
    """一次理智检定：返回骰点、成败、损失与新的 SAN。"""
    current_san = int(current_san)
    success_expr, failure_expr = split_loss_spec(spec)
    check = skill_check(
        current_san,
        bonus_dice=bonus_dice,
        penalty_dice=penalty_dice,
        forced_roll=forced_roll,
    )
    expr = success_expr if check["success"] else failure_expr
    loss = max(0, roll_expr(expr))
    return {
        "roll": check["roll"],
        "target": current_san,
        "success": check["success"],
        "degree": check["degree"],
        "spec": spec,
        "loss_expr": expr,
        "loss": loss,
        "san_before": current_san,
        "san_after": max(0, current_san - loss),
        "bout_trigger": loss >= BOUT_THRESHOLD,
    }


def int_bout_check(int_value: int) -> dict[str, Any]:
    """临时疯狂判定：智力检定成功 = 理解所见 → 1D10 轮疯狂。"""
    check = skill_check(int_value)
    rounds = random.randint(1, 10) if check["success"] else 0
    return {
        "roll": check["roll"],
        "target": int(int_value),
        "success": check["success"],
        "rounds": rounds,
    }


def daily_limit(san: int) -> int:
    """不定性疯狂的日阈值：⌊当前 SAN ÷ 5⌋（至少 1）。"""
    return max(1, int(san) // 5)


def evaluate_sanity_event(
    current_san: int,
    spec: str,
    int_value: int,
    daily_loss_so_far: int = 0,
    *,
    forced_roll: int | None = None,
) -> dict[str, Any]:
    """一次完整的理智事件：检定 → 损失 → 临时疯狂（INT）→ 不定性疯狂（日阈值）。

    返回结构化结果 + 人话日志（logs），调用方负责落库/下发。
    forced_roll：玩家点击后的理智检定出目；智力检定仍由引擎自动。
    """
    result = sanity_check(current_san, spec, forced_roll=forced_roll)
    logs = [
        "理智检定：D100={roll} / {target} → {degree}；损失 {loss}（{expr}）→ SAN {before} → {after}".format(
            roll=result["roll"],
            target=current_san,
            degree=result["degree"],
            loss=result["loss"],
            expr=result["loss_expr"],
            before=current_san,
            after=result["san_after"],
        )
    ]

    if result["bout_trigger"]:
        bout = int_bout_check(int_value)
        result["bout"] = bout
        if bout["success"]:
            symptom = pick_bout_symptom()
            bout["symptom"] = symptom
            logs.append(
                f"单次损失 ≥5，智力检定：D100={bout['roll']} ≤ {int_value} —— "
                f"你理解了所见之物，陷入临时疯狂（{bout['rounds']} 轮）：{symptom}"
            )
        else:
            logs.append(
                f"单次损失 ≥5，智力检定：D100={bout['roll']} > {int_value} —— "
                "心智拒绝理解这一切，暂未陷入疯狂（记忆仍潜伏在深处）"
            )

    total_daily = int(daily_loss_so_far) + result["loss"]
    limit = daily_limit(current_san)
    result["daily"] = {
        "limit": limit,
        "before": int(daily_loss_so_far),
        "after": total_daily,
        "indefinite": total_daily >= limit,
    }
    if result["daily"]["indefinite"]:
        logs.append(
            f"本日累计损失 {total_daily} ≥ 阈值 {limit}（当前 SAN 的 1/5）—— 陷入不定性疯狂"
        )

    result["logs"] = logs
    return result


def recover_from_indefinite(current_san: int) -> dict[str, Any]:
    """不定性疯狂疗程结束的恢复（v1：+1D10 SAN，上限 99）。"""
    gain = random.randint(1, 10)
    return {
        "gain": gain,
        "san_before": int(current_san),
        "san_after": min(99, int(current_san) + gain),
    }
