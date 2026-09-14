"""规则知识库检索自检：跑几条典型问题看能否召回正确分块。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:  # GBK 控制台下打印 Unicode 字符不要崩
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from app.kb import search_rules  # noqa: E402

QUERIES = [
    "属性最高能到多少？",
    "点数分配总和是多少",
    "40 多岁年龄调整减多少",
    "大失败怎么判定",
    "奖励骰和惩罚骰怎么用",
    "生命值怎么计算",
    "16 岁角色有什么惩罚",
    "伤害加值怎么查表",
]

for q in QUERIES:
    hits = search_rules(q, top_k=2)
    print(f"\nQ: {q}")
    for i, h in enumerate(hits, 1):
        print(f"  {i}. [{h['score']:>5}] {h['section']}（{h['source']}）")
    if not hits:
        print("  （无结果）")
