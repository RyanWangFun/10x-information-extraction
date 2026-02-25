# Obsidian 看板视图设计

> 统一的知识萃取数据库视图设计方案

---

## 一、设计目标

- **统一视图**：所有文章在一个 DB Folder 数据库中，不按天分散
- **按时间排序**：最新文章在最上面（created 降序）
- **只显示未读**：默认筛选 `status = unread`，已读自动隐藏
- **一键深挖**：通过 checkbox 触发第二轮深度分析
- **渐进展示**：第一轮字段常驻，第二轮字段在完成后出现

---

## 二、目录结构

```
Obsidian Vault/
└── 知识萃取/
    ├── _database.md          # DB Folder 数据库配置文件
    └── articles/             # 所有文章存放目录
        ├── 2026-01-19_文章标题1.md
        ├── 2026-01-19_文章标题2.md
        └── ...
```

**文件命名规则**：`{created日期}_{title_clean}.md`

---

## 三、YAML Frontmatter 完整字段

```yaml
---
# === 基础元数据 ===
title: "原标题（保留用于追溯）"
title_clean: "开门见山标题（≤15字）"
url: "https://原文链接"
source: "RSS源名称"
created: 2026-01-19T10:30:00

# === 第一轮生成（筛选层）===
score: 7
summary: "新在哪 + 价值在哪"
matched_topics: ["AI编程工具", "知识管理"]
word_count: 2500

# === 状态控制 ===
status: unread              # unread / read / archived
deep_analysis: false        # 用户勾选触发第二轮
deep_done: false            # 第二轮完成标记

# === 第二轮生成（深挖层，deep_done=true 后出现）===
entities:
  companies_international: []
  companies_domestic: []
  people_international: []
  people_domestic: []
  industry_upper: []
  industry_mid: []
  industry_lower: []
summarize_paragraphs: []
hidden_facts: []
golden_quotes: []
---
```

---

## 四、Dataview 表格设计

### 4.1 列定义

| 列名 | 字段 | 宽度 | 说明 |
|------|------|------|------|
| 标题 | `title_clean` | 25% | 点击可打开文章 |
| 分数 | `score` | 5% | 数字，用于排序 |
| 摘要 | `summary` | 35% | 新在哪 + 价值在哪 |
| 话题 | `matched_topics` | 15% | 标签形式显示 |
| 来源 | `source` | 10% | RSS 源名称 |
| 时间 | `created` | 10% | 日期格式 |
| 深挖 | `deep_analysis` | - | Checkbox，勾选触发 |

### 4.2 Dataview 查询代码

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "标题",
  score AS "分",
  summary AS "摘要",
  matched_topics AS "话题",
  source AS "来源",
  dateformat(created, "MM-dd HH:mm") AS "时间",
  deep_analysis AS "深挖"
FROM "知识萃取/articles"
WHERE status = "unread"
SORT created DESC
```

### 4.3 DB Folder 配置

```yaml
# _database.md 的 frontmatter
name: 知识萃取库
description: AI 驱动的个人知识萃取系统
columns:
  - id: title_clean
    name: 标题
    type: text
    width: 250
  - id: score
    name: 分
    type: number
    width: 50
  - id: summary
    name: 摘要
    type: text
    width: 350
  - id: matched_topics
    name: 话题
    type: tags
    width: 150
  - id: source
    name: 来源
    type: text
    width: 100
  - id: created
    name: 时间
    type: datetime
    width: 100
  - id: deep_analysis
    name: 深挖
    type: checkbox
    width: 50
filters:
  - field: status
    operator: eq
    value: unread
sorting:
  - field: created
    direction: desc
```

---

## 五、交互设计

### 5.1 日常使用流程

```
1. 打开 Obsidian → 进入「知识萃取库」
2. 看到按时间排序的未读文章列表
3. 快速扫描：标题 + 分数 + 摘要
4. 感兴趣 → 点击标题查看详情
5. 有价值 → 勾选「深挖」checkbox
6. 后台自动执行第二轮分析
7. 刷新后看到 hidden_facts、golden_quotes
8. 处理完毕 → 将 status 改为 read，文章从列表消失
```

### 5.2 字段交互说明

| 字段 | 交互方式 | 触发效果 |
|------|----------|----------|
| `title_clean` | 点击 | 打开文章详情 |
| `score` | 只读 | 用于视觉判断优先级 |
| `deep_analysis` | 勾选 | 触发后台深度分析 |
| `status` | 下拉选择 | `read` 后从列表消失 |

### 5.3 视觉优先级提示

- **高分文章（≥8分）**：可通过 CSS 或 Dataview 条件格式高亮显示
- **已深挖文章（deep_done=true）**：显示特殊图标或颜色标记

---

## 六、数据库多视图设计

> 所有视图在同一个数据库中，通过 Tab 切换，类似 Notion 的多视图功能

### 6.1 视图总览

| 视图名称 | 用途 | 筛选条件 | 排序 |
|----------|------|----------|------|
| **未读列表** | 日常主视图 | `status = unread` | 时间降序 |
| **按话题** | 分类浏览 | `status = unread` | 话题分组，组内按分数 |
| **高分精选** | 深度阅读 | `score ≥ 8 AND deep_done = true` | 分数降序 |
| **本周新增** | 周度回顾 | `created ≥ 7天前` | 时间降序 |
| **已深挖** | 查看分析结果 | `deep_done = true` | 时间降序 |

### 6.2 视图一：未读列表（默认）

**用途**：日常主视图，快速筛选和标记

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "标题",
  score AS "分",
  summary AS "摘要",
  matched_topics AS "话题",
  source AS "来源",
  dateformat(created, "MM-dd HH:mm") AS "时间",
  deep_analysis AS "深挖"
FROM "知识萃取/articles"
WHERE status = "unread"
SORT created DESC
```

