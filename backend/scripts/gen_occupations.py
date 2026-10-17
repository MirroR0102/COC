"""从调查员手册职业章抽出职业表，并写入 app/rules/occupations_data.py。

只在本机有资料/ 时运行。生成结果进仓库，运行时不再读规则正文。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from app.rules.skills import canon_name, canon_specialty  # noqa: E402

OUT = BASE / "app" / "rules" / "occupations_data.py"
SOURCE = ROOT / "资料" / "rulebook-kb" / "investigator" / "04-occupations.md"

_STAT = {
    "教育": "EDU",
    "敏捷": "DEX",
    "力量": "STR",
    "外貌": "APP",
    "意志": "POW",
    "体质": "CON",
    "智力": "INT",
    "体型": "SIZ",
}
_NUM = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6}
_GROUP_WORD = {
    "艺术与手艺": "艺术与手艺",
    "艺术/工艺": "艺术与手艺",
    "艺术": "艺术与手艺",
    "工艺": "艺术与手艺",
    "格斗": "格斗",
    "射击": "射击",
    "科学": "科学",
    "生存": "生存",
    "驾驶": "驾驶",
    "外语": "语言（其他）",
    "其他语言": "语言（其他）",
    "语言": "语言（其他）",
}

KEEPER = (
    {
        "id": "keeper/古文物学家",
        "name": "古文物学家",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (30, 70),
        "slots": ("估价", "艺术与手艺", "历史", "图书馆使用", "语言（其他）", "social*1", "侦查", "free*1"),
    },
    {
        "id": "keeper/艺术家",
        "name": "艺术家",
        "source": "keeper",
        "formula": "EDU*2+DEX|POW*2",
        "credit": (9, 50),
        "slots": ("艺术与手艺", "one:历史|博物学", "social*1", "语言（其他）", "心理学", "侦查", "free*2"),
    },
    {
        "id": "keeper/运动员",
        "name": "运动员",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (9, 70),
        "slots": ("攀爬", "跳跃", "格斗~斗殴", "骑术", "social*1", "游泳", "投掷", "free*1"),
    },
    {
        "id": "keeper/作家",
        "name": "作家",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (9, 30),
        "slots": ("艺术与手艺~写作", "历史", "图书馆使用", "one:博物学|神秘学", "语言（其他）", "语言（母语）", "心理学", "free*1"),
    },
    {
        "id": "keeper/神职人员",
        "name": "神职人员",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (9, 60),
        "slots": ("会计", "历史", "图书馆使用", "聆听", "语言（其他）", "social*1", "心理学", "free*1"),
    },
    {
        "id": "keeper/罪犯",
        "name": "罪犯",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (5, 65),
        "slots": ("social*1", "心理学", "侦查", "潜行", "pick4:估价|乔装|格斗|射击|锁匠|机械维修|妙手"),
    },
    {
        "id": "keeper/业余艺术爱好者",
        "name": "业余艺术爱好者",
        "source": "keeper",
        "formula": "EDU*2+APP*2",
        "credit": (50, 99),
        "slots": ("艺术与手艺", "射击", "语言（其他）", "骑术", "social*1", "free*3"),
    },
    {
        "id": "keeper/医生",
        "name": "医生",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (30, 80),
        "slots": ("急救", "语言（其他）~拉丁文", "医学", "心理学", "科学~生物学", "科学~药学", "free*2"),
    },
    {
        "id": "keeper/流浪者",
        "name": "流浪者",
        "source": "keeper",
        "formula": "EDU*2+APP|DEX|STR*2",
        "credit": (0, 5),
        "slots": ("攀爬", "跳跃", "聆听", "导航", "social*1", "潜行", "free*2"),
    },
    {
        "id": "keeper/工程师",
        "name": "工程师",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (30, 60),
        "slots": ("艺术与手艺~技术制图", "电气维修", "图书馆使用", "机械维修", "操作重型机械", "科学~工程学", "科学~物理", "free*1"),
    },
    {
        "id": "keeper/艺人",
        "name": "艺人",
        "source": "keeper",
        "formula": "EDU*2+APP*2",
        "credit": (9, 70),
        "slots": ("艺术与手艺~表演", "乔装", "social*2", "聆听", "心理学", "free*2"),
    },
    {
        "id": "keeper/农民",
        "name": "农民",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (9, 30),
        "slots": ("艺术与手艺~耕作", "one:汽车驾驶|驾驶~马车", "social*1", "机械维修", "博物学", "操作重型机械", "追踪", "free*1"),
    },
    {
        "id": "keeper/黑客",
        "name": "黑客",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (10, 70),
        "slots": ("计算机使用", "电气维修", "电子学", "图书馆使用", "侦查", "social*1", "free*2"),
    },
    {
        "id": "keeper/记者",
        "name": "记者",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (9, 30),
        "slots": ("艺术与手艺~摄影", "历史", "图书馆使用", "语言（其他）", "social*1", "心理学", "free*2"),
    },
    {
        "id": "keeper/律师",
        "name": "律师",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (30, 80),
        "slots": ("会计", "法律", "图书馆使用", "social*2", "心理学", "free*2"),
    },
    {
        "id": "keeper/图书馆管理员",
        "name": "图书馆管理员",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (9, 35),
        "slots": ("会计", "图书馆使用", "语言（其他）", "语言（母语）", "free*4"),
    },
    {
        "id": "keeper/军官",
        "name": "军官",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (20, 70),
        "slots": ("会计", "射击", "导航", "social*2", "心理学", "生存", "free*1"),
    },
    {
        "id": "keeper/传教士",
        "name": "传教士",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (0, 30),
        "slots": ("艺术与手艺", "机械维修", "医学", "博物学", "social*1", "free*2"),
    },
    {
        "id": "keeper/音乐家",
        "name": "音乐家",
        "source": "keeper",
        "formula": "EDU*2+DEX|POW*2",
        "credit": (9, 30),
        "slots": ("艺术与手艺~乐器", "social*1", "聆听", "心理学", "free*4"),
    },
    {
        "id": "keeper/超心理学家",
        "name": "超心理学家",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (9, 30),
        "slots": ("人类学", "艺术与手艺~摄影", "历史", "图书馆使用", "神秘学", "语言（其他）", "心理学", "free*1"),
    },
    {
        "id": "keeper/飞行员",
        "name": "飞行员",
        "source": "keeper",
        "formula": "EDU*2+DEX*2",
        "credit": (20, 70),
        "slots": ("电气维修", "机械维修", "导航", "操作重型机械", "驾驶~飞行器", "科学~天文学", "free*2"),
    },
    {
        "id": "keeper/警探",
        "name": "警探",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (20, 50),
        "slots": ("one:艺术与手艺~表演|乔装", "射击", "法律", "聆听", "social*1", "心理学", "侦查", "free*1"),
    },
    {
        "id": "keeper/警察",
        "name": "警察",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (9, 30),
        "slots": ("格斗~斗殴", "射击", "急救", "social*1", "法律", "心理学", "侦查", "one:汽车驾驶|骑术"),
    },
    {
        "id": "keeper/私家侦探",
        "name": "私家侦探",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (9, 30),
        "slots": ("艺术与手艺~摄影", "乔装", "法律", "图书馆使用", "social*1", "心理学", "侦查", "free*1"),
    },
    {
        "id": "keeper/教授",
        "name": "教授",
        "source": "keeper",
        "formula": "EDU*4",
        "credit": (20, 70),
        "slots": ("图书馆使用", "语言（其他）", "语言（母语）", "心理学", "free*4"),
    },
    {
        "id": "keeper/士兵",
        "name": "士兵",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (9, 30),
        "slots": ("one:攀爬|游泳", "闪避", "格斗", "射击", "潜行", "生存", "pick2:急救|机械维修|语言（其他）"),
    },
    {
        "id": "keeper/部落成员",
        "name": "部落成员",
        "source": "keeper",
        "formula": "EDU*2+DEX|STR*2",
        "credit": (0, 15),
        "slots": ("攀爬", "one:格斗|投掷", "博物学", "聆听", "神秘学", "侦查", "游泳", "生存"),
    },
    {
        "id": "keeper/狂热者",
        "name": "狂热者",
        "source": "keeper",
        "formula": "EDU*2+APP|POW*2",
        "credit": (0, 30),
        "slots": ("历史", "social*2", "心理学", "潜行", "free*3"),
    },
)


def main() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    occupations, problems = parse_handbook(text)
    payload = list(KEEPER) + occupations
    OUT.write_text(render(payload), encoding="utf-8")
    report = BASE / "scripts" / "_occ_report.txt"
    lines = [f"{item['id']}\t{item['formula']}\t{item['credit'][0]}-{item['credit'][1]}\t{' '.join(item['slots'])}" for item in occupations]
    lines.append("---")
    lines.extend(problems)
    report.write_text("\n".join(lines), encoding="utf-8")
    print(f"occupations {len(payload)} problems {len(problems)}")


def parse_handbook(text: str) -> tuple[list[dict], list[str]]:
    lines = []
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("=") or stripped.startswith("克苏鲁"):
            continue
        if stripped.startswith("第四章") or re.fullmatch(r"\d+", stripped):
            continue
        if stripped in {"技能", "职业"}:
            continue
        lines.append(stripped)
    found: list[dict] = []
    problems: list[str] = []
    seen: dict[str, int] = {}
    for index, line in enumerate(lines):
        if not line.startswith("本职技能点数："):
            continue
        window = lines[index : index + 8]
        credit_line = next((item for item in window if item.startswith("信用范围：")), "")
        credit_match = re.search(r"(\d+)\s*-\s*(\d+)", credit_line)
        if not credit_match:
            problems.append(f"无信用范围\t{line}")
            continue
        skill_text = skill_paragraph(lines, index)
        try:
            formula = parse_formula(line.split("：", 1)[1])
            slots = parse_skill_line(skill_text)
        except ValueError as exc:
            problems.append(f"{exc}\t{line}\t{skill_text}")
            continue
        name = title_before(lines, index)
        seen[name] = seen.get(name, 0) + 1
        suffix = "" if seen[name] == 1 else f"#{seen[name]}"
        found.append(
            {
                "id": f"investigator/{name}{suffix}",
                "name": name,
                "source": "investigator",
                "formula": formula,
                "credit": (int(credit_match.group(1)), int(credit_match.group(2))),
                "slots": tuple(slots),
            }
        )
    return found, problems


def title_before(lines: list[str], index: int) -> str:
    cursor = index - 1
    while cursor >= 0:
        line = lines[cursor]
        if line.startswith(("本职", "信用", "推荐")):
            cursor -= 1
            continue
        if line.startswith("※") or (len(line) <= 32 and "。" not in line and "，" not in line and not line.startswith("本")):
            return line.lstrip("※").strip()
        cursor -= 1
    return "未命名"


def skill_paragraph(lines: list[str], index: int) -> str:
    chunks: list[str] = []
    started = False
    for line in lines[index : index + 12]:
        if line.startswith("本职技能："):
            started = True
            chunks.append(line.split("：", 1)[1])
            continue
        if not started:
            continue
        if line.startswith(("本职", "信用", "推荐", "※")) or (len(line) <= 32 and "。" not in line and "，" not in line):
            break
        chunks.append(line)
        if "。" in line:
            break
    return "".join(chunks)


def parse_formula(text: str) -> str:
    cleaned = re.sub(r"（译注.*?）", "", text)
    cleaned = cleaned.replace(" ", "").replace("＋", "+").replace("×", "*").replace("ｘ", "*").replace("Ｘ", "*")
    terms = []
    for part in cleaned.split("+"):
        part = part.strip("。")
        matched = re.fullmatch(r"([^\*]+)\*(\d+)", part)
        if matched:
            names, mult = matched.group(1), int(matched.group(2))
        else:
            names, mult = part, 2
        stats = []
        for name in names.split("或"):
            if name not in _STAT:
                raise ValueError(f"公式无法识别：{text}")
            stats.append(_STAT[name])
        terms.append(f"{stats[0]}*{mult}" if len(stats) == 1 else f"{'|'.join(stats)}*{mult}")
    return "+".join(terms)


def parse_skill_line(text: str) -> list[str]:
    body = _mask_choice_pauses(text.strip().strip("。"))
    slots: list[str] = []
    for clause in split_top(body):
        slots.extend(parse_clause(clause.replace("\ue000", "、")))
    if not slots:
        raise ValueError("没有本职技能")
    return slots


def _mask_choice_pauses(text: str) -> str:
    """任意 / 下面 短语内部的顿号不是技能分隔。"""
    chars: list[str] = []
    depth = 0
    index = 0
    masking = False
    while index < len(text):
        char = text[index]
        if char == "（":
            depth += 1
        elif char == "）":
            depth = max(0, depth - 1)
        if depth == 0 and text.startswith(("任意", "自选", "下面", "下列"), index):
            masking = True
        if masking and char in "，。；":
            masking = False
        if masking and char == "、":
            chars.append("\ue000")
        else:
            chars.append(char)
        index += 1
    return "".join(chars)


def parse_clause(text: str) -> list[str]:
    clause = text.strip().strip("。；")
    clause = clause.replace(" ", "").replace("\u3000", "")
    if not clause:
        return []
    if "社交技能" in clause:
        return [f"social*{number_in(clause)}"]
    if clause.startswith(("下面", "下列")) or ("任选" in clause and "：" in clause):
        count = number_in(clause)
        inner = clause.split("：", 1)[-1]
        options = [slot_token(part) for part in re.split(r"[、，]", inner) if part.strip()]
        return [f"pick{count}:" + "|".join(options)]
    if any(mark in clause for mark in ("任意其他", "其他个人", "其他学术", "其他技能", "时代特长", "个人特长", "专业书籍", "学习的专业")) or clause.startswith("自选") or clause.startswith("任意"):
        if "社交" not in clause:
            return [f"free*{number_in(clause)}"]
    alternatives = split_or(clause)
    if len(alternatives) > 1:
        options: list[str] = []
        for part in alternatives:
            for item in parse_clause(part):
                if item.startswith("one:"):
                    options.extend(item[4:].split("|"))
                else:
                    options.append(item)
        if len(options) >= 2 and all(not item.startswith(("free", "social", "pick")) for item in options):
            return ["one:" + "|".join(options)]
    return [part for part in slot_token(clause).split(" ") if part]


def slot_token(text: str) -> str:
    clause = text.strip().strip("。")
    alternate = re.fullmatch(r"(.+?)（或(.+)）", clause)
    if alternate:
        left = slot_token(alternate.group(1))
        right_raw = alternate.group(2)
        right = _VEHICLE.get(right_raw, slot_token(right_raw))
        return f"one:{left}|{right}"
    paired = re.fullmatch(r"语言（母语或外语）", clause)
    if paired:
        return "one:语言（母语）|语言（其他）"
    grouped = re.fullmatch(r"(艺术/?工艺|艺术与手艺|艺术|工艺|格斗|射击|科学|生存|驾驶|外语|其他语言|语言)（(.+)）", clause)
    if grouped:
        group = _GROUP_WORD[grouped.group(1)]
        inner = grouped.group(2).strip()
        if inner in {"任一", "任意", "任选", "各种各样"} or inner.startswith(("任二", "任意两", "任两")):
            return group if "任二" not in inner and not inner.startswith(("任意两", "任两")) else f"{group}*2"
        if "和任意" in inner:
            fixed, rest = inner.split("和任意", 1)
            return f"{group}~{clean_spec(group, fixed)} {group}*{number_in(rest)}"
        if inner.startswith(("任一", "任意", "任选", "如")) or "类似" in inner:
            return group
        pieces = [part for part in re.split(r"[、，]", inner) if part.strip()]
        if len(pieces) > 1:
            return " ".join(f"{group}~{clean_spec(group, part)}" for part in pieces)
        if "或" in inner:
            options = [f"{group}~{clean_spec(group, part)}" if part not in {"任一", "任意"} else group for part in inner.split("或")]
            return "one:" + "|".join(options)
        return f"{group}~{clean_spec(group, inner)}"
    if clause in {"母语", "语言（母语）"}:
        return "语言（母语）"
    if clause in {"外语", "其他语言"}:
        return "语言（其他）"
    name = canon_name(clause)
    if name in {"格斗", "射击", "艺术与手艺", "科学", "语言（其他）", "生存", "驾驶"}:
        return name
    return name


def clean_spec(group: str, text: str) -> str:
    text = text.strip().strip("：").strip("。")
    if text.startswith("如"):
        text = text[1:]
    text = text.split("：")[-1]
    text = text.removesuffix("等")
    aliases = {"天文": "天文学", "地理": "地质学", "生物": "生物学"}
    text = aliases.get(text, text)
    return canon_specialty(group, text)


def number_in(text: str) -> int:
    for word, count in _NUM.items():
        if word in text:
            return count
    matched = re.search(r"(\d+)", text)
    return int(matched.group(1)) if matched else 1


_VEHICLE = {"运货马车": "驾驶~马车", "畜车": "驾驶~马车", "马车": "驾驶~马车"}


def split_or(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char == "（":
            depth += 1
        elif char == "）":
            depth = max(0, depth - 1)
        if depth == 0 and text.startswith("或", index):
            parts.append("".join(buf).strip())
            buf = []
            index += 1
            continue
        buf.append(char)
        index += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return [part for part in parts if part]


def split_top(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for char in text:
        if char == "（":
            depth += 1
        elif char == "）":
            depth = max(0, depth - 1)
        if char in "，,、" and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(char)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return [part for part in parts if part]


def render(rows: list[dict]) -> str:
    body = ",\n".join(_row(row) for row in rows)
    return (
        '"""职业表。由 scripts/gen_occupations.py 根据规则切块生成，运行时不读资料/。\n\n'
        "keeper 样本来自守秘人规则书第三章的范例职业。\n"
        "investigator 条目来自调查员手册第四章。\n"
        '"""\n'
        f"OCCUPATIONS = (\n{body}\n)\n"
    )


def _row(row: dict) -> str:
    slots = ", ".join(repr(item) for item in row["slots"])
    return (
        "    {\n"
        f"        \"id\": {row['id']!r},\n"
        f"        \"name\": {row['name']!r},\n"
        f"        \"source\": {row['source']!r},\n"
        f"        \"formula\": {row['formula']!r},\n"
        f"        \"credit\": {row['credit']!r},\n"
        f"        \"slots\": ({slots}),\n"
        "    }"
    )


if __name__ == "__main__":
    main()
