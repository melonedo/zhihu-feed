#!/usr/bin/env python3
"""
使用 Playwright 持久化上下文关注所有作者
完善版：尝试所有关注按钮，遇到验证码停止，保存截图分析
"""

import json
import os
import sys
import time
from datetime import datetime
from playwright.sync_api import sync_playwright

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(WORKSPACE, "output")
FOLLOWING_FILE = os.path.join(OUTPUT_DIR, "zhihu_following.json")
USER_DATA_DIR = os.path.join(OUTPUT_DIR, "zhihu_browser_data")
SCREENSHOT_DIR = os.path.join(OUTPUT_DIR, "debug_screenshots")
STATE_FILE = os.path.join(OUTPUT_DIR, "follow_state.json")

# 用户状态
STATUS_PENDING = "pending"
STATUS_FOLLOWED = "followed"
STATUS_ALREADY = "already"
STATUS_FAILED = "failed"
STATUS_CAPTCHA = "captcha"


def load_following():
    """加载关注列表
    
    合并 follow_state.json 和 zhihu_following.json 的用户
    """
    following = []
    seen_tokens = set()
    
    # 从 zhihu_following.json 获取
    if os.path.exists(FOLLOWING_FILE):
        try:
            with open(FOLLOWING_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for user in data:
                    url_token = user.get("url_token", "")
                    if url_token and url_token not in seen_tokens:
                        following.append(user)
                        seen_tokens.add(url_token)
            print(f"从 zhihu_following.json 加载 {len(following)} 个用户")
        except Exception as e:
            print(f"从 zhihu_following.json 加载失败：{e}")
    
    # 从 follow_state.json 补充缺失的用户
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r', encoding='utf-8') as f:
                state = json.load(f)
            users = state.get("users", {})
            added = 0
            for url_token, user_data in users.items():
                if url_token not in seen_tokens:
                    following.append({
                        "url_token": url_token,
                        "name": user_data.get("name", url_token)
                    })
                    seen_tokens.add(url_token)
                    added += 1
            if added > 0:
                print(f"从 follow_state.json 补充 {added} 个用户")
        except Exception as e:
            print(f"从 follow_state.json 加载失败：{e}")
    
    # 都没有
    if not following:
        print("❌ 未找到关注列表文件")
        print(f"   需要：{FOLLOWING_FILE} 或 {STATE_FILE}")
    
    return following


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"users": {}, "summary": {}}


