#!/bin/bash
# 知乎推送流爬虫自动化脚本
# 用途：清理浏览器锁 -> 启动爬虫 -> 重建 feed 和 Markdown

set -e

WORKSPACE="/home/ubuntu/workspace"
RAW_DIR="$WORKSPACE/output/zhihu_feed_raw"
FEED_DIR="$WORKSPACE/output/zhihu_feed"
MD_DIR="$FEED_DIR/markdown"

# 默认参数
DAYS_BACK=2
REBUILD_ALL=false
TO_MARKDOWN=true

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case $1 in
        --days-back)
            DAYS_BACK="$2"
            shift 2
            ;;
        --rebuild-all)
            REBUILD_ALL=true
            shift
            ;;
        --no-markdown)
            TO_MARKDOWN=false
            shift
            ;;
        --help)
            echo "用法：$0 [选项]"
            echo ""
            echo "选项:"
            echo "  --days-back N     爬取最近 N 天的数据 (默认：2)"
            echo "  --rebuild-all     重建所有日期的 feed (默认：只重建爬取的日期)"
            echo "  --no-markdown     不生成 Markdown 文件"
            echo "  --help            显示帮助信息"
            echo ""
            echo "示例:"
            echo "  $0                          # 爬取最近 2 天"
            echo "  $0 --days-back 7            # 爬取最近 7 天"
            echo "  $0 --days-back 1 --no-markdown  # 只爬取今天，不生成 Markdown"
            exit 0
            ;;
        *)
            echo "未知选项：$1"
            echo "使用 --help 查看帮助"
            exit 1
            ;;
    esac
done

cd "$WORKSPACE"

echo "============================================================"
echo "知乎推送流爬虫自动化脚本"
echo "============================================================"
echo "爬取天数：$DAYS_BACK"
echo "重建所有：$REBUILD_ALL"
echo "生成 Markdown: $TO_MARKDOWN"
echo ""

# 1. 清理浏览器锁（仅在存在时清理）
echo "[1/3] 检查浏览器锁..."
LOCK_CLEANED=false
if [ -f "$WORKSPACE/output/zhihu_browser_data/SingletonLock" ] || [ -f "$WORKSPACE/output/zhihu_browser_data/SingletonCookie" ]; then
    rm -f "$WORKSPACE/output/zhihu_browser_data/SingletonLock"
    rm -f "$WORKSPACE/output/zhihu_browser_data/SingletonCookie"
    LOCK_CLEANED=true
    echo "      已清理残留的锁文件"
fi
if ls /tmp/.org.chromium.Chromium.* >/dev/null 2>&1; then
    rm -rf /tmp/.org.chromium.Chromium.*
    LOCK_CLEANED=true
    echo "      已清理残留的 Chromium 临时文件"
fi
if [ "$LOCK_CLEANED" = false ]; then
    echo "      无需清理（未发现锁文件）"
fi
echo ""

# 2. 启动爬虫
echo "[2/3] 启动爬虫..."
START_TIME=$(date +%s)

timeout 7200 xvfb-run -a python3 src/zhihu_feed_api.py --days-back "$DAYS_BACK"

END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))
echo ""
echo "      爬虫运行时间：$((DURATION / 60)) 分 $((DURATION % 60)) 秒"
echo ""

# 3. 重建 feed 文件
echo "[3/3] 重建 feed 文件..."

# 获取最新原始数据文件的日期
LATEST_FILE=$(ls -t "$RAW_DIR"/api_responses_*.jsonl 2>/dev/null | head -1)
if [ -z "$LATEST_FILE" ]; then
    echo "错误：未找到原始数据文件"
    exit 1
fi

# 从文件名提取日期（格式：api_responses_YYYY-MM-DD_HH-MM-SS.jsonl）
FILENAME=$(basename "$LATEST_FILE")
CRAWL_DATE=$(echo "$FILENAME" | sed 's/api_responses_//' | cut -d'_' -f1)

echo "检测到爬取日期：$CRAWL_DATE"

# 计算日期范围（从 CRAWL_DATE 往前推 DAYS_BACK 天）
if [ "$REBUILD_ALL" = true ]; then
    echo "重建所有日期..."
    python3 src/rebuild_feed.py --all $( [ "$TO_MARKDOWN" = true ] && echo "--to-markdown" )
else
    # 只重建最近 DAYS_BACK 天
    echo "重建最近 $DAYS_BACK 天..."
    for ((i=0; i<DAYS_BACK; i++)); do
        DATE=$(date -d "$CRAWL_DATE -$i days" +%Y-%m-%d)
        echo "处理：$DATE"
        if [ "$TO_MARKDOWN" = true ]; then
            python3 src/rebuild_feed.py --date "$DATE" --to-markdown
        else
            python3 src/rebuild_feed.py --date "$DATE"
        fi
    done
fi

echo ""
echo "============================================================"
echo "完成！"
echo "============================================================"
echo ""
echo "Feed 文件：$FEED_DIR/feed_*.json"
echo "Markdown 文件：$MD_DIR/feed_*.md"
