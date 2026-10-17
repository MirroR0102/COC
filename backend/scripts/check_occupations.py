"""职业技能点自检。

对照 keeper/03 的 3.3、investigator/04 与 keeper/04。
本职点按职业公式，兴趣点为智力×2。信用评级必须落在职业范围内。
创建时不能投入克苏鲁神话。母语底值是教育，闪避底值是敏捷的一半。
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.occupations import allocate_skills, list_occupations  # noqa: E402

HARVEY = {"STR": 20, "CON": 70, "SIZ": 80, "DEX": 55, "APP": 80, "INT": 85, "POW": 45, "EDU": 84}


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def fails(message_part: str, **kwargs) -> None:
    try:
        allocate_skills(**kwargs)
    except ValueError as exc:
        if message_part not in str(exc):
            raise SystemExit(f"错误信息不含「{message_part}」：{exc}") from exc
        return
    raise SystemExit(f"应当拒绝：{message_part}")


def test_catalog() -> None:
    rows = list_occupations()
    expect(len(rows) >= 100, "职业表应当覆盖手册里的职业")
    accountant = next(row for row in rows if row["id"] == "investigator/会计师")
    expect(accountant["formula"] == "EDU*4", "会计师本职点是教育×4")
    expect(accountant["credit"] == [30, 70], "会计师信用范围 30–70")
    journalist = next(row for row in rows if row["id"] == "keeper/记者")
    expect(journalist["formula"] == "EDU*4", "记者本职点是教育×4")
    expect(journalist["credit"] == [9, 30], "守秘人范例记者的信用范围是 9–30")
    reporter = next(row for row in rows if row["id"] == "investigator/调查记者")
    expect(reporter["credit"] == [9, 30], "调查记者信用范围 9–30")


def test_harvey_journalist() -> None:
    # 书里哈维在信用上投了 41，但同一章记者范围是 9–30。引擎跟范围，不跟那句举例。
    spent = {
        "信用评级": 30,
        "艺术与手艺（摄影）": 50,
        "历史": 40,
        "图书馆使用": 50,
        "外语（法语）": 40,
        "魅惑": 40,
        "心理学": 40,
        "锁匠": 30,
        "潜行": 16,
    }
    expect(sum(spent.values()) == 336, "记者样例本职点应正好 336")
    sheet = allocate_skills(
        "keeper/记者",
        HARVEY,
        spent,
        {"母语": 10, "闪避": 10, "侦查": 20, "历史": 15},
    )
    expect(sheet["occupation_pool"] == 336, "哈维教育 84，记者本职点 336")
    expect(sheet["interest_pool"] == 170, "哈维智力 85，兴趣点 170")
    expect(sheet["occupation_unspent"] == 0, "本职点已花完")
    expect(sheet["interest_unspent"] == 115, "没花掉的兴趣点不保留，但要报出来")
    expect(sheet["credit"] == 30, "信用评级取投入的点数")
    by_label = {row["label"]: row for row in sheet["skills"]}
    own = by_label["语言（母语）"]
    expect(own["base"] == 84 and own["total"] == 94 and own["half"] == 47, "母语底值是教育")
    dodge = by_label["闪避"]
    expect(dodge["base"] == 27 and dodge["total"] == 37, "闪避底值是敏捷的一半")
    history = by_label["历史"]
    expect(history["base"] == 5 and history["occupation"] == 40 and history["interest"] == 15, "兴趣点可以加在本职技能上")
    expect(history["total"] == 60 and history["fifth"] == 12, "点数加在底值上，再算五分之一")
    photo = by_label["艺术与手艺（摄影）"]
    expect(photo["base"] == 5 and photo["total"] == 55, "艺术与手艺底值 5%")
    french = by_label["语言（其他）（法语）"]
    expect(french["base"] == 1 and french["total"] == 41, "其他语言底值 1%")


def test_illegal() -> None:
    base = {
        "信用评级": 30,
        "艺术与手艺（摄影）": 20,
        "历史": 20,
        "图书馆使用": 20,
        "外语（法语）": 20,
        "取悦": 20,
        "心理学": 20,
        "锁匠": 20,
        "潜行": 20,
    }
    fails("9–30", occupation="keeper/记者", stats=HARVEY, occupation_points={**base, "信用评级": 41})
    fails("9–30", occupation="keeper/记者", stats=HARVEY, occupation_points={**base, "信用评级": 0})
    fails("克苏鲁神话", occupation="keeper/记者", stats=HARVEY, occupation_points=base, interest_points={"克苏鲁神话": 10})
    fails("不能投入", occupation="keeper/记者", stats=HARVEY, occupation_points={**base, "会计": 10})
    fails("不能投入", occupation="keeper/记者", stats=HARVEY, occupation_points={**base, "外语（德语）": 10})
    fails("上限是 336", occupation="keeper/记者", stats=HARVEY, occupation_points={**base, "历史": 200})
    fails("不能超过 99", occupation="keeper/记者", stats=HARVEY, occupation_points={**base, "图书馆使用": 90})
    fails("须为整数", occupation="keeper/记者", stats=HARVEY, occupation_points={"信用评级": True})
    fails("不能为负", occupation="keeper/记者", stats=HARVEY, occupation_points={"信用评级": -1})
    fails("必须写明专攻", occupation="keeper/士兵", stats=HARVEY, choice="DEX", occupation_points={"信用评级": 9, "格斗": 20})
    fails("里选一项", occupation="keeper/运动员", stats=HARVEY, occupation_points={"信用评级": 9})
    fails("里选一项", occupation="keeper/运动员", stats=HARVEY, choice="CON", occupation_points={"信用评级": 9})
    fails("不能超过 99", occupation="keeper/记者", stats=HARVEY, occupation_points={"信用评级": 9}, interest_points={"母语": 20})


def test_pools_and_unspent() -> None:
    athlete = allocate_skills(
        "keeper/运动员",
        HARVEY,
        {"信用评级": 9, "格斗（斗殴）": 20},
        choice="STR",
    )
    expect(athlete["occupation_pool"] == 84 * 2 + 20 * 2, "运动员可选力量×2")
    expect(athlete["occupation_unspent"] == athlete["occupation_pool"] - 29, "没分配的本职点会消失，不记到技能上")
    brawl = next(row for row in athlete["skills"] if row["specialty"] == "斗殴")
    expect(brawl["base"] == 25 and brawl["total"] == 45, "斗殴底值 25%")
    accountant = allocate_skills(
        "investigator/会计师",
        {**HARVEY, "EDU": 80},
        {
            "信用评级": 40,
            "会计": 40,
            "法律": 40,
            "图书馆": 40,
            "聆听": 40,
            "说服": 40,
            "侦查": 40,
            "医学": 20,
            "潜行": 20,
        },
    )
    expect(accountant["occupation_pool"] == 320, "教育 80 的会计师有 320 点本职点")
    expect(accountant["credit"] == 40, "信用 40 落在 30–70")
    law = next(row for row in accountant["skills"] if row["name"] == "法律")
    expect(law["base"] == 5 and law["total"] == 45, "法律底值 5%，别名图书馆仍按图书馆使用")


def test_api() -> None:
    client = TestClient(app)
    listed = client.get("/api/rules/occupations", params={"source": "keeper"})
    expect(listed.status_code == 200, listed.text)
    ids = {row["id"] for row in listed.json()["occupations"]}
    expect("keeper/记者" in ids and "investigator/会计师" not in ids, "可以按来源列出职业")
    response = client.post(
        "/api/rules/skills",
        json={
            "occupation": "keeper/记者",
            "stats": HARVEY,
            "occupation_points": {"信用评级": 41},
        },
    )
    expect(response.status_code == 400, response.text)
    expect("9–30" in response.json()["detail"], response.text)
    ok = client.post(
        "/api/rules/skills",
        json={
            "occupation": "记者",
            "stats": HARVEY,
            "occupation_points": {"信用评级": 30, "历史": 10},
            "interest_points": {"母语": 5},
        },
    )
    expect(ok.status_code == 200, ok.text)
    body = ok.json()
    expect(body["id"] == "keeper/记者" and body["credit"] == 30, body)
    own = next(row for row in body["skills"] if row["name"] == "语言（母语）")
    expect(own["total"] == 89, own)


if __name__ == "__main__":
    test_catalog()
    test_harvey_journalist()
    test_illegal()
    test_pools_and_unspent()
    test_api()
    print("occupations ok")