def save_state(state):
    state["last_updated"] = datetime.now().isoformat()
    with open(STATE_FILE, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def save_screenshot(page, name):
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    try:
        page.screenshot(path=f"{SCREENSHOT_DIR}/{name}_{ts}.png", full_page=True)
        with open(f"{SCREENSHOT_DIR}/{name}_{ts}.html", 'w', encoding='utf-8') as f:
            f.write(page.content())
        return f"{SCREENSHOT_DIR}/{name}_{ts}"
    except Exception as e:
        print(f"保存截图失败：{e}")
        return None


def is_logged_in(page):
    try:
        if page.query_selector('[class*="Avatar"]'):
            return True
        login_btn = page.query_selector('button:has-text("登录")')
        if not login_btn:
            return True
    except:
        pass
    return False


def is_captcha_page(page):
    """检查是否是验证码页面"""
    try:
        title = page.title()
        if title and '安全验证' in title:
            return True
        if 'unhuman' in page.url.lower():
            return True
        content = page.content()
        if '开始验证' in content:
            return True
    except:
        pass
    return False


def wait_for_ready(page, timeout=180):
    """等待页面准备好"""
    start = time.time()
    
    while time.time() - start < timeout:
        try:
            if is_captcha_page(page):
                return "captcha"
            
            if is_logged_in(page):
                return "ready"
            
            time.sleep(2)
        except:
            time.sleep(1)
    
    return "timeout"


def check_follow_status(page):
    """检查关注状态"""
    try:
        buttons = page.query_selector_all('button')
        for btn in buttons:
            text = btn.inner_text()
            if "已关注" in text:
                return "already"
            # 检查各种关注按钮文本
            if "关注" in text and "已" not in text:
                return "not_following"
    except:
        pass
    return "unknown"


def try_follow_buttons(page):
    """
    尝试点击所有关注按钮
    返回：(是否成功，按钮数量，尝试的按钮位置)
    """
    buttons = page.query_selector_all('button')
    follow_buttons = []
    
    # 收集所有关注按钮（包含"关注"但不包含"已关注"）
    for i, btn in enumerate(buttons):
        try:
            text = btn.inner_text()
            if "关注" in text and "已" not in text:
                box = btn.bounding_box()
                if box:
                    follow_buttons.append({
                        'index': i,
                        'text': text.strip(),
                        'y': box['y'],
                        'x': box['x'],
                        'element': btn
                    })
        except:
            continue
    
    if not follow_buttons:
        return False, 0, []
    
    print(f"  找到{len(follow_buttons)}个关注按钮", end="", flush=True)
    
    # 按 Y 坐标排序，从上到下尝试
    follow_buttons.sort(key=lambda b: b['y'])
    
    tried_positions = []
    
    # 尝试点击每个按钮
    for btn_info in follow_buttons:
        try:
            # 滚动到按钮位置
            page.evaluate(f"window.scrollTo(0, {int(btn_info['y']) - 100})")
            time.sleep(0.3)
            
            # 尝试点击
            btn_info['element'].click(force=False)
            time.sleep(1)
            
            tried_positions.append(btn_info['text'])
            
            # 检查是否变成已关注
            status = check_follow_status(page)
            if status == "already":
                return True, len(follow_buttons), tried_positions
        except Exception as e:
            print(f"  按钮点击失败：{btn_info['text']}", end="", flush=True)
            continue
    
    # 所有按钮都尝试过了
    return False, len(follow_buttons), tried_positions


def get_users_to_process(state, following, batch_size=20, retry_failed_first=True):
    """获取需要处理的用户列表"""
    users_state = state.get("users", {})
    
    # 优先处理失败的用户
    if retry_failed_first:
        failed_users = []
        for i, user in enumerate(following):
            url_token = user.get('url_token')
            if not url_token:
                continue
            
            user_state = users_state.get(url_token, {}).get("status", STATUS_PENDING)
            if user_state == STATUS_FAILED:
                failed_users.append((i, user))
        
        if failed_users:
            print(f"发现 {len(failed_users)} 个失败用户，优先重试")
            return failed_users[:batch_size]
    
    # 收集未处理的用户
    pending_users = []
    for i, user in enumerate(following):
        url_token = user.get('url_token')
        if not url_token:
            continue
        
        user_state = users_state.get(url_token, {}).get("status", STATUS_PENDING)
        if user_state == STATUS_PENDING:
            pending_users.append((i, user))
    
    return pending_users[:batch_size]


def update_user_state(state, url_token, name, status, screenshot_path=None):
    """更新用户状态"""
    if url_token not in state["users"]:
        state["users"][url_token] = {"name": name, "attempts": 0}
    
    state["users"][url_token]["name"] = name
    state["users"][url_token]["status"] = status
    state["users"][url_token]["attempts"] = state["users"][url_token].get("attempts", 0) + 1
    state["users"][url_token]["last_updated"] = datetime.now().isoformat()
    if screenshot_path:
        state["users"][url_token]["screenshot"] = screenshot_path


def follow_users(retry_failed_first=True, batch_size=20):
    """关注用户"""
    following = load_following()
    state = load_state()
    
    # 初始化用户状态
    if "users" not in state:
        state["users"] = {}
    
    for user in following:
        url_token = user.get('url_token')
        if url_token and url_token not in state["users"]:
            state["users"][url_token] = {
                "name": user.get('name', '?'),
                "status": STATUS_PENDING,
                "attempts": 0,
                "last_updated": None
            }
    
    # 获取待处理用户
    to_process = get_users_to_process(state, following, batch_size, retry_failed_first)
    
    if not to_process:
        print("没有需要处理的用户！")
        print_summary(state)
        return True
    
    print(f"\n{'='*60}")
    print(f"将处理 {len(to_process)} 个用户")
    print(f"{'='*60}\n")

    os.makedirs(USER_DATA_DIR, exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=False,
            viewport={"width": 1200, "height": 800},
        )

        page = context.pages[0]
        page.set_default_timeout(15000)

        # 打开首页
        print("打开知乎首页...")
        page.goto("https://www.zhihu.com/", wait_until="domcontentloaded")
        time.sleep(3)

        # 检查状态
        print("检查状态...")
        status = wait_for_ready(page, timeout=180)
        
        if status == "captcha":
            print("\n\n⚠⚠⚠ 检测到安全验证页面！")
            print("  请在浏览器中手动完成验证")
            print("  完成后重新运行脚本继续")
            save_screenshot(page, "captcha_blocker")
            context.close()
            return False
        
        if status == "timeout":
            print("\n等待超时，退出")
            save_screenshot(page, "timeout")
            context.close()
            return False
        
        print("✓ 页面就绪\n")
        save_screenshot(page, "ready")

        # 处理用户
        success = 0
        already = 0
        failed = 0
        captcha_count = 0
        captcha_encountered = False

        for idx, (global_index, user) in enumerate(to_process, 1):
            url_token = user.get('url_token')
            name = user.get('name', '?')
            
            print(f"[{idx}/{len(to_process)}] {name} (#{global_index+1})...", end=" ")

            try:
                # 访问用户主页
                page.goto(f"https://www.zhihu.com/people/{url_token}", wait_until="domcontentloaded")
                time.sleep(2)

                # 检查是否跳转到验证码页面
                if is_captcha_page(page):
                    print("\n\n⚠⚠⚠ 遇到安全验证！")
                    captcha_count += 1
                    captcha_encountered = True
                    screenshot_path = save_screenshot(page, f"captcha_user_{url_token}")
                    
                    print(f"  已保存截图：{screenshot_path}")
                    print("  请在浏览器中手动完成验证")
                    print("  完成后重新运行脚本继续处理剩余用户")
                    
                    update_user_state(state, url_token, name, STATUS_CAPTCHA, screenshot_path)
                    save_state(state)
                    context.close()
                    return False

                # 检查关注状态
                status = check_follow_status(page)

                if status == "already":
                    print("✓ (已关注)")
                    update_user_state(state, url_token, name, STATUS_ALREADY)
                    already += 1
                    continue

                if status == "not_following":
                    # 尝试所有关注按钮
                    followed, btn_count, tried = try_follow_buttons(page)
                    
                    if followed:
                        print(f" ✓ ({btn_count}个按钮，尝试：{', '.join(tried)})")
                        update_user_state(state, url_token, name, STATUS_FOLLOWED)
                        success += 1
                    else:
                        # 关注失败，保存截图
                        screenshot_path = save_screenshot(page, f"failed_{url_token}")
                        print(f" ✗ (尝试{btn_count}个按钮都失败)")
                        print(f"  截图：{screenshot_path}")
                        update_user_state(state, url_token, name, STATUS_FAILED, screenshot_path)
                        failed += 1
                else:
                    screenshot_path = save_screenshot(page, f"unknown_{url_token}")
                    print(f" ? (未知状态)")
                    update_user_state(state, url_token, name, STATUS_FAILED, screenshot_path)
                    failed += 1

            except Exception as e:
                screenshot_path = save_screenshot(page, f"error_{url_token}")
                print(f" ✗ (错误：{str(e)[:30]})")
                print(f"  截图：{screenshot_path}")
                update_user_state(state, url_token, name, STATUS_FAILED, screenshot_path)
                failed += 1

            # 每 5 个保存一次状态
            if idx % 5 == 0:
                save_state(state)

        # 最终保存
        save_state(state)

        print(f"\n{'='*60}")
        print(f"本次完成：{success}新关注，{already}已关注，{failed}失败，{captcha_count}次验证码")
        print(f"{'='*60}")

        # 打开推送流
        try:
            page.goto("https://www.zhihu.com/follow", wait_until="domcontentloaded")
            save_screenshot(page, "follow_feed")
            print("\n✓ 已打开推送流")
        except:
            pass

        context.close()

        # 打印总结
        print_summary(state)

        # 检查是否还有未处理
        remaining = count_remaining(state)
        if remaining > 0:
            print(f"\n还有 {remaining} 个用户未处理")
            if captcha_encountered:
                print("遇到验证码拦截，请手动完成后重新运行")
            elif failed > 0:
                print(f"重试失败用户：python3 follow_users.py --retry")
            else:
                print(f"继续处理：python3 follow_users.py")
        else:
            print("\n🎉 所有用户已处理完成！")

        return remaining == 0 and failed == 0


def count_remaining(state):
    """统计剩余未处理用户数"""
    users = state.get("users", {})
    count = 0
    for url_token, data in users.items():
        status = data.get("status", STATUS_PENDING)
        if status in [STATUS_PENDING, STATUS_FAILED, STATUS_CAPTCHA]:
            count += 1
    return count


def print_summary(state):
    """打印状态总结"""
    users = state.get("users", {})
    
    followed = sum(1 for u in users.values() if u.get("status") == STATUS_FOLLOWED)
    already = sum(1 for u in users.values() if u.get("status") == STATUS_ALREADY)
    failed = sum(1 for u in users.values() if u.get("status") == STATUS_FAILED)
    captcha = sum(1 for u in users.values() if u.get("status") == STATUS_CAPTCHA)
    pending = sum(1 for u in users.values() if u.get("status") == STATUS_PENDING)
    
    print(f"\n{'='*60}")
    print(f"总状态：{followed}已关注，{already}已关注过，{failed}失败，{captcha}验证码，{pending}未处理")
    print(f"{'='*60}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description='知乎自动关注脚本')
    parser.add_argument('--retry', action='store_true', help='优先重试失败用户')
    parser.add_argument('--batch-size', type=int, default=20, help='每批处理数')
    args = parser.parse_args()

    print(f"{'='*60}")
    print("知乎关注脚本 - 完善版")
    print(f"{'='*60}\n")

    follow_users(retry_failed_first=args.retry, batch_size=args.batch_size)


if __name__ == "__main__":
    main()