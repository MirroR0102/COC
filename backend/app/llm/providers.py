"""LLM Provider 抽象：同一套业务代码可切换在线 API 与本地 Ollama。

切换方式：改 backend/.env 里的 LLM_PROVIDER。
在线 API 走 OpenAI 兼容协议——DeepSeek / Kimi / 通义 / OpenAI 等
只需替换 OPENAI_BASE_URL + OPENAI_MODEL + OPENAI_API_KEY。
"""
from langchain_core.language_models.chat_models import BaseChatModel

from app.config import get_settings


def get_llm(temperature: float = 0.7) -> BaseChatModel:
    """按配置返回聊天模型实例。"""
    s = get_settings()
    if s.llm_provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=s.ollama_model,
            base_url=s.ollama_base_url,
            temperature=temperature,
        )
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=s.openai_model,
        api_key=s.openai_api_key or "sk-not-needed",
        base_url=s.openai_base_url,
        temperature=temperature,
    )


def llm_available() -> bool:
    """在线 API 未填 key 且未选 ollama 时视为不可用（/health 用）。"""
    s = get_settings()
    return s.llm_provider == "ollama" or bool(s.openai_api_key)
