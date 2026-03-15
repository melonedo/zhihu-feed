#!/usr/bin/env python3
"""
知乎用户关注列表抓取脚本
使用 Playwright 持久化浏览器获取关注列表

依赖安装:
    apt-get update && apt-get install -y python3-pip
    pip3 install playwright
    python3 -m playwright install chromium

使用:
    # 登录模式（首次运行需要）
    python3 src/zhihu_get_following.py --login

    # 抓取模式（使用已保存的登录状态）
    python3 src/zhihu_get_following.py --user buhezuobugaoxing
"""

import json
import time
import sys
import os
from playwright.sync_api import sync_playwright

# 配置
WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(WORKSPACE, "output")
USER_DATA_DIR = os.path.join(OUTPUT_DIR, "zhihu_browser_data")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "zhihu_following.json")

# 默认用户
DEFAULT_USER = "buhezuobugaoxing"


def login_and_save_state():
    """登录知乎并保存浏览器状态"""
    print("=" * 60)
    print("知乎登录")
    print("=" * 60)
    print("\n将打开浏览器，请在浏览器中完成登录")
    print("登录成功后会自动保存状态\n")
    
    # 确保输出目录存在
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(USER_DATA_DIR, exist_ok=True)
    
    with sync_playwright() as p:
        # 使用持久化浏览器上下文保存登录状态
        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            viewport={"width": 1200, "height": 800},
        )
        
        page = context.pages[0]
        
        # 打开知乎登录页
        print("打开知乎登录页面...")
        page.goto("https://www.zhihu.com/signin", wait_until="domcontentloaded")
        
        # 等待用户手动登录（自动检测登录状态）
        print("\n请在浏览器中完成登录...")
        print("检测到登录成功后会自动继续\n")
        
        # 等待登录成功（最多 5 分钟）
        for i in range(300):
            time.sleep(1)
            if "signin" not in page.url.lower():
                print("✓ 检测到已登录")
                break
            if i % 30 == 0 and i > 0:
                print(f"等待中... {i}秒")
        
        context.close()
    
    print("✓ 浏览器已关闭")
    print(f"✓ 浏览器状态已保存到：{USER_DATA_DIR}")
    print("\n下次运行可以使用 --user 参数直接抓取关注列表")


def get_following_list(user_token, max_pages=1, max_users=20):
    """获取用户的关注列表
    
    Args:
        user_token: 用户 URL token
        max_pages: 最大滚动页数（默认 1 页）
        max_users: 最大用户数（默认 20）
    """
    print(f"\n获取用户 {user_token} 的关注列表...")
    
    all_users = []
    
    with sync_playwright() as p:
        # 使用持久化浏览器上下文（自动使用已保存的登录状态）
        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False,
            viewport={"width": 1200, "height": 800},
        )
        
        page = context.pages[0]
        page.set_default_timeout(30000)
        
        # 访问用户关注列表页面
        url = f"https://www.zhihu.com/people/{user_token}/following"
        print(f"访问：{url}")
        page.goto(url, wait_until="domcontentloaded")
        time.sleep(3)
        
        # 检查是否已登录
        if "signin" in page.url.lower():
            print("\n⚠ 未登录，请先运行 --login 进行登录")
            context.close()
            return []
        
        print("✓ 已登录，开始获取关注列表...")
        
        # 滚动页面加载更多
        scroll_count = 0
        last_height = page.evaluate("document.documentElement.scrollHeight")
        
        while scroll_count < max_pages:
            # 滚动到底部
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(2)
            
            # 检查是否还有更多内容
            new_height = page.evaluate("document.body.scrollHeight")
            if new_height == last_height:
                print("已到达底部")
                break
            
            last_height = new_height
            scroll_count += 1
            
            if scroll_count % 5 == 0:
                print(f"已滚动 {scroll_count} 页...")
        
        # 从页面提取关注列表
        users = extract_following_from_page(page)
        
        # 限制用户数量
        if max_users and len(users) > max_users:
            users = users[:max_users]
            print(f"（限制为前 {max_users} 个用户）")

        print(f"\n✓ 共获取 {len(users)} 个关注用户")

        context.close()

    return users


def extract_following_from_page(page):
    """从页面中提取关注列表"""
    users = []
    
    # 方法 1: 从 initialState 中提取
    try:
        content = page.content()
        if 'initialState' in content:
            start = content.find('id="js-initialData"')
            if start != -1:
                start = content.find('>', start) + 1
                end = content.find('</script>', start)
                if end != -1:
                    json_str = content[start:end]
                    data = json.loads(json_str)
                    
                    entities = data.get('initialState', {}).get('entities', {})
                    following = entities.get('following', {})
                    
                    for user_id, user_info in following.items():
                        if isinstance(user_info, dict):
                            users.append({
                                'id': user_info.get('id', ''),
                                'name': user_info.get('name', ''),
                                'headline': user_info.get('headline', ''),
                                'url_token': user_info.get('urlToken', ''),
                                'avatar_url': user_info.get('avatarUrl', ''),
                                'follower_count': user_info.get('followerCount', 0),
                                'answer_count': user_info.get('answerCount', 0),
                                'articles_count': user_info.get('articlesCount', 0),
                            })
    except Exception as e:
        print(f"从 initialState 解析失败：{e}")
    
    # 方法 2: 从 DOM 中提取
    if not users:
        cards = page.query_selector_all('[class*="List-item"]')
        for card in cards:
            try:
                name_elem = card.query_selector('[class*="UserAvatar"]')
                if name_elem:
                    name = name_elem.get_attribute('aria-label') or name_elem.get_attribute('title') or ''
                    img = card.query_selector('img')
                    avatar = img.get_attribute('src') if img else ''
                    
                    if name:
                        users.append({
                            'name': name,
                            'avatar_url': avatar,
                            'url_token': '',
                        })
            except:
                continue
    
    return users


def save_following(users, output_file):
    """保存关注列表到文件"""
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=2)
    print(f"✓ 已保存到：{output_file}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description='知乎用户关注列表抓取脚本')
    parser.add_argument('--login', action='store_true', help='登录知乎')
    parser.add_argument('--user', type=str, default=DEFAULT_USER, help='要抓取的用户 URL token')
    parser.add_argument('--pages', type=int, default=1, help='最大滚动页数（默认 1）')
    parser.add_argument('--max-users', type=int, default=20, help='最大用户数（默认 20）')
    
    args = parser.parse_args()
    
    if args.login:
        login_and_save_state()
    elif args.user:
        users = get_following_list(args.user, max_pages=args.pages, max_users=args.max_users)

        if users:
            save_following(users, OUTPUT_FILE)

            # 显示前 10 个
            print("\n前 10 个关注用户:")
            for i, user in enumerate(users[:10], 1):
                name = user.get('name', 'N/A')
                headline = user.get('headline', '')[:30] if user.get('headline') else '无简介'
                print(f"  {i}. {name} - {headline}")

            if len(users) > 10:
                print(f"  ... 还有 {len(users) - 10} 个用户")


if __name__ == "__main__":
    main()