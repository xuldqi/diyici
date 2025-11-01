#!/usr/bin/env python3
"""
Append a 35-topic batch (2025-10-30) into topics.js and sync backlog/queue.
"""

from __future__ import annotations

import json
import importlib.util
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
TOPICS_PATH = ROOT / "data" / "topics.js"
BACKLOG_PATH = ROOT / "data" / "backlog.json"
QUEUE_PATH = ROOT / "data" / "next_batch.json"

UPDATED_AT = "2025-10-30"


def q(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def format_string_array(name: str, values: List[str], indent: str) -> List[str]:
    lines = [f"{indent}{name}: ["]
    for idx, value in enumerate(values):
        comma = "," if idx < len(values) - 1 else ""
        lines.append(f"{indent}  {q(value)}{comma}")
    lines.append(f"{indent}],")
    return lines


def format_steps(steps: List[Dict[str, str]], indent: str) -> List[str]:
    lines = [f"{indent}steps: ["]
    for idx, step in enumerate(steps):
        comma = "," if idx < len(steps) - 1 else ""
        lines.append(f"{indent}  {{")
        lines.append(f"{indent}    title: {q(step['title'])},")
        lines.append(f"{indent}    detail: {q(step['detail'])}")
        lines.append(f"{indent}  }}{comma}")
    lines.append(f"{indent}],")
    return lines


def format_resources(resources: List[Dict[str, str]], indent: str) -> List[str]:
    lines = [f"{indent}resources: ["]
    for idx, res in enumerate(resources):
        comma = "," if idx < len(resources) - 1 else ""
        lines.append(f"{indent}  {{")
        lines.append(f"{indent}    label: {q(res['label'])},")
        if res.get("url"):
            lines.append(f"{indent}    url: {q(res['url'])},")
        lines.append(f"{indent}    note: {q(res['note'])}")
        lines.append(f"{indent}  }}{comma}")
    lines.append(f"{indent}],")
    return lines


def format_extras(extras: List[Dict], indent: str) -> List[str]:
    lines = [f"{indent}extras: ["]
    for idx, extra in enumerate(extras):
        comma = "," if idx < len(extras) - 1 else ""
        lines.append(f"{indent}  {{")
        lines.append(f"{indent}    type: {q(extra['type'])},")
        lines.append(f"{indent}    title: {q(extra['title'])},")
        body_lines = format_string_array("body", extra["body"], indent + "    ")
        # 去掉 body 末尾多余的逗号
        body_lines[-1] = body_lines[-1][:-1]
        lines.extend(body_lines)
        lines.append(f"{indent}  }}{comma}")
    lines.append(f"{indent}],")
    return lines


def load_existing_topic_ids() -> set[str]:
    text = TOPICS_PATH.read_text(encoding="utf-8")
    ids: set[str] = set()
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("id: '"):
            ids.add(stripped.split("'", 2)[1])
    return ids


def build_topic_block(topic: Dict) -> str:
    lines: List[str] = [
        "  {",
        f"    id: {q(topic['id'])},",
        f"    title: {q(topic['title'])},",
        f"    category: {q(topic['category'])},",
        f"    categoryId: {q(topic['categoryId'])},",
        "    tags: ["
    ]
    for idx, tag in enumerate(topic["tags"]):
        comma = "," if idx < len(topic["tags"]) - 1 else ""
        lines.append(f"      {q(tag)}{comma}")
    lines.append("    ],")
    lines.append(f"    featured: {'true' if topic.get('featured', False) else 'false'},")
    lines.append("    keywords: [")
    for idx, kw in enumerate(topic["keywords"]):
        comma = "," if idx < len(topic["keywords"]) - 1 else ""
        lines.append(f"      {q(kw)}{comma}")
    lines.append("    ],")
    lines.append(f"    intro: {q(topic['intro'])},")
    stats = topic["stats"]
    lines.append("    stats: {")
    lines.append(f"      duration: {q(stats['duration'])},")
    lines.append(f"      cost: {q(stats['cost'])},")
    lines.append(f"      difficulty: {q(stats['difficulty'])},")
    lines.append(f"      safety: {q(stats['safety'])}")
    lines.append("    },")
    lines.extend(format_string_array("prep", topic["prep"], "    "))
    lines.extend(format_steps(topic["steps"], "    "))
    lines.extend(format_string_array("dos", topic["dos"], "    "))
    lines.extend(format_string_array("donts", topic["donts"], "    "))
    lines.extend(format_string_array("pitfalls", topic["pitfalls"], "    "))
    lines.extend(format_string_array("tips", topic["tips"], "    "))
    lines.extend(format_resources(topic["resources"], "    "))
    lines.extend(format_extras(topic["extras"], "    "))
    lines.append(f"    updatedAt: {q(topic.get('updatedAt', UPDATED_AT))}")
    lines.append("  }")
    return "\n".join(lines)


def append_topics(topics: List[Dict]) -> None:
    existing = load_existing_topic_ids()
    fresh = [topic for topic in topics if topic["id"] not in existing]
    if not fresh:
        print("All topics already exist, skip topics.js update.")
        return

    text = TOPICS_PATH.read_text(encoding="utf-8")
    if not text.rstrip().endswith("]);"):
        raise RuntimeError("topics.js ending not as expected.")
    blocks = []
    for idx, topic in enumerate(fresh):
        block = build_topic_block(topic)
        if idx < len(fresh) - 1:
            block += ','
        blocks.append(block)
    insertion = "\n\n".join(blocks)
    base = text.rstrip()[:-3].rstrip()
    new_text = f"{base},\n{insertion}\n]);\n"
    TOPICS_PATH.write_text(new_text, encoding="utf-8")
    print(f"Appended {len(fresh)} topics to topics.js")


def sync_backlog(topics: List[Dict]) -> None:
    backlog = json.loads(BACKLOG_PATH.read_text(encoding="utf-8"))
    existing_ids = {item["id"] for item in backlog["items"]}
    added = 0
    for topic in topics:
        if topic["id"] in existing_ids:
            continue
        backlog["items"].append(
            {
                "id": topic["id"],
                "title": topic["title"],
                "categoryId": topic["categoryId"],
                "tags": topic["tags"],
                "priority": "medium",
                "status": "ready",
                "owner": "",
                "notes": topic["intro"],
                "linkedTopics": [],
                "createdAt": UPDATED_AT,
                "updatedAt": UPDATED_AT
            }
        )
        added += 1
    if added:
        BACKLOG_PATH.write_text(json.dumps(backlog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"backlog.json synchronized, added {added} entries.")


def complete_queue() -> None:
    queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
    updated = False
    for item in queue.get("items", []):
        if item.get("status") in {"pending", "activated"}:
            item["status"] = "completed"
            item["completedAt"] = UPDATED_AT
            updated = True
    if updated:
        queue["meta"]["batchSize"] = 35
        QUEUE_PATH.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("next_batch.json statuses updated." if updated else "next_batch.json already up to date.")


def load_topics_batch() -> List[Dict]:
    module_path = ROOT / "scripts" / "new_topics_batch.py"
    spec = importlib.util.spec_from_file_location("new_topics_batch", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("无法加载 new_topics_batch 模块")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[arg-type]
    return getattr(module, "TOPICS_BATCH")


def main() -> None:
    topics = load_topics_batch()

    append_topics(topics)
    sync_backlog(topics)
    complete_queue()


if __name__ == "__main__":
    main()
