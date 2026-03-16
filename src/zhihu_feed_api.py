#!/usr/bin/env python3
"""
知乎推送流收集器 - API 监控版
监控并提取 https://www.zhihu.com/api/v3/moments API 返回的结构化数据
不使用.inner_text() 等非结构化方法
"""

import json
import os
import time
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(WORKSPACE, "output")
USER_DATA_DIR = os.path.join(OUTPUT_DIR, "zhihu_browser_data")
FEED_DIR = os.path.join(OUTPUT_DIR, "zhihu_feed")
RAW_DIR = os.path.join(FEED_DIR, "raw")

# 存储 API 响应
api_responses = []


def ensure_dirs():
    os.makedirs(FEED_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)


def get_date_str(days_ago=0):
    date = datetime.now() - timedelta(days=days_ago)
    return date.strftime("%Y-%m-%d")


def get_timestamp():
    return datetime.now().isoformat()


def timestamp_to_date(ts):
    """将时间戳转换为日期"""
    try:
        if isinstance(ts, (int, float)):
            # 秒转毫秒
            if ts < 10000000000:
                ts *= 1000
            dt = datetime.fromtimestamp(ts / 1000)
            return dt.strftime("%Y-%m-%d")
        elif isinstance(ts, str):
            if "T" in ts:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                return dt.strftime("%Y-%m-%d")
    except:
        pass
    return get_date_str(0)


def setup_request_monitoring(page):
    """设置请求监控"""
    global api_responses
    api_responses = []
    
    # 标记是否正在关闭
    is_closing = False

    def handle_moments(route):
        """拦截 moments API 请求"""
        if is_closing:
            route.abort()
            return
        
        try:
            response = route.fetch()
            body = response.body()
            json_data = json.loads(body)

            # 保存 API 响应
            api_responses.append({
                "url": response.url,
                "status": response.status,
                "data": json_data,
                "timestamp": get_timestamp()
            })

            print(f"✓ 捕获 moments API: {len(json_data.get('data', []))} 条数据")

            route.fulfill(response=response)
        except Exception as e:
            # 优雅处理：浏览器关闭时的错误
            if "Target closed" in str(e) or "closed" in str(e).lower():
                route.abort()
            else:
                print(f"API 解析错误：{e}")
                route.continue_()

    def handle_feed(route):
        """拦截 feed API 请求"""
        if is_closing:
            route.abort()
            return
        
        try:
            response = route.fetch()
            body = response.body()
            json_data = json.loads(body)

            api_responses.append({
                "url": response.url,
                "status": response.status,
                "data": json_data,
                "timestamp": get_timestamp()
            })

            print(f"✓ 捕获 feed API: {len(json_data.get('data', []))} 条数据")

            route.fulfill(response=response)
        except Exception as e:
            # 优雅处理：浏览器关闭时的错误
            if "Target closed" in str(e) or "closed" in str(e).lower():
                route.abort()
            else:
                print(f"API 解析错误：{e}")
                route.continue_()

    # 注册路由
    page.route("**/api/v3/moments*", handle_moments)
    page.route("**/api/v3/feed*", handle_feed)
    
    # 返回关闭函数
    def cleanup():
        nonlocal is_closing
        is_closing = True
    
    return cleanup


def clean_html_text(text):
    """清理 HTML 标签，返回纯文本"""
    import re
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


