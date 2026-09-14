"""建卡 API 冒烟测试：直接驱动 FastAPI 应用（需 MySQL 可用；智能体测试会真实调 LLM）。"""
from __future__ import annotations

import base64
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

try:  # GBK 控制台下打印 Unicode 字符不要崩
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.main import app  # noqa: E402
from app.services import avatars  # noqa: E402

client = TestClient(app)
FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} - {name}{(' | ' + detail) if detail and not cond else ''}")
    if not cond:
        FAILED.append(name)


# 0) 清理上一次中断留下的测试数据
for c in client.get("/api/characters").json()["items"]:
    if c["name"] in ("测试调查员", "改名调查员"):
        client.delete(f"/api/characters/{c['id']}")


# 1) 元数据
r = client.get("/api/creation/meta")
check("meta 200", r.status_code == 200, r.text[:200])
meta = r.json()
check("技能 54 项", len(meta["skill_keys"]) == 54, str(len(meta["skill_keys"])))
check("职业模板 ≥ 10", len(meta["occupations"]) >= 10, str(len(meta["occupations"])))
print("  服务状态:", meta["services"])

# 2) 点数分配起点
r = client.post("/api/creation/generate", json={"method": "points", "age": 30})
pts = r.json()
check("点数模式起点全 40", all(pts["attrs"][k] == 40 for k in meta["attr_order"]), str(pts["attrs"]))

# 3) 掷骰 + 年龄调整
r = client.post("/api/creation/generate", json={"method": "roll", "age": 45})
roll = r.json()
check("掷骰日志 ≥ 9 行", len(roll["logs"]) >= 9, str(len(roll["logs"])))
r2 = client.post("/api/creation/age-adjust", json={"attrs": roll["attrs"], "age": 45})
adj = r2.json()
check("年龄调整 200", r2.status_code == 200, r2.text[:200])
check("45 岁：外貌 −5", adj["attrs"]["外貌"] == roll["attrs"]["外貌"] - 5,
      f"{roll['attrs']['外貌']} → {adj['attrs']['外貌']}")
check("年龄调整日志非空", len(adj["logs"]) >= 2, str(adj["logs"]))

# 4) 派生值
r = client.post("/api/creation/derive", json={
    "attrs": {"体质": 60, "体型": 80, "意志": 50, "力量": 75, "敏捷": 70}, "age": 27,
})
check("派生 HP=14", r.json()["derived"]["hp"] == 14, r.text[:200])

# 5) 角色 CRUD
base_attrs = {k: 50 for k in meta["attr_order"]}
base_attrs["幸运"] = 55
payload = {
    "name": "测试调查员", "occupation": "私家侦探", "age": 33,
    "attrs": base_attrs, "skills": {"侦查": 60}, "gender": "女",
}
r = client.post("/api/characters", json=payload)
check("创建角色 201", r.status_code in (200, 201), r.text[:300])
char = r.json()["character"]
cid = char["id"]
check("派生重算 HP=10", char["hp"] == 10, str(char["hp"]))
check("技能保留 侦查=60", char["skills"].get("侦查") == 60)
check("新字段入库", char.get("gender") == "女", str(char.get("gender")))

r = client.get("/api/characters")
check("列表包含新角色", any(c["id"] == cid for c in r.json()["items"]))
r = client.put(f"/api/characters/{cid}", json={**payload, "name": "改名调查员"})
check("更新角色", r.json()["character"]["name"] == "改名调查员", r.text[:200])

# 6) 规则检索
r = client.get("/api/creation/rules/search", params={"q": "属性上限是多少"})
items = r.json()["items"]
check("规则检索有结果", bool(items) and any("上限" in i["text"] for i in items),
      str([i["section"] for i in items[:2]]))

# 7) 头像上传（1×1 PNG）
png = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
r = client.post("/api/creation/avatar", files={"file": ("a.png", png, "image/png")})
body = r.json() if r.status_code == 200 else {}
avatar_rel = body.get("avatar", "")
check("头像上传", r.status_code == 200 and avatar_rel.startswith("avatars/"), r.text[:200])
check("头像审核状态字段", "moderation" in body, str(body))
if avatar_rel:
    r = client.get(f"/uploads/{avatar_rel}")
    check("静态访问 200", r.status_code == 200)

# 8) AI 生图（未配置 → 友好提示）
r = client.post("/api/creation/avatar/generate", json={"prompt": "一位 1920 年代侦探的肖像"})
check("生图未配置提示", r.status_code == 200 and r.json()["status"] == "not_configured", r.text[:200])

# 9) 照片读卡（未配置视觉模型 → 友好提示）
r = client.post("/api/creation/parse-photo", files={"file": ("a.png", png, "image/png")})
check("照片识别未配置提示", r.status_code == 200 and r.json()["status"] == "not_configured", r.text[:200])

# 10) 创建智能体（真实 LLM 调用）
r = client.post(
    "/api/creation/agent",
    json={"messages": [{"role": "user", "content": "帮我随机创建一个硬汉侦探"}], "draft": None},
    timeout=180,
)
check("智能体 200", r.status_code == 200, r.text[:200])
agent_body = r.json()
print("  智能体回复:", (agent_body.get("reply") or "")[:100].replace("\n", " "))
check("智能体产出初稿", bool(agent_body.get("draft")), str(agent_body)[:300])
if agent_body.get("draft"):
    d = agent_body["draft"]
    print(f"  初稿: {d['name']} / {d['occupation']} / {d['age']} 岁 / 力量 {d['attrs']['力量']}")
    check("初稿有属性与技能", len(d["attrs"]) == 9 and len(d["skills"]) > 10)

# ── 清理 ──
if avatar_rel:
    avatars.delete_avatar(avatar_rel)
client.delete(f"/api/characters/{cid}")
print()

print(f"共 {len(FAILED)} 项失败" if FAILED else "全部通过 ✔")
sys.exit(1 if FAILED else 0)
