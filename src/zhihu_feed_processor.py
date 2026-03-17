#!/usr/bin/env python3
"""
知乎推送流数据处理模块
提供从原始 API 数据到结构化 feed 数据的完整处理流程

可独立使用（无需爬虫），仅需原始 API 响应数据即可生成 feed 文件。
"""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Any, Optional, Tuple

# 北京时间时区（UTC+8）
BEIJING_TZ = timezone(timedelta(hours=8))


# ============ 工具函数 ============

def get_date_str(days_ago: int = 0) -> str:
    """获取偏移 days_ago 天的日期字符串（北京时间）"""
    date = datetime.now(BEIJING_TZ) - timedelta(days=days_ago)
    return date.strftime("%Y-%m-%d")


def get_timestamp() -> str:
    """获取当前时间戳字符串（北京时间）"""
    return datetime.now(BEIJING_TZ).isoformat()


def get_datetime_str() -> str:
    """获取当前日期时间字符串（北京时间，用于文件命名）"""
    return datetime.now(BEIJING_TZ).strftime("%Y-%m-%d_%H-%M-%S")


def timestamp_to_date(ts: Any) -> Optional[str]:
    """将时间戳转换为日期字符串（北京时间）"""
    try:
        if isinstance(ts, (int, float)):
            # 秒转毫秒
            if ts < 10000000000:
                ts *= 1000
            dt = datetime.fromtimestamp(ts / 1000, tz=BEIJING_TZ)
            return dt.strftime("%Y-%m-%d")
        elif isinstance(ts, str):
            if "T" in ts:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                # 转换为北京时间
                dt_beijing = dt.astimezone(BEIJING_TZ)
                return dt_beijing.strftime("%Y-%m-%d")
    except Exception:
        pass
    return None


def clean_html_text(text: Any) -> str:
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


def get_target_url(target: Dict, target_type: str) -> str:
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


# ============ 类型映射 ============

TYPE_MAPPING = {
    # verb 映射
    "MEMBER_ANSWER": "answer",
    "ANSWER_QUESTION": "answer",
    "MEMBER_CREATE_ARTICLE": "article",
    "CREATE_ARTICLE": "article",
    "MEMBER_CREATE_PIN": "pin",
    "CREATE_PIN": "pin",
    "MEMBER_VOTE_PIN": "vote_pin",
    "VOTE_PIN": "vote_pin",
    "MEMBER_VOTEUP_ANSWER": "like",
    "MEMBER_VOTEUP_ARTICLE": "like",
    "VOTEUP": "like",
    "MEMBER_FOLLOW": "follow",
    "FOLLOW": "follow",
    "MEMBER_COLLECT": "favorite",
    "COLLECT": "favorite",
    "MEMBER_SHARE": "share",
    "SHARE": "share",
    "MEMBER_CREATE": "publish",
    "CREATE": "publish",
}

# action_text 映射
ACTION_TEXT_MAPPING = {
    "回答": "answer",
    "文章": "article",
    "想法": "pin",
    "关注": "follow",
    "赞": "like",
    "收藏": "favorite",
}


# ============ 核心数据提取 ============

def map_item_type(verb: str, item_type: str, action_text: str = "") -> str:
    """根据 verb、item_type、action_text 映射为标准类型"""
    # 优先从 verb 映射
    if verb in TYPE_MAPPING:
        return TYPE_MAPPING[verb]

    # 从 item_type 判断
    if item_type == "feed" and action_text:
        for keyword, mapped_type in ACTION_TEXT_MAPPING.items():
            if keyword in action_text:
                return mapped_type

    # 返回原始 item_type 或 verb
    return item_type or verb or "unknown"


def extract_actor(item: Dict) -> str:
    """提取执行操作的人（如点赞者、转发者）的名字"""
    # 从 actors 数组
    actors = item.get("actors", [])
    if actors and len(actors) > 0:
        actor = actors[0]
        if isinstance(actor, dict):
            return actor.get("name", "")

    # 从 actor 对象
    actor = item.get("actor", {})
    if isinstance(actor, dict):
        return actor.get("name", "")

    return ""


