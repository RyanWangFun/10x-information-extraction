# EPIC-12: Obsidian Web Clipper 整合 — 完整执行方案

> **创建时间**: 2026-01-27
> **架构方案**: 方案C（最小差异化 — 统一Prompt + 代码层控制保存策略）
> **关联Epic**: [epic-12-clipper-integration.md](../dev-logs/epic-12-clipper-integration.md)

---

## 一、架构决策

| 决策项 | 选择 | 理由 |
|--------|------|------|
| 输出位置 | `rssinbox/`（与RSS统一） | 统一知识入口，共享Dashboard，无需在两个地方切换 |
| 原文件处理 | 删除原文件 | rssinbox中已有AI增强版，保留原文会导致重复 |
| 触发方式 | 集成到定时任务 | 每小时自动扫描00Inbox新增剪藏文件，零摩擦 |

## 二、核心设计原则

方案C的哲学：**Prompt保持纯粹，差异由代码控制。**

剪藏内容和RSS内容走完全相同的AI分析流程（评分、摘要、清晰标题、话题匹配），唯一区别在代码层的保存决策：

```
RSS流:     采集 → AI分析 → matched判断 → 匹配才保存
剪藏流:    扫描 → AI分析 → 强制matched=true → 无条件保存
```

两种来源的输出格式完全一致，在Obsidian Dashboard中无差别管理。

## 三、数据流设计

### 现有RSS流（不变）

```
feeds.json → RSSFetcher.fetch(url) → [Article] → JSONStorage去重
→ ContentClassifier.classify() → matched? → ObsidianWriter.write()
                                    ↓
                               matched=false → 丢弃
```

### 新增剪藏流

```
00Inbox/*.md → ClipperFetcher.scan() → [Article] → JSONStorage去重
→ ContentClassifier.classify() → 强制matched=true → ObsidianWriter.write()
→ 删除原始剪藏文件
```

### 合并后的main()流程

```python
def main():
    # ... 初始化组件 ...

    # Phase 1: 处理RSS订阅（现有逻辑不变）
    for feed_config in feeds_config:
        process_feed(feed_config, ...)

    # Phase 2: 处理剪藏内容（新增）
    process_clipper(clipper_fetcher, storage, classifier, writer, settings)

    # Phase 3: 更新Dashboard（现有逻辑不变）
    writer.write_digest(all_matched_articles)
```

## 四、实现步骤

### Step 1: 新增 `src/input/clipper_fetcher.py`

**职责**: 扫描00Inbox根目录，将剪藏的Markdown文件转换为Article模型。

```python
class ClipperFetcher:
    def __init__(self, inbox_dir: str, exclude_dirs: list[str] = None):
        """
        Args:
            inbox_dir: 00Inbox目录路径
            exclude_dirs: 排除的子目录（如rssinbox、.obsidian）
        """
        self.inbox_dir = inbox_dir
        self.exclude_dirs = exclude_dirs or ['rssinbox', '.obsidian', '.trash']

    def scan(self) -> list[Article]:
        """扫描00Inbox根目录的.md文件，转换为Article列表"""
        articles = []
        for filename in os.listdir(self.inbox_dir):
            filepath = os.path.join(self.inbox_dir, filename)

            # 只处理根目录的.md文件，跳过子目录
            if not os.path.isfile(filepath):
                continue
            if not filename.endswith('.md'):
                continue
            if filename.startswith('.'):  # 隐藏文件
                continue

            article = self._parse_markdown(filepath, filename)
            if article:
                articles.append(article)

        return articles

    def _parse_markdown(self, filepath: str, filename: str) -> Article:
        """解析Markdown文件为Article对象"""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        # 提取标题（优先用文件名，去掉.md后缀）
        title = filename.replace('.md', '').strip()

        # 如果内容以 # 开头，用第一个标题作为title
        lines = content.split('\n')
        for line in lines:
            if line.startswith('# '):
                title = line.lstrip('# ').strip()
                break

        return Article(
            title=title,
            url=filepath,           # 用文件路径作为唯一ID
            content=content,
            source_name="Web Clipper",
            raw_data={
                'source_type': 'clipper',       # 关键标记
                'original_filepath': filepath    # 记录原始路径（用于后续删除）
            }
        )

    def cleanup(self, article: Article):
        """处理完成后删除原始剪藏文件"""
        original_path = article.raw_data.get('original_filepath')
        if original_path and os.path.exists(original_path):
            os.remove(original_path)
```

**设计要点**:
- `url`字段使用文件路径作为唯一ID，确保JSONStorage去重机制生效
- `source_name`统一为"Web Clipper"，便于在Dashboard中识别来源
- `raw_data['source_type']`标记为"clipper"，这是方案C的核心标识
- `cleanup()`方法在确认写入rssinbox后才删除原文件

### Step 2: 新增 `process_clipper()` 函数（在main.py中）

