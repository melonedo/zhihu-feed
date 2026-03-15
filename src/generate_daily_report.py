#!/usr/bin/env python3
"""
生成每日总结报告
包含昨日内容总结和今日内容总结
"""

import json
import os
import re
from datetime import datetime, timedelta

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(WORKSPACE, "output")
FEED_DIR = os.path.join(OUTPUT_DIR, "zhihu_feed")


def get_date_str(days_ago=0):
    date = datetime.now() - timedelta(days=days_ago)
    return date.strftime("%Y-%m-%d")


def clean_html_text(text):
    """清理 HTML 标签，返回纯文本"""
    if not text:
        return ""

    # 如果是列表（如 pin 类型），提取所有文本
    if isinstance(text, list):
        text_parts = []
        for item in text:
            if isinstance(item, dict):
                text_parts.append(item.get("text", "") or item.get("content", "") or item.get("own_text", ""))
            elif isinstance(item, str):
                text_parts.append(item)
        text = " ".join(text_parts)

    # 如果是字典，尝试提取 text 字段
    if isinstance(text, dict):
        text = text.get("text", "") or text.get("content", "") or json.dumps(text, ensure_ascii=False)

    # 确保是字符串
    text = str(text)

    # 移除所有 HTML 标签
    text = re.sub(r'<[^>]+>', '', text)
    # 移除多余空白
    text = re.sub(r'\s+', ' ', text)
    return text.strip()[:500]


def generate_daily_report():
    """生成每日总结报告"""
    today = get_date_str(0)
    yesterday = get_date_str(1)
    
    # 加载今日和昨日数据
    today_file = f"{FEED_DIR}/feed_{today}.json"
    yesterday_file = f"{FEED_DIR}/feed_{yesterday}.json"
    
    today_items = []
    yesterday_items = []
    
    if os.path.exists(today_file):
        with open(today_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            today_items = data.get("items", [])
    
    if os.path.exists(yesterday_file):
        with open(yesterday_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            yesterday_items = data.get("items", [])
    
    # 生成报告
    report = {
        "generated_at": datetime.now().isoformat(),
        "today": {
            "date": today,
            "total": len(today_items),
            "summary": generate_summary(today_items),
            "items_with_content": generate_items_with_content(today_items)
        },
        "yesterday": {
            "date": yesterday,
            "total": len(yesterday_items),
            "summary": generate_summary(yesterday_items),
            "items_with_content": generate_items_with_content(yesterday_items)
        },
        "comparison": {
            "total_change": len(today_items) - len(yesterday_items),
            "type_distribution_change": {}
        }
    }
    
    # 计算类型分布变化
    today_types = {}
    yesterday_types = {}
    
    for item in today_items:
        t = item.get("type", "unknown")
        today_types[t] = today_types.get(t, 0) + 1
    
    for item in yesterday_items:
        t = item.get("type", "unknown")
        yesterday_types[t] = yesterday_types.get(t, 0) + 1
    
    all_types = set(today_types.keys()) | set(yesterday_types.keys())
    for t in all_types:
        today_count = today_types.get(t, 0)
        yesterday_count = yesterday_types.get(t, 0)
        report["comparison"]["type_distribution_change"][t] = {
            "today": today_count,
            "yesterday": yesterday_count,
            "change": today_count - yesterday_count
        }
    
    # 保存报告
    report_file = f"{FEED_DIR}/daily_report.json"
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"✓ 已生成每日总结报告：{report_file}")
    print(f"\n今日内容：{len(today_items)} 条")
    print(f"昨日内容：{len(yesterday_items)} 条")
    print(f"变化：{len(today_items) - len(yesterday_items):+d} 条")
    
    return report


def generate_summary(items):
    """生成内容摘要"""
    summary = {
        "by_type": {},
        "by_user": {},
        "top_liked": [],
        "top_commented": []
    }
    
    for item in items:
        t = item.get("type", "unknown")
        summary["by_type"][t] = summary["by_type"].get(t, 0) + 1
        
        user = item.get("actor", {}).get("name", "未知")
        if user not in summary["by_user"]:
            summary["by_user"][user] = {"total": 0, "likes": 0, "comments": 0}
        summary["by_user"][user]["total"] += 1
        summary["by_user"][user]["likes"] += item.get("actions", {}).get("likes", 0)
        summary["by_user"][user]["comments"] += item.get("actions", {}).get("comments", 0)
        
        likes = item.get("actions", {}).get("likes", 0)
        comments = item.get("actions", {}).get("comments", 0)
        content = item.get("content", {})
        
        entry = {
            "type": t,
            "user": user,
            "likes": likes,
            "comments": comments,
            "title": content.get("title", ""),
            "content": clean_html_text(content.get("text", "")),
            "url": content.get("url", "")
        }
        
        if likes > 0:
            summary["top_liked"].append(entry)
        if comments > 0:
            summary["top_commented"].append(entry)
    
    # 排序并截取
    summary["top_liked"].sort(key=lambda x: x["likes"], reverse=True)
    summary["top_liked"] = summary["top_liked"][:20]
    
    summary["top_commented"].sort(key=lambda x: x["comments"], reverse=True)
    summary["top_commented"] = summary["top_commented"][:20]
    
    return summary


def generate_items_with_content(items):
    """生成包含标题和内容的项目列表"""
    result = []
    
    for item in items:
        content = item.get("content", {})
        title = content.get("title", "")
        text = clean_html_text(content.get("text", ""))
        
        if title or text:
            result.append({
                "type": item.get("type", "unknown"),
                "user": item.get("actor", {}).get("name", "未知"),
                "title": title,
                "content": text,
                "url": content.get("url", ""),
                "likes": item.get("actions", {}).get("likes", 0),
                "comments": item.get("actions", {}).get("comments", 0)
            })
    
    # 按点赞数排序
    result.sort(key=lambda x: x["likes"], reverse=True)
    
    return result


if __name__ == "__main__":
    generate_daily_report()