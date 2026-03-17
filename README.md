# 知乎自动化工具集

基于 Playwright 的知乎自动化工具集，支持推送流收集、用户关注、数据分析和报告生成。

## Docker 快速开始

### 启动容器

```bash
docker compose up -d
```

### 查看日志

```bash
docker compose logs -f
```

### 停止容器

```bash
docker compose down
```

### 重启容器

```bash
docker compose restart
```

### 进入容器

```bash
docker compose exec zhihu /bin/bash
```

### 在容器内运行脚本

```bash
cd /workspace
python3 src/zhihu_feed_api.py --days-back 7
```

## VNC 远程桌面访问

容器内置 VNC 服务器，可通过浏览器访问：

```
http://localhost:6080
```

对应屏幕为`DISPLAY=:1.0`

### 使用场景

- 手动处理验证码
- 查看浏览器运行状态
- 故障诊断

## 目录结构

```
/workspace/
├── README.md              # 本文档
├── AGENTS.md              # AI 助手指南
├── CLAUDE.md              # 项目配置
├── Dockerfile             # Docker 构建配置
├── src/                   # 脚本目录
│   ├── zhihu_feed_processor.py   # 数据处理核心模块
│   ├── zhihu_feed_api.py         # 推送流爬虫
│   ├── rebuild_feed.py           # 离线数据重建
│   ├── feed_to_markdown.py       # Markdown 导出
│   ├── zhihu_get_following.py    # 获取关注列表
│   ├── follow_users.py           # 批量关注用户
│   ├── generate_daily_report.py  # 生成每日报告
│   ├── generate_daily_summary.py # 生成每日总结
│   ├── check_status.py           # 检查状态
│   └── run_test.py               # 测试脚本
├── doc/                   # 文档目录
│   └── architecture.md    # 代码架构说明
└── output/                # 输出目录
    ├── zhihu_browser_data/    # 浏览器持久化数据
    ├── zhihu_feed/            # 推送流数据
    │   ├── raw/               # 原始 API 数据
    │   └── markdown/          # Markdown 导出
    ├── debug_screenshots/     # 调试截图
    ├── follow_state.json      # 关注状态
    └── zhihu_following.json   # 关注列表
```

---

## 快速开始

```bash
# 进入容器
docker compose exec zhihu /bin/bash

cd /workspace

# 1. 获取关注列表（默认用户：buhezuobugaoxing）
python3 src/zhihu_get_following.py --user buhezuobugaoxing --pages 1 --max-users 20

# 2. 批量关注用户
python3 src/follow_users.py --batch-size 20

# 3. 收集推送流
python3 src/zhihu_feed_api.py

# 4. 从原始数据重建 feed（可选，离线模式）
python3 src/rebuild_feed.py --date 2026-03-16 --to-markdown

# 5. 导出 Markdown
python3 src/feed_to_markdown.py --all

# 6. 生成每日总结
python3 src/generate_daily_summary.py

# 7. 检查状态
python3 src/check_status.py
```

### 三种使用方式

#### 方式 1：运行爬虫（在线）

```bash
python3 src/zhihu_feed_api.py --days-back 7
```

从知乎 API 实时收集推送数据，保存到 `output/zhihu_feed/raw/`。

#### 方式 2：从原始数据重建（离线）

```bash
# 重建指定日期并生成 Markdown
python3 src/rebuild_feed.py --date 2026-03-16 --to-markdown

# 重建所有日期
python3 src/rebuild_feed.py --all
```

从已收集的原始 API 数据重新生成 feed，无需运行爬虫。

#### 方式 3：直接使用处理器模块（编程方式）

```python
from zhihu_feed_processor import (
    load_raw_api_responses,
    process_api_response,
    deduplicate_items,
    save_feed_data,
)

# 加载原始数据
responses = load_raw_api_responses("output/zhihu_feed/raw", "2026-03-16")

# 处理
all_items = []
for resp in responses:
    items = process_api_response(resp.get('data', {}))
    all_items.extend(items)

# 去重并保存
unique_items = deduplicate_items(all_items)
save_feed_data("2026-03-16", unique_items, "output/zhihu_feed")
```

### 运行测试

```bash
# 运行完整测试（测试两种场景）
python3 src/run_test.py
```

