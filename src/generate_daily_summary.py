#!/usr/bin/env python3
"""
知乎每日总结生成器
从已收集的推送数据生成 Markdown 格式的每日总结报告

使用:
    python3 src/generate_daily_summary.py --days-back 7 --output output/zhihu_feed/weekly_summary.md
"""

import json
import os
import argparse
from datetime import datetime, timedelta


def get_date_str(offset):
    """获取偏移 offset 天的日期字符串"""
    date = datetime.now() - timedelta(days=offset)
    return date.strftime("%Y-%m-%d")


def generate_summary(days_back=7, output_file=None):
    """生成每日总结 Markdown 报告

    Args:
        days_back: 回溯天数
        output_file: 输出文件路径
    """
    # 计算日期范围
    dates = []
    for i in range(days_back - 1, -1, -1):
        dates.append(get_date_str(i))

    # 确定输出目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    workspace = os.path.dirname(script_dir)
    feed_dir = os.path.join(workspace, "output", "zhihu_feed")

    all_user_stats = {}
    all_top_contents = []
    type_total = {'answer': 0, 'article': 0, 'pin': 0, 'vote_pin': 0, 'follow': 0}
    daily_stats = []

    # 读取每日 summary 数据
    for day in dates:
        summary_file = os.path.join(feed_dir, f"summary_{day}.json")
        if not os.path.exists(summary_file):
            daily_stats.append({'date': day, 'available': False})
            continue

        try:
            with open(summary_file, 'r', encoding='utf-8') as f:
                d = json.load(f)

            daily_stats.append({
                'date': day,
                'available': True,
                'total': d['total'],
                'by_type': d['by_type'],
            })

            # 汇总用户数据
            for user, stats in d.get('by_user', {}).items():
                if user not in all_user_stats:
                    all_user_stats[user] = {'total': 0, 'likes': 0, 'comments': 0}
                all_user_stats[user]['total'] += stats.get('total', 0)
                all_user_stats[user]['likes'] += stats.get('likes', 0)
                all_user_stats[user]['comments'] += stats.get('comments', 0)

            # 收集高赞内容
            if 'top_liked' in d:
                all_top_contents.extend(d['top_liked'])

            # 汇总类型分布
            for t in type_total.keys():
                type_total[t] += d['by_type'].get(t, 0)
        except Exception as e:
            print(f"读取 {day} 失败：{e}")
            daily_stats.append({'date': day, 'available': False})

    # 生成 Markdown 报告
    markdown = generate_markdown_report(dates, daily_stats, all_user_stats, all_top_contents, type_total)

    # 输出
    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(markdown)
        print(f"总结报告已保存到：{output_file}")
    else:
        print(markdown)

    return markdown


def generate_markdown_report(dates, daily_stats, user_stats, top_contents, type_total):
    """生成 Markdown 格式报告"""
    lines = []

    # 标题
    start_date = dates[0][5:] if dates else "Unknown"
    end_date = dates[-1][5:] if dates else "Unknown"
    lines.append(f"# 知乎每日推送总结 ({start_date} ~ {end_date})")
    lines.append("")

    # 数据概览
    lines.append("## 数据概览")
    lines.append("")
    lines.append("| 日期 | 总数 | 回答 | 文章 | 想法 |")
    lines.append("|------|------|------|------|------|")

    for stat in daily_stats:
        if stat['available']:
            day = stat['date'][5:]
            total = stat['total']
            answer = stat['by_type'].get('answer', 0)
            article = stat['by_type'].get('article', 0)
            pin = stat['by_type'].get('pin', 0) + stat['by_type'].get('vote_pin', 0)
            lines.append(f"| {day} | {total} | {answer} | {article} | {pin} |")
        else:
            lines.append(f"| {stat['date'][5:]} | - | - | - | - |")

    lines.append("")

    # 用户活跃度 Top 10
    lines.append("## 用户活跃度 Top 10")
    lines.append("")
    lines.append("| 排名 | 用户 | 总赞数 | 总评论 | 内容数 |")
    lines.append("|------|------|--------|--------|--------|")

    top_users = sorted(user_stats.items(), key=lambda x: x[1]['likes'], reverse=True)[:10]
    for i, (user, stats) in enumerate(top_users, 1):
        lines.append(f"| {i} | {user} | {stats['likes']:,} | {stats['comments']:,} | {stats['total']} |")

    lines.append("")

    # 高赞内容 Top 20
    lines.append("## 高赞内容 Top 20")
    lines.append("")
    lines.append("| 排名 | 类型 | 标题 | 作者 | 赞 | 评论 |")
    lines.append("|------|------|------|------|-----|------|")

    top_contents.sort(key=lambda x: x.get('likes', 0), reverse=True)
    for i, item in enumerate(top_contents[:20], 1):
        title = item.get('title', '')
        if len(title) > 40:
            title = title[:40] + '...'
        item_type = item.get('type', '')
        user = item.get('user', '')
        likes = item.get('likes', 0)
        comments = item.get('comments', 0)
        lines.append(f"| {i} | {item_type} | {title} | {user} | {likes:,} | {comments:,} |")

    lines.append("")

    # 内容类型分布
    lines.append("## 内容类型分布")
    lines.append("")
    lines.append("| 类型 | 数量 | 占比 |")
    lines.append("|------|------|------|")

    total_sum = sum(type_total.values())
    if total_sum > 0:
        for t, count in sorted(type_total.items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                percentage = count / total_sum * 100
                lines.append(f"| {t} | {count} | {percentage:.1f}% |")

    lines.append("")
    lines.append("---")
    lines.append(f"*数据生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}*")
    lines.append("*数据来源：知乎推送流 (output/zhihu_feed/)*")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description='知乎每日总结生成器')
    parser.add_argument('--days-back', type=int, default=7, help='回溯天数（默认 7 天）')
    parser.add_argument('--output', type=str, help='输出文件路径')

    args = parser.parse_args()

    generate_summary(days_back=args.days_back, output_file=args.output)


if __name__ == "__main__":
    main()
