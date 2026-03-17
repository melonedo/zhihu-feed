#!/usr/bin/env python3
"""
知乎推送流 Markdown 导出器
将 feed_*.json 文件转换为 Markdown 格式

使用:
    python3 src/feed_to_markdown.py --date 2026-03-16
    python3 src/feed_to_markdown.py --all  # 导出所有 feed 文件
"""

import json
import os
import argparse
from datetime import datetime, timezone, timedelta
from glob import glob

# 北京时间时区（UTC+8）
BEIJING_TZ = timezone(timedelta(hours=8))


def load_feed(feed_file):
    """加载 feed 文件"""
    with open(feed_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def item_to_markdown(item, index=0):
    """将单个 item 转换为 Markdown"""
    lines = []

    item_type = item.get('type', 'unknown')
    actor = item.get('actor', '')  # 字符串：执行操作的人（如点赞者）
    author = item.get('author', '')  # 字符串：内容原作者
    content = item.get('content', {})
    actions = item.get('actions', {})
    timestamp = item.get('timestamp')

    # 格式化时间（北京时间）
    if timestamp:
        time_str = datetime.fromtimestamp(timestamp, tz=BEIJING_TZ).strftime('%H:%M')
    else:
        time_str = '--:--'

    # 获取标题和内容
    title = content.get('title', '')
    text = content.get('text', '')
    url = content.get('url', '')

    # 类型图标
    type_icons = {
        'answer': '📝 回答',
        'article': '📄 文章',
        'pin': '📌 想法',
        'vote_pin': '👍 赞想法',
        'follow': '➕ 关注问题',
        'question': '❓ 问题',
        'like': '👍 赞回答',
    }
    type_label = type_icons.get(item_type, item_type)

    # 生成 Markdown
    # 标题带链接
    if url:
        lines.append(f"### {index + 1}. [{title}]({url})")
    else:
        lines.append(f"### {index + 1}. {title}")
    lines.append("")

    # 区分显示作者
    if author and item_type not in ['like', 'vote_pin']:
        # 非点赞类内容，显示原作者
        author_text = author
    elif actor and item_type in ['like', 'vote_pin']:
        # 点赞类内容，显示原作者和点赞者
        if author:
            author_text = f"{author}（原作者）"
        else:
            author_text = actor
    elif actor:
        # 其他类型
        author_text = actor
    else:
        author_text = ""

    # 类型、作者、时间写在同一行
    if author_text:
        lines.append(f"**类型**: {type_label} | **作者**: {author_text} | **时间**: {time_str}")
    else:
        lines.append(f"**类型**: {type_label} | **时间**: {time_str}")

    lines.append(f"**赞**: {actions.get('likes', 0):,} | **评论**: {actions.get('comments', 0):,}")

    if text:
        lines.append("")
        lines.append(f"> {text[:200]}{'...' if len(text) > 200 else ''}")

    lines.append("")
    lines.append("---")
    lines.append("")

    return "\n".join(lines)


def feed_to_markdown(feed_data, include_header=True):
    """将整个 feed 转换为 Markdown"""
    lines = []

    date = feed_data.get('date', 'Unknown')
    items = feed_data.get('items', [])
    total = feed_data.get('total', len(items))

    if include_header:
        lines.append(f"# 知乎推送 - {date}")
        lines.append("")
        lines.append(f"**总计**: {total} 条")
        lines.append("")
        lines.append("---")
        lines.append("")

    # 按类型分组统计
    type_count = {}
    for item in items:
        t = item.get('type', 'unknown')
        type_count[t] = type_count.get(t, 0) + 1

    if type_count:
        lines.append("## 类型分布")
        lines.append("")
        for t, count in sorted(type_count.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"- {t}: {count}")
        lines.append("")
        lines.append("---")
        lines.append("")

    # 列出所有内容
    lines.append("## 内容列表")
    lines.append("")

    for i, item in enumerate(items):
        lines.append(item_to_markdown(item, i))

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description='知乎推送流 Markdown 导出器')
    parser.add_argument('--date', type=str, help='指定日期 (YYYY-MM-DD)')
    parser.add_argument('--all', action='store_true', help='导出所有 feed 文件')
    parser.add_argument('--output-dir', type=str, help='输出目录 (默认：output/zhihu_feed/markdown/)')

    args = parser.parse_args()

    # 确定输出目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    workspace = os.path.dirname(script_dir)

    if args.output_dir:
        output_dir = args.output_dir
    else:
        output_dir = os.path.join(workspace, "output", "zhihu_feed", "markdown")

    os.makedirs(output_dir, exist_ok=True)

    # 查找 feed 文件
    feed_dir = os.path.join(workspace, "output", "zhihu_feed")

    if args.date:
        feed_files = [os.path.join(feed_dir, f"feed_{args.date}.json")]
    elif args.all:
        feed_files = sorted(glob(os.path.join(feed_dir, "feed_*.json")))
    else:
        # 默认导出最近一天
        feed_files = sorted(glob(os.path.join(feed_dir, "feed_*.json")), reverse=True)[:1]

    for feed_file in feed_files:
        if not os.path.exists(feed_file):
            print(f"文件不存在：{feed_file}")
            continue

        print(f"处理：{feed_file}")

        try:
            feed_data = load_feed(feed_file)
            markdown = feed_to_markdown(feed_data)

            # 确定输出文件名
            date = feed_data.get('date', 'unknown')
            output_file = os.path.join(output_dir, f"feed_{date}.md")

            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(markdown)

            print(f"  -> {output_file}")
        except Exception as e:
            print(f"  处理失败：{e}")


if __name__ == "__main__":
    main()