def extract_author(target: Dict) -> str:
    """提取内容原作者的名字"""
    target_author = target.get("author", {})
    if isinstance(target_author, dict):
        return target_author.get("name", "")
    return ""


def extract_content(target: Dict, verb: str) -> Dict:
    """提取目标内容"""
    target_type = target.get("type", "")

    # 获取标题
    title = target.get("title", "")
    if not title and target_type == "answer":
        question = target.get("question", {})
        if isinstance(question, dict):
            title = question.get("title", "")

    # 获取文本内容
    raw_content = target.get("content", "")
    text_content = ""

    if isinstance(raw_content, list):
        text_parts = []
        for elem in raw_content:
            if isinstance(elem, dict):
                text_parts.append(elem.get("text", "") or elem.get("content", "") or elem.get("own_text", ""))
            elif isinstance(elem, str):
                text_parts.append(elem)
        text_content = " ".join(text_parts)
    elif isinstance(raw_content, dict):
        text_content = raw_content.get("text", "") or raw_content.get("content", "") or json.dumps(raw_content, ensure_ascii=False)
    elif isinstance(raw_content, str):
        text_content = raw_content

    text_content = clean_html_text(text_content)

    # 如果是 voteup，从 brief 获取实际内容类型
    content_type = target_type
    if "VOTEUP" in verb:
        brief = target.get("brief", {})
        if isinstance(brief, dict):
            brief_type = brief.get("type", "")
            if brief_type in ["answer", "article"]:
                content_type = brief_type

    return {
        "id": target.get("id"),
        "type": content_type,
        "title": title,
        "text": text_content,
        "url": get_target_url(target, target_type)
    }


def extract_actions(target: Dict) -> Dict:
    """提取互动数据"""
    return {
        "likes": target.get("voteup_count", 0) or target.get("voteupCount", 0),
        "comments": target.get("comment_count", 0) or target.get("commentCount", 0),
        "favorites": target.get("favorite_count", 0) or target.get("favoriteCount", 0)
    }


def extract_timestamp(item: Dict) -> Tuple[Optional[int], Optional[str]]:
    """提取时间戳和日期"""
    created_time = item.get("created_time")
    if created_time:
        return created_time, timestamp_to_date(created_time)
    return None, None


def extract_structured_item(item: Dict) -> Optional[Dict]:
    """从单个 API 响应项提取结构化数据

    Args:
        item: API 响应中的单个数据项

    Returns:
        结构化数据字典，如果提取失败返回 None
    """
    if not isinstance(item, dict):
        return None

    verb = item.get("verb", "")
    item_type = item.get("type", "")
    action_text = item.get("action_text", "")

    # 映射类型
    mapped_type = map_item_type(verb, item_type, action_text)

    # 获取演员（执行操作的人）
    actor = extract_actor(item)

    # 获取目标和内容
    target = item.get("target", {})
    content = {}
    author = {}
    actions = {"likes": 0, "comments": 0, "favorites": 0}

    if isinstance(target, dict):
        content = extract_content(target, verb)
        author = extract_author(target)
        actions = extract_actions(target)

    # 获取时间
    timestamp, date = extract_timestamp(item)

    return {
        "id": item.get("id"),
        "type": mapped_type,
        "actor": actor,  # 执行操作的人（如点赞者）
        "author": author,  # 内容原作者（如文章作者、回答作者）
        "content": content,
        "actions": actions,
        "timestamp": timestamp,
        "date": date,
        "source": "api_v3_moments"
    }


def process_api_response(api_response: Dict) -> List[Dict]:
    """从 API 响应中提取所有结构化数据

    Args:
        api_response: API 响应数据（包含 data 字段）

    Returns:
        结构化数据列表
    """
    items = []
    data_list = api_response.get("data", [])

    for item in data_list:
        # 跳过广告
        item_type = item.get("type", "")
        if item_type == "feed_advert":
            continue

        # 处理 feed_group：提取嵌套的 feed
        if item_type == "feed_group":
            group_items = item.get("list", [])
            if isinstance(group_items, list):
                for group_item in group_items:
                    structured = extract_structured_item(group_item)
                    if structured:
                        items.append(structured)
            continue

        structured = extract_structured_item(item)
        if structured:
            items.append(structured)

    return items


