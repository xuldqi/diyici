#!/usr/bin/env python3
"""
Auto batch helper:

1. 统计 data/topics.js 中各分类覆盖数量，帮助选取下一个扩展方向。
2. 读取 data/next_batch.json，将尚未激活的候选主题推入 backlog（默认 10 条）。

用法示例：
  python scripts/auto_batch.py                # 仅查看覆盖统计与候选状态
  python scripts/auto_batch.py --activate     # 激活默认批次（参照 next_batch.meta.batchSize）
  python scripts/auto_batch.py --activate 5   # 激活 5 条
  python scripts/auto_batch.py --activate --dry-run  # 预览将要激活的条目
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"

TOPICS_PATH = DATA_DIR / "topics.js"
BACKLOG_PATH = DATA_DIR / "backlog.json"
QUEUE_PATH = DATA_DIR / "next_batch.json"
TAXONOMY_PATH = DATA_DIR / "taxonomy.json"


def extract_topics_meta() -> Tuple[Dict[str, str], List[str]]:
    """从 topics.js 中提取 topic -> categoryId 的映射，并返回主题顺序列表。"""
    text = TOPICS_PATH.read_text(encoding="utf-8")
    topic_ids: List[str] = []
    topic_categories: Dict[str, str] = {}

    current_id = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("id: '") and not stripped.startswith("updatedAt"):
            current_id = stripped.split("'", 2)[1]
            topic_ids.append(current_id)
        elif stripped.startswith("categoryId: '") and current_id:
            category_id = stripped.split("'", 2)[1]
            topic_categories[current_id] = category_id
        elif stripped.startswith("},") or stripped.startswith("]"):
            current_id = None

    return topic_categories, topic_ids


def load_taxonomy_labels() -> Dict[str, str]:
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    labels: Dict[str, str] = {}
    for cat in taxonomy.get("categories", []):
        labels[cat["id"]] = cat.get("name", cat["id"])
        for child in cat.get("children", []):
            labels[child["id"]] = child.get("name", child["id"])
    return labels


def load_backlog_ids() -> set[str]:
    backlog = json.loads(BACKLOG_PATH.read_text(encoding="utf-8"))
    return {item["id"] for item in backlog.get("items", [])}


def load_queue() -> dict:
    return json.loads(QUEUE_PATH.read_text(encoding="utf-8"))


def summarize_categories() -> None:
    mapping, order = extract_topics_meta()
    labels = load_taxonomy_labels()

    counts = Counter(mapping.values())
    # 统计顶层 group
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    parent_map: Dict[str, str] = {}
    parent_name: Dict[str, str] = {}
    for cat in taxonomy.get("categories", []):
        group = cat.get("group", cat["name"])
        parent_name[cat["id"]] = group
        if "children" in cat:
            for child in cat["children"]:
                parent_map[child["id"]] = cat["id"]

    group_counts: Counter = Counter()
    for cat_id, cnt in counts.items():
        parent_id = parent_map.get(cat_id, cat_id)
        group_counts[parent_name.get(parent_id, parent_id)] += cnt

    print("=== 分类覆盖统计（按子类从少到多） ===")
    for cat_id, cnt in sorted(counts.items(), key=lambda kv: (kv[1], kv[0])):
        label = labels.get(cat_id, cat_id)
        parent = parent_name.get(parent_map.get(cat_id, cat_id), "")
        parent_display = f" / {parent}" if parent else ""
        print(f"{cnt:>3}  {label} ({cat_id}{parent_display})")

    print("\n=== 一级大类覆盖统计 ===")
    for group, cnt in sorted(group_counts.items(), key=lambda kv: (kv[1], kv[0])):
        print(f"{cnt:>3}  {group}")

    print(f"\n当前 topics 总数：{len(order)}\n")


def activate_queue(batch_size: int, dry_run: bool) -> None:
    queue = load_queue()
    backlog = json.loads(BACKLOG_PATH.read_text(encoding="utf-8"))
    existing_ids = set(extract_topics_meta()[1]) | {item["id"] for item in backlog.get("items", [])}

    candidates = []
    for item in queue.get("items", []):
        if item.get("status") != "pending":
            continue
        if item["id"] in existing_ids:
            continue
        candidates.append(item)
        if len(candidates) >= batch_size:
            break

    if not candidates:
        print("没有可激活的候选项（可能队列为空或已全部进入 backlog）。")
        return

    today = date.today().isoformat()
    print(f"将激活 {len(candidates)} 条候选任务（dry-run={dry_run}）：")
    for item in candidates:
        print(f"- {item['id']}: {item['title']} -> {item['categoryId']}")

    if dry_run:
        return

    for item in candidates:
        backlog_entry = {
            "id": item["id"],
            "title": item["title"],
            "categoryId": item["categoryId"],
            "tags": item.get("tags", []),
            "priority": item.get("priority", queue.get("meta", {}).get("defaultPriority", "medium")),
            "status": "idea",
            "owner": "",
            "notes": item.get("notes", ""),
            "linkedTopics": [],
            "createdAt": today,
            "updatedAt": today
        }
        backlog["items"].append(backlog_entry)
        item["status"] = "activated"
        item["activatedAt"] = today

    BACKLOG_PATH.write_text(json.dumps(backlog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    QUEUE_PATH.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("已写入 backlog.json 与 next_batch.json。")


def main() -> None:
    parser = argparse.ArgumentParser(description="自动批次助手")
    parser.add_argument(
        "--activate",
        nargs="?",
        const="auto",
        help="激活候选队列。可选传入数字指定激活数量，默认读取 meta.batchSize。"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="激活模式下仅打印结果，不落盘。"
    )
    args = parser.parse_args()

    summarize_categories()

    if args.activate is None:
        return

    queue_meta = load_queue().get("meta", {})
    batch_size = queue_meta.get("batchSize", 10)
    if args.activate != "auto":
        batch_size = int(args.activate)

    activate_queue(batch_size, args.dry_run)


if __name__ == "__main__":
    main()
