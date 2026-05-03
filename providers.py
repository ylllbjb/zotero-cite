"""
LLM 提供商配置
支持多种大模型 API，统一调用接口。
"""

import json
import os

# ── 提供商配置 ────────────────────────────────────────────────────────────────

PROVIDERS = {
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com",
        "default_model": "deepseek-chat",
        "api_key_env": "DEEPSEEK_API_KEY",
        "description": "国内注册方便，价格便宜，效果好",
    },
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "api_key_env": "OPENAI_API_KEY",
        "description": "效果最好，需海外访问",
    },
    "anthropic": {
        "name": "Anthropic (Claude)",
        "base_url": "https://api.anthropic.com",
        "default_model": "claude-sonnet-4-20250514",
        "api_key_env": "ANTHROPIC_API_KEY",
        "description": "语义理解能力强",
    },
    "mimo": {
        "name": "MIMO (小米)",
        "base_url": "https://api.mimo.com/v1",
        "default_model": "MiMo-7B-RL",
        "api_key_env": "MIMO_API_KEY",
        "description": "小米大模型",
    },
    "qwen": {
        "name": "通义千问 (阿里)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "default_model": "qwen-plus",
        "api_key_env": "DASHSCOPE_API_KEY",
        "description": "阿里云出品，有免费额度",
    },
    "glm": {
        "name": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "default_model": "glm-4-flash",
        "api_key_env": "ZHIPU_API_KEY",
        "description": "清华系，学术领域表现不错",
    },
    "ollama": {
        "name": "Ollama (本地)",
        "base_url": "http://localhost:11434/v1",
        "default_model": "qwen2.5:7b",
        "api_key_env": "",
        "description": "本地运行，无需 API Key",
    },
}


def get_provider_config(provider_name):
    """获取提供商配置"""
    if provider_name not in PROVIDERS:
        available = ", ".join(PROVIDERS.keys())
        raise ValueError(f"未知的提供商: {provider_name}，可选: {available}")
    return PROVIDERS[provider_name]


def get_api_key(provider_name, provided_key=None):
    """获取 API Key（优先使用提供的，其次读取环境变量）"""
    if provided_key:
        return provided_key
    config = get_provider_config(provider_name)
    if config["api_key_env"]:
        return os.environ.get(config["api_key_env"], "")
    return ""


def list_providers():
    """列出所有可用的提供商"""
    return {k: v["name"] for k, v in PROVIDERS.items()}


# ── 统一的 LLM 调用接口 ───────────────────────────────────────────────────────

class LLMClient:
    """统一的 LLM 调用客户端，支持 OpenAI 兼容格式和 Anthropic 格式"""

    def __init__(self, provider, api_key=None, model=None):
        self.provider = provider
        self.config = get_provider_config(provider)
        self.api_key = api_key or get_api_key(provider)
        self.model = model or self.config["default_model"]
        self.base_url = self.config["base_url"]

        if not self.api_key and provider != "ollama":
            raise ValueError(
                f"请设置 {self.config['name']} 的 API Key\n"
                f"方式一: 命令行参数 --api-key YOUR_KEY\n"
                f"方式二: 环境变量 {self.config['api_key_env']}=YOUR_KEY"
            )

    def chat(self, system_prompt, user_prompt, max_tokens=2000, temperature=0):
        """发送聊天请求，返回文本回复"""
        if self.provider == "anthropic":
            return self._call_anthropic(user_prompt, max_tokens, system_prompt)
        else:
            return self._call_openai_compatible(system_prompt, user_prompt, max_tokens, temperature)

    def _call_openai_compatible(self, system_prompt, user_prompt, max_tokens, temperature):
        """调用 OpenAI 兼容格式的 API"""
        import requests

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
        except requests.ConnectionError:
            raise RuntimeError(f"无法连接到 {self.config['name']} API: {self.base_url}")
        except requests.HTTPError as e:
            error_msg = ""
            try:
                error_msg = resp.json().get("error", {}).get("message", "")
            except Exception:
                pass
            raise RuntimeError(f"{self.config['name']} API 错误: {e}\n{error_msg}")
        except (KeyError, IndexError) as e:
            raise RuntimeError(f"{self.config['name']} API 返回格式异常: {e}")

    def _call_anthropic(self, user_prompt, max_tokens, system_prompt):
        """调用 Anthropic API"""
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key)
        response = client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return response.content[0].text
