"""下载官方免费《Call of Cthulhu 7th Edition Quick-Start Rules》PDF。

    .venv\\Scripts\\python.exe scripts\\fetch_quickstart.py

- 官方免费材料（Chaosium 官网 FreePDFs），仅下载到 knowledge/private/ 本地使用；
- 该目录已 gitignore，请勿提交到公开仓库或用于分发。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx

BASE_DIR = Path(__file__).resolve().parent.parent
DEST = BASE_DIR / "knowledge" / "private" / "quickstart.pdf"

URL = (
    "https://www.chaosium.com/content/FreePDFs/CoC/"
    "CHA23131%20Call%20of%20Cthulhu%207th%20Edition%20Quick-Start%20Rules.pdf"
)


def _try_download(proxy: str | None) -> int:
    """尝试下载，返回字节数；失败抛异常。proxy=None 表示直连。"""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "application/pdf,application/octet-stream,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Referer": "https://www.chaosium.com/cthulhu-quickstart/",
    }
    total = 0
    with httpx.Client(follow_redirects=True, timeout=180, headers=headers, proxy=proxy) as client:
        # 先进一次下载页拿 Cookie（站点有反爬，直接拉 PDF 会 403）
        try:
            client.get("https://www.chaosium.com/cthulhu-quickstart/")
        except Exception:
            pass
        with client.stream("GET", URL) as resp:
            resp.raise_for_status()
            with DEST.open("wb") as fh:
                for chunk in resp.iter_bytes():
                    fh.write(chunk)
                    total += len(chunk)
    return total


def main() -> None:
    DEST.parent.mkdir(parents=True, exist_ok=True)
    print(f"download: {URL}")
    candidates: list[tuple[str, str | None]] = [("直连", None)]
    env_proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if env_proxy:
        candidates.append(("环境变量代理", env_proxy))
    candidates.append(("本地 Clash 代理", "http://127.0.0.1:7892"))

    last_error = ""
    for label, proxy in candidates:
        try:
            print(f"  尝试：{label}…")
            total = _try_download(proxy)
            print(f"[OK] saved: {DEST} ({total / 1024:.0f} KB)")
            return
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            print(f"  [FAIL] {label}：{last_error}")

    print("[FAIL] 全部下载方式失败。")
    print("        可在浏览器打开 https://www.chaosium.com/cthulhu-quickstart/ 手动下载，")
    print(f"        保存为 {DEST}（然后在 backend 目录运行 scripts\\extract_pdf.py 入库）")
    sys.exit(1)


if __name__ == "__main__":
    main()
