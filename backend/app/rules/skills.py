"""技能底值与名称。

对照 keeper/04 技能表。建卡时点数加在底值上，合计不超过 99。
母语底值是教育，闪避底值是敏捷的一半（向下取整）。信用评级从 0 起算。
创建时不能把点数投入克苏鲁神话。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.rules.dice import fifth_value, half_value

SKILL_CAP = 99
MYTHOS = "克苏鲁神话"
CREDIT = "信用评级"
OWN_LANGUAGE = "语言（母语）"
DODGE = "闪避"
SOCIAL = ("取悦", "话术", "恐吓", "说服")

# 见技能表「各种各样」的类属。未写专攻就不能加点。
GROUPS = ("格斗", "射击", "艺术与手艺", "科学", "语言（其他）", "生存", "驾驶")

_PLAIN: dict[str, int] = {
    "会计": 5,
    "动物驯养": 5,
    "人类学": 1,
    "估价": 5,
    "考古学": 1,
    "炮术": 1,
    "取悦": 15,
    "攀爬": 20,
    "计算机使用": 5,
    "信用评级": 0,
    "克苏鲁神话": 0,
    "爆破": 1,
    "乔装": 5,
    "潜水": 1,
    "汽车驾驶": 20,
    "电气维修": 10,
    "电子学": 1,
    "话术": 5,
    "急救": 30,
    "历史": 5,
    "催眠": 1,
    "恐吓": 15,
    "跳跃": 20,
    "法律": 5,
    "图书馆使用": 20,
    "聆听": 20,
    "锁匠": 1,
    "学识": 1,
    "机械维修": 10,
    "医学": 1,
    "博物学": 10,
    "导航": 10,
    "神秘学": 5,
    "操作重型机械": 1,
    "说服": 10,
    "精神分析": 1,
    "心理学": 10,
    "读唇": 1,
    "骑术": 5,
    "妙手": 10,
    "侦查": 25,
    "潜行": 20,
    "游泳": 20,
    "投掷": 20,
    "追踪": 10,
}

_FIGHT: dict[str, int] = {
    "斧": 15,
    "斗殴": 25,
    "链锯": 10,
    "连枷": 10,
    "绞索": 15,
    "矛": 20,
    "剑": 20,
    "鞭": 5,
}
_SHOOT: dict[str, int] = {
    "弓": 15,
    "火焰喷射器": 10,
    "手枪": 20,
    "重武器": 10,
    "机枪": 10,
    "步枪": 25,
    "步霰": 25,
    "霰弹枪": 25,
    "冲锋枪": 15,
}
_SCIENCE: dict[str, int] = {
    "天文学": 1,
    "生物学": 1,
    "植物学": 1,
    "化学": 1,
    "密码学": 1,
    "工程学": 1,
    "司法科学": 1,
    "法庭科学": 1,
    "地质学": 1,
    "数学": 10,
    "气象学": 1,
    "药学": 1,
    "物理": 1,
    "动物学": 1,
}
_ART = 5
_LANG = 1
_SURVIVAL = 10
_DRIVE = 1
_GROUP_DEFAULT = {
    "格斗": 1,
    "射击": 1,
    "艺术与手艺": _ART,
    "科学": 1,
    "语言（其他）": _LANG,
    "生存": _SURVIVAL,
    "驾驶": _DRIVE,
}
_GROUP_TABLE = {
    "格斗": _FIGHT,
    "射击": _SHOOT,
    "科学": _SCIENCE,
}

_NAME_ALIAS = {
    "会计学": "会计",
    "考古": "考古学",
    "图书馆": "图书馆使用",
    "心理": "心理学",
    "心理分析": "精神分析",
    "自然": "博物学",
    "博物学": "博物学",
    "魅惑": "取悦",
    "母语": OWN_LANGUAGE,
    "语言（母语）": OWN_LANGUAGE,
    "外语": "语言（其他）",
    "其他语言": "语言（其他）",
    "汽车": "汽车驾驶",
    "骑乘": "骑术",
    "计算机": "计算机使用",
    "艺术与手艺": "艺术与手艺",
    "艺术/工艺": "艺术与手艺",
    "艺术": "艺术与手艺",
    "工艺": "艺术与手艺",
    "手艺": "艺术与手艺",
    "格斗": "格斗",
    "射击": "射击",
    "科学": "科学",
    "生存": "生存",
    "驾驶": "驾驶",
    "语言": "语言（其他）",
    "电工": "电气维修",
}

_SPEC_ALIAS = {
    ("格斗", "拳击"): "斗殴",
    ("艺术与手艺", "文学"): "写作",
    ("艺术与手艺", "设计图纸"): "技术制图",
    ("艺术与手艺", "农事"): "耕作",
    ("艺术与手艺", "表演类"): "表演",
    ("科学", "法庭科学"): "司法科学",
    ("射击", "步霰"): "步枪",
}


@dataclass(frozen=True)
class SkillRef:
    name: str
    specialty: str | None = None

    @property
    def label(self) -> str:
        if self.specialty:
            return f"{self.name}（{self.specialty}）"
        return self.name


def canon_name(text: str) -> str:
    cleaned = _clean(text)
    return _NAME_ALIAS.get(cleaned, cleaned)


def canon_specialty(group: str, specialty: str) -> str:
    specialty = specialty.strip().strip("。")
    return _SPEC_ALIAS.get((group, specialty), specialty)


def parse_skill_ref(text: str) -> SkillRef:
    """把玩家写的技能名收成表内名称。类属技能必须带专攻。"""
    raw = _clean(text)
    if not raw:
        raise ValueError("技能名不能为空")
    paired = re.fullmatch(r"(语言（其他）|外语|其他语言)（(.+)）", raw)
    if paired:
        return SkillRef("语言（其他）", canon_specialty("语言（其他）", paired.group(2)))
    if raw in {"母语", "语言（母语）"}:
        return SkillRef(OWN_LANGUAGE, None)
    grouped = re.fullmatch(r"(.+?)（(.+)）", raw)
    if grouped:
        group = canon_name(grouped.group(1))
        inner = grouped.group(2)
        if group == "语言（其他）" and inner in {"母语", "外语"}:
            raise ValueError("母语或外语必须写成具体的一项")
        if group in GROUPS:
            if inner in {"任一", "任意", "任选", "各种各样"}:
                raise ValueError(f"{group}必须写明专攻")
            return SkillRef(group, canon_specialty(group, inner))
    name = canon_name(raw)
    redirected = _redirect_short(name)
    if redirected is not None:
        return redirected
    if name in GROUPS:
        raise ValueError(f"{name}必须写明专攻")
    if name not in _PLAIN and name not in {OWN_LANGUAGE, DODGE, CREDIT, MYTHOS}:
        raise ValueError(f"不认识的技能：{text}")
    return SkillRef(name, None)


def base_value(skill: SkillRef, stats: dict) -> int:
    if skill.name == OWN_LANGUAGE:
        return _stat(stats, "EDU")
    if skill.name == DODGE:
        return half_value(_stat(stats, "DEX"))
    if skill.name == MYTHOS:
        return 0
    if skill.name == CREDIT:
        return 0
    if skill.name in GROUPS:
        if not skill.specialty:
            raise ValueError(f"{skill.name}必须写明专攻")
        table = _GROUP_TABLE.get(skill.name, {})
        if skill.specialty in table:
            return table[skill.specialty]
        return _GROUP_DEFAULT[skill.name]
    if skill.name not in _PLAIN:
        raise ValueError(f"不认识的技能：{skill.label}")
    return _PLAIN[skill.name]


def sheet_values(total: int) -> dict:
    if isinstance(total, bool) or not isinstance(total, int):
        raise ValueError("技能值须为整数")
    if total < 0 or total > SKILL_CAP:
        raise ValueError(f"技能值须在 0 到 {SKILL_CAP} 之间")
    return {"total": total, "half": half_value(total), "fifth": fifth_value(total)}


def _redirect_short(name: str) -> SkillRef | None:
    """技能表里标了「见格斗 / 见射击 / 见科学 / 见艺术」的专名。"""
    if name in _FIGHT:
        return SkillRef("格斗", name)
    if name in _SHOOT:
        return SkillRef("射击", canon_specialty("射击", name))
    if name in _SCIENCE:
        return SkillRef("科学", canon_specialty("科学", name))
    if name in {"表演", "美术", "伪造", "摄影", "写作", "书法", "厨艺"}:
        return SkillRef("艺术与手艺", name)
    return None


def _stat(stats: dict, key: str) -> int:
    value = stats.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"缺少属性 {key}")
    return value


def _clean(text: str) -> str:
    return (
        text.strip()
        .replace(" ", "")
        .replace("\u3000", "")
        .replace("／", "/")
        .replace("（", "（")
        .replace("(", "（")
        .replace(")", "）")
    )
