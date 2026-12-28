# -*- coding: utf-8 -*-
"""
ai_router.py (v2)
Roteador multi-IA com fallback automático para o CRM Vagas.
Lê as chaves do .env e as preferências de roteamento do config_crm.json.
Suporta: Google Gemini (gemini-3.5-flash-lite), OpenAI, Anthropic (Claude), DeepSeek e Ollama local.
"""

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
CONFIG_PATH = BASE_DIR / "config_crm.json"


def load_env_dict():
    env = dict(os.environ)
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def load_config():
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "ia_mode": "single",
        "ia_primary": "gemini",
        "ia_routing": {
            "triagem": "gemini",
            "estrategico": "gemini",
            "mensagens": "gemini",
            "local": "ollama",
        },
        "ia_fallback": True,
        "ollama_url": "http://localhost:11434",
        "ollama_model": "llama3",
    }


def save_config(cfg):
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def get_available_providers():
    env = load_env_dict()
    cfg = load_config()
    avail = []
    if env.get("GEMINI_API_KEY"):
        avail.append("gemini")
    if env.get("OPENAI_API_KEY"):
        avail.append("openai")
    if env.get("ANTHROPIC_API_KEY"):
        avail.append("anthropic")
    if env.get("DEEPSEEK_API_KEY"):
        avail.append("deepseek")
    if cfg.get("ollama_enabled"):
        avail.append("ollama")
    return avail


def _call_gemini(prompt, env):
    from google import genai
    client = genai.Client(api_key=env["GEMINI_API_KEY"])
    resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
    return (resp.text or "").strip()


def _call_openai_compat(prompt, api_key, model, base_url=None):
    from openai import OpenAI
    kwargs = {"api_key": api_key}
    if base_url:
        kwargs["base_url"] = base_url
    client = OpenAI(**kwargs)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4,
    )
    return (resp.choices[0].message.content or "").strip()


def _call_anthropic(prompt, env):
    import anthropic
    client = anthropic.Anthropic(api_key=env["ANTHROPIC_API_KEY"])
    msg = client.messages.create(
        model="claude-3-5-sonnet-latest",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in msg.content if hasattr(block, "text")).strip()


def _call_ollama(prompt, cfg):
    import urllib.request
    url = cfg.get("ollama_url", "http://localhost:11434").rstrip("/") + "/api/generate"
    model = cfg.get("ollama_model", "llama3")
    data = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = json.loads(r.read().decode("utf-8"))
        return (body.get("response") or "").strip()


def generate_text(prompt, task="mensagens"):
    """
    Executa o prompt usando a IA configurada para a tarefa ('triagem', 'estrategico', 'mensagens', 'local').
    Se ia_fallback=True, tenta automaticamente os outros provedores disponíveis em caso de erro.
    Retorna (texto_gerado, provedor_usado).
    """
    env = load_env_dict()
    cfg = load_config()
    avail = get_available_providers()
    if not avail:
        raise RuntimeError("Nenhuma IA configurada. Acesse a aba 'Configurações de IA' para adicionar uma chave.")

    if cfg.get("ia_mode") == "multi":
        escolhido = cfg.get("ia_routing", {}).get(task) or cfg.get("ia_primary") or avail[0]
    else:
        escolhido = cfg.get("ia_primary") or avail[0]

    ordem = [escolhido] if escolhido in avail else []
    if cfg.get("ia_fallback", True):
        for p in avail:
            if p not in ordem:
                ordem.append(p)
    if not ordem:
        ordem = avail

    erros = []
    for prov in ordem:
        try:
            if prov == "gemini":
                return _call_gemini(prompt, env), "gemini"
            elif prov == "openai":
                return _call_openai_compat(prompt, env["OPENAI_API_KEY"], "gpt-4o-mini"), "openai"
            elif prov == "deepseek":
                return _call_openai_compat(
                    prompt, env["DEEPSEEK_API_KEY"], "deepseek-chat", base_url="https://api.deepseek.com"
                ), "deepseek"
            elif prov == "anthropic":
                return _call_anthropic(prompt, env), "anthropic"
            elif prov == "ollama":
                return _call_ollama(prompt, cfg), "ollama"
        except Exception as e:
            erros.append(f"{prov}: {e}")

    raise RuntimeError("Falha em todos os provedores de IA: " + " | ".join(erros))
