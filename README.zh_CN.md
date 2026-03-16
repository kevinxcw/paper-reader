# Paper Reader

AI 驱动的学术论文阅读与摘要生成工具。

> **English**: [README.md](README.md) - View English version

## 作为 Claude Code Skill

本项目可作为 **Claude Code Skill** 使用，运行一个专业的论文阅读 Subagent。安装后，你可以直接告诉 Claude Code：

- "阅读并分析这篇论文"
- "总结主要发现"
- "提取引用及其相关性"
- "生成引用图谱"

该 skill 自动处理 PDF 解析、LLM 驱动的摘要生成、引用分析等功能。

## 功能特性

- **多格式支持**: PDF、HTML 等论文格式解析
- **智能摘要**: 自动提取论文核心内容，生成结构化摘要
- **引用跟踪**: 自动识别和分析论文中的引用关系
- **引用分析**: 使用 LLM 分析引文相关性，识别关键参考文献（含标题、作者、arXiv 链接）
- **公式解释**: 对论文中的公式和函数进行详细解释，标注变量含义
- **图表提取**: 检测并提取论文中的图表
- **引用图谱**: 生成论文引用关系可视化图谱
- **GitHub 项目集成**: 自动提取论文关联的 GitHub 仓库代码，辅助理解论文核心算法
- **Markdown 优化**: 自动修复 Markdown 格式（行内符号空格、中英文间距）
- **多模型支持**: 支持 OpenAI、Anthropic、MiniMax 等多种 LLM

## 安装

### 前置要求

- Python 3.11+
- uv 包管理器

### 安装步骤

```bash
# 1. 克隆项目
git clone <repository-url>
cd paper-reader/scripts

# 2. 使用 uv 安装依赖
uv pip install -e .
```

## 配置

### 环境变量

在项目根目录创建 `.env` 文件：

```bash
# Anthropic 配置 (推荐 - 默认)
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key
ANTHROPIC_MODEL=claude-sonnet-4-20250514

# OpenAI 配置 (可选)
OPENAI_API_KEY=sk-your-openai-key
OPENAI_MODEL=gpt-4o

# MiniMax 配置 (可选)
MINIMAX_API_KEY=your-minimax-key
MINIMAX_GROUP_ID=your-group-id

# 默认模型设置 (可选，会根据 API_KEY 自动检测)
DEFAULT_MODEL=claude-sonnet-4-20250514

# 其他配置
OUTPUT_DIR=~/paper_reader_output
INCLUDE_FIGURES=true
MAX_PAGES_PER_CHUNK=10
CONCURRENCY=4
```

### 配置说明

| 环境变量 | 说明 | 默认值 |
|---------|------|-------|
| `ANTHROPIC_API_KEY` | Anthropic API Key | 自动检测 |
| `ANTHROPIC_MODEL` | Anthropic 模型 | `claude-sonnet-4-20250514` |
| `OPENAI_API_KEY` | OpenAI API Key | 自动检测 |
| `OPENAI_MODEL` | OpenAI 模型 | `gpt-4o` |
| `MINIMAX_API_KEY` | MiniMax API Key | - |
| `MINIMAX_GROUP_ID` | MiniMax Group ID | - |
| `DEFAULT_MODEL` | 默认使用的 LLM 模型 | 自动检测 |
| `VISION_MODEL` | 视觉理解模型 | 同 DEFAULT_MODEL |
| `OUTPUT_DIR` | 输出目录 | `~/paper_reader_output` |
| `INCLUDE_FIGURES` | 是否包含图表分析 | `true` |
| `MAX_PAGES_PER_CHUNK` | 每批次处理的最大页数 | `10` |
| `CONCURRENCY` | 并发处理数 | `4` |

### 模型优先级

1. **Anthropic** (默认): 使用 `ANTHROPIC_API_KEY` + `ANTHROPIC_MODEL`
2. **OpenAI**: 使用 `OPENAI_API_KEY` + `OPENAI_MODEL`
3. **MiniMax**: 备用选项

## 使用方法

### 命令行调用

```bash
# 基本用法 - 指定论文路径
paper-reader /path/to/your_paper.pdf

# 指定输出路径
paper-reader /path/to/your_paper.pdf -o ./output/

# 指定模型
paper-reader /path/to/your_paper.pdf -m gpt-4o

# 调整温度参数
paper-reader /path/to/your_paper.pdf -t 0.5

# 启用详细日志
paper-reader /path/to/your_paper.pdf -v
```

### Python API 调用

```python
from pathlib import Path
from src.agent import PaperAgent

# 初始化 Agent
agent = PaperAgent(
    model="minimax/MiniMax-M2.5",  # 使用 MiniMax 模型
    temperature=0.7
)

# 分析论文 - 使用绝对路径或相对于当前目录的路径
paper_path = Path("./your_paper.pdf")
output_path = Path("./output/summary.md")

summary = agent.read_and_summarize(paper_path, output_path)

# 访问摘要内容
print(f"Title: {summary.title}")
print(f"Abstract: {summary.abstract}")
print(f"Key Findings: {summary.key_findings}")
```

