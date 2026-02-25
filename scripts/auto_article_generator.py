#!/usr/bin/env python3
"""
自动文章生成 Watcher
扫描 Obsidian 文章中 frontmatter 的 generate_article: true 属性，
根据内容类型调用对应 Claude Code Skill
"""

import os
import re
import subprocess
from pathlib import Path
from datetime import datetime
import logging

# 配置日志
LOG_DIR = Path(__file__).parent.parent / "logs"
LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_DIR / "auto_article_generator.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 配置路径
CONTEXT_ROOT = Path("os.environ.get("CONTEXT_ROOT", ".")")
SCAN_DIRS = [
    CONTEXT_ROOT / "00Inbox",
    CONTEXT_ROOT / "02Areas",
    CONTEXT_ROOT / "03Resources",
]
OUTPUT_DIR = CONTEXT_ROOT / "02Areas/小王小王"

# Frontmatter 触发属性
TRIGGER_PROPERTY = "generate_article"

# Skills 映射
SKILLS = {
    "youtube": "youtube-to-article",
    "podcast": "podcast-to-article",
    "translate": "article-translator"
}

def send_notification(title, message, sound=True):
    """发送 macOS 系统通知"""
    sound_arg = ["-sound", "default"] if sound else []
    try:
        subprocess.run(
            ["osascript", "-e", f'display notification "{message}" with title "{title}"'] + sound_arg,
            check=True,
            capture_output=True
        )
    except subprocess.CalledProcessError as e:
        logger.error(f"通知发送失败: {e}")

def detect_content_type(file_path):
    """
    智能判断内容类型
    返回: ("youtube"|"podcast"|"translate"|None, metadata)
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. 检查 frontmatter 的 source 字段
    frontmatter_match = re.search(r'^---\n(.*?)\n---', content, re.DOTALL)
    if frontmatter_match:
        fm = frontmatter_match.group(1)
        source_match = re.search(r'^source:\s*(.+)$', fm, re.MULTILINE)
        if source_match:
            source = source_match.group(1).strip().lower()
            if 'youtube' in source:
                return ("youtube", {"source": "frontmatter"})
            elif 'podcast' in source or 'apple' in source:
                return ("podcast", {"source": "frontmatter"})

    # 2. 扫描正文中的 URL
    body_match = re.search(r'^---\n.*?\n---\n(.*)$', content, re.DOTALL)
    body = body_match.group(1) if body_match else content

    # YouTube URL 检测
    youtube_patterns = [
        r'youtube\.com/watch\?v=',
        r'youtu\.be/',
        r'youtube\.com/embed/'
    ]
    for pattern in youtube_patterns:
        if re.search(pattern, body, re.IGNORECASE):
            # 精确提取 YouTube URL，避免包含 HTML 标签
            url_match = re.search(
                r'https?://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)[\w\-]+(?:&[\w=]+)*',
                body, re.IGNORECASE
            )
            return ("youtube", {"url": url_match.group(0) if url_match else None})

    # Podcast URL 检测
    podcast_patterns = [
        r'podcasts\.apple\.com',
        r'www\.xiaoyuzhoufm\.com',
        r'spotify\.com/episode',
        r'overcast\.fm'
    ]
    for pattern in podcast_patterns:
        if re.search(pattern, body, re.IGNORECASE):
            # 精确提取播客 URL
            url_match = re.search(
                r'https?://(?:podcasts\.apple\.com|www\.xiaoyuzhoufm\.com)/[^\s\"\'\<\>\)\]]+',
                body, re.IGNORECASE
            )
            return ("podcast", {"url": url_match.group(0) if url_match else None})

    # 3. 语言检测：如果正文主要是英文 → 翻译
    # 简单启发式：去除代码块后，检测英文字符比例
    text_without_code = re.sub(r'```.*?```', '', body, flags=re.DOTALL)
    text_without_code = re.sub(r'`[^`]+`', '', text_without_code)

    # 统计字母数量（英文指标）
    alpha_chars = len(re.findall(r'[a-zA-Z]', text_without_code))
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text_without_code))

    if alpha_chars > 100 and alpha_chars > chinese_chars * 2:
        return ("translate", {"detected": "english"})

    return (None, {})

def is_already_processed(file_path):
    """检查文件是否已处理过"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 检查 frontmatter 中的 processed 字段
    frontmatter_match = re.search(r'^---\n(.*?)\n---', content, re.DOTALL)
    if frontmatter_match:
        fm = frontmatter_match.group(1)
        if re.search(r'^processed:\s*true', fm, re.MULTILINE):
            return True

    return False

