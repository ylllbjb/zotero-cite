"""
Zotero 文献自动插入 — Web 界面
本地网页浏览 Zotero 文献库，一键插入引用到 Word 论文。
支持 DeepSeek、OpenAI、Claude、通义千问、智谱 GLM、MIMO、Ollama。
"""

import json
import os
import re
import sys
from pathlib import Path

import requests
from flask import Flask, jsonify, render_template, request

from zotero_cite import (
    CitationInserter,
    DocParser,
    ZoteroFetcher,
    _extract_year,
    format_reference,
)
from providers import LLMClient, PROVIDERS

app = Flask(__name__)


# ── 全局状态 ─────────────────────────────────────────────────────────────────

class AppState:
    def __init__(self):
        self.docx_path = None
        self.doc_parser = None
        self.citation_inserter = None
        self.references = []
        self.citations = []
        self.llm_client = None
        self.citation_style = "GB/T 7714"

    def load_document(self, docx_path):
        self.docx_path = Path(docx_path)
        self.doc_parser = DocParser(docx_path)
        self.citation_inserter = CitationInserter(docx_path)
        self.citations = []

    def load_zotero(self, limit=100):
        fetcher = ZoteroFetcher(limit=limit)
        self.references = fetcher.fetch_items()

    def init_llm(self, provider, api_key=None, model=None):
        self.llm_client = LLMClient(provider=provider, api_key=api_key, model=model)

state = AppState()


# ── 页面路由 ─────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ── API 路由 ─────────────────────────────────────────────────────────────────

@app.route("/api/providers")
def api_providers():
    """获取所有可用的 LLM 提供商"""
    result = {}
    for k, v in PROVIDERS.items():
        result[k] = {
            "name": v["name"],
            "default_model": v["default_model"],
            "api_key_env": v["api_key_env"],
            "description": v["description"],
        }
    return jsonify(result)