def process_multiple_api_responses(responses: List[Dict]) -> List[Dict]:
    """处理多个 API 响应

    Args:
        responses: API 响应列表

    Returns:
        合并后的结构化数据列表
    """
    all_items = []
    for response in responses:
        data = response.get("data", {})
        items = process_api_response(data)
        all_items.extend(items)
    return all_items


# ============ 数据去重与保存 ============

def deduplicate_items(items: List[Dict]) -> List[Dict]:
    """去重：使用 content.url + actor + type + timestamp 作为唯一键"""
    seen_keys = set()
    unique_items = []

    for item in items:
        key = (
            item.get("content", {}).get("url", ""),
            item.get("actor", ""),  # 字符串
            item.get("type", ""),
            item.get("timestamp", "")
        )

        # 跳过重复
        if key[0] and key in seen_keys:
            continue

        # 移除_raw 字段（不保存到最终文件）
        clean_item = {k: v for k, v in item.items() if not k.startswith("_")}
        unique_items.append(clean_item)

        if key[0]:
            seen_keys.add(key)

    return unique_items


def group_items_by_date(items: List[Dict]) -> Tuple[Dict[str, List[Dict]], int]:
    """按日期分组（排除没有日期的内容）

    Returns:
        (按日期分组的字典，跳过的项目数)
    """
    items_by_date = {}
    no_date_count = 0

    for item in items:
        date = item.get("date")
        if date is None:
            no_date_count += 1
            continue
        if date not in items_by_date:
            items_by_date[date] = []
        items_by_date[date].append(item)

    return items_by_date, no_date_count


def save_feed_data(date_str: str, items: List[Dict], feed_dir: str) -> Tuple[int, int]:
    """保存推送数据到文件（幂等：覆盖保存当天数据）

    Args:
        date_str: 日期字符串
        items: 推送数据列表
        feed_dir: 输出目录

    Returns:
        (总数，新增数)
    """
    # 去重
    unique_items = deduplicate_items(items)

    # 保存
    feed_data = {
        "date": date_str,
        "items": unique_items,
        "total": len(unique_items),
        "source": "api_v3_moments",
        "last_updated": get_timestamp()
    }

    filename = os.path.join(feed_dir, f"feed_{date_str}.json")
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(feed_data, f, ensure_ascii=False, indent=2)

    return len(unique_items), len(unique_items)


def save_raw_api_data(date_str: str, responses: List[Dict], raw_dir: str, use_datetime: bool = True) -> str:
    """保存原始 API 数据（JSONL 格式，逐行保存）

    Args:
        date_str: 日期字符串
        responses: API 响应列表
        raw_dir: 输出目录
        use_datetime: 是否使用日期时间（避免一天运行多次时互相覆盖）

    Returns:
        保存的文件路径
    """
    if use_datetime:
        # 使用日期时间命名：api_responses_2026-03-17_14-30-00.jsonl
        datetime_str = get_datetime_str()
        filename = os.path.join(raw_dir, f"api_responses_{datetime_str}.jsonl")
    else:
        # 仅使用日期命名：api_responses_2026-03-17.jsonl
        filename = os.path.join(raw_dir, f"api_responses_{date_str}.jsonl")

    # JSONL 格式：每行一个 JSON 对象
    with open(filename, 'w', encoding='utf-8') as f:
        for response in responses:
            f.write(json.dumps(response, ensure_ascii=False) + '\n')

    return filename


# ============ 从原始文件加载 ============

