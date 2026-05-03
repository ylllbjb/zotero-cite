# Zotero 文献自动插入工具

自动将 Zotero 文献库中的参考文献插入到 Word 论文的合适位置。支持两种模式：**命令行批量处理** 和 **Web 交互界面**（浏览文献库，一键插入）。

支持 7 种大模型：DeepSeek、通义千问、智谱 GLM、MIMO、OpenAI、Claude、Ollama。

## 工作原理

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Word 论文   │────▶│              │────▶│  Word 论文   │
│  (无引用)    │     │  zotero_cite │     │  (含引用)    │
└─────────────┘     │     .py      │     └─────────────┘
                    │              │
┌─────────────┐     │  ┌────────┐  │     ┌─────────────┐
│   Zotero    │────▶│  │  LLM   │  │────▶│  参考文献    │
│   文献库    │     │  │  API   │  │     │   列表      │
└─────────────┘     │  └────────┘  │     └─────────────┘
                    └──────────────┘
```

1. **获取文献库** — 通过 Zotero 本地 API 读取所有文献元数据
2. **解析论文** — 提取 Word 文档中的段落和章节结构
3. **语义匹配** — 调用大模型分析每个段落，判断应引用哪些文献
4. **插入引用** — 在段落末尾插入上标引用标记 `[1]`、`[1,2]`、`[1-3]`
5. **生成参考文献** — 在文档末尾按指定格式生成参考文献列表

## 环境要求

- Python 3.9+
- Zotero 桌面端（需保持运行状态）
- 任意大模型的 API Key

## 安装

```bash
cd zotero-cite
pip install -r requirements.txt
```

## 支持的 LLM 提供商

| 提供商 | `--provider` 值 | API Key 环境变量 | 获取地址 | 说明 |
|--------|----------------|-----------------|----------|------|
| **DeepSeek** | `deepseek` | `DEEPSEEK_API_KEY` | platform.deepseek.com | 国内方便，便宜，推荐 |
| 通义千问 | `qwen` | `DASHSCOPE_API_KEY` | dashscope.console.aliyun.com | 阿里云，有免费额度 |
| 智谱 GLM | `glm` | `ZHIPU_API_KEY` | open.bigmodel.cn | 清华系，有免费额度 |
| MIMO | `mimo` | `MIMO_API_KEY` | — | 小米大模型 |
| OpenAI | `openai` | `OPENAI_API_KEY` | platform.openai.com | 需海外访问 |
| Anthropic | `anthropic` | `ANTHROPIC_API_KEY` | console.anthropic.com | Claude |
| Ollama | `ollama` | 无需 Key | 本地运行 | 需本地安装 Ollama |

---

## 命令行用法

### 基本用法

```bash
# DeepSeek（推荐）
python zotero_cite.py your_paper.docx --provider deepseek --api-key YOUR_KEY

# 通义千问
python zotero_cite.py your_paper.docx --provider qwen --api-key YOUR_KEY

# Ollama（本地，无需 Key）
python zotero_cite.py your_paper.docx --provider ollama
```

### 完整参数

```bash
python zotero_cite.py <论文文件> [选项]
```

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `docx` | Word 文档路径（必填） | — |
| `--provider` | LLM 提供商 | `deepseek` |
| `--api-key` | API Key | 读取对应环境变量 |
| `--model` | 模型名称 | 各提供商默认模型 |
| `--style` | 参考文献格式 | `GB/T 7714` |
| `--batch-size` | 每批处理的段落数 | `5` |
| `--limit` | 从 Zotero 获取的最大文献数 | `100` |
| `--output` | 输出文件路径 | `原文件名_cited.docx` |
| `--dry-run` | 只显示匹配结果，不修改文档 | `false` |

### 使用示例

```bash
# 使用 DeepSeek + GB/T 7714 格式（推荐组合）
python zotero_cite.py 论文.docx --provider deepseek --api-key sk-xxx

# 使用通义千问 + APA 格式
python zotero_cite.py 论文.docx --provider qwen --api-key sk-xxx --style APA

# 先预览，不修改文档
python zotero_cite.py 论文.docx --provider deepseek --api-key sk-xxx --dry-run

# 使用环境变量设置 Key（不用每次输入）
export DEEPSEEK_API_KEY=sk-xxx
python zotero_cite.py 论文.docx --provider deepseek

