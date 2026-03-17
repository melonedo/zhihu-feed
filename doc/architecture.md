# 知乎推送流代码架构说明

## 模块划分

### 1. zhihu_feed_processor.py - 数据处理核心模块

**功能**：纯数据处理，不依赖浏览器或 Playwright

**主要函数**：
- `process_api_response()` - 从 API 响应提取结构化数据
- `deduplicate_items()` - 去重
- `group_items_by_date()` - 按日期分组
- `save_feed_data()` - 保存 feed 文件
- `save_summary()` - 生成总结
- `generate_feed_from_raw()` - 从原始数据生成 feed（无需爬虫）
- `load_raw_api_responses()` - 加载原始 API 数据

**数据结构**：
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

### 2. zhihu_feed_api.py - 爬虫模块

**功能**：使用 Playwright 监控知乎 API，收集原始数据

**依赖**：`zhihu_feed_processor` 模块

**主要函数**：
- `setup_request_monitoring()` - 设置 API 请求拦截
- `collect_feed()` - 滚动页面收集数据
- `run_collection()` - 执行完整收集流程

### 3. rebuild_feed.py - 数据重建工具

**功能**：从原始 API 数据重新生成 feed，无需运行爬虫

**使用场景**：
- 修复损坏的 feed 文件
- 重新处理原始数据（如更新数据结构）
- 离线生成 feed

### 4. feed_to_markdown.py - Markdown 导出工具

**功能**：将 feed JSON 转换为 Markdown 格式

## 数据流程

```
                    ┌─────────────────────────────────────┐
                    │       原始 API 数据 (raw/)           │
                    │  api_responses_2026-03-16.json      │
                    └─────────────────┬───────────────────┘
                                      │
         ┌────────────────────────────┼────────────────────────────┐
         │                            │                            │
         ▼                            ▼                            │
┌─────────────────┐          ┌─────────────────┐                   │
│  zhihu_feed_api │          │ rebuild_feed.py │                   │
│     (爬虫)       │          │   (重建工具)     │                   │
│                 │          │                 │                   │
│ 监控 API 请求     │          │ 读取已有文件     │                   │
│ 保存原始数据     │          │ 重新处理生成     │                   │
└────────┬────────┘          └────────┬────────┘                   │
         │                            │                            │
         └────────────────────────────┼────────────────────────────┘
                                      │
                                      ▼
                    ┌─────────────────────────────────┐
                    │  zhihu_feed_processor (处理器)  │
                    │                                 │
                    │  • process_api_response()       │
                    │  • deduplicate_items()          │
                    │  • save_feed_data()             │
                    └─────────────────┬───────────────┘
                                      │
                                      ▼
                    ┌─────────────────────────────────┐
                    │       处理后的 feed 数据          │
                    │    feed_2026-03-16.json         │
                    └─────────────────┬───────────────┘
                                      │
                    ┌─────────────────┴───────────────┐
                    │                                 │
                    ▼                                 ▼
         ┌─────────────────────┐           ┌─────────────────────┐
         │   feed_to_markdown  │           │  generate_summary   │
         │   (Markdown 导出)    │           │    (统计总结)        │
         └─────────┬───────────┘           └─────────┬───────────┘
                   │                                 │
                   ▼                                 ▼
        feed_2026-03-16.md              summary_2026-03-16.json
```

## 使用方式

### 方式 1：运行爬虫（在线）
```bash
python3 src/zhihu_feed_api.py --days-back 7
```

### 方式 2：从原始数据重建（离线）
```bash
# 重建指定日期
python3 src/rebuild_feed.py --date 2026-03-16

# 重建所有日期
python3 src/rebuild_feed.py --all

# 重建并生成 Markdown
python3 src/rebuild_feed.py --date 2026-03-16 --to-markdown
```

### 方式 3：直接使用处理器模块（编程方式）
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

# 去重
unique_items = deduplicate_items(all_items)

# 保存
save_feed_data("2026-03-16", unique_items, "output/zhihu_feed")
```

## 关键设计

### 1. 演员 (actor) 与作者 (author) 分离

- **actor**：执行操作的人（如点赞者、转发者）
- **author**：内容原作者（如回答作者、文章作者）

对于直接发布内容（回答、文章），actor 和 author 是同一人。
对于点赞、转发等操作，actor 是操作者，author 是内容原作者。

### 2. 幂等性设计

- `save_feed_data()` 使用覆盖模式，多次运行结果一致
- 去重键：`content.url + actor + type + timestamp`

### 3. 模块化

- 数据处理与爬虫分离
- 可独立使用处理器模块
- 便于测试和维护
