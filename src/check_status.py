#!/usr/bin/env python3
"""
检查当前状态
"""

import json
import os
from datetime import datetime

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(WORKSPACE, "output")


def check_status():
    """检查所有状态"""
    print("=" * 60)
    print("知乎自动化工具 - 状态检查")
    print("=" * 60)
    print()
    
    # 1. 检查登录状态
    print("1. 登录状态")
    browser_data = os.path.join(OUTPUT_DIR, "zhihu_browser_data")
    if os.path.exists(browser_data):
        files = os.listdir(browser_data)
        print(f"   ✓ 浏览器数据目录存在 ({len(files)} 个文件)")
        if "Default" in files:
            print(f"   ✓ 用户配置文件存在")
    else:
        print(f"   ✗ 浏览器数据目录不存在，需要重新登录")
    print()

    # 2. 检查关注进度
    print("2. 关注进度")
    state_file = os.path.join(OUTPUT_DIR, "follow_state.json")
    if os.path.exists(state_file):
        with open(state_file, 'r') as f:
            state = json.load(f)
        users = state.get("users", {})
        followed = sum(1 for u in users.values() if u.get("status") == "followed")
        already = sum(1 for u in users.values() if u.get("status") == "already")
        pending = sum(1 for u in users.values() if u.get("status") == "pending")
        failed = sum(1 for u in users.values() if u.get("status") in ["failed", "captcha"])
        print(f"   已关注：{followed}")
        print(f"   已跳过：{already}")
        print(f"   未处理：{pending}")
        print(f"   失败：{failed}")
    else:
        print(f"   ✗ 状态文件不存在")
    print()

    # 3. 检查推送流数据
    print("3. 推送流数据")
    feed_dir = os.path.join(OUTPUT_DIR, "zhihu_feed")
    if os.path.exists(feed_dir):
        files = [f for f in os.listdir(feed_dir) if f.endswith(".json")]
        print(f"   ✓ 推送目录存在 ({len(files)} 个文件)")
        
        # 检查最新 feed 文件
        feed_files = [f for f in files if f.startswith("feed_20")]
        if feed_files:
            latest = sorted(feed_files)[-1]
            with open(os.path.join(feed_dir, latest), 'r') as f:
                data = json.load(f)
            print(f"   最新数据：{latest}")
            print(f"   总条数：{data.get('total', 0)}")
    else:
        print(f"   ✗ 推送目录不存在")
    print()
    
    # 4. 检查报告
    print("4. 每日报告")
    report_file = os.path.join(feed_dir, "daily_report.json")
    if os.path.exists(report_file):
        with open(report_file, 'r') as f:
            report = json.load(f)
        print(f"   ✓ 报告已生成")
        print(f"   生成时间：{report.get('generated_at', 'N/A')}")
        print(f"   今日：{report.get('today', {}).get('total', 0)} 条")
        print(f"   昨日：{report.get('yesterday', {}).get('total', 0)} 条")
    else:
        print(f"   ✗ 报告未生成")
    print()
    
    # 5. 磁盘使用
    print("5. 磁盘使用")
    total_size = 0
    for dirpath, dirnames, filenames in os.walk(WORKSPACE):
        for f in filenames:
            if f.endswith(".json") or f.endswith(".png") or f.endswith(".html"):
                fp = os.path.join(dirpath, f)
                total_size += os.path.getsize(fp)
    print(f"   数据文件总大小：{total_size / 1024 / 1024:.1f} MB")
    print()
    
    print("=" * 60)


if __name__ == "__main__":
    check_status()