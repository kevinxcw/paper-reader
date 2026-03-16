# Paper Reader

AI-powered academic paper analysis and summarization tool.

> **中文**: [README.zh_CN.md](README.zh_CN.md) - 查看中文版本

## As a Claude Code Skill

This project can be used as a **Claude Code Skill** that runs a specialized paper-reading subagent. When installed, you can simply tell Claude Code to:

- "Read and analyze this paper"
- "Summarize the key findings"
- "Extract citations and their relevance"
- "Generate a citation graph"

The skill handles PDF parsing, LLM-powered summarization, citation analysis, and more - all automatically.

## Features

- **Multi-format Support**: Parse PDF, HTML and other paper formats
- **Smart Summarization**: Extract core content and generate structured summaries
- **Citation Tracking**: Automatically identify and analyze citation relationships
- **Citation Analysis**: Use LLM to analyze citation relevance, identify key references with titles and arXiv links
- **Formula Explanation**: Explain all formulas and functions with detailed variable definitions
- **Figure Extraction**: Detect and extract figures and tables from papers
- **Citation Graph**: Generate visualization of paper citation relationships
- **GitHub Integration**: Automatically extract GitHub repository code linked to papers
- **Markdown Optimization**: Auto-fix Markdown formatting (inline symbol spacing, CJK spacing)
- **Multi-model Support**: Support OpenAI, Anthropic, MiniMax and other LLMs

## Installation

### Prerequisites

- Python 3.11+
- uv package manager

### Installation Steps

```bash
# 1. Clone the repository
git clone <repository-url>
cd paper-reader/scripts

# 2. Install dependencies with uv
uv pip install -e .
```

## Configuration

### Environment Variables

Create a `.env` file in the project root:

```bash
# Anthropic Configuration (Recommended - Default)
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key
ANTHROPIC_MODEL=claude-sonnet-4-20250514

# OpenAI Configuration (Optional)
OPENAI_API_KEY=sk-your-openai-key
OPENAI_MODEL=gpt-4o

# MiniMax Configuration (Optional)
MINIMAX_API_KEY=your-minimax-key
MINIMAX_GROUP_ID=your-group-id

# Default Model (Optional, auto-detected based on API_KEY)
DEFAULT_MODEL=claude-sonnet-4-20250514

# Other Configuration
OUTPUT_DIR=~/paper_reader_output
INCLUDE_FIGURES=true
MAX_PAGES_PER_CHUNK=10
CONCURRENCY=4
```

### Configuration Reference

| Environment Variable | Description | Default |
|---------------------|-------------|---------|
| `ANTHROPIC_API_KEY` | Anthropic API Key | Auto-detect |
| `ANTHROPIC_MODEL` | Anthropic Model | `claude-sonnet-4-20250514` |
| `OPENAI_API_KEY` | OpenAI API Key | Auto-detect |
| `OPENAI_MODEL` | OpenAI Model | `gpt-4o` |
| `MINIMAX_API_KEY` | MiniMax API Key | - |
| `MINIMAX_GROUP_ID` | MiniMax Group ID | - |
| `DEFAULT_MODEL` | Default LLM Model | Auto-detect |
| `VISION_MODEL` | Vision Understanding Model | Same as DEFAULT_MODEL |
| `OUTPUT_DIR` | Output Directory | `~/paper_reader_output` |
| `INCLUDE_FIGURES` | Include Figure Analysis | `true` |
| `MAX_PAGES_PER_CHUNK` | Max Pages Per Batch | `10` |
| `CONCURRENCY` | Concurrent Tasks | `4` |

### Model Priority

1. **Anthropic** (Default): Uses `ANTHROPIC_API_KEY` + `ANTHROPIC_MODEL`
2. **OpenAI**: Uses `OPENAI_API_KEY` + `OPENAI_MODEL`
3. **MiniMax**: Fallback option

## Usage

### Command Line

```bash
# Basic usage - specify paper path
paper-reader /path/to/your_paper.pdf

# Specify output path
paper-reader /path/to/your_paper.pdf -o ./output/

# Specify model
paper-reader /path/to/your_paper.pdf -m gpt-4o

# Adjust temperature
paper-reader /path/to/your_paper.pdf -t 0.5

# Enable verbose logging
paper-reader /path/to/your_paper.pdf -v
```

### Python API

```python
from pathlib import Path
from src.agent import PaperAgent

# Initialize Agent
agent = PaperAgent(
    model="minimax/MiniMax-M2.5",  # Using MiniMax model
    temperature=0.7
)

# Analyze paper - use absolute or relative path
paper_path = Path("./your_paper.pdf")
output_path = Path("./output/summary.md")

summary = agent.read_and_summarize(paper_path, output_path)

# Access summary content
print(f"Title: {summary.title}")
print(f"Abstract: {summary.abstract}")
print(f"Key Findings: {summary.key_findings}")
```

