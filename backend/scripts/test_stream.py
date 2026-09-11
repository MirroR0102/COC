"""SSE 流式接口测试：打印事件序列与到达节奏。

    .venv\\Scripts\\python.exe scripts\\test_stream.py [session_id]
"""
import json
import sys
import time

import httpx

BASE = "http://127.0.0.1:8000"


def main() -> None:
    sid = sys.argv[1] if len(sys.argv) > 1 else None
    payload = {"session_id": sid, "action": "我推开那扇橡木门"}
    t0 = time.time()
    deltas = 0

    with httpx.stream(
        "POST", f"{BASE}/api/game/turn/stream", json=payload, timeout=180
    ) as res:
        event = ""
        for line in res.iter_lines():
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data = json.loads(line[5:].strip())
                if event == "delta":
                    deltas += 1
                    if deltas <= 3 or deltas % 25 == 0:
                        print(f"[{time.time() - t0:6.2f}s] delta #{deltas}: {data['text']!r}")
                else:
                    brief = json.dumps(data, ensure_ascii=False)[:110]
                    print(f"[{time.time() - t0:6.2f}s] {event}: {brief}")

    print(f"\n共收到 {deltas} 个 delta 事件，总耗时 {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