def load_raw_api_responses(raw_dir: str, date_str: str) -> Optional[List[Dict]]:
    """从文件加载原始 API 响应数据（支持 JSONL 格式和带时间戳的文件名）

    Args:
        raw_dir: 原始数据目录
        date_str: 日期字符串

    Returns:
        API 响应列表，如果文件不存在返回 None
    """
    import glob
    # 匹配 api_responses_2026-03-17.jsonl 或 api_responses_2026-03-17_14-30-00.jsonl
    pattern = os.path.join(raw_dir, f"api_responses_{date_str}*.jsonl")
    files = sorted(glob.glob(pattern))

    if not files:
        return None

    # 合并所有文件的数据
    all_responses = []
    for file in files:
        with open(file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        data = json.loads(line)
                        all_responses.append(data)
                    except json.JSONDecodeError:
                        continue

    return all_responses


def load_feed_data(feed_dir: str, date_str: str) -> Optional[Dict]:
    """从文件加载已处理的 feed 数据

    Args:
        feed_dir: feed 数据目录
        date_str: 日期字符串

    Returns:
        feed 数据字典，如果文件不存在返回 None
    """
    filename = os.path.join(feed_dir, f"feed_{date_str}.json")
    if not os.path.exists(filename):
        return None

    with open(filename, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_summary(date_str: str, items: List[Dict], feed_dir: str, is_daily: bool = False) -> Dict:
    """生成总结

    Args:
        date_str: 日期字符串
        items: 推送数据列表
        feed_dir: 输出目录
        is_daily: 是否为每日总结（包含完整内容）

    Returns:
        总结数据字典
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

        user = item.get("actor", "未知")  # 字符串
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

    filename = os.path.join(feed_dir, f"summary_{date_str}.json")
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(f"  ✓ {date_str}: 总结已保存")
    return summary


# ============ 高层接口：从原始数据生成 feed ============

def generate_feed_from_raw(raw_dir: str, feed_dir: str, date_str: str, use_next_day_response: bool = True, filter_by_date: bool = True) -> Optional[str]:
    """从原始 API 数据生成 feed 文件（无需爬虫）

    Args:
        raw_dir: 原始 API 数据目录
        feed_dir: 输出 feed 目录
        date_str: 日期字符串
        use_next_day_response: 是否优先使用下一天的 API 响应（知乎 API 响应是累积的，下一天的响应包含当天的完整数据）
        filter_by_date: 是否按日期过滤（从累积数据中只提取指定日期的内容）

    Returns:
        生成的 feed 文件路径，如果失败返回 None
    """
    from datetime import timedelta

    # 优先使用下一天的 API 响应
    responses = None
    if use_next_day_response:
        # 计算下一天日期
        date_obj = datetime.strptime(date_str, "%Y-%m-%d") + timedelta(days=1)
        next_day_str = date_obj.strftime("%Y-%m-%d")
        responses = load_raw_api_responses(raw_dir, next_day_str)
        if responses:
            print(f"使用下一天的 API 响应：{next_day_str}")

    # 如果没有下一天的响应，使用当天的
    if not responses:
        responses = load_raw_api_responses(raw_dir, date_str)
        if not responses:
            print(f"原始数据不存在：{date_str}")
            return None

    # 处理多个响应（可能是多个 API 调用的结果）
    all_items = []
    for response in responses:
        items = process_api_response(response.get('data', {}))
        all_items.extend(items)

    # 按日期过滤（只保留指定日期的内容）
    if filter_by_date:
        all_items = [item for item in all_items if item.get('date') == date_str]
        print(f"过滤后保留 {len(all_items)} 条（{date_str}）")

    # 去重
    unique_items = deduplicate_items(all_items)

    # 保存
    feed_data = {
        "date": date_str,
        "items": unique_items,
        "total": len(unique_items),
        "source": "api_v3_moments",
        "last_updated": get_timestamp()
    }

    filename = os.path.join(feed_dir, f"feed_{date_str}.json")
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(feed_data, f, ensure_ascii=False, indent=2)

    print(f"已生成 feed: {filename} ({len(unique_items)} 条)")
    return filename


def generate_all_feeds_from_raw(raw_dir: str, feed_dir: str) -> List[str]:
    """从原始 API 数据生成所有 feed 文件

    Args:
        raw_dir: 原始 API 数据目录
        feed_dir: 输出 feed 目录

    Returns:
        生成的 feed 文件路径列表
    """
    generated = []

    # 查找所有原始数据文件
    import glob
    raw_files = sorted(glob.glob(os.path.join(raw_dir, "api_responses_*.json")))

    for raw_file in raw_files:
        date_str = raw_file.split('_')[-1].replace('.json', '')
        result = generate_feed_from_raw(raw_dir, feed_dir, date_str)
        if result:
            generated.append(result)

    return generated