### Using UniversalParser (Multi-format Support)

```python
from pathlib import Path
from src.parsers import UniversalParser

# Parse PDF or HTML
parser = UniversalParser()

# Parse PDF
result = parser.parse(Path("paper.pdf"))

# Parse HTML
result = parser.parse(Path("paper.html"))

print(result.title)
print(result.text)
print(result.sections)
```

### Citation Graph Generation

```python
from src.analysis.citation_tracker import CitationTracker
from src.analysis.citation_graph import CitationGraphVisualizer

# Extract citations
tracker = CitationTracker()
tracker.extract_citations(paper_text)

# Generate graph
visualizer = CitationGraphVisualizer()
graph = visualizer.build_graph_from_tracker(tracker, "Paper Title")

# Generate Mermaid diagram
mermaid = visualizer.generate_mermaid(graph)
print(mermaid)

# Generate HTML visualization
html = visualizer.generate_html(graph, Path("citation_graph.html"))
```

## Output Format

The generated Markdown summary includes:

```markdown
# Paper Title

## Abstract
Overview of paper's core content

## Introduction
Research background and problem definition

## Key Innovations
Main contributions of the paper

## Core Techniques
Methods and techniques employed

## Experimental Results
Performance metrics and comparison data

## Discussion
Results analysis and limitations

## Conclusion
Research summary and future work

## Datasets
Datasets used

## Metrics
Evaluation methods

## Tables
Important data tables

## Figures
Figure descriptions

## Related Citation Analysis
Key references with titles, authors, arXiv links, and relevance scores
```

## Project Structure

```
paper-reader/
├── scripts/               # Project root
│   ├── src/
│   │   ├── agent/           # Agent core
│   │   │   ├── paper_agent.py
│   │   │   └── github_integration.py  # GitHub integration
│   │   ├── analysis/        # Analysis modules
│   │   │   ├── citation_tracker.py    # Citation tracking
│   │   │   ├── citation_analyzer.py   # Citation analysis
│   │   │   ├── citation_graph.py      # Citation graph
│   │   │   ├── figure_analyzer.py     # Figure analysis
│   │   │   └── result_extractor.py    # Result extraction
│   │   ├── llm/            # LLM integration
│   │   │   ├── client.py
│   │   │   └── multi_turn.py
│   │   ├── parsers/        # Parsers
│   │   │   ├── pdf_parser.py
│   │   │   ├── html_parser.py
│   │   │   ├── section_detector.py
│   │   │   ├── figure_detector.py
│   │   │   └── ...
│   │   ├── output/         # Output generation
│   │   │   └── markdown_generator.py
│   │   ├── prompts/        # Prompts
│   │   ├── config.py      # Configuration
│   │   └── cli.py         # CLI
│   ├── tests/             # Tests
│   ├── paper_reader.py  # CLI entry point
│   └── pyproject.toml
├── error_example/         # Example files with issues
├── SKILL.md               # Claude Code Skill config
└── README.md
```

## Testing

```bash
# Run all tests
uv run pytest tests/ -v

# Run with coverage
uv run pytest tests/ --cov=src --cov-report=term-missing
```

## Supported Models

| Model | Provider | Description |
|-------|----------|-------------|
| `minimax/MiniMax-M2.5` | MiniMax | Default model |
| `gpt-4o` | OpenAI | GPT-4 |
| `gpt-4o-mini` | OpenAI | GPT-4 Mini |
| `claude-3-5-sonnet` | Anthropic | Claude |
| Other litellm supported models | - | See litellm docs |

## Dependencies

- **PDF Parsing**: pypdf, pdfplumber, PyMuPDF
- **LLM**: litellm, openai, anthropic
- **Data Processing**: pydantic, tiktoken
- **HTML Parsing**: beautifulsoup4
- **Image Processing**: Pillow
- **HTTP**: requests
- **CLI**: click

## Claude Code Integration

### As Subagent

When Claude Code encounters a paper reading task, it automatically triggers the `paper-reading` skill.

Usage:

```bash
# Run wrapper script directly
uv run python paper_reader.py /path/to/your_paper.pdf

# Specify output
uv run python paper_reader.py /path/to/your_paper.pdf -o ./output/summary.md

# Specify model
uv run python paper_reader.py /path/to/your_paper.pdf -m minimax/MiniMax-M2.5

# Verbose output
uv run python paper_reader.py /path/to/your_paper.pdf -v
```

### Skill Triggers

The agent is automatically invoked when you say to Claude Code:
- "Read this paper"
- "Analyze this PDF"
- "Summarize this paper"
- "Extract citations"
- "Generate citation graph"

## License

MIT License