def mark_as_processed(file_path):
    """标记文件为已处理"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 更新或添加 processed: true 到 frontmatter
    frontmatter_match = re.search(r'^---\n(.*?)\n---', content, re.DOTALL)
    if frontmatter_match:
        fm = frontmatter_match.group(1)
        if re.search(r'^processed:', fm, re.MULTILINE):
            # 更新现有字段
            new_fm = re.sub(r'^processed:\s*.*$', 'processed: true', fm, flags=re.MULTILINE)
        else:
            # 添加新字段
            new_fm = fm + "\nprocessed: true"

        new_content = content.replace(f"---\n{fm}\n---", f"---\n{new_fm}\n---")
    else:
        # 如果没有 frontmatter，创建一个
        new_content = f"---\nprocessed: true\n---\n\n{content}"

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(new_content)

def extract_url_from_file(file_path, content_type):
    """从文件中提取对应类型的 URL"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 先检查 frontmatter 的 url 字段（仅当 URL 匹配目标类型时使用）
    frontmatter_match = re.search(r'^---\n(.*?)\n---', content, re.DOTALL)
    if frontmatter_match:
        fm = frontmatter_match.group(1)
        url_match = re.search(r'^url:\s*(.+)$', fm, re.MULTILINE)
        if url_match:
            fm_url = url_match.group(1).strip()
            # 检查 frontmatter URL 是否匹配目标类型
            if content_type == "youtube" and ('youtube.com' in fm_url or 'youtu.be' in fm_url):
                return fm_url
            elif content_type == "podcast" and ('podcasts.apple.com' in fm_url or 'xiaoyuzhoufm.com' in fm_url):
                return fm_url

    # 从正文提取 URL
    body_match = re.search(r'^---\n.*?\n---\n(.*)$', content, re.DOTALL)
    body = body_match.group(1) if body_match else content

    # 使用更精确的正则表达式，排除 HTML 标签和引号
    if content_type == "youtube":
        # 匹配 YouTube URL，在遇到引号、尖括号、空白或右括号时停止
        url_match = re.search(
            r'https?://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)[\w\-]+(?:&[\w=]+)*',
            body, re.IGNORECASE
        )
    elif content_type == "podcast":
        # 匹配播客 URL
        url_match = re.search(
            r'https?://(?:podcasts\.apple\.com|www\.xiaoyuzhoufm\.com)/[^\s\"\'\<\>\)\]]+',
            body, re.IGNORECASE
        )
    else:
        url_match = None

    return url_match.group(0) if url_match else None


