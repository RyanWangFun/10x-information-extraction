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

> AI 驱动的个人信息萃取系统。从 RSS、YouTube、网页剪藏等多源信息中自动筛选、分类、打分、深度提炼高价值内容，输出到 Obsidian 知识库。

## 功能概述

系统通过 macOS `launchd` 全自动运行，每日处理数百篇文章，经过两阶段 AI 流水线：

**第一阶段 — 分类与打分**
- 将文章匹配 16 大类（85 项细化话题）
- 使用透明评分规则为每篇文章打分：基础分 + 加分项/减分项
- 生成去标题党的清晰标题和聚焦价值的摘要

**第二阶段 — 深度萃取**（仅针对高分文章）
- 实体提取（公司、人物、行业）
- 段落级精炼
- "水下信息"挖掘 — 通常隐藏在付费墙后或深埋在实践经验中的洞察
- 金句提取

最终效果：从每日 ~500 篇输入中，仅 ~20 篇高价值文章进入知识库 — **10 倍**信噪比提升。

## 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                     信息流入层 (Input Layer)                  │
├──────────────┬──────────────────┬────────────────────────────┤
│  RSS 订阅源  │  YouTube 视频     │  网页剪藏                   │
│  (feedparser)│  (transcript)    │  (Markdown inbox)          │
└──────┬───────┴────────┬─────────┴──────────┬─────────────────┘
       │                │                    │
       └────────────────┼────────────────────┘
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                  AI 处理层 (Processing Layer)                 │
│                   (via OpenRouter API)                        │
├──────────────┬──────────────────┬────────────────────────────┤
│  话题匹配    │  质量打分          │  深度萃取                   │
│  (16 大类)   │  (+加分/-减分)     │  (实体/金句/水下信息)        │
└──────┬───────┴────────┬─────────┴──────────┬─────────────────┘
       │                │                    │
       └────────────────┼────────────────────┘
                        ▼
┌─────────────────────────────────────────────────────────────┐
│                  存储展示层 (Output Layer)                    │
├─────────────────────────────────────────────────────────────┤
│  Obsidian Markdown + DB Folder + Dataview                    │
│  (结构化笔记 + 元数据，支持多维表格展示)                        │
└─────────────────────────────────────────────────────────────┘
```

## 评分引擎

评分系统（`config/prompts.yaml`）是核心差异化能力。使用透明、可审计的评分规则：

| 类型 | 条目 | 示例 |
|------|------|------|
| **基础分** | 5 分 | 任何命中话题的文章起步分 |
| **加分项** (+1/项) | A-K | 作者一手实践经验、内幕信息、5+ 案例集锦、正反观点、深度长文 |
| **减分项** (-1 至 -3) | V-Z | 一边倒评价、纯工具罗列、通篇服务于卖东西 |

**最终分 = 5 + Σ(加分项) - Σ(减分项)**

每个分数都附带完整的评分明细，标明触发了哪些条目 — 无黑箱排名。

## 项目结构

```
.
├── src/
│   ├── main.py                # 入口，并发处理信息源
│   ├── core/models.py         # 文章数据模型
│   ├── input/
│   │   ├── rss_fetcher.py     # RSS/Atom 解析器
│   │   ├── youtube_fetcher.py # YouTube 字幕提取
│   │   └── clipper_fetcher.py # 网页剪藏扫描器
│   ├── processing/
│   │   ├── classifier.py      # AI 分类 + 打分
│   │   ├── extractor.py       # 深度萃取（第二阶段）
│   │   └── llm_client.py      # OpenRouter API 客户端
│   ├── output/
│   │   └── obsidian_writer.py # Markdown 输出 + YAML frontmatter
│   ├── storage/
│   │   └── json_storage.py    # 去重 + 原始数据备份
│   └── utils/
│       ├── logger.py          # 日志工具
│       └── watcher.py         # 文件监听器（深度萃取触发）
├── scripts/
│   ├── auto_article_generator.py  # 自动文章生成
│   ├── cleanup.py                 # 旧文章清理
│   ├── import_opml.py             # OPML 导入
│   └── run_cleanup.sh             # 清理脚本
├── config/
│   ├── prompts.yaml               # AI Prompt 定义（评分引擎）
│   ├── feeds.json.example         # 信息源配置模板
│   └── settings.json.example      # 系统设置模板
├── run_pipeline.sh                # 主自动化脚本
├── com.ryan.100x.plist.example    # macOS launchd 调度模板
├── requirements.txt
└── LICENSE
```

## 快速开始

### 环境要求
- Python 3.10+
- [OpenRouter](https://openrouter.ai/) API Key

### 安装

```bash
git clone https://github.com/RyanWangFun/10x-information-extraction.git
cd 10x-information-extraction

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 配置
cp .env.example .env                          # 填入 API Key
cp config/feeds.json.example config/feeds.json # 添加你的 RSS 信息源
cp config/settings.json.example config/settings.json
```

### 运行

```bash
# 手动运行
python src/main.py

# 自动运行（macOS launchd — 每小时执行）
cp com.ryan.100x.plist.example ~/Library/LaunchAgents/com.ryan.100x.plist
# 编辑 plist 文件设置你的项目路径
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.ryan.100x.plist
```

## 技术栈

- **语言**: Python 3.10+
- **AI 后端**: OpenRouter API (Claude / GPT 模型)
- **信息源解析**: feedparser, youtube-transcript-api
- **并发处理**: concurrent.futures (10 并行 worker)
- **输出格式**: Obsidian 兼容 Markdown + YAML frontmatter
- **调度**: macOS launchd