```python
def process_clipper(clipper_fetcher, storage, classifier, writer, settings):
    """处理00Inbox中的剪藏内容"""
    logger.info("Scanning Inbox for clipped articles...")

    articles = clipper_fetcher.scan()

    if not articles:
        logger.info("No new clipped articles found.")
        return []

    # 过滤已处理的文件
    new_articles = [art for art in articles if not storage.is_seen(art)]

    if not new_articles:
        logger.info("All clipped articles already processed.")
        return []

    logger.info(f"Found {len(new_articles)} new clipped articles.")

    # AI分析（与RSS完全相同的Prompt和流程）
    processed_articles = []
    if classifier:
        for art in new_articles:
            processed_articles.append(classifier.classify(art))
    else:
        processed_articles = new_articles

    # 保存到JSON备份
    storage.save(processed_articles)

    # 写入Obsidian（方案C核心：剪藏内容强制保存）
    matched_articles = []
    for art in processed_articles:
        # 方案C的关键一行：根据来源决定保存策略
        source_type = art.raw_data.get('source_type', 'rss')
        ai_analysis = art.raw_data.get('ai_analysis', {})

        if source_type == 'clipper':
            matched = True  # 剪藏内容无条件保存
        else:
            matched = ai_analysis.get('matched', False)

        if matched:
            writer.write(art)
            matched_articles.append(art)

            # 写入成功后删除原始文件
            if source_type == 'clipper':
                clipper_fetcher.cleanup(art)

    logger.info(f"Processed {len(matched_articles)} clipped articles to Obsidian.")
    return matched_articles
```

### Step 3: 修改 `main.py` 主函数

在现有的RSS处理流程**之后**，新增剪藏处理调用：

```python
# 在 main() 函数中，RSS处理循环结束后新增：

from input.clipper_fetcher import ClipperFetcher

# 初始化 ClipperFetcher
inbox_dir = settings.get('inbox_path', '$INBOX_PATH')
clipper_fetcher = ClipperFetcher(inbox_dir=inbox_dir)

# 处理剪藏内容
clipper_matched = process_clipper(
    clipper_fetcher, storage, classifier, writer, settings
)
if clipper_matched:
    all_matched_articles.extend(clipper_matched)
    total_matched_articles_count += len(clipper_matched)
```

### Step 4: 更新 `config/settings.json`

新增inbox_path配置项：

```json
{
    "storage_path": "./data",
    "obsidian_vault_path": "$OBSIDIAN_VAULT_PATH",
    "inbox_path": "$INBOX_PATH",
    "generate_digest": true,
    "max_articles_per_feed": 10
}
```

### Step 5: 验证与测试

1. **单元测试**: 在00Inbox中放置1-2个测试剪藏文件，运行系统验证
2. **确认输出**: 检查rssinbox中生成的Markdown是否包含完整的AI分析（评分、摘要、标题、话题）
3. **确认删除**: 验证原始剪藏文件在成功处理后被删除
4. **确认去重**: 如果重新运行,不应重复处理已处理过的文件
5. **Dashboard验证**: 确认剪藏文章在Obsidian Dashboard中正常显示

## 五、需要注意的边界情况

### 5.1 已有frontmatter的剪藏文件

Obsidian Web Clipper可能已经为剪藏文件生成了frontmatter（如source URL、日期等）。ClipperFetcher需要能解析并保留这些信息，不要丢失原始URL。

**处理策略**: 如果剪藏文件已有frontmatter中的`source`或`url`字段，优先使用它作为Article的url（而非文件路径），这样在Obsidian中仍能链接回原文。但去重ID仍使用文件路径。

### 5.2 大文件处理

部分剪藏可能是完整网页，内容很长。当前Classifier已有4000字符截断逻辑，剪藏内容会自动适用同样的限制。

### 5.3 非文章类文件

00Inbox中可能有非文章类的.md文件（如待办清单、随手笔记）。这些文件经过AI分析后，如果不匹配任何话题，`matched`会是`false`——但方案C会强制设为`true`，导致它们也被保存到rssinbox。

**处理策略**: 可以在ClipperFetcher中添加最小内容长度过滤（如<100字的文件跳过），或者在00Inbox中约定一个命名规则来区分（如剪藏文件通常有URL来源）。

### 5.4 并发安全

现有RSS处理使用ThreadPoolExecutor。剪藏处理在RSS之后顺序执行，不存在并发问题。如果未来需要并发处理剪藏，需要注意文件删除的安全性。

## 六、文件变更清单

| 操作 | 文件 | 说明 |
|------|------|------|
| **新增** | `src/input/clipper_fetcher.py` | 剪藏内容输入适配器 |
| **修改** | `src/main.py` | 新增process_clipper函数和main()调用 |
| **修改** | `config/settings.json` | 新增inbox_path配置 |
| 不变 | `config/prompts.yaml` | Prompt零改动（方案C核心） |
| 不变 | `src/processing/classifier.py` | 分类器零改动 |
| 不变 | `src/output/obsidian_writer.py` | 输出模块零改动 |

**改动范围**: 1个新文件 + 2个小修改，核心逻辑零侵入。

## 七、未来扩展

方案C的`source_type`标记机制天然支持更多来源：

```python
# 未来扩展只需定义新来源的保存策略
SAVE_POLICY = {
    'rss': lambda analysis: analysis.get('matched', False),  # AI判断
    'clipper': lambda _: True,                                # 无条件保存
    'email': lambda _: True,                                  # 未来: 邮件转发
    'wechat': lambda analysis: analysis.get('score', 0) >= 3, # 未来: 微信低阈值
}
```

这种设计让每种来源都能有自己的保存策略，同时共享完全一致的AI分析能力。