def extract_structured_data(api_response):
    """从 API 响应中提取结构化数据"""
    items = []
    
    data_list = api_response.get("data", [])
    
    for item in data_list:
        try:
            # 跳过非字典项（可能是字符串 ID）
            if not isinstance(item, dict):
                continue
            
            structured = {
                "id": item.get("id"),
                "type": "unknown",
                "actor": {},
                "content": {},
                "actions": {"likes": 0, "comments": 0, "favorites": 0},
                "timestamp": None,
                "date": None,
                "source": "api_v3_moments"
            }

            # 获取类型 - 从 API 的 verb 字段
            verb = item.get("verb", "")
            item_type = item.get("type", "")

            # 映射类型 - 使用精确匹配（==）而非模糊匹配（in）
            # 知乎 API verb 格式：MEMBER_XXX_YYY
            if verb in ["MEMBER_ANSWER", "ANSWER_QUESTION"]:
                structured["type"] = "answer"
            elif verb in ["MEMBER_CREATE_ARTICLE", "CREATE_ARTICLE"]:
                structured["type"] = "article"
            elif verb in ["MEMBER_CREATE_PIN", "CREATE_PIN"]:
                structured["type"] = "pin"
            elif verb in ["MEMBER_VOTE_PIN", "VOTE_PIN"]:
                # 赞想法独立类型
                structured["type"] = "vote_pin"
            elif verb in ["MEMBER_VOTEUP", "VOTEUP"]:
                structured["type"] = "like"
            elif verb in ["MEMBER_FOLLOW", "FOLLOW"]:
                structured["type"] = "follow"
            elif verb in ["MEMBER_COLLECT", "COLLECT"]:
                structured["type"] = "favorite"
            elif verb in ["MEMBER_SHARE", "SHARE"]:
                structured["type"] = "share"
            elif verb in ["MEMBER_CREATE", "CREATE"]:
                structured["type"] = "publish"
            elif item_type == "feed":
                # 从 action_text 判断具体类型
                action_text = item.get("action_text", "")
                if "回答" in action_text:
                    structured["type"] = "answer"
                elif "文章" in action_text:
                    structured["type"] = "article"
                elif "想法" in action_text:
                    structured["type"] = "pin"
                elif "关注" in action_text:
                    structured["type"] = "follow"
                elif "赞" in action_text:
                    structured["type"] = "like"
                elif "收藏" in action_text:
                    structured["type"] = "favorite"
                else:
                    structured["type"] = item_type or verb or "unknown"
            else:
                # 未知类型，使用原始 verb 或 item_type，便于后续添加映射
                structured["type"] = item_type or verb or "unknown"
            
            # 获取演员（actor）- 从 actors 数组或 actor 对象
            actors = item.get("actors", [])
            if actors and len(actors) > 0:
                actor = actors[0]
                if isinstance(actor, dict):
                    structured["actor"] = {
                        "id": actor.get("id"),
                        "name": actor.get("name", ""),
                        "url_token": actor.get("urlToken", ""),
                        "url": f"https://www.zhihu.com/people/{actor.get('urlToken', '')}",
                        "avatar": actor.get("avatarUrl", "")
                    }
            
            # 如果没有 actors，检查 actor 对象
            if not structured["actor"].get("name"):
                actor = item.get("actor", {})
                if isinstance(actor, dict):
                    structured["actor"] = {
                        "id": actor.get("id"),
                        "name": actor.get("name", ""),
                        "url_token": actor.get("urlToken", ""),
                        "url": f"https://www.zhihu.com/people/{actor.get('urlToken', '')}",
                        "avatar": actor.get("avatarUrl", "")
                    }
            
            # 获取目标内容（target）- 从 API 结构化数据
            target = item.get("target", {})
            if isinstance(target, dict):
                target_type = target.get("type", "")

                # 获取标题 - 不同类型标题位置不同
                title = target.get("title", "")
                if not title and target_type == "answer":
                    # answer 的标题在 question 中
                    question = target.get("question", {})
                    if isinstance(question, dict):
                        title = question.get("title", "")

                # 获取文本内容 - 处理可能的 JSON 内容或列表
                raw_content = target.get("content", "")
                
                if isinstance(raw_content, list):
                    # 如果是列表（如 pin 类型），提取所有文本
                    text_parts = []
                    for item in raw_content:
                        if isinstance(item, dict):
                            text_parts.append(item.get("text", "") or item.get("content", "") or item.get("own_text", ""))
                        elif isinstance(item, str):
                            text_parts.append(item)
                    text_content = " ".join(text_parts)
                elif isinstance(raw_content, dict):
                    # 如果是 JSON 对象，尝试提取 text 字段
                    text_content = raw_content.get("text", "") or raw_content.get("content", "") or json.dumps(raw_content, ensure_ascii=False)
                elif isinstance(raw_content, str):
                    text_content = raw_content
                else:
                    text_content = ""
                
                # 清理 HTML 标签
                text_content = clean_html_text(text_content)

                structured["content"] = {
                    "id": target.get("id"),
                    "type": target_type,
                    "title": title,
                    "text": text_content,
                    "url": get_target_url(target, target_type)
                }
                
                # 如果是投票（voteup），target 可能是被赞的内容
                if "VOTEUP" in verb:
                    # 从 brief 获取实际内容类型
                    brief = item.get("brief", {})
                    if isinstance(brief, dict):
                        brief_type = brief.get("type", "")
                        if brief_type == "answer":
                            structured["content"]["type"] = "answer"
                        elif brief_type == "article":
                            structured["content"]["type"] = "article"
                
                # 获取目标作者信息
                target_author = target.get("author", {})
                if isinstance(target_author, dict) and not structured["actor"].get("name"):
                    structured["actor"] = {
                        "id": target_author.get("id"),
                        "name": target_author.get("name", ""),
                        "url_token": target_author.get("urlToken", ""),
                        "url": f"https://www.zhihu.com/people/{target_author.get('urlToken', '')}",
                        "avatar": target_author.get("avatarUrl", "")
                    }
                
                # 获取互动数据 - 从 target 的统计字段
                structured["actions"] = {
                    "likes": target.get("voteup_count", 0) or target.get("voteupCount", 0),
                    "comments": target.get("comment_count", 0) or target.get("commentCount", 0),
                    "favorites": target.get("favorite_count", 0) or target.get("favoriteCount", 0)
                }
            
            # 获取时间 - 从 API 的 created_time 字段
            created_time = item.get("created_time")
            if created_time:
                structured["timestamp"] = created_time
                structured["date"] = timestamp_to_date(created_time)
            else:
                # 没有时间戳的内容（如广告、推荐），标记为 null
                structured["timestamp"] = None
                structured["date"] = None

            items.append(structured)
            
        except Exception as e:
            continue
    
    return items


