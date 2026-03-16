# 知乎自动化工具集

## 目录结构

```
/workspace/
├── README.md              # 本文档
├── AGENTS.md              # AI 助手指南
├── src/                   # 脚本目录
│   ├── zhihu_get_following.py    # 获取关注列表
│   ├── follow_users.py           # 批量关注用户
│   ├── zhihu_feed_api.py         # 收集推送流
│   ├── generate_daily_report.py  # 生成每日报告
│   ├── check_status.py           # 检查状态
│   └── run_test.py               # 测试脚本
├── doc/                   # 文档目录
└── output/                # 输出目录
    ├── zhihu_browser_data/    # 浏览器持久化数据
    ├── zhihu_feed/            # 推送流数据
    ├── debug_screenshots/     # 调试截图
    ├── follow_state.json      # 关注状态
    └── zhihu_following.json   # 关注列表
```

---

## 快速开始

### 完整流程（已登录状态）

```bash
cd /workspace

# 获取关注列表（默认用户：buhezuobugaoxing）
python3 src/zhihu_get_following.py --user buhezuobugaoxing --pages 1 --max-users 20

# 批量关注用户
python3 src/follow_users.py --batch-size 20

# 收集推送流
python3 src/zhihu_feed_api.py

# 生成每日报告
python3 src/generate_daily_report.py

# 检查状态
python3 src/check_status.py
```

### 运行测试

```bash
# 运行完整测试（测试两种场景）
python3 src/run_test.py
```

---

## 脚本说明

### 1. zhihu_get_following.py - 获取关注列表

```bash
# 登录知乎（首次运行）
python3 src/zhihu_get_following.py --login

# 获取关注列表
python3 src/zhihu_get_following.py --user buhezuobugaoxing --pages 1 --max-users 20
```

**参数：**
- `--login`: 登录知乎
- `--user <token>`: 要抓取的用户 URL token（默认：buhezuobugaoxing）
- `--pages <num>`: 最大滚动页数（默认：1）
- `--max-users <num>`: 最大用户数（默认：20）

**输出：** `output/zhihu_following.json`

### 2. follow_users.py - 批量关注用户

```bash
# 基本用法
python3 src/follow_users.py

# 重试失败的用户
python3 src/follow_users.py --retry

# 自定义批次大小
python3 src/follow_users.py --batch-size 50
```

**参数：**
- `--retry`: 重试失败的用户
- `--batch-size <num>`: 每批处理用户数（默认：20）

**状态保存：** `output/follow_state.json`

### 3. zhihu_feed_api.py - 收集推送流

```bash
# 收集最近 7 天的内容（默认）
python3 src/zhihu_feed_api.py

# 自定义回溯天数
python3 src/zhihu_feed_api.py --days-back 7
```

**参数：**
- `--days-back <num>`: 回溯天数（默认：7）

**输出：**
- `output/zhihu_feed/feed_YYYY-MM-DD.json` - 推送数据
- `output/zhihu_feed/summary_YYYY-MM-DD.json` - 每日总结
- `output/zhihu_feed/raw/api_responses_YYYY-MM-DD.json` - 原始 API 数据

### 4. generate_daily_report.py - 生成每日报告

```bash
python3 src/generate_daily_report.py
```

**输出：** `output/zhihu_feed/daily_report.json`

### 5. check_status.py - 检查状态

```bash
python3 src/check_status.py
```

### 6. run_test.py - 运行测试

```bash
python3 src/run_test.py
```

**测试场景：**
1. 没有 `follow_state.json` 能否关注
2. 已有 `follow_state.json` 能否兼容新的关注列表

---

## 输出文件

所有输出文件都在 `output/` 目录：

| 文件/目录 | 说明 |
|------|------|
| `zhihu_browser_data/` | 浏览器持久化数据（登录状态） |
| `zhihu_feed/` | 推送流数据 |
| `zhihu_feed/raw/` | 原始 API 数据 |
| `debug_screenshots/` | 调试截图 |
| `zhihu_following.json` | 关注列表 |
| `follow_state.json` | 关注状态 |
| `test_config.json` | 测试配置 |

---

## 查看报告

```bash
# 查看每日报告摘要
cat output/zhihu_feed/daily_report.json | python3 -c "
import sys, json
r = json.load(sys.stdin)
print(f'今日：{r[\"today\"][\"total\"]} 条')
print(f'昨日：{r[\"yesterday\"][\"total\"]} 条')
print(f'变化：{r[\"today\"][\"total\"] - r[\"yesterday\"][\"total\"]:+d} 条')
print(f'\n今日高赞 Top 3:')
for i in r['today']['summary']['top_liked'][:3]:
    print(f'  {i[\"likes\"]}赞 - {i[\"user\"]}: {i[\"title\"][:50]}')
"
```

---

## 环境配置

### DISPLAY 环境变量

运行浏览器自动化脚本前，需要设置 DISPLAY 环境变量：

```bash
export DISPLAY=:1.0
```

或者在命令前直接指定：

```bash
DISPLAY=:1.0 python3 src/zhihu_feed_api.py --days-back 7
```

### 依赖安装

```bash
# 系统依赖
apt-get update && apt-get install -y python3-pip

# Python 依赖
pip3 install playwright
python3 -m playwright install chromium
```

---

## 注意事项

1. **不要删除** `output/zhihu_browser_data/` - 会丢失登录状态
2. **不要删除** `output/follow_state.json` - 会丢失关注进度
3. 建议每天运行一次推送收集
4. 遵守知乎服务条款，不要频繁请求

---

## 故障排除

### Q: 提示未登录？
A: 运行 `python3 src/zhihu_get_following.py --login` 重新登录

### Q: 关注失败？
A: 使用 `--retry` 参数重试：`python3 src/follow_users.py --retry`

### Q: 推送数据重复？
A: 脚本已自动去重，同一内容被同一用户多次推送只保留一条

### Q: 测试失败？
A: 运行 `python3 src/run_test.py` 查看详细日志