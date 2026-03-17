#!/usr/bin/env python3
"""
知乎推送流收集器 - API 监控版
监控并提取 https://www.zhihu.com/api/v3/moments API 返回的结构化数据

数据处理器已移至 zhihu_feed_processor.py 模块，本文件仅保留爬虫相关代码。
"""

import json
import os
import time
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright

# 导入数据处理器模块
from zhihu_feed_processor import (
    get_date_str,
    get_timestamp,
    get_datetime_str,
    process_api_response,
    deduplicate_items,
    group_items_by_date,
    save_feed_data,
    save_summary,
    timestamp_to_date,
)

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(WORKSPACE, "output")
USER_DATA_DIR = os.path.join(OUTPUT_DIR, "zhihu_browser_data")
FEED_DIR = os.path.join(OUTPUT_DIR, "zhihu_feed")
RAW_DIR = os.path.join(OUTPUT_DIR, "zhihu_feed_raw")

# 存储 API 响应
api_responses = []
filename_holder = {'filename': None}


def ensure_dirs():
    os.makedirs(FEED_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)


def setup_request_monitoring(page, raw_dir):
    """设置请求监控

    Args:
        page: Playwright page 对象
        raw_dir: 原始数据保存目录
    """
    global api_responses, filename_holder
    api_responses = []
    # 初始化全局 filename_holder
    filename_holder = {'filename': None}

    # 标记是否正在关闭
    is_closing = False

    def handle_moments(route):
        """拦截 moments API 请求"""
        global filename_holder
        if is_closing:
            route.abort()
            return

        try:
            response = route.fetch()
            body = response.body()
            json_data = json.loads(body)

            # 构建响应记录
            record = {
                "url": response.url,
                "status": response.status,
                "data": json_data,
            }

            # 保存到 api_responses 列表（用于后续处理）
            api_responses.append(record)

            # 实时保存到 JSONL 文件：如果还没有文件名，创建一个
            if not filename_holder.get('filename'):
                datetime_str = get_datetime_str()
                filename_holder['filename'] = os.path.join(raw_dir, f"api_responses_{datetime_str}.jsonl")

            # 追加模式写入
            with open(filename_holder['filename'], 'a', encoding='utf-8') as f:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')

            print(f"✓ 捕获 moments API: {len(json_data.get('data', []))} 条数据")
            route.fulfill(response=response)
        except Exception as e:
            if "Target closed" in str(e) or "closed" in str(e).lower():
                route.abort()
            else:
                print(f"API 解析错误：{e}")
                route.continue_()

    def handle_feed(route):
        """拦截 feed API 请求"""
        global filename_holder
        if is_closing:
            route.abort()
            return

        try:
            response = route.fetch()
            body = response.body()
            json_data = json.loads(body)

            # 构建响应记录
            record = {
                "url": response.url,
                "status": response.status,
                "data": json_data,
            }

            # 保存到 api_responses 列表（用于后续处理）
            api_responses.append(record)

            # 实时保存到 JSONL 文件：如果还没有文件名，创建一个
            if not filename_holder.get('filename'):
                datetime_str = get_datetime_str()
                filename_holder['filename'] = os.path.join(raw_dir, f"api_responses_{datetime_str}.jsonl")

            # 追加模式写入
            with open(filename_holder['filename'], 'a', encoding='utf-8') as f:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')

            print(f"✓ 捕获 feed API: {len(json_data.get('data', []))} 条数据")
            route.fulfill(response=response)
        except Exception as e:
            if "Target closed" in str(e) or "closed" in str(e).lower():
                route.abort()
            else:
                print(f"API 解析错误：{e}")
                route.continue_()

    # 注册路由
    page.route("**/api/v3/moments*", handle_moments)
    page.route("**/api/v3/feed*", handle_feed)

    # 返回关闭函数和文件名 holder
    def cleanup():
        nonlocal is_closing
        is_closing = True

    return cleanup, filename_holder


def get_oldest_content_date(api_responses):
    """获取已收集内容中的最旧日期"""
    oldest_date = None

    for response in api_responses:
        data = response.get("data", {})
        items = data.get("data", [])
        for item in items:
            created_time = item.get("created_time")
            if created_time:
                try:
                    if isinstance(created_time, (int, float)):
                        if created_time < 10000000000:
                            created_time *= 1000
                        dt = datetime.fromtimestamp(created_time / 1000)
                        date_str = dt.strftime("%Y-%m-%d")
                        if oldest_date is None or date_str < oldest_date:
                            oldest_date = date_str
                except:
                    pass

    return oldest_date