# 指定输出路径
python zotero_cite.py 论文.docx --provider deepseek --api-key sk-xxx --output 论文_已引用.docx
```

### 参考文献格式

| 格式 | 说明 | 适用场景 |
|------|------|----------|
| `GB/T 7714` | 中国国家标准 | 中文论文（默认） |
| `APA` | 美国心理学会格式 | 社会科学类英文论文 |
| `MLA` | 现代语言协会格式 | 人文学科英文论文 |
| `IEEE` | 电气电子工程师学会格式 | 工程技术类英文论文 |

### 输出示例

```
论文文件: 论文.docx
LLM 提供商: DeepSeek
模型: deepseek-chat
引用格式: GB/T 7714

正在获取 Zotero 文献库...
获取到 15 篇文献

文献列表:
  [1] Smith, J (2023) - Deep Learning for NLP
  [2] Li, W (2022) - Transformer Architecture Survey
  [3] Wang, X (2024) - Large Language Models Review
  ...

正在解析论文...
共 45 个段落，其中 32 个内容段落

正在进行语义匹配（这可能需要一些时间）...
  处理第 1/7 批段落...
  处理第 2/7 批段落...
  ...
找到 12 个需要插入引用的段落

匹配结果:
  段落 3: "近年来，深度学习技术在自然语言处理领域取得了显著进展..."
    -> [1] Smith, J (2023) - Deep Learning for NLP
    -> [2] Li, W (2022) - Transformer Architecture Survey
  段落 8: "大型语言模型通过大规模预训练展现出了强大的泛化能力..."
    -> [3] Wang, X (2024) - Large Language Models Review
  ...

正在插入引用标记...
正在添加参考文献列表（8 篇）...

完成！已保存到: 论文_cited.docx
```

---

## Web 交互界面（推荐）

浏览 Zotero 文献库，发现合适文献后一键插入到论文中。

### 启动

```bash
python web_app.py --port 5000
```

然后在浏览器中打开 `http://127.0.0.1:5000`

### 使用流程

1. **初始化** — 选择 LLM 模型，输入 Word 文档路径和 API Key
2. **浏览文献库** — 左侧面板展示所有 Zotero 文献，支持搜索
3. **分析位置** — 点击文献旁的「分析最佳位置」按钮，AI 会推荐最相关的段落
4. **插入引用** — 确认位置后点击「插入此处」，引用自动插入到文档
5. **导出文档** — 完成后点击「导出最终文档」，生成带引用的 Word 文件

### Web 界面参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--port` | 服务端口 | `5000` |
| `--host` | 服务地址 | `127.0.0.1` |

### 功能特点

- 支持 7 种 LLM，网页内直接切换
- 文献库实时搜索（按标题、作者、标签）
- AI 分析每个文献的最佳引用位置（显示 1-3 个推荐）
- 显示推荐理由和相关度（高度/中度/低度）
- 文档预览，高亮已有引用的段落
- 可随时移除已插入的引用
- 实时更新引用计数

---

## 文件结构

```
zotero-cite/
├── providers.py        # 多 LLM 提供商配置和统一调用接口
├── zotero_cite.py      # 命令行脚本（批量处理）
├── web_app.py          # Web 界面后端（Flask）
├── templates/
│   └── index.html      # Web 界面前端
├── requirements.txt    # Python 依赖
├── README.md           # 本说明文档
└── SNAPSHOT.md         # 项目快照（快速了解项目）
```

## 注意事项

1. **Zotero 必须运行** — 脚本通过 Zotero 本地 API（localhost:23119）获取文献，请确保 Zotero 桌面端已启动
2. **不会覆盖原文** — 输出文件默认以 `_cited` 后缀命名，原文件保持不变
3. **建议先用 dry-run** — 首次使用建议加 `--dry-run` 参数预览匹配结果
4. **API 费用** — 每批段落会调用一次 API，论文较长时请注意用量（DeepSeek 很便宜）
5. **匹配质量** — 语义匹配依赖大模型的理解能力，建议人工检查插入结果

## 故障排除

| 问题 | 解决方案 |
|------|----------|
| `无法连接到 Zotero 本地 API` | 确保 Zotero 桌面端正在运行 |
| `请设置 API Key` | 通过 `--api-key` 或对应环境变量设置 |
| `无法连接到 LLM API` | 检查网络连接和 API 地址是否正确 |
| 引用位置不准确 | 尝试减小 `--batch-size`（如 3）提高精度 |
| 参考文献格式不正确 | 检查 Zotero 中的文献元数据是否完整 |
| Ollama 无法连接 | 确保 Ollama 已启动，运行 `ollama serve` |
