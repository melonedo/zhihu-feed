#!/usr/bin/env python3
"""
知乎推送流数据重建工具
从原始 API 响应数据重新生成 feed 文件，无需运行爬虫

使用:
    # 重建指定日期
    python3 src/rebuild_feed.py --date 2026-03-16

    # 重建所有日期
    python3 src/rebuild_feed.py --all

    # 重新生成并导出 Markdown
    python3 src/rebuild_feed.py --date 2026-03-16 --to-markdown
"""

import json
import os
import argparse
from datetime import datetime, timedelta
from glob import glob

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED_DIR = os.path.join(WORKSPACE, "output", "zhihu_feed")
RAW_DIR = os.path.join(WORKSPACE, "output", "zhihu_feed_raw")
MD_DIR = os.path.join(FEED_DIR, "markdown")

# 导入数据处理器模块
from zhihu_feed_processor import (
    get_date_str,
    generate_feed_from_raw,
    load_feed_data,
    process_api_response,
    deduplicate_items,
)


def rebuild_feed(date_str: str, to_markdown: bool = False) -> bool:
    """从原始 API 数据重建 feed 文件

    Args:
        date_str: 日期字符串
        to_markdown: 是否同时生成 Markdown

    Returns:
        是否成功
    """
    from zhihu_feed_processor import load_raw_api_responses, get_timestamp

    # 尝试加载下一天的响应（包含完整数据）
    next_day = datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=1)
    next_day_str = next_day.strftime("%Y-%m-%d")

    # 加载所有 raw 文件的数据
    import glob
    raw_files = sorted(glob.glob(os.path.join(RAW_DIR, "api_responses_*.jsonl")))

    if not raw_files:
        print(f"原始数据不存在：{RAW_DIR}")
        return False

    # 合并所有文件的数据
    all_responses = []
    for raw_file in raw_files:
        with open(raw_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        data = json.loads(line)
                        all_responses.append(data)
                    except json.JSONDecodeError:
                        continue

    if not all_responses:
        print("无有效数据")
        return False

    # 处理并过滤指定日期的数据
    all_items = []
    for response in all_responses:
        items = process_api_response(response.get('data', {}))
        all_items.extend(items)

    # 按日期过滤
    filtered_items = [item for item in all_items if item.get('date') == date_str]

    if not filtered_items:
        print(f"未找到 {date_str} 的数据")
        return False

    print(f"过滤后保留 {len(filtered_items)} 条（{date_str}）")

    # 去重
    unique_items = deduplicate_items(filtered_items)

    # 保存 feed
    feed_data = {
        "date": date_str,
        "items": unique_items,
        "total": len(unique_items),
        "source": "api_v3_moments",
        "last_updated": get_timestamp()
    }

    filename = os.path.join(FEED_DIR, f"feed_{date_str}.json")
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(feed_data, f, ensure_ascii=False, indent=2)

    print(f"已生成 feed: {filename} ({len(unique_items)} 条)")

    # 生成 Markdown
    if to_markdown:
        os.makedirs(MD_DIR, exist_ok=True)
        from feed_to_markdown import load_feed, feed_to_markdown

        markdown = feed_to_markdown(feed_data)

        md_file = os.path.join(MD_DIR, f"feed_{date_str}.md")
        with open(md_file, 'w', encoding='utf-8') as f:
            f.write(markdown)
        print(f"  已生成 Markdown: {md_file}")

    return True


def rebuild_all(to_markdown: bool = False) -> list:
    """重建所有 feed 文件

    Args:
        to_markdown: 是否同时生成 Markdown

    Returns:
        成功重建的日期列表
    """
    import re
    from datetime import datetime, timezone, timedelta

    success = []

    # 从内容中提取所有唯一的日期
    BEIJING_TZ = timezone(timedelta(hours=8))

    def timestamp_to_date(ts):
        try:
            if isinstance(ts, (int, float)):
                if ts < 10000000000:
                    ts *= 1000
                dt = datetime.fromtimestamp(ts / 1000, tz=BEIJING_TZ)
                return dt.strftime("%Y-%m-%d")
        except:
            pass
        return None

    dates = set()
    raw_files = sorted(glob(os.path.join(RAW_DIR, "api_responses_*.jsonl")))

    for raw_file in raw_files:
        with open(raw_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        record = json.loads(line)
                        data = record.get('data', {}).get('data', [])
                        for item in data:
                            created_time = item.get('created_time')
                            date = timestamp_to_date(created_time)
                            if date:
                                dates.add(date)
                    except:
                        pass

    print(f"从内容中找到 {len(dates)} 个唯一日期")

    for date_str in sorted(dates, reverse=True):
        print(f"\n处理：{date_str}")
        if rebuild_feed(date_str, to_markdown=to_markdown):
            success.append(date_str)

    return success


def main():
    parser = argparse.ArgumentParser(description='知乎推送流数据重建工具')
    parser.add_argument('--date', type=str, help='指定日期 (YYYY-MM-DD)')
    parser.add_argument('--all', action='store_true', help='重建所有日期')
    parser.add_argument('--to-markdown', action='store_true', help='同时生成 Markdown 文件')

    args = parser.parse_args()

    print("=" * 60)
    print("知乎推送流数据重建工具")
    print("=" * 60)
    print(f"原始数据目录：{RAW_DIR}")
    print(f"输出目录：{FEED_DIR}")

    if args.date:
        print(f"\n重建日期：{args.date}")
        success = rebuild_feed(args.date, to_markdown=args.to_markdown)
        if success:
            print("\n✓ 重建完成")
        else:
            print("\n✗ 重建失败")
    elif args.all:
        print("\n重建所有日期...")
        success = rebuild_all(to_markdown=args.to_markdown)
        print(f"\n✓ 重建完成：{len(success)} 个日期")
        for date in success:
            print(f"  - {date}")
    else:
        # 默认重建最近一天
        date_str = get_date_str(0)
        print(f"\n重建最近一天：{date_str}")
        success = rebuild_feed(date_str, to_markdown=args.to_markdown)
        if success:
            print("\n✓ 重建完成")
        else:
            print("\n✗ 原始数据不存在")


if __name__ == "__main__":
    main()