### 使用 UniversalParser (支持多种格式)

```python
from pathlib import Path
from src.parsers import UniversalParser

# 解析 PDF 或 HTML
parser = UniversalParser()

# 解析 PDF
result = parser.parse(Path("paper.pdf"))

# 解析 HTML
result = parser.parse(Path("paper.html"))

print(result.title)
print(result.text)
print(result.sections)
```

### 引用图谱生成

```python
from src.analysis.citation_tracker import CitationTracker
from src.analysis.citation_graph import CitationGraphVisualizer

# 提取引用
tracker = CitationTracker()
tracker.extract_citations(paper_text)

# 生成图谱
visualizer = CitationGraphVisualizer()
graph = visualizer.build_graph_from_tracker(tracker, "Paper Title")

# 生成 Mermaid 图
mermaid = visualizer.generate_mermaid(graph)
print(mermaid)

# 生成 HTML 可视化
html = visualizer.generate_html(graph, Path("citation_graph.html"))
```

## 输出格式

生成的 Markdown 摘要包含以下部分：

```markdown
# 论文标题

## 摘要 (Abstract)
论文的核心内容概述

## 引言 (Introduction)
研究背景和问题定义

## 创新点 (Key Innovations)
论文的主要贡献

## 核心技术 (Core Techniques)
采用的方法和技术

## 实验结果 (Experimental Results)
性能指标和对比数据

## 讨论 (Discussion)
结果分析和局限性

## 结论 (Conclusion)
研究总结和未来工作

## 数据集 (Datasets)
使用的数据集

## 评估指标 (Metrics)
评估方法

## 表格 (Tables)
重要数据表格

## 图表 (Figures)
重要图表说明
```

## 项目结构

```
paper-reader/
├── scripts/               # 项目主目录
│   ├── src/
│   │   ├── agent/           # Agent 核心
│   │   │   ├── paper_agent.py
│   │   │   └── github_integration.py  # GitHub 集成
│   │   ├── analysis/        # 分析模块
│   │   │   ├── citation_tracker.py    # 引用跟踪
│   │   │   ├── citation_analyzer.py    # 引用分析
│   │   │   ├── citation_graph.py      # 引用图谱
│   │   │   ├── figure_analyzer.py     # 图表分析
│   │   │   └── result_extractor.py    # 结果提取
│   │   ├── llm/            # LLM 集成
│   │   │   ├── client.py
│   │   │   └── multi_turn.py
│   │   ├── parsers/        # 解析器
│   │   │   ├── pdf_parser.py
│   │   │   ├── html_parser.py
│   │   │   ├── section_detector.py
│   │   │   ├── figure_detector.py
│   │   │   └── ...
│   │   ├── output/         # 输出生成
│   │   │   └── markdown_generator.py
│   │   ├── prompts/        # 提示词
│   │   ├── config.py      # 配置
│   │   └── cli.py         # 命令行
│   ├── tests/             # 测试
│   ├── paper_reader.py  # CLI 入口
│   └── pyproject.toml
├── error_example/         # 问题示例
├── SKILL.md               # Claude Code Skill 配置
└── README.md
```

## 测试

```bash
# 运行所有测试
uv run pytest tests/ -v

# 运行测试并查看覆盖率
uv run pytest tests/ --cov=src --cov-report=term-missing
```

## 支持的模型

| 模型 | 提供商 | 说明 |
|------|--------|------|
| `minimax/MiniMax-M2.5` | MiniMax | 默认模型 |
| `gpt-4o` | OpenAI | GPT-4 |
| `gpt-4o-mini` | OpenAI | GPT-4 Mini |
| `claude-3-5-sonnet` | Anthropic | Claude |
| 其他 litellm 支持的模型 | - | 查看 litellm 文档 |

## 依赖

- **PDF 解析**: pypdf, pdfplumber, PyMuPDF
- **LLM**: litellm, openai, anthropic
- **数据处理**: pydantic, tiktoken
- **HTML 解析**: beautifulsoup4
- **图像处理**: Pillow
- **HTTP 请求**: requests
- **CLI**: click

## Claude Code 集成

### 作为 Subagent 调用

当 Claude Code 遇到论文阅读任务时，会自动触发 `paper-reading` skill。

使用方法：

```bash
# 直接运行 wrapper 脚本
uv run python paper_reader.py /path/to/your_paper.pdf

# 指定输出
uv run python paper_reader.py /path/to/your_paper.pdf -o ./output/summary.md

# 指定模型
uv run python paper_reader.py /path/to/your_paper.pdf -m minimax/MiniMax-M2.5

# 详细输出
uv run python paper_reader.py /path/to/your_paper.pdf -v
```

### Skill 触发条件

当您对 Claude Code 说以下内容时会自动调用此 agent：
- "阅读这篇论文"
- "分析这个 PDF"
- "总结这篇论文"
- "提取引用"
- "生成引用图谱"

## 许可证

MIT License
