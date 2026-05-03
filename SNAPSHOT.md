# 项目快照

## 项目概述
Zotero 文献自动插入工具 — 将 Zotero 文献库中的参考文献自动插入到 Word 论文的合适位置。支持两种模式：命令行批量处理 和 Web 交互界面。

## 技术栈
- Python 3.9+
- `python-docx` — 读写 Word 文档
- `providers.py` — 多 LLM 提供商统一接口
- `requests` — Zotero 本地 API + LLM API
- `flask` — Web 界面后端

## 支持的 LLM 提供商
| 提供商 | 环境变量 | 说明 |
|--------|----------|------|
| DeepSeek | `DEEPSEEK_API_KEY` | 国内方便，便宜 |
| 通义千问 | `DASHSCOPE_API_KEY` | 阿里云，有免费额度 |
| 智谱 GLM | `ZHIPU_API_KEY` | 清华系 |
| MIMO | `MIMO_API_KEY` | 小米大模型 |
| OpenAI | `OPENAI_API_KEY` | 需海外访问 |
| Anthropic | `ANTHROPIC_API_KEY` | Claude |
| Ollama | 无需 Key | 本地运行 |

## 核心流程
1. 调用 Zotero 本地 API (`localhost:23119`) 获取文献元数据
2. 用 `python-docx` 解析 Word 文档段落
3. 分批发送段落到 LLM API，判断哪些段落需要引用哪些文献
4. 在段落末尾插入上标引用标记 `[1]`、`[1,2]`、`[1-3]`
5. 在文档末尾生成参考文献列表（支持 GB/T 7714、APA、MLA、IEEE）

## 文件结构
```
zotero-cite/
├── providers.py        # 多 LLM 提供商配置和统一调用接口
├── zotero_cite.py      # 命令行脚本（批量处理所有文献）
├── web_app.py          # Web 界面后端（Flask）
├── templates/
│   └── index.html      # Web 界面前端
├── requirements.txt    # 依赖
├── README.md           # 完整使用说明
└── SNAPSHOT.md         # 本文件
```

## 两种使用模式

### 模式一：命令行批量处理
```bash
# DeepSeek（推荐）
python zotero_cite.py your_paper.docx --provider deepseek --api-key YOUR_KEY

# 通义千问
python zotero_cite.py your_paper.docx --provider qwen --api-key YOUR_KEY

# 预览模式
python zotero_cite.py your_paper.docx --provider deepseek --api-key YOUR_KEY --dry-run
```

### 模式二：Web 交互界面
```bash
python web_app.py --port 5000
# 浏览器打开 http://127.0.0.1:5000
# 1. 选择 LLM 模型，输入 API Key
# 2. 浏览 Zotero 文献库，点击「分析最佳位置」
# 3. 确认位置后点击「插入此处」
# 4. 完成后点击「导出文档」
```

## 前置条件
- Zotero 桌面端运行中（本地 API 需要）
- 任意一个支持的 LLM 的 API Key

## 当前状态
命令行脚本和 Web 界面均已完成，支持 7 种 LLM 提供商。依赖已安装。