def get_target_url(target, target_type):
    """根据目标类型生成 URL"""
    target_id = target.get("id", "")
    
    if target_type == "answer":
        question = target.get("question", {})
        question_id = question.get("id", "") if isinstance(question, dict) else ""
        return f"https://www.zhihu.com/question/{question_id}/answer/{target_id}"
    elif target_type == "article":
        return f"https://zhuanlan.zhihu.com/p/{target_id}"
    elif target_type == "question":
        return f"https://www.zhihu.com/question/{target_id}"
    elif target_type == "pin":
        return f"https://www.zhihu.com/pin/{target_id}"
    elif target_type == "column":
        return f"https://zhuanlan.zhihu.com/{target.get('urlToken', '')}"
    else:
        return ""


def save_raw_api_data(date_str, responses):
    """保存原始 API 数据"""
    filename = f"{RAW_DIR}/api_responses_{date_str}.json"
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(responses, f, ensure_ascii=False, indent=2)
    print(f"✓ 已保存 API 响应：{filename} ({len(responses)} 个)")
    return filename


def save_feed(date_str, items):
    """保存推送数据（幂等：覆盖保存当天数据）"""
    filename = f"{FEED_DIR}/feed_{date_str}.json"

    # 去重：使用 content.url + actor.id + type + created_time 作为唯一键
    seen_keys = set()
    unique_items = []

    for item in items:
        key = (
            item.get("content", {}).get("url", ""),
            item.get("actor", {}).get("id", ""),
            item.get("type", ""),
            item.get("timestamp", "")  # 添加时间戳作为去重条件
        )
        # 跳过重复
        if key[0] and key in seen_keys:
            continue

        # 移除_raw 字段（不保存到最终文件）
        clean_item = {k: v for k, v in item.items() if not k.startswith("_")}
        unique_items.append(clean_item)

        if key[0]:
            seen_keys.add(key)

    # 保存（覆盖模式，确保幂等）
    feed_data = {
        "date": date_str,
        "items": unique_items,
        "total": len(unique_items),
        "source": "api_v3_moments",
        "last_updated": get_timestamp()
    }

    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(feed_data, f, ensure_ascii=False, indent=2)

    return len(unique_items), len(unique_items)


