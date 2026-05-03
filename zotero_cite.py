"""
Zotero 文献自动插入脚本
从 Zotero 本地 API 获取文献库，用大模型语义匹配，自动在 Word 文档中插入引用。
支持 DeepSeek、OpenAI、Claude、通义千问、智谱 GLM、MIMO、Ollama。
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

import requests
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn

from providers import LLMClient, PROVIDERS, get_provider_config


# ── Zotero 本地 API ──────────────────────────────────────────────────────────

class ZoteroFetcher:
    """从 Zotero 桌面端本地 API 获取文献库"""

    BASE_URL = "http://localhost:23119"

    def __init__(self, limit=100):
        self.limit = limit

    def fetch_items(self):
        """获取所有文献条目"""
        url = f"{self.BASE_URL}/api/users/0/items"
        params = {"format": "json", "limit": self.limit, "itemType": "-attachment || note"}
        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
        except requests.ConnectionError:
            print("错误：无法连接到 Zotero 本地 API。请确保 Zotero 桌面端正在运行。")
            sys.exit(1)
        except requests.RequestException as e:
            print(f"错误：请求 Zotero API 失败：{e}")
            sys.exit(1)

        raw_items = resp.json()
        references = []
        for i, item in enumerate(raw_items, 1):
            data = item.get("data", {})
            if data.get("itemType") in ("attachment", "note"):
                continue
            ref = {
                "id": i,
                "key": data.get("key", ""),
                "itemType": data.get("itemType", ""),
                "title": data.get("title", ""),
                "abstractNote": data.get("abstractNote", ""),
                "creators": self._format_creators(data.get("creators", [])),
                "date": data.get("date", ""),
                "DOI": data.get("DOI", ""),
                "url": data.get("url", ""),
                "tags": [t.get("tag", "") for t in data.get("tags", [])],
                "publicationTitle": data.get("publicationTitle", ""),
                "volume": data.get("volume", ""),
                "issue": data.get("issue", ""),
                "pages": data.get("pages", ""),
                "publisher": data.get("publisher", ""),
                "place": data.get("place", ""),
                "ISBN": data.get("ISBN", ""),
                "ISSN": data.get("ISSN", ""),
            }
            references.append(ref)
        return references

    @staticmethod
    def _format_creators(creators):
        result = []
        for c in creators:
            if c.get("creatorType") == "author":
                if "name" in c:
                    result.append(c["name"])
                elif "lastName" in c:
                    name = c["lastName"]
                    if "firstName" in c:
                        name = f"{c['lastName']}, {c['firstName']}"
                    result.append(name)
        return result


# ── 参考文献格式化 ────────────────────────────────────────────────────────────

def format_reference(ref, style="GB/T 7714"):
    authors = ref["creators"]
    title = ref["title"]
    year = _extract_year(ref["date"])
    journal = ref["publicationTitle"]
    volume = ref["volume"]
    issue = ref["issue"]
    pages = ref["pages"]
    doi = ref["DOI"]
    publisher = ref["publisher"]
    place = ref["place"]

    if style == "GB/T 7714":
        return _format_gb7714(authors, title, year, journal, volume, issue, pages, doi, publisher, place)
    elif style == "APA":
        return _format_apa(authors, title, year, journal, volume, issue, pages, doi)
    elif style == "MLA":
        return _format_mla(authors, title, year, journal, volume, issue, pages, doi)
    elif style == "IEEE":
        return _format_ieee(authors, title, year, journal, volume, issue, pages, doi)
    else:
        return _format_gb7714(authors, title, year, journal, volume, issue, pages, doi, publisher, place)


def _extract_year(date_str):
    if not date_str:
        return ""
    match = re.search(r"\d{4}", date_str)
    return match.group(0) if match else date_str


def _format_authors_gb7714(authors):
    if not authors:
        return ""
    if len(authors) <= 3:
        return ", ".join(authors)
    return ", ".join(authors[:3]) + ", 等"


def _format_gb7714(authors, title, year, journal, volume, issue, pages, doi, publisher, place):
    author_str = _format_authors_gb7714(authors)
    if journal:
        parts = [f"{author_str}. {title}[J]. {journal},"]
        if year:
            parts[-1] += f" {year}"
        if volume:
            parts[-1] += f", {volume}"
        if issue:
            parts[-1] += f"({issue})"
        if pages:
            parts[-1] += f": {pages}"
        parts[-1] += "."
        if doi:
            parts[-1] += f" DOI: {doi}."
        return "".join(parts)
    elif publisher:
        loc = f"{place}: " if place else ""
        return f"{author_str}. {title}[M]. {loc}{publisher}, {year}." if year else f"{author_str}. {title}[M]. {loc}{publisher}."
    else:
        return f"{author_str}. {title}. {year}." if year else f"{author_str}. {title}."


def _format_apa(authors, title, year, journal, volume, issue, pages, doi):
    if not authors:
        author_str = ""
    elif len(authors) == 1:
        author_str = authors[0]
    elif len(authors) == 2:
        author_str = f"{authors[0]} & {authors[1]}"
    else:
        author_str = f"{authors[0]} et al."
    year_str = f"({year})" if year else "(n.d.)"
    if journal:
        result = f"{author_str} {year_str}. {title}. *{journal}*"
        if volume:
            result += f", *{volume}*"
        if issue:
            result += f"({issue})"
        if pages:
            result += f", {pages}"
        result += "."
        if doi:
            result += f" https://doi.org/{doi}"
        return result
    else:
        return f"{author_str} {year_str}. *{title}*."


def _format_mla(authors, title, year, journal, volume, issue, pages, doi):
    if not authors:
        author_str = ""
    elif len(authors) == 1:
        author_str = authors[0]
    elif len(authors) == 2:
        author_str = f"{authors[0]} and {authors[1]}"
    else:
        author_str = f"{authors[0]} et al."
    if journal:
        result = f'{author_str}. "{title}." *{journal}*'
        if volume:
            result += f", vol. {volume}"
        if issue:
            result += f", no. {issue}"
        if year:
            result += f", {year}"
        if pages:
            result += f", pp. {pages}"
        result += "."
        if doi:
            result += f" DOI: {doi}."
        return result
    else:
        return f"{author_str}. *{title}*. {year}." if year else f"{author_str}. *{title}*."


def _format_ieee(authors, title, year, journal, volume, issue, pages, doi):
    if not authors:
        author_str = ""
    elif len(authors) <= 6:
        author_str = ", ".join(authors)
    else:
        author_str = ", ".join(authors[:6]) + ", et al."
    if journal:
        result = f'{author_str}, "{title}," *{journal}*'
        if volume:
            result += f", vol. {volume}"
        if issue:
            result += f", no. {issue}"
        if pages:
            result += f", pp. {pages}"
        if year:
            result += f", {year}"
        result += "."
        if doi:
            result += f" DOI: {doi}."
        return result
    else:
        return f'{author_str}, "{title}," {year}.' if year else f'{author_str}, "{title}."'


# ── Word 文档解析 ─────────────────────────────────────────────────────────────

class DocParser:
    def __init__(self, docx_path):
        self.docx_path = docx_path
        self.doc = Document(docx_path)

    def get_paragraphs(self):
        paragraphs = []
        for i, para in enumerate(self.doc.paragraphs):
            text = para.text.strip()
            if text:
                style_name = para.style.name if para.style else ""
                paragraphs.append({
                    "index": i,
                    "text": text,
                    "style": style_name,
                    "is_heading": style_name.startswith("Heading") or style_name.startswith("标题"),
                })
        return paragraphs

    def get_document_text(self):
        return "\n\n".join(p["text"] for p in self.get_paragraphs())


# ── 语义匹配（支持多 LLM 提供商）──────────────────────────────────────────────

class CitationMatcher:
    """用大模型进行语义匹配，确定引用插入位置"""

    def __init__(self, provider="deepseek", api_key=None, model=None):
        self.llm = LLMClient(provider=provider, api_key=api_key, model=model)

    def match_references(self, paragraphs, references, batch_size=5):
        ref_summary = self._build_reference_summary(references)
        all_matches = []
        content_paragraphs = [p for p in paragraphs if not p["is_heading"]]
        batches = [content_paragraphs[i:i + batch_size] for i in range(0, len(content_paragraphs), batch_size)]

        for batch_idx, batch in enumerate(batches):
            print(f"  处理第 {batch_idx + 1}/{len(batches)} 批段落...")
            matches = self._match_batch(batch, ref_summary, paragraphs)
            all_matches.extend(matches)

        return all_matches

    def _build_reference_summary(self, references):
        lines = []
        for ref in references:
            authors = ", ".join(ref["creators"][:3]) if ref["creators"] else "未知作者"
            year = _extract_year(ref["date"])
            title = ref["title"]
            abstract = ref["abstractNote"][:200] if ref["abstractNote"] else ""
            tags = ", ".join(ref["tags"][:5]) if ref["tags"] else ""

            line = f"[{ref['id']}] {authors} ({year}). {title}"
            if abstract:
                line += f"\n    摘要: {abstract}"
            if tags:
                line += f"\n    标签: {tags}"
            lines.append(line)
        return "\n".join(lines)

    def _match_batch(self, batch, ref_summary, all_paragraphs):
        para_texts = []
        for p in batch:
            ctx_before = ""
            ctx_after = ""
            para_idx = p["index"]
            if para_idx > 0:
                ctx_before = all_paragraphs[para_idx - 1]["text"][:100]
            if para_idx < len(all_paragraphs) - 1:
                ctx_after = all_paragraphs[para_idx + 1]["text"][:100]

            para_texts.append(
                f"段落索引 {p['index']}:\n"
                f"  前文: {ctx_before}\n"
                f"  正文: {p['text']}\n"
                f"  后文: {ctx_after}"
            )

        system_prompt = "你是一个学术论文引用助手。只返回 JSON 格式的结果。"
        user_prompt = f"""请分析以下论文段落，判断哪些段落需要引用参考文献，以及应该引用哪些文献。