@app.route("/api/init", methods=["POST"])
def api_init():
    """初始化：加载文档和 Zotero 文献库"""
    data = request.json
    docx_path = data.get("docx_path")
    provider = data.get("provider", "deepseek")
    api_key = data.get("api_key")
    model = data.get("model")
    style = data.get("style", "GB/T 7714")
    limit = data.get("limit", 100)

    if not docx_path or not Path(docx_path).exists():
        return jsonify({"error": f"文件不存在：{docx_path}"}), 400

    try:
        state.citation_style = style
        state.load_document(docx_path)
        state.init_llm(provider, api_key=api_key, model=model)
        state.load_zotero(limit)
        return jsonify({
            "message": "初始化成功",
            "references_count": len(state.references),
            "paragraphs_count": len(state.doc_parser.get_paragraphs()),
            "provider": PROVIDERS[provider]["name"],
            "model": state.llm_client.model,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/references")
def api_references():
    return jsonify(state.references)


@app.route("/api/paragraphs")
def api_paragraphs():
    if not state.doc_parser:
        return jsonify({"error": "请先初始化"}), 400
    paragraphs = state.doc_parser.get_paragraphs()
    cited_indices = set()
    for c in state.citations:
        cited_indices.add(c["paragraph_index"])
    for p in paragraphs:
        p["has_citation"] = p["index"] in cited_indices
        p["cited_refs"] = []
        for c in state.citations:
            if c["paragraph_index"] == p["index"]:
                p["cited_refs"].extend(c["reference_ids"])
    return jsonify(paragraphs)


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    """分析单篇文献应该插入到哪个段落"""
    if not state.llm_client or not state.doc_parser:
        return jsonify({"error": "请先初始化"}), 400

    data = request.json
    ref_id = data.get("reference_id")
    if not ref_id:
        return jsonify({"error": "请提供 reference_id"}), 400

    ref = next((r for r in state.references if r["id"] == ref_id), None)
    if not ref:
        return jsonify({"error": f"文献 {ref_id} 不存在"}), 404

    paragraphs = state.doc_parser.get_paragraphs()
    content_paragraphs = [p for p in paragraphs if not p["is_heading"]]

    authors = ", ".join(ref["creators"][:3]) if ref["creators"] else "未知作者"
    year = _extract_year(ref["date"])
    abstract = ref["abstractNote"][:300] if ref["abstractNote"] else ""
    ref_info = f"[{ref['id']}] {authors} ({year}). {ref['title']}"
    if abstract:
        ref_info += f"\n摘要: {abstract}"

    para_list = [f"段落索引 {p['index']}: {p['text'][:200]}" for p in content_paragraphs]

    system_prompt = "你是一个学术论文引用助手。只返回 JSON 格式的结果。"
    user_prompt = f"""请分析以下论文段落，找出最适合插入这篇文献引用的位置。

## 要引用的文献
{ref_info}

## 论文段落
{chr(10).join(para_list)}

## 任务
请找出与这篇文献最相关的 1-3 个段落。考虑：
1. 段落内容是否涉及该文献的研究领域、方法或结论
2. 引用是否能增强段落的论证
3. 优先选择内容直接相关的段落

## 输出格式
返回 JSON 数组，按相关度从高到低排列：
```json
[
  {{"paragraph_index": 段落索引, "relevance": "high/medium/low", "reason": "为什么应该在这里引用"}},
  ...
]
```
最多返回 3 个推荐位置。如果找不到合适的位置，返回空数组 []。"""

    try:
        text = state.llm_client.chat(system_prompt, user_prompt, max_tokens=1500)
        matches = _extract_json(text)

        for m in matches:
            para_idx = m["paragraph_index"]
            para = next((p for p in paragraphs if p["index"] == para_idx), None)
            if para:
                m["paragraph_text"] = para["text"][:150]
                m["already_cited"] = para_idx in {c["paragraph_index"] for c in state.citations}

        return jsonify({"reference": ref, "matches": matches})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/insert", methods=["POST"])
def api_insert():
    if not state.doc_parser:
        return jsonify({"error": "请先初始化"}), 400

    data = request.json
    ref_id = data.get("reference_id")
    para_index = data.get("paragraph_index")

    if not ref_id or para_index is None:
        return jsonify({"error": "请提供 reference_id 和 paragraph_index"}), 400

    for c in state.citations:
        if c["paragraph_index"] == para_index and ref_id in c["reference_ids"]:
            return jsonify({"message": "该段落已包含此引用", "already_exists": True})

    existing = next((c for c in state.citations if c["paragraph_index"] == para_index), None)
    if existing:
        existing["reference_ids"].append(ref_id)
        existing["reference_ids"].sort()
    else:
        state.citations.append({"paragraph_index": para_index, "reference_ids": [ref_id]})

    _rebuild_document()

    return jsonify({
        "message": "插入成功",
        "paragraph_index": para_index,
        "reference_id": ref_id,
        "total_citations": len(state.citations),
    })


@app.route("/api/remove", methods=["POST"])
def api_remove():
    data = request.json
    ref_id = data.get("reference_id")
    para_index = data.get("paragraph_index")

    for c in state.citations:
        if c["paragraph_index"] == para_index:
            if ref_id in c["reference_ids"]:
                c["reference_ids"].remove(ref_id)
                if not c["reference_ids"]:
                    state.citations.remove(c)
                break

    _rebuild_document()
    return jsonify({"message": "移除成功"})


@app.route("/api/status")
def api_status():
    return jsonify({
        "docx_path": str(state.docx_path) if state.docx_path else None,
        "references_count": len(state.references),
        "citations": state.citations,
        "cited_ref_ids": list({rid for c in state.citations for rid in c["reference_ids"]}),
        "citation_style": state.citation_style,
    })


@app.route("/api/export", methods=["POST"])
def api_export():
    if not state.citation_inserter:
        return jsonify({"error": "请先初始化"}), 400

    output = request.json.get("output") if request.json else None
    if not output:
        stem = state.docx_path.stem
        suffix = state.docx_path.suffix
        output = state.docx_path.parent / f"{stem}_cited{suffix}"

    _rebuild_document()
    return jsonify({"message": "导出成功", "path": str(output)})


# ── 内部工具函数 ─────────────────────────────────────────────────────────────

def _rebuild_document():
    state.citation_inserter = CitationInserter(state.docx_path)
    if state.citations:
        state.citation_inserter.insert_citations(state.citations)
        cited_ids = {rid for c in state.citations for rid in c["reference_ids"]}
        state.citation_inserter.add_bibliography(
            state.references, cited_ids, style=state.citation_style
        )
    stem = state.docx_path.stem
    suffix = state.docx_path.suffix
    output = state.docx_path.parent / f"{stem}_cited{suffix}"
    state.citation_inserter.save(output)


def _extract_json(text):
    text = text.strip()
    if text.startswith("["):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return []


# ── 启动 ─────────────────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Zotero 文献自动插入 — Web 界面")
    parser.add_argument("--port", type=int, default=5000, help="服务端口（默认 5000）")
    parser.add_argument("--host", default="127.0.0.1", help="服务地址（默认 127.0.0.1）")
    args = parser.parse_args()

    print(f"启动 Zotero 文献自动插入 Web 界面...")
    print(f"请在浏览器中打开: http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=True)


if __name__ == "__main__":
    main()