### 6.3 视图二：按话题分组

**用途**：按兴趣领域分类浏览

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "标题",
  score AS "分",
  summary AS "摘要",
  dateformat(created, "MM-dd") AS "时间"
FROM "知识萃取/articles"
WHERE status = "unread"
GROUP BY matched_topics
SORT rows.score DESC
```

### 6.4 视图三：高分精选

**用途**：深度阅读已分析的高质量文章，展示水下信息

| 列 | 字段 | 说明 |
|----|------|------|
| 标题 | `title_clean` | 点击打开 |
| 分 | `score` | ≥8 |
| 摘要 | `summary` | 核心价值 |
| 水下信息 | `hidden_facts` | 第二轮提取 |
| 金句 | `golden_quotes` | 第二轮提取 |

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "标题",
  score AS "分",
  summary AS "摘要",
  hidden_facts AS "水下信息",
  golden_quotes AS "金句"
FROM "知识萃取/articles"
WHERE score >= 8 AND deep_done = true
SORT score DESC
```

### 6.5 视图四：本周新增

**用途**：周度回顾，查看本周获取的所有文章

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "标题",
  score AS "分",
  matched_topics AS "话题",
  source AS "来源",
  dateformat(created, "MM-dd HH:mm") AS "时间"
FROM "知识萃取/articles"
WHERE created >= date(today) - dur(7 days)
SORT created DESC
```

### 6.6 视图五：已深挖

**用途**：查看所有完成深度分析的文章

| 列 | 字段 | 说明 |
|----|------|------|
| 标题 | `title_clean` | 点击打开 |
| 分 | `score` | 评分 |
| 实体 | `entities` | 公司/人物/行业 |
| 段落精炼 | `summarize_paragraphs` | 逐段归纳 |
| 水下信息 | `hidden_facts` | 内幕知识 |
| 金句 | `golden_quotes` | 值得收藏 |

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "标题",
  score AS "分",
  entities.companies_domestic AS "国内公司",
  entities.people_domestic AS "国内人物",
  hidden_facts AS "水下信息"
FROM "知识萃取/articles"
WHERE deep_done = true
SORT created DESC
```

### 6.7 DB Folder 多视图配置

```yaml
# _database.md 的 frontmatter
name: 知识萃取库
description: AI 驱动的个人知识萃取系统

views:
  - name: 未读列表
    type: table
    filter: status = "unread"
    sort: created desc
    default: true

  - name: 按话题
    type: table
    filter: status = "unread"
    group_by: matched_topics
    sort: score desc

  - name: 高分精选
    type: table
    filter: score >= 8 AND deep_done = true
    sort: score desc
    columns: [title_clean, score, summary, hidden_facts, golden_quotes]

  - name: 本周新增
    type: table
    filter: created >= date(today) - dur(7 days)
    sort: created desc

  - name: 已深挖
    type: table
    filter: deep_done = true
    sort: created desc
    columns: [title_clean, score, entities, hidden_facts, golden_quotes]
```

---

## 七、技术依赖

| 插件 | 用途 | 必需 |
|------|------|------|
| **Dataview** | 数据查询和表格渲染 | ✅ |
| **DB Folder** | 可交互的数据库视图 | ✅ |
| **Templater** | 文章模板生成（可选） | ⚪ |

---

## 八、待实现清单

- [ ] 创建 Obsidian vault 目录结构
- [ ] 配置 DB Folder 数据库
- [ ] 编写 Dataview 查询
- [ ] 测试 checkbox 触发文件修改
- [ ] 集成文件监听服务

---

*文档创建：2026-01-19*
*关联文档：`范冰数据库呈现设计与分层萃取架构.md`*
