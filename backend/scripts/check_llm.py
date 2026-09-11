"""LLM 连通性检查：读取 backend/.env 配置，实际发起一次调用。

用法（可直接绝对路径执行，无需先切目录）：

    .venv\\Scripts\\python.exe scripts\\check_llm.py

只输出诊断信息，不打印 API Key 明文。
"""
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.config import get_settings  # noqa: E402
from app.llm.providers import get_llm, llm_available  # noqa: E402


def main() -> None:
    s = get_settings()
    key = s.openai_api_key or ""

    print(f"provider  : {s.llm_provider}")
    print(f"base_url  : {s.openai_base_url}")
    print(f"model     : {s.openai_model}")
    print(f"api_key   : {'已配置' if key else '未配置'}")
    if key:
        print(f"            长度 {len(key)}，{'sk- 开头' if key.startswith('sk-') else '非 sk- 开头'}")

    if not llm_available():
        print("\n[!] 未配置密钥且未选 ollama，跳过调用测试。")
        return

    print("\n正在调用模型……")
    try:
        reply = get_llm(temperature=0).invoke("用一句话描述克苏鲁风格的灯塔氛围。")
        print("✅ 调用成功，模型回复：")
        print(str(reply.content)[:300])
    except Exception as exc:
        print(f"❌ 调用失败：{type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