---

## 脚本说明

### 数据处理模块

#### 1. zhihu_feed_processor.py - 数据处理核心模块

纯数据处理模块，不依赖浏览器或 Playwright。

**主要功能：**
- `process_api_response()` - 从 API 响应提取结构化数据
- `deduplicate_items()` - 去重
- `save_feed_data()` - 保存 feed 文件
- `save_summary()` - 生成总结
- `generate_feed_from_raw()` - 从原始数据生成 feed（无需爬虫）

**数据结构：**
```python
{
    "id": "...",
    "type": "answer|article|like|follow|pin|...",
    "actor": "操作者名字",    # 执行操作的人（如点赞者）
    "author": "原作者名字",   # 内容原作者（如回答作者）
    "content": {...},        # 标题、文本、URL
    "actions": {...},        # 赞、评论、收藏数
    "timestamp": ...,
    "date": "..."
}
```

#### 2. zhihu_feed_api.py - 推送流爬虫

使用 Playwright 监控知乎 API，收集推送数据。

```bash
# 收集最近 7 天的内容（默认）
python3 src/zhihu_feed_api.py

# 自定义回溯天数
python3 src/zhihu_feed_api.py --days-back 7
```

**输出：**
- `output/zhihu_feed/feed_YYYY-MM-DD.json` - 推送数据
- `output/zhihu_feed/summary_YYYY-MM-DD.json` - 每日总结
- `output/zhihu_feed/raw/api_responses_YYYY-MM-DD.json` - 原始 API 数据

#### 3. rebuild_feed.py - 离线数据重建

从原始 API 响应数据重新生成 feed 文件，无需运行爬虫。

```bash
# 重建指定日期并生成 Markdown
python3 src/rebuild_feed.py --date 2026-03-16 --to-markdown

# 重建所有日期
python3 src/rebuild_feed.py --all
```

**使用场景：**
- 修复损坏的 feed 文件
- 重新处理原始数据
- 离线生成 feed

#### 4. feed_to_markdown.py - Markdown 导出

将 feed JSON 转换为 Markdown 格式。

```bash
# 导出指定日期
python3 src/feed_to_markdown.py --date 2026-03-16

# 导出所有
python3 src/feed_to_markdown.py --all
```

**输出：** `output/zhihu_feed/markdown/feed_YYYY-MM-DD.md`

#### 5. generate_daily_summary.py - 生成每日总结

从已收集的推送数据生成 Markdown 格式的每日总结报告。

```bash
# 生成最近 7 天的总结
python3 src/generate_daily_summary.py

# 自定义回溯天数
python3 src/generate_daily_summary.py --days-back 30
```

**输出：** `output/zhihu_feed/weekly_summary.md`

### 用户自动化模块

#### 6. zhihu_get_following.py - 获取关注列表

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

#### 7. follow_users.py - 批量关注用户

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

### 工具模块

#### 8. generate_daily_report.py - 生成每日报告

```bash
python3 src/generate_daily_report.py
```

**输出：** `output/zhihu_feed/daily_report.json`

#### 9. check_status.py - 检查状态

```bash
python3 src/check_status.py
```

#### 10. run_test.py - 运行测试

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
| `zhihu_feed/markdown/` | Markdown 导出文件 |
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
# ubuntu-desktop-lxde-vnc 中默认为`:1.0`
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

### 故障排除

**Q: 容器启动失败？**

A: 查看日志：
```bash
docker compose logs
```

**Q: 如何进入容器？**

A: 使用 exec 命令：
```bash
docker compose exec zhihu /bin/bash
```

**Q: 如何查看容器状态？**

A:
```bash
docker compose ps
```

### 应用相关

**Q: 提示未登录？**
A: 运行 `python3 src/zhihu_get_following.py --login` 重新登录

**Q: 关注失败？**
A: 使用 `--retry` 参数重试：`python3 src/follow_users.py --retry`

**Q: 推送数据重复？**
A: 脚本已自动去重，同一内容被同一用户多次推送只保留一条

**Q: 如何重新生成 feed？**
A: 使用重建工具：`python3 src/rebuild_feed.py --date 2026-03-16 --to-markdown`

**Q: 测试失败？**
A: 运行 `python3 src/run_test.py` 查看详细日志