#!/usr/bin/env python3
"""
知乎自动化工具 - 完整流程测试脚本

测试场景：
1. 没有 follow_state.json，没有 zhihu_following.json
2. 有 follow_state.json，没有 zhihu_following.json
3. 没有 follow_state.json，有 zhihu_following.json
4. 有 follow_state.json，有 zhihu_following.json

每次测试只关注 1 个人，若所有用户已关注，则读取第二页关注列表
"""

import json
import os
import sys
import subprocess
import shutil
from datetime import datetime

# 配置
WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(WORKSPACE, "output")
SRC_DIR = os.path.join(WORKSPACE, "src")

# 测试用户
TEST_USER = "buhezuobugaoxing"

# 备份目录
BACKUP_DIR = os.path.join(OUTPUT_DIR, ".backup")


def log(message):
    """打印日志"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {message}")


def run_command(cmd, description=""):
    """运行命令"""
    if description:
        log(f"执行：{description}")
    log(f"命令：{' '.join(cmd)}")
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.stdout:
        for line in result.stdout.strip().split('\n'):
            log(f"  {line}")
    
    if result.returncode != 0:
        log(f"❌ 失败：{result.stderr}")
        return False
    
    log("✓ 成功")
    return True


def backup_file(filepath):
    """备份文件"""
    if os.path.exists(filepath):
        os.makedirs(BACKUP_DIR, exist_ok=True)
        backup_path = os.path.join(BACKUP_DIR, os.path.basename(filepath))
        shutil.copy(filepath, backup_path)
        log(f"备份：{filepath} -> {backup_path}")


def restore_file(filepath):
    """恢复文件"""
    backup_path = os.path.join(BACKUP_DIR, os.path.basename(filepath))
    if os.path.exists(backup_path):
        shutil.copy(backup_path, filepath)
        log(f"恢复：{backup_path} -> {filepath}")
        return True
    return False


def remove_file(filepath):
    """删除文件"""
    if os.path.exists(filepath):
        os.remove(filepath)
        log(f"删除：{filepath}")


def get_following_list(page=1, max_users=5):
    """获取关注列表"""
    log(f"\n{'='*60}")
    log(f"步骤 1: 获取关注列表 (第{page}页)")
    log(f"{'='*60}")
    
    cmd = [
        sys.executable,
        os.path.join(SRC_DIR, "zhihu_get_following.py"),
        "--user", TEST_USER,
        "--pages", str(page),
        "--max-users", str(max_users)
    ]
    
    return run_command(cmd, "获取关注列表")


def follow_users(batch_size=1):
    """关注用户"""
    log(f"\n{'='*60}")
    log(f"步骤 2: 批量关注用户")
    log(f"{'='*60}")
    
    cmd = [
        sys.executable,
        os.path.join(SRC_DIR, "follow_users.py"),
        "--batch-size", str(batch_size)
    ]
    
    return run_command(cmd, "关注用户")


def collect_feed():
    """收集推送流"""
    log(f"\n{'='*60}")
    log(f"步骤 3: 收集推送流")
    log(f"{'='*60}")
    
    cmd = [
        sys.executable,
        os.path.join(SRC_DIR, "zhihu_feed_api.py")
    ]
    
    return run_command(cmd, "收集推送流")


def generate_report():
    """生成每日报告"""
    log(f"\n{'='*60}")
    log(f"步骤 4: 生成每日报告")
    log(f"{'='*60}")
    
    cmd = [
        sys.executable,
        os.path.join(SRC_DIR, "generate_daily_report.py")
    ]
    
    return run_command(cmd, "生成报告")


def check_status():
    """检查状态"""
    log(f"\n{'='*60}")
    log(f"步骤 5: 检查状态")
    log(f"{'='*60}")
    
    cmd = [
        sys.executable,
        os.path.join(SRC_DIR, "check_status.py")
    ]
    
    return run_command(cmd, "检查状态")


def get_follow_state():
    """获取关注状态"""
    state_file = os.path.join(OUTPUT_DIR, "follow_state.json")
    if os.path.exists(state_file):
        with open(state_file, 'r') as f:
            return json.load(f)
    return None


def check_all_followed():
    """检查是否所有用户都已关注"""
    state = get_follow_state()
    if not state:
        return False
    
    users = state.get("users", {})
    if not users:
        return False
    
    # 检查是否所有用户都已关注或已跳过
    for user_data in users.values():
        status = user_data.get("status", "")
        if status in ["pending", "failed", "captcha"]:
            return False
    
    return True


def test_scenario_1():
    """测试场景 1: 没有 follow_state.json，没有 zhihu_following.json"""
    log("\n" + "="*70)
    log("测试场景 1: 没有 follow_state.json，没有 zhihu_following.json")
    log("="*70)
    
    # 备份并删除文件
    backup_file(os.path.join(OUTPUT_DIR, "follow_state.json"))
    backup_file(os.path.join(OUTPUT_DIR, "zhihu_following.json"))
    remove_file(os.path.join(OUTPUT_DIR, "follow_state.json"))
    remove_file(os.path.join(OUTPUT_DIR, "zhihu_following.json"))
    
    # 获取关注列表
    if not get_following_list(page=1, max_users=5):
        return False
    
    # 关注 1 个用户
    if not follow_users(batch_size=1):
        return False
    
    # 检查状态
    check_status()
    
    log("\n✓ 场景 1 测试完成")
    return True


def test_scenario_2():
    """测试场景 2: 有 follow_state.json，没有 zhihu_following.json"""
    log("\n" + "="*70)
    log("测试场景 2: 有 follow_state.json，没有 zhihu_following.json")
    log("="*70)
    
    # 恢复 follow_state.json
    restore_file(os.path.join(OUTPUT_DIR, "follow_state.json"))
    
    # 删除 zhihu_following.json
    remove_file(os.path.join(OUTPUT_DIR, "zhihu_following.json"))
    
    # 获取关注列表（应该能兼容已有状态）
    if not get_following_list(page=1, max_users=5):
        return False
    
    # 关注 1 个用户
    if not follow_users(batch_size=1):
        return False
    
    # 检查状态
    check_status()
    
    log("\n✓ 场景 2 测试完成")
    return True


def test_scenario_3():
    """测试场景 3: 没有 follow_state.json，有 zhihu_following.json"""
    log("\n" + "="*70)
    log("测试场景 3: 没有 follow_state.json，有 zhihu_following.json")
    log("="*70)
    
    # 删除 follow_state.json
    remove_file(os.path.join(OUTPUT_DIR, "follow_state.json"))
    
    # 恢复 zhihu_following.json
    restore_file(os.path.join(OUTPUT_DIR, "zhihu_following.json"))
    
    # 关注用户（应该能从 zhihu_following.json 读取）
    if not follow_users(batch_size=1):
        return False
    
    # 检查状态
    check_status()
    
    log("\n✓ 场景 3 测试完成")
    return True


def test_scenario_4():
    """测试场景 4: 有 follow_state.json，有 zhihu_following.json"""
    log("\n" + "="*70)
    log("测试场景 4: 有 follow_state.json，有 zhihu_following.json")
    log("="*70)
    
    # 恢复所有文件
    restore_file(os.path.join(OUTPUT_DIR, "follow_state.json"))
    restore_file(os.path.join(OUTPUT_DIR, "zhihu_following.json"))
    
    # 检查是否所有用户都已关注
    if check_all_followed():
        log("所有用户都已关注，读取第二页关注列表")
        
        # 获取第二页
        if not get_following_list(page=2, max_users=5):
            return False
    
    # 关注 1 个用户
    if not follow_users(batch_size=1):
        return False
    
    # 检查状态
    check_status()
    
    log("\n✓ 场景 4 测试完成")
    return True


def run_full_workflow():
    """运行完整工作流程"""
    log("\n" + "="*70)
    log("运行完整工作流程")
    log("="*70)
    
    # 获取关注列表
    if not get_following_list(page=1, max_users=20):
        return False
    
    # 关注用户
    if not follow_users(batch_size=5):
        return False
    
    # 收集推送流
    if not collect_feed():
        return False
    
    # 生成报告
    if not generate_report():
        return False
    
    # 检查状态
    check_status()
    
    log("\n✓ 完整工作流程完成")
    return True


def cleanup():
    """清理测试文件"""
    log("\n清理测试文件...")
    
    # 删除备份目录
    if os.path.exists(BACKUP_DIR):
        shutil.rmtree(BACKUP_DIR)
        log(f"删除备份目录：{BACKUP_DIR}")


def main():
    """主函数"""
    log("="*70)
    log("知乎自动化工具 - 测试脚本")
    log(f"测试用户：{TEST_USER}")
    log(f"输出目录：{OUTPUT_DIR}")
    log("="*70)
    
    # 确保输出目录存在
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # 测试场景 1: 没有 follow_state.json，没有 zhihu_following.json
    if not test_scenario_1():
        log("\n❌ 场景 1 测试失败")
        cleanup()
        return 1
    
    # 测试场景 2: 有 follow_state.json，没有 zhihu_following.json
    if not test_scenario_2():
        log("\n❌ 场景 2 测试失败")
        cleanup()
        return 1
    
    # 测试场景 3: 没有 follow_state.json，有 zhihu_following.json
    if not test_scenario_3():
        log("\n❌ 场景 3 测试失败")
        cleanup()
        return 1
    
    # 测试场景 4: 有 follow_state.json，有 zhihu_following.json
    if not test_scenario_4():
        log("\n❌ 场景 4 测试失败")
        cleanup()
        return 1
    
    # 运行完整工作流程
    if not run_full_workflow():
        log("\n❌ 完整工作流程测试失败")
        cleanup()
        return 1
    
    # 清理
    cleanup()
    
    log("\n" + "="*70)
    log("✓ 所有测试完成")
    log("="*70)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())