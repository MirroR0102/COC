"""骨架自检：应用可导入，健康检查能看见规则库目录。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def main() -> None:
    client = TestClient(app)
    root = client.get("/")
    if root.status_code != 200:
        raise SystemExit(f"GET / -> {root.status_code} {root.text}")
    health = client.get("/api/health")
    if health.status_code != 200:
        raise SystemExit(f"GET /api/health -> {health.status_code} {health.text}")
    root_body = root.json()
    if root_body.get("stage") != "playable":
        raise SystemExit(f"unexpected root: {root_body}")
    body = health.json()
    if body.get("status") != "ok" or body.get("stage") != "playable":
        raise SystemExit(f"unexpected health: {body}")
    rulebook = body.get("rulebook") or {}
    if not rulebook.get("keeper") or not rulebook.get("investigator"):
        raise SystemExit(f"rulebook dirs missing: {rulebook}")
    print("playable ok")


if __name__ == "__main__":
    main()
