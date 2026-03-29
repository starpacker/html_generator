# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 多模型 LLM 客户端 (Multi-LLM Client)
=====================================================

统一管理多个 LLM 模型的调用，支持：
- 从 config_llm.yaml 加载模型配置
- 按用途选择最佳模型（文案生成、JSON蓝图、图片生成等）
- 自动重试 + 降级策略
- 统一的 OpenAI 兼容接口
"""

import os
import time
import yaml
from typing import Optional
from openai import OpenAI

from xiumiflow.config.config import CONFIG_LLM_PATH
from xiumiflow.config.logger import get_logger

log = get_logger("llm_client")


# ============================================================
# 配置加载
# ============================================================

CONFIG_PATH = CONFIG_LLM_PATH


def load_llm_config(config_path: str = CONFIG_PATH) -> dict:
    """加载 config_llm.yaml 中的所有模型配置"""
    with open(config_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return raw


# ============================================================
# 模型角色映射 —— 不同任务使用不同模型
# ============================================================

# 模型用途定义
MODEL_ROLES = {
    # 核心文案生成（需要高质量中文输出）
    "copywriting": [
        "zhangli/claude-4.6-opus",
        "global.anthropic.claude-opus-4-6-v1",
        "gemini-3.1-pro-preview",
    ],
    # JSON 蓝图生成（需要严格 JSON 格式）
    "blueprint": [
        "zhangli/claude-4.6-opus",
        "global.anthropic.claude-opus-4-6-v1",
        "gemini-3.1-pro-preview",
    ],
    # 图片生成（Gemini 原生图片输出）
    "image_generation": [
        "gemini-3-pro-image-preview",
    ],
    # 模板清洗（HTML → Jinja2 参数化）
    "template_cleaning": [
        "gemini-3.1-pro-preview",
        "zhangli/claude-4.6-opus",
    ],
    # 轻量任务（标签提取、分类等）
    "lightweight": [
        "gemini-3.1-pro-preview",
        "zhangli/claude-4.6-opus",
    ],
}


class LLMClient:
    """
    统一的多模型 LLM 客户端。
    
    用法：
        client = LLMClient()
        # 自动选择最佳模型
        result = client.chat("copywriting", messages=[...])
        # 指定模型
        result = client.chat("blueprint", messages=[...], model="gemini-3.1-pro-preview")
    """

    def __init__(self, config_path: str = CONFIG_PATH):
        self.config = load_llm_config(config_path)
        self._clients = {}  # 缓存 OpenAI 客户端实例
        print(f"[LLMClient] 已加载 {len(self.config)} 个模型配置")

    def _get_client(self, model_name: str) -> tuple[OpenAI, dict]:
        """获取指定模型的 OpenAI 客户端和配置"""
        if model_name not in self.config:
            raise ValueError(f"模型 '{model_name}' 未在 config_llm.yaml 中配置")

        cfg = self.config[model_name]

        if model_name not in self._clients:
            self._clients[model_name] = OpenAI(
                base_url=cfg["base_url"],
                api_key=cfg["api_key"],
            )

        return self._clients[model_name], cfg

    def chat(
        self,
        role: str,
        messages: list[dict],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: int = 4096,
        max_retries: int = 2,
        timeout: int = 120,
        **kwargs,
    ) -> dict:
        """
        发送 chat completion 请求，支持自动降级。

        Args:
            role: 模型用途角色 (copywriting/blueprint/image_generation/...)
            messages: OpenAI 格式的消息列表
            model: 指定模型名（可选，不指定则按角色自动选择）
            temperature: 温度参数
            max_tokens: 最大输出 token 数
            max_retries: 每个模型的最大重试次数
            timeout: 超时秒数
            **kwargs: 传递给 API 的额外参数

        Returns:
            {"content": str, "model": str, "usage": dict, "raw": response}
        """
        # 确定候选模型列表
        if model:
            candidates = [model]
        else:
            candidates = MODEL_ROLES.get(role, list(self.config.keys()))

        last_error = None

        for model_name in candidates:
            if model_name not in self.config:
                continue

            client, cfg = self._get_client(model_name)
            temp = temperature if temperature is not None else cfg.get("temperature", 0.7)

            for attempt in range(max_retries + 1):
                try:
                    print(f"[LLM] 调用 {model_name} (attempt {attempt+1}/{max_retries+1})...")

                    response = client.chat.completions.create(
                        model=model_name,
                        messages=messages,
                        temperature=temp,
                        max_tokens=max_tokens,
                        timeout=timeout,
                        **kwargs,
                    )

                    content = response.choices[0].message.content
                    usage = {}
                    if response.usage:
                        usage = {
                            "prompt_tokens": response.usage.prompt_tokens,
                            "completion_tokens": response.usage.completion_tokens,
                            "total_tokens": response.usage.total_tokens,
                        }

                    # Gemini 3.1 有时返回 null content（thinking tokens 用完）
                    if content is None and max_tokens < 1000:
                        print(f"[LLM] ⚠ {model_name} 返回空内容，增加 max_tokens 重试")
                        max_tokens = max(max_tokens * 4, 2000)
                        continue

                    print(f"[LLM] ✓ {model_name} 成功 (tokens: {usage.get('total_tokens', '?')})")

                    return {
                        "content": content or "",
                        "model": model_name,
                        "usage": usage,
                        "raw": response,
                    }

                except Exception as e:
                    last_error = e
                    error_str = str(e)
                    print(f"[LLM] ✗ {model_name} 失败 (attempt {attempt+1}): {error_str[:200]}")

                    # 429 限流 → 等待后重试
                    if "429" in error_str or "rate" in error_str.lower():
                        wait = (attempt + 1) * 5
                        print(f"[LLM]   限流，等待 {wait}s...")
                        time.sleep(wait)
                        continue

                    # 其他错误 → 跳到下一个模型
                    break

            print(f"[LLM] ⚠ {model_name} 所有重试均失败，尝试下一个模型...")

        raise RuntimeError(
            f"所有候选模型均失败 (role={role}, candidates={candidates}): {last_error}"
        )

    def generate_text(self, prompt: str, role: str = "copywriting", **kwargs) -> str:
        """简便方法：生成纯文本"""
        result = self.chat(
            role=role,
            messages=[{"role": "user", "content": prompt}],
            **kwargs,
        )
        return result["content"]

    def generate_json(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        """简便方法：生成 JSON（用于蓝图）"""
        result = self.chat(
            role="blueprint",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=kwargs.pop("max_tokens", 8192),
            **kwargs,
        )
        return result["content"]


# ============================================================
# 全局单例
# ============================================================

_global_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """获取全局 LLM 客户端单例"""
    global _global_client
    if _global_client is None:
        _global_client = LLMClient()
    return _global_client


if __name__ == "__main__":
    # 快速测试
    client = LLMClient()
    print("\n--- 测试 copywriting ---")
    result = client.chat(
        "copywriting",
        messages=[{"role": "user", "content": "用一句话描述春天的美好"}],
        max_tokens=100,
    )
    print(f"模型: {result['model']}")
    print(f"内容: {result['content']}")