def call_skill(skill_name, file_path, content_type, content_type_meta):
    """
    调用对应的 Claude Code Skill
    使用 claude -p 模式进行非交互式调用
    """
    logger.info(f"调用 Skill: {skill_name} 处理文件: {file_path}")

    try:
        # 根据内容类型构建 prompt
        if content_type in ["youtube", "podcast"]:
            # 需要提取 URL
            url = content_type_meta.get("url") or extract_url_from_file(file_path, content_type)
            if not url:
                logger.error(f"无法从文件中提取 URL: {file_path}")
                send_notification("文章生成失败", f"无法提取 URL: {file_path.name}", sound=True)
                return False
            prompt = f"/{skill_name} {url}"
        else:
            # 翻译类型：传入文件路径
            prompt = f"/{skill_name} {file_path}"

        logger.info(f"执行命令: claude -p \"{prompt}\"")

        # 构建命令：使用 -p 模式进行非交互式调用
        cmd = ["claude", "-p", prompt]

        # 执行 Skill，设置工作目录为项目根目录
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=900,  # 15分钟超时（AI处理可能较慢）
            cwd=str(Path(__file__).parent.parent)  # 项目根目录
        )

        if result.returncode == 0:
            logger.info(f"✅ Skill {skill_name} 执行成功")
            logger.debug(f"输出: {result.stdout[:500]}...")  # 记录部分输出
            return True
        else:
            error_msg = result.stderr or result.stdout
            logger.error(f"❌ Skill {skill_name} 执行失败: {error_msg[:500]}")
            send_notification(
                "文章生成失败",
                f"处理 {file_path.name} 时出错",
                sound=True
            )
            return False

    except subprocess.TimeoutExpired:
        logger.error(f"⏱️ Skill {skill_name} 执行超时 (15分钟)")
        send_notification("文章生成超时", f"处理 {file_path.name} 超时", sound=True)
        return False
    except Exception as e:
        logger.error(f"💥 调用 Skill 时发生异常: {e}")
        send_notification("文章生成异常", str(e), sound=True)
        return False

def check_generate_article_trigger(content):
    """检查 frontmatter 中的 generate_article 属性是否为 true"""
    frontmatter_match = re.search(r'^---\n(.*?)\n---', content, re.DOTALL)
    if frontmatter_match:
        fm = frontmatter_match.group(1)
        # 匹配 generate_article: true (支持各种 YAML 布尔值写法)
        if re.search(r'^generate_article:\s*(?:true|yes|on|1)\s*$', fm, re.MULTILINE | re.IGNORECASE):
            return True
    return False


def scan_and_process():
    """扫描所有目录，处理 generate_article: true 的文章"""
    logger.info("=" * 60)
    logger.info(f"开始扫描 - {datetime.now().isoformat()}")

    processed_count = 0
    skipped_count = 0
    failed_count = 0

    for scan_dir in SCAN_DIRS:
        if not scan_dir.exists():
            logger.warning(f"目录不存在，跳过: {scan_dir}")
            continue

        # 递归扫描所有 .md 文件
        for md_file in scan_dir.rglob("*.md"):
            # 跳过系统文件
            if md_file.name in ["CLAUDE.md", "README.md"]:
                continue

            try:
                with open(md_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                # 检查 frontmatter 中的 generate_article: true
                if not check_generate_article_trigger(content):
                    continue

                logger.info(f"发现触发标记 (generate_article: true): {md_file}")

                # 检查是否已处理
                if is_already_processed(md_file):
                    logger.info(f"已处理过 (processed: true)，跳过: {md_file}")
                    skipped_count += 1
                    continue

                # 判断内容类型
                content_type, meta = detect_content_type(md_file)

                if content_type is None:
                    logger.warning(f"无法判断内容类型，跳过: {md_file}")
                    skipped_count += 1
                    continue

                logger.info(f"检测到内容类型: {content_type} (meta: {meta})")

                # 调用对应 Skill
                skill_name = SKILLS.get(content_type)
                if skill_name:
                    success = call_skill(skill_name, md_file, content_type, meta)
                    if success:
                        mark_as_processed(md_file)
                        processed_count += 1
                    else:
                        failed_count += 1
                else:
                    logger.error(f"未找到对应 Skill: {content_type}")
                    failed_count += 1

            except Exception as e:
                logger.error(f"处理文件时出错 {md_file}: {e}")
                failed_count += 1

    logger.info(f"扫描完成 - 处理: {processed_count}, 跳过: {skipped_count}, 失败: {failed_count}")
    logger.info("=" * 60)

    # 如果有成功处理的文件，发送汇总通知
    if processed_count > 0:
        send_notification(
            "文章生成完成",
            f"成功生成 {processed_count} 篇文章",
            sound=False
        )

if __name__ == "__main__":
    scan_and_process()
