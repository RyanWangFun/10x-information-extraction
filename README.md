# 10x Information Extraction System

> AI-powered personal information extraction system. Automatically filters, classifies, scores, and distills high-value content from multi-source feeds (RSS, YouTube, Web Clippings) into an Obsidian knowledge base.

[中文版](#中文说明)

---

## What It Does

This system runs autonomously (via macOS `launchd`), processing hundreds of articles per day through a two-stage AI pipeline:

**Stage 1 — Classification & Scoring**
- Matches articles against 16 interest categories (85 fine-grained topics)
- Scores each article using a transparent rubric: base score + bonus/penalty items
- Generates clean, clickbait-free titles and value-focused summaries

**Stage 2 — Deep Extraction** (for high-scoring articles)
- Entity extraction (companies, people, industries)
- Paragraph-level distillation
- "Hidden knowledge" mining — insights typically behind paywalls or buried in experience
- Golden quote extraction

The result: from ~500 daily inputs, only ~20 high-value articles reach the knowledge base — a **10x** signal-to-noise improvement.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Input Layer                               │
├──────────────┬──────────────────┬────────────────────────────┤
│  RSS Feeds   │  YouTube         │  Web Clippings             │
│  (feedparser)│  (transcript)    │  (Markdown inbox)          │
└──────┬───────┴────────┬─────────┴──────────┬─────────────────┘
       │                │                    │
       └────────────────┼────────────────────┘
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                 AI Processing Layer                          │
│                  (via OpenRouter API)                         │
├──────────────┬──────────────────┬────────────────────────────┤
│  Topic Match │  Quality Scoring │  Deep Extraction            │
│  (16 cats)   │  (+bonus/-penalty)│ (entities/quotes/insights) │
└──────┬───────┴────────┬─────────┴──────────┬─────────────────┘
       │                │                    │
       └────────────────┼────────────────────┘
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                   Output Layer                               │
├─────────────────────────────────────────────────────────────┤
│  Obsidian Markdown + DB Folder + Dataview                    │
│  (structured notes with metadata for multi-view dashboards)  │
└─────────────────────────────────────────────────────────────┘
```

## The Scoring Engine

The scoring system (`config/prompts.yaml`) is the core differentiator. It uses a transparent, auditable rubric:

| Type | Items | Examples |
|------|-------|---------|
| **Base** | 5 points | Any matched article starts here |
| **Bonus** (+1 each) | A-K | First-person experience, insider info, 5+ case studies, balanced perspectives, word count depth |
| **Penalty** (-1 to -3) | V-Z | One-sided review, pure tool listing, entire article sells something |

**Score = 5 + Σ(bonus) - Σ(penalty)**

Every score comes with a full breakdown showing which items triggered — no black-box ranking.

## Project Structure

```
.
├── src/
│   ├── main.py                # Entry point, concurrent feed processing
│   ├── core/models.py         # Article data model
│   ├── input/
│   │   ├── rss_fetcher.py     # RSS/Atom feed parser
│   │   ├── youtube_fetcher.py # YouTube transcript extraction
│   │   └── clipper_fetcher.py # Web clipping inbox scanner
│   ├── processing/
│   │   ├── classifier.py      # AI classification + scoring
│   │   ├── extractor.py       # Deep extraction (Stage 2)
│   │   └── llm_client.py      # OpenRouter API client
│   ├── output/
│   │   └── obsidian_writer.py # Markdown output with YAML frontmatter
│   ├── storage/
│   │   └── json_storage.py    # Dedup + raw data backup
│   └── utils/
│       ├── logger.py          # Logging utilities
│       └── watcher.py         # File system watcher for deep extraction
├── scripts/
│   ├── auto_article_generator.py  # Automated article generation
│   ├── cleanup.py                 # Old article cleanup
│   ├── import_opml.py             # OPML feed import
│   └── run_cleanup.sh             # Cleanup shell script
├── config/
│   ├── prompts.yaml               # AI prompt definitions (scoring engine)
│   ├── feeds.json.example         # Feed sources template
│   └── settings.json.example      # System settings template
├── run_pipeline.sh                # Main automation script
├── com.ryan.100x.plist.example    # macOS launchd schedule template
├── requirements.txt
└── LICENSE
```

## Getting Started

### Prerequisites
- Python 3.10+
- An [OpenRouter](https://openrouter.ai/) API key

### Installation

```bash
git clone https://github.com/RyanWangFun/10x-information-extraction.git
cd 10x-information-extraction

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure
cp .env.example .env                          # Add your API key
cp config/feeds.json.example config/feeds.json # Add your RSS feeds
cp config/settings.json.example config/settings.json
```

### Run

```bash
# Manual run
python src/main.py

# Automated (macOS launchd — runs every hour)
cp com.ryan.100x.plist.example ~/Library/LaunchAgents/com.ryan.100x.plist
# Edit the plist to set your project path
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.ryan.100x.plist
```

## Tech Stack

- **Language**: Python 3.10+
- **AI Backend**: OpenRouter API (Claude / GPT models)
- **Feed Parsing**: feedparser, youtube-transcript-api
- **Concurrency**: concurrent.futures (10 parallel workers)
- **Output**: Obsidian-compatible Markdown with YAML frontmatter
- **Scheduling**: macOS launchd

## License

MIT

---

<a name="中文说明"></a>

## 中文说明

AI 驱动的个人信息萃取系统。从 RSS、YouTube、网页剪藏等多源信息中自动筛选、分类、打分、深度提炼高价值内容，输出到 Obsidian 知识库。

### 核心特点

- **双层 AI 流水线**：第一层分类打分，第二层深度萃取（实体、金句、水下信息）
- **透明评分引擎**：16 大类 85 细项话题匹配 + 11 项加分 / 5 项减分的公开评分规则
- **10 倍信噪比提升**：从每日 ~500 篇输入中筛选出 ~20 篇高价值内容
- **全自动运行**：通过 macOS launchd 每小时自动执行，零人工干预
- **Obsidian 原生输出**：结构化 Markdown + YAML frontmatter，支持 DB Folder / Dataview 多维展示

### 快速开始

```bash
git clone https://github.com/RyanWangFun/10x-information-extraction.git
cd 10x-information-extraction
pip install -r requirements.txt
cp .env.example .env  # 填入 OpenRouter API Key
cp config/feeds.json.example config/feeds.json  # 配置你的信息源
python src/main.py
```