def save_summary(date_str, items, is_daily=False):
    """生成总结
    
    Args:
        date_str: 日期字符串
        items: 推送数据列表
        is_daily: 是否为每日总结（包含完整内容）
    """
    if not date_str:
        date_str = get_date_str(0)
    
    summary = {
        "date": date_str,
        "generated_at": get_timestamp(),
        "total": len(items),
        "by_type": {},
        "by_user": {},
        "top_liked": [],
        "top_commented": [],
        "items_with_content": [] if is_daily else None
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
        title = content.get("title", "") or ""
        text = content.get("text", "") or ""
        
        # 清理 HTML 标签
        text_clean = clean_html_text(str(text))[:500] if text else ""
        
        entry = {
            "type": t,
            "user": user,
            "likes": likes,
            "comments": comments,
            "title": title,
            "url": content.get("url", "")
        }
        
        if is_daily:
            entry["content"] = text_clean
        
        if likes > 0:
            summary["top_liked"].append(entry)
        if comments > 0:
            summary["top_commented"].append(entry)
        
        if is_daily and (title or text_clean):
            summary["items_with_content"].append(entry)
    
    summary["top_liked"].sort(key=lambda x: x["likes"], reverse=True)
    summary["top_liked"] = summary["top_liked"][:50]
    
    summary["top_commented"].sort(key=lambda x: x["comments"], reverse=True)
    summary["top_commented"] = summary["top_commented"][:50]
    
    if is_daily and summary["items_with_content"]:
        summary["items_with_content"].sort(key=lambda x: x["likes"], reverse=True)
    
    filename = f"{FEED_DIR}/summary_{date_str}.json"
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    
    print(f"  ✓ {date_str}: 总结已保存")
    return summary


def clean_html_text(text):
    """清理 HTML 标签，返回纯文本"""
    import re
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


def collect_feed(page, days_back=7):
    """收集推送流

    Args:
        page: Playwright page 对象
        days_back: 回溯天数（默认 7 天）
    """
    global api_responses
    api_responses = []

    print("开始收集推送流...")
    print("监控 API: https://www.zhihu.com/api/v3/moments")
    print(f"目标：收集最近 {days_back} 天的内容")

    # 设置请求监控
    setup_request_monitoring(page)

    # 计算目标日期
    from datetime import datetime, timedelta
    target_date = datetime.now() - timedelta(days=days_back)
    target_date_str = target_date.strftime("%Y-%m-%d")

    print(f"目标日期：{target_date_str}")

    # 滚动页面触发 API 请求，直到收集到目标日期的内容
    scroll_count = 0
    max_scrolls = 500  # 最大滚动次数（增加以获取更多历史数据）
    has_old_content = False
    oldest_date = None
    last_oldest_date = None
    no_progress_count = 0  # 连续没有新进展的次数
    max_no_progress = 50  # 连续多少次没有进展就停止

    while scroll_count < max_scrolls and not has_old_content and no_progress_count < max_no_progress:
        page.evaluate("window.scrollBy(0, 500)")
        time.sleep(0.3)
        scroll_count += 1

        if scroll_count % 20 == 0:
            # 检查已收集到的最旧日期
            oldest_date = get_oldest_content_date(api_responses)
            status = f"滚动 {scroll_count} 次，已捕获 {len(api_responses)} 个 API 响应"
            if oldest_date:
                status += f"，最旧内容：{oldest_date}"
                if oldest_date <= target_date_str:
                    has_old_content = True
                    status += " ✓"
                # 检查是否有进展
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
        # 判断停止原因
        if oldest_date > target_date_str:
            # 没有达到目标日期，检查原因
            if scroll_count >= max_scrolls:
                print(f"⚠ 已达到最大滚动次数 ({max_scrolls})，停止滚动")
            elif no_progress_count >= max_no_progress:
                print(f"⚠ 连续 {max_no_progress} 次无进展，停止滚动")

            # 检查是否还有更多内容
            if no_progress_count > 0:
                print(f"⚠ 知乎 API 限制：当前最旧日期为 {oldest_date}，无法获取更多历史数据")
            else:
                print(f"  目标日期：{target_date_str}，需要继续滚动")
    else:
        print("⚠ 未获取到任何内容")

    # 从所有 API 响应中提取结构化数据
    all_items = []
    for response in api_responses:
        data = response.get("data", {})
        items = extract_structured_data(data)
        all_items.extend(items)

    print(f"提取到 {len(all_items)} 条结构化数据")

    return api_responses, all_items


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

    cleanup_routes = None  # 路由清理函数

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

            # 设置路由监控
            cleanup_routes = setup_request_monitoring(page)

            # 收集
            api_responses, items = collect_feed(page, days_back=days_back)

            if not items:
                print("❌ 未收集到数据")
                context.close()
                return

            # 保存原始 API 数据
            print("\n保存数据...")
            content_date = get_date_str(0)
            save_raw_api_data(content_date, api_responses)

            # 按日期分组（排除没有日期的内容，如广告、推荐）
            items_by_date = {}
            no_date_count = 0
            for item in items:
                date = item.get("date")
                if date is None:
                    # 没有时间戳的内容（广告、推荐等）归为 null 日期，不保存
                    no_date_count += 1
                    continue
                if date not in items_by_date:
                    items_by_date[date] = []
                items_by_date[date].append(item)

            if no_date_count > 0:
                print(f"跳过 {no_date_count} 条无日期内容（广告、推荐等）")

            # 保存每天的数据
            print("\n按日期保存...")
            total = 0
            today_summary = None
            yesterday_summary = None

            for date_str, date_items in sorted(items_by_date.items(), reverse=True):
                count, new_count = save_feed(date_str, date_items)

                # 每日总结包含完整内容
                summary = save_summary(date_str, date_items, is_daily=True)

                if date_str == get_date_str(0):
                    today_summary = summary
                elif date_str == get_date_str(1):
                    yesterday_summary = summary

                print(f"  {date_str}: {count} 条 (新增 {new_count} 条)")
                total += count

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

                # 保存对比总结
                comparison_file = f"{FEED_DIR}/daily_comparison.json"
                with open(comparison_file, 'w', encoding='utf-8') as f:
                    json.dump(comparison, f, ensure_ascii=False, indent=2)
                print(f"\n  ✓ 已保存对比总结：{comparison_file}")

            print(f"\n{'=' * 60}")
            print(f"收集完成！")
            print(f"总条数：{total}")
            print(f"原始 API 数据：{RAW_DIR}/")
            print(f"{'=' * 60}")

            # 优雅关闭：先清理路由，再关闭浏览器
            if cleanup_routes:
                cleanup_routes()

            context.close()

    except KeyboardInterrupt:
        print("\n\n⚠ 用户中断")
        if cleanup_routes:
            cleanup_routes()
    except Exception as e:
        print(f"\n❌ 错误：{e}")
        if cleanup_routes:
            cleanup_routes()
        raise


if __name__ == "__main__":
    import signal
    import sys
    import argparse

    # 解析命令行参数
    parser = argparse.ArgumentParser(description='知乎推送流收集器')
    parser.add_argument('--days-back', type=int, default=7,
                        help='回溯天数（默认 7 天，即最近一周）')
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print("\n\n⚠ 收到中断信号，正在退出...")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        run_collection(days_back=args.days_back)
    except KeyboardInterrupt:
        print("\n\n⚠ 程序已中断")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ 程序错误：{e}")
        sys.exit(1)