## 参考文献列表
{ref_summary}

## 论文段落
{chr(10).join(para_texts)}

## 任务
请分析每个段落的内容，判断是否有需要引用参考文献的地方。

## 输出格式
请严格返回 JSON 数组，每个元素表示一个需要插入引用的段落：
```json
[
  {{"paragraph_index": 段落索引, "reference_ids": [文献编号1, 文献编号2]}},
  ...
]
```
只返回确实需要引用的段落。如果整批段落都不需要引用，返回空数组 []。

注意：
- 只引用与段落内容直接相关的文献
- 不要过度引用，每个段落通常引用 1-3 篇文献即可
- 参考文献编号对应列表中的 [数字]"""

        try:
            text = self.llm.chat(system_prompt, user_prompt, max_tokens=2000)
            return self._extract_json(text)
        except Exception as e:
            print(f"  警告：API 调用失败：{e}")
            return []

    @staticmethod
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


# ── 引用插入器 ─────────────────────────────────────────────────────────────────

class CitationInserter:
    def __init__(self, docx_path):
        self.docx_path = docx_path
        self.doc = Document(docx_path)

    def insert_citations(self, matches):
        sorted_matches = sorted(matches, key=lambda m: m["paragraph_index"], reverse=True)
        for match in sorted_matches:
            para_idx = match["paragraph_index"]
            ref_ids = sorted(match["reference_ids"])
            if not ref_ids:
                continue
            if len(ref_ids) == 1:
                cite_text = f"[{ref_ids[0]}]"
            elif len(ref_ids) == 2:
                cite_text = f"[{ref_ids[0]},{ref_ids[1]}]"
            else:
                if ref_ids == list(range(ref_ids[0], ref_ids[-1] + 1)):
                    cite_text = f"[{ref_ids[0]}-{ref_ids[-1]}]"
                else:
                    cite_text = f"[{','.join(str(r) for r in ref_ids)}]"
            if para_idx < len(self.doc.paragraphs):
                para = self.doc.paragraphs[para_idx]
                run = para.add_run(cite_text)
                run.font.superscript = True
                run.font.size = Pt(10)

    def add_bibliography(self, references, cited_ids, style="GB/T 7714"):
        self.doc.add_page_break()
        heading = self.doc.add_heading("参考文献", level=1)
        sorted_refs = sorted([r for r in references if r["id"] in cited_ids], key=lambda r: r["id"])
        for ref in sorted_refs:
            ref_text = format_reference(ref, style)
            para = self.doc.add_paragraph(ref_text)
            para.paragraph_format.first_line_indent = Pt(-24)
            para.paragraph_format.left_indent = Pt(24)

    def save(self, output_path=None):
        if output_path is None:
            stem = Path(self.docx_path).stem
            suffix = Path(self.docx_path).suffix
            parent = Path(self.docx_path).parent
            output_path = parent / f"{stem}_cited{suffix}"
        self.doc.save(output_path)
        return output_path


# ── 主流程 ─────────────────────────────────────────────────────────────────────

def main():
    provider_names = list(PROVIDERS.keys())
    provider_desc = ", ".join(f"{k} ({v['name']})" for k, v in PROVIDERS.items())

    parser = argparse.ArgumentParser(
        description=f"Zotero 文献自动插入脚本\n支持的模型: {provider_desc}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("docx", help="Word 文档路径 (.docx)")
    parser.add_argument("--provider", default="deepseek", choices=provider_names,
                        help="LLM 提供商（默认 deepseek）")
    parser.add_argument("--api-key", help="API Key（也可通过对应环境变量设置）")
    parser.add_argument("--model", help="模型名称（默认使用各提供商的默认模型）")
    parser.add_argument("--style", default="GB/T 7714", choices=["GB/T 7714", "APA", "MLA", "IEEE"],
                        help="参考文献格式（默认 GB/T 7714）")
    parser.add_argument("--batch-size", type=int, default=5, help="每批处理的段落数（默认 5）")
    parser.add_argument("--limit", type=int, default=100, help="从 Zotero 获取的最大文献数（默认 100）")
    parser.add_argument("--output", help="输出文件路径（默认: 原文件名_cited.docx）")
    parser.add_argument("--dry-run", action="store_true", help="只显示匹配结果，不修改文档")

    args = parser.parse_args()

    # 检查文件
    docx_path = Path(args.docx)
    if not docx_path.exists():
        print(f"错误：文件不存在：{docx_path}")
        sys.exit(1)

    config = get_provider_config(args.provider)
    print(f"论文文件: {docx_path}")
    print(f"LLM 提供商: {config['name']}")
    print(f"模型: {args.model or config['default_model']}")
    print(f"引用格式: {args.style}")
    print()

    # 1. 获取 Zotero 文献库
    print("正在获取 Zotero 文献库...")
    fetcher = ZoteroFetcher(limit=args.limit)
    references = fetcher.fetch_items()
    print(f"获取到 {len(references)} 篇文献")
    if not references:
        print("错误：Zotero 中没有找到文献")
        sys.exit(1)
    print()

    print("文献列表:")
    for ref in references:
        authors = ", ".join(ref["creators"][:2]) if ref["creators"] else "未知"
        year = _extract_year(ref["date"])
        print(f"  [{ref['id']}] {authors} ({year}) - {ref['title']}")
    print()

    # 2. 解析 Word 文档
    print("正在解析论文...")
    doc_parser = DocParser(docx_path)
    paragraphs = doc_parser.get_paragraphs()
    content_paras = [p for p in paragraphs if not p["is_heading"]]
    print(f"共 {len(paragraphs)} 个段落，其中 {len(content_paras)} 个内容段落")
    print()

    # 3. 语义匹配
    print("正在进行语义匹配（这可能需要一些时间）...")
    matcher = CitationMatcher(
        provider=args.provider,
        api_key=args.api_key,
        model=args.model,
    )
    matches = matcher.match_references(paragraphs, references, batch_size=args.batch_size)
    print(f"找到 {len(matches)} 个需要插入引用的段落")
    print()

    if not matches:
        print("未找到需要插入引用的位置。")
        return

    print("匹配结果:")
    for match in matches:
        para_idx = match["paragraph_index"]
        ref_ids = match["reference_ids"]
        para_text = paragraphs[para_idx]["text"][:60]
        ref_titles = []
        for rid in ref_ids:
            for ref in references:
                if ref["id"] == rid:
                    ref_titles.append(f"[{rid}] {ref['title'][:30]}")
                    break
        print(f"  段落 {para_idx}: \"{para_text}...\"")
        for rt in ref_titles:
            print(f"    -> {rt}")
    print()

    if args.dry_run:
        print("(dry-run 模式，未修改文档)")
        return

    # 4. 插入引用
    print("正在插入引用标记...")
    inserter = CitationInserter(docx_path)
    inserter.insert_citations(matches)

    # 5. 添加参考文献列表
    cited_ids = set()
    for match in matches:
        cited_ids.update(match["reference_ids"])
    print(f"正在添加参考文献列表（{len(cited_ids)} 篇）...")
    inserter.add_bibliography(references, cited_ids, style=args.style)

    # 6. 保存
    output_path = inserter.save(args.output)
    print(f"\n完成！已保存到: {output_path}")


if __name__ == "__main__":
    main()