def collect_feed(page, raw_dir, days_back=7):
    """收集推送流

    Args:
        page: Playwright page 对象
        raw_dir: 原始数据保存目录
        days_back: 回溯天数（默认 7 天）

    Returns:
        (api_responses, items) API 响应列表和结构化数据列表
    """
    global api_responses
    api_responses = []

    print("开始收集推送流...")
    print("监控 API: https://www.zhihu.com/api/v3/moments")
    print(f"目标：收集最近 {days_back} 天的内容")

    # 设置请求监控（传入 raw_dir 用于实时保存）
    cleanup_routes, filename_holder = setup_request_monitoring(page, raw_dir)

    # 计算目标日期
    target_date = datetime.now() - timedelta(days=days_back)
    target_date_str = target_date.strftime("%Y-%m-%d")

    print(f"目标日期：{target_date_str}")

    # 滚动页面触发 API 请求，直到收集到目标日期的内容
    scroll_count = 0
    max_scrolls = 5000
    has_old_content = False
    oldest_date = None
    last_oldest_date = None
    no_progress_count = 0
    max_no_progress = 50

    while scroll_count < max_scrolls and not has_old_content and no_progress_count < max_no_progress:
        page.evaluate("window.scrollBy(0, 500)")
        time.sleep(0.1)
        scroll_count += 1

        if scroll_count % 20 == 0:
            oldest_date = get_oldest_content_date(api_responses)
            status = f"滚动 {scroll_count} 次，已捕获 {len(api_responses)} 个 API 响应"
            if oldest_date:
                status += f"，最旧内容：{oldest_date}"
                if oldest_date <= target_date_str:
                    has_old_content = True
                    status += " ✓"
                if last_oldest_date and oldest_date == last_oldest_date:
                    no_progress_count += 1
                    status += f" (无进展 {no_progress_count}/{max_no_progress})"
                else:
                    no_progress_count = 0
                last_oldest_date = oldest_date
            print(status)

    # 最终检查最旧日期
    if not oldest_date:
        oldest_date = get_oldest_content_date(api_responses)

    print(f"\n滚动完成，共 {scroll_count} 次")
    print(f"共捕获 {len(api_responses)} 个 API 响应")
    if oldest_date:
        print(f"最旧内容日期：{oldest_date}")

    # 从所有 API 响应中提取结构化数据
    all_items = []
    for response in api_responses:
        data = response.get("data", {})
        items = process_api_response(data)
        all_items.extend(items)

    print(f"提取到 {len(all_items)} 条结构化数据")

    return api_responses, all_items


def run_collection(days_back=7):
    """执行收集任务

    Args:
        days_back: 回溯天数（默认 7 天）
    """
    ensure_dirs()

    print("=" * 60)
    print("知乎推送流收集器 - API 监控版")
    print("=" * 60)
    print(f"开始时间：{get_timestamp()}")
    print(f"回溯天数：{days_back} 天")

    cleanup_routes = None
    filename_holder = None

    try:
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=USER_DATA_DIR,
                headless=False,
                viewport={"width": 1200, "height": 800},
            )

            page = context.pages[0]
            page.set_default_timeout(30000)

            print("\n打开知乎推送流...")
            page.goto("https://www.zhihu.com/follow", wait_until="domcontentloaded")
            time.sleep(5)

            # 检查登录
            if "signin" in page.url.lower():
                print("\n⚠ 未登录，请手动登录...")
                for i in range(180):
                    time.sleep(1)
                    if "signin" not in page.url.lower():
                        print("✓ 已登录")
                        break
                else:
                    print("❌ 登录超时")
                    context.close()
                    return

            # 设置路由监控（传入 raw_dir 用于实时保存）
            cleanup_routes, _ = setup_request_monitoring(page, RAW_DIR)

            # 收集（同时实时保存到 JSONL）
            api_responses, items = collect_feed(page, RAW_DIR, days_back=days_back)

            if not items:
                print("❌ 未收集到数据")
                context.close()
                return

            # 提示已保存的文件（使用全局 filename_holder）
            if filename_holder and filename_holder.get('filename'):
                print(f"\n原始数据已实时保存至：{filename_holder['filename']}")

            # 按日期分组（排除没有日期的内容，如广告、推荐）
            items_by_date, no_date_count = group_items_by_date(items)

            if no_date_count > 0:
                print(f"跳过 {no_date_count} 条无日期内容（广告、推荐等）")

            # 保存每天的数据
            print("\n按日期保存...")
            total = 0
            today_summary = None
            yesterday_summary = None

            for date_str, date_items in sorted(items_by_date.items(), reverse=True):
                save_feed_data(date_str, date_items, FEED_DIR)
                summary = save_summary(date_str, date_items, FEED_DIR, is_daily=True)

                if date_str == get_date_str(0):
                    today_summary = summary
                elif date_str == get_date_str(1):
                    yesterday_summary = summary

                print(f"  {date_str}: {len(date_items)} 条")
                total += len(date_items)

            # 生成昨日和今日对比总结
            if today_summary and yesterday_summary:
                comparison = {
                    "generated_at": get_timestamp(),
                    "today": {
                        "date": get_date_str(0),
                        "total": today_summary["total"],
                        "by_type": today_summary["by_type"],
                        "top_liked": today_summary["top_liked"][:10],
                        "top_commented": today_summary["top_commented"][:10]
                    },
                    "yesterday": {
                        "date": get_date_str(1),
                        "total": yesterday_summary["total"],
                        "by_type": yesterday_summary["by_type"],
                        "top_liked": yesterday_summary["top_liked"][:10],
                        "top_commented": yesterday_summary["top_commented"][:10]
                    }
                }

                comparison_file = f"{FEED_DIR}/daily_comparison.json"
                with open(comparison_file, 'w', encoding='utf-8') as f:
                    json.dump(comparison, f, ensure_ascii=False, indent=2)
                print(f"\n✓ 已保存对比总结：{comparison_file}")

            print(f"\n{'=' * 60}")
            print(f"完成！共保存 {total} 条数据")
            print(f"结束时间：{get_timestamp()}")
            print(f"{'=' * 60}")

    except Exception as e:
        print(f"\n❌ 错误：{e}")
        import traceback
        traceback.print_exc()
    finally:
        if cleanup_routes:
            cleanup_routes()


def main():
    import argparse
    parser = argparse.ArgumentParser(description='知乎推送流收集器')
    parser.add_argument('--days-back', type=int, default=7, help='回溯天数（默认 7 天）')
    args = parser.parse_args()

    run_collection(days_back=args.days_back)


if __name__ == "__main__":
    main()
