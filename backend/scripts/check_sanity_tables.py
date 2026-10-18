"""表Ⅷ总结症状，以及表Ⅸ、表Ⅹ的百条恐惧和躁狂。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.rules.dice import percentile  # noqa: E402
from app.rules.sanity import (  # noqa: E402
    lookup_mania,
    lookup_phobia,
    resolve_insanity_insight,
    resolve_mania_roll,
    resolve_phobia_roll,
)
from app.rules.sanity_tables import MANIAS, PHOBIAS  # noqa: E402


def expect(condition: bool, message) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    expect(len(PHOBIAS) == 100 and len(MANIAS) == 100, "百表条目数不对")
    expect(set(PHOBIAS) == set(range(1, 101)) and set(MANIAS) == set(range(1, 101)), "编号不连续")

    first = lookup_phobia(1)
    expect(first["id"] == "洗澡恐惧症" and first["latin"] == "Ablutophobia" and "洗涤或洗澡" in first["summary"], first)
    last = lookup_phobia(100)
    expect(last["id"] == "动物恐惧症" and last["latin"] == "Zoophobia" and last["summary"].startswith("动物恐惧症"), last)
    expect(lookup_phobia(13)["id"] == "蜘蛛恐惧症" and lookup_phobia(50)["latin"] == "Iatrophobia", "恐惧中位不对")
    expect(lookup_mania(1)["id"] == "沐浴癖" and lookup_mania(1)["latin"] == "Ablutomania", lookup_mania(1))
    expect(lookup_mania(100)["id"] == "喜兽癖" and "动物" in lookup_mania(100)["summary"], lookup_mania(100))
    expect(lookup_mania(32)["id"] == "杀戮癖" and lookup_mania(50)["id"] == "写作癖", "躁狂中位不对")
    double_zero = percentile(0, 0)
    expect(double_zero == 100 and lookup_phobia(double_zero)["id"] == "动物恐惧症", double_zero)

    drawn = resolve_phobia_roll(queue=[100])
    expect(drawn["phobia_roll"] == 100 and drawn["phobia_id"] == "动物恐惧症", drawn)
    held = [13]
    chosen = resolve_mania_roll(entry=32, queue=held)
    expect(chosen["mania_id"] == "杀戮癖" and held == [13], chosen)
    specified = resolve_phobia_roll(roll=2)
    expect(specified["phobia_id"] == "恐高症" and specified["phobia_latin"] == "Acrophobia", specified)

    try:
        lookup_phobia(0)
    except ValueError:
        pass
    else:
        raise SystemExit("0 应拒绝")
    try:
        resolve_mania_roll(roll=1, entry=2)
    except ValueError:
        pass
    else:
        raise SystemExit("条目和出目不一致应拒绝")

    violent = resolve_insanity_insight(70, 20, queue=[3, 4], symptom_table="viii")
    expect(violent["hours"] == 3 and violent["bout_rounds"] is None and violent["symptom_id"] == "暴力倾向", violent)
    expect(violent["symptom_table"] == "viii" and "破坏" in violent["symptom_summary"], violent)
    stolen = resolve_insanity_insight(70, 20, queue=[1, 2], symptom_table="viii")
    expect(stolen["symptom_id"] == "被窃" and "hp" not in stolen, stolen)
    bruised = resolve_insanity_insight(70, 20, queue=[1, 3], symptom_table="viii")
    expect(bruised["symptom_id"] == "遍体鳞伤" and "一半" in bruised["symptom_summary"], bruised)
    person = resolve_insanity_insight(70, 20, queue=[1, 6], symptom_table="viii")
    expect(person["symptom_id"] == "重要之人", person)
    instant = resolve_insanity_insight(70, 20, queue=[7, 4, 1])
    expect(instant["symptom_table"] == "vii" and instant["bout_rounds"] == 4 and instant["symptom_id"] == "失忆", instant)
    expect(resolve_insanity_insight(70, 20, queue=[1, 1, 4])["symptom_id"] == "偏执", "表Ⅶ的 4 仍是偏执")

    fear = resolve_insanity_insight(70, 20, queue=[2, 9], symptom_table="viii")
    expect(fear["needs_phobia_roll"] is True and fear["bout_rounds"] is None and "phobia_roll" not in fear, fear)
    mania = resolve_insanity_insight(70, 20, queue=[2, 10], symptom_table="viii")
    expect(mania["needs_mania_roll"] is True and "mania_roll" not in mania, mania)
    opened = resolve_insanity_insight(70, 20, queue=[5, 4, 9, 1], symptom_table="vii", expand_tables=True)
    expect(opened["bout_rounds"] == 4 and opened["phobia_id"] == "洗澡恐惧症" and opened["needs_phobia_roll"] is True, opened)
    opened_mania = resolve_insanity_insight(70, 20, queue=[8, 10], symptom_table="viii", expand_tables=True, mania_entry=100)
    expect(opened_mania["mania_roll"] == 100 and opened_mania["mania_id"] == "喜兽癖" and opened_mania["bout_rounds"] is None, opened_mania)

    leftover = [9, 4]
    suppressed = resolve_insanity_insight(70, 90, queue=leftover, symptom_table="viii")
    expect(suppressed["suppressed"] is True and suppressed["symptom_id"] is None and leftover == [9, 4], suppressed)

    client = TestClient(app)
    summary = client.post(
        "/api/rules/sanity/insight",
        json={"intelligence": 70, "roll": 20, "symptom_table": "viii", "queue": [2, 6]},
    )
    body = summary.json()
    expect(summary.status_code == 200 and body["symptom_id"] == "重要之人" and body["bout_rounds"] is None, summary.text)
    phobia = client.post("/api/rules/sanity/phobia", json={"roll": 100})
    mania_http = client.post("/api/rules/sanity/mania", json={"entry": 1})
    expect(phobia.status_code == 200 and phobia.json()["phobia_id"] == "动物恐惧症", phobia.text)
    expect(mania_http.status_code == 200 and mania_http.json()["mania_id"] == "沐浴癖", mania_http.text)
    bad = client.post("/api/rules/sanity/phobia", json={"roll": 101})
    expect(bad.status_code == 400, bad.text)

    print("sanity tables ok")


if __name__ == "__main__":
    main()
