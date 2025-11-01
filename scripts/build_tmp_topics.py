from __future__ import annotations

import json
from pathlib import Path
from typing import Any

TOPICS: list[dict[str, Any]] = [
]



def format_topic(topic: dict[str, Any]) -> str:
    def esc(value: str) -> str:
        return value.replace('\\', '\\\\').replace("'", "\\'")

    lines: list[str] = ["  {"]
    lines.append(f"    id: '{esc(topic['id'])}',")
    lines.append(f"    title: '{esc(topic['title'])}',")
    lines.append(f"    category: '{esc(topic['category'])}',")
    lines.append(f"    categoryId: '{esc(topic['categoryId'])}',")
    lines.append("    tags: [")
    for idx, tag in enumerate(topic["tags"]):
        comma = "," if idx < len(topic["tags"]) - 1 else ""
        lines.append(f"      '{esc(tag)}'{comma}")
    lines.append("    ],")
    lines.append(f"    featured: {'true' if topic['featured'] else 'false'},")
    lines.append("    keywords: [")
    for idx, kw in enumerate(topic["keywords"]):
        comma = "," if idx < len(topic["keywords"]) - 1 else ""
        lines.append(f"      '{esc(kw)}'{comma}")
    lines.append("    ],")
    lines.append(f"    intro: '{esc(topic['intro'])}',")
    stats = topic["stats"]
    lines.append("    stats: {")
    lines.append(f"      duration: '{esc(stats['duration'])}',")
    lines.append(f"      cost: '{esc(stats['cost'])}',")
    lines.append(f"      difficulty: '{esc(stats['difficulty'])}',")
    lines.append(f"      safety: '{esc(stats['safety'])}'")
    lines.append("    },")

    def write_list(name: str) -> None:
        lines.append(f"    {name}: [")
        for idx, item in enumerate(topic[name]):
            comma = "," if idx < len(topic[name]) - 1 else ""
            lines.append(f"      '{esc(item)}'{comma}")
        lines.append("    ],")

    write_list("prep")
    lines.append("    steps: [")
    for idx, step in enumerate(topic["steps"]):
        comma = "," if idx < len(topic["steps"]) - 1 else ""
        lines.append("      {")
        lines.append(f"        title: '{esc(step['title'])}',")
        lines.append(f"        detail: '{esc(step['detail'])}'")
        lines.append(f"      }}{comma}")
    lines.append("    ],")
    write_list("dos")
    write_list("donts")
    write_list("pitfalls")
    write_list("tips")
    lines.append("    resources: [")
    for idx, res in enumerate(topic["resources"]):
        comma = "," if idx < len(topic["resources"]) - 1 else ""
        lines.append("      {")
        lines.append(f"        label: '{esc(res['label'])}',")
        if res.get("url"):
            lines.append(f"        url: '{esc(res['url'])}',")
        lines.append(f"        note: '{esc(res['note'])}'")
        lines.append(f"      }}{comma}")
    lines.append("    ],")
    lines.append("    extras: [")
    for idx, extra in enumerate(topic["extras"]):
        comma = "," if idx < len(topic["extras"]) - 1 else ""
        lines.append("      {")
        lines.append(f"        type: '{esc(extra['type'])}',")
        lines.append(f"        title: '{esc(extra['title'])}',")
        lines.append("        body: [")
        for j, item in enumerate(extra["body"]):
            c2 = "," if j < len(extra["body"]) - 1 else ""
            lines.append(f"          '{esc(item)}'{c2}")
        lines.append("        ]")
        lines.append(f"      }}{comma}")
    lines.append("    ],")
    lines.append(f"    updatedAt: '{esc(topic['updatedAt'])}'")
    lines.append("  }")
    return "\n".join(lines)


def build_script(topics: list[dict[str, Any]]) -> str:
    header = """# Temporary helper script to append another batch of topics and sync related data files.\nfrom __future__ import annotations\n\nimport json\nfrom copy import deepcopy\nfrom pathlib import Path\n\nDATA_ROOT = Path(__file__).resolve().parent.parent\n\nTOPICS_PATH = DATA_ROOT / \"data\" / \"topics.js\"\nBACKLOG_PATH = DATA_ROOT / \"data\" / \"backlog.json\"\nNEXT_BATCH_PATH = DATA_ROOT / \"data\" / \"next_batch.json\"\nTAXONOMY_PATH = DATA_ROOT / \"data\" / \"taxonomy.json\"\nSCRIPT_PATH = DATA_ROOT / \"scripts\" / \"new_topics_batch.py\"\n\n\n"""
    footer = """\n\ndef escape_single(text: str) -> str:\n    return text.replace('\\\\', '\\\\').replace(\"'\", \\"\\'\\")\n\n\ndef format_js_topic(topic: dict[str, Any]) -> str:\n    lines = [\"  {\"]\n    lines.append(f\"    id: '{escape_single(topic['id'])}',\")\n    lines.append(f\"    title: '{escape_single(topic['title'])}',\")\n    lines.append(f\"    category: '{escape_single(topic['category'])}',\")\n    lines.append(f\"    categoryId: '{escape_single(topic['categoryId'])}',\")\n    lines.append(\"    tags: [\")\n    for idx, tag in enumerate(topic[\\\"tags\\\"]):\n        comma = \\",\\" if idx < len(topic[\\\"tags\\\"]) - 1 else \"\"\n        lines.append(f\"      '{escape_single(tag)}'{comma}\")\n    lines.append(\"    ],\")\n    lines.append(f\"    featured: {'true' if topic['featured'] else 'false'},\")\n    lines.append(\"    keywords: [\")\n    for idx, kw in enumerate(topic[\\\"keywords\\\"]):\n        comma = \\",\\" if idx < len(topic[\\\"keywords\\\"]) - 1 else \"\"\n        lines.append(f\"      '{escape_single(kw)}'{comma}\")\n    lines.append(\"    ],\")\n    lines.append(f\"    intro: '{escape_single(topic['intro'])}',\")\n    stats = topic[\"stats\"]\n    lines.append(\"    stats: {\")\n    lines.append(f\"      duration: '{escape_single(stats['duration'])}',\")\n    lines.append(f\"      cost: '{escape_single(stats['cost'])}',\")\n    lines.append(f\"      difficulty: '{escape_single(stats['difficulty'])}',\")\n    lines.append(f\"      safety: '{escape_single(stats['safety'])}'\")\n    lines.append(\"    },\")\n\n    def write_list(name: str) -> None:\n        lines.append(f\"    {name}: [\")\n        for idx, item in enumerate(topic[name]):\n            comma = \\",\\" if idx < len(topic[name]) - 1 else \"\"\n            lines.append(f\"      '{escape_single(item)}'{comma}\")\n        lines.append(\"    ],\")\n\n    write_list(\"prep\")\n    lines.append(\"    steps: [\")\n    for idx, step in enumerate(topic[\"steps\"]):\n        comma = \\",\\" if idx < len(topic[\"steps\"]) - 1 else \"\"\n        lines.append(\"      {\")\n        lines.append(f\"        title: '{escape_single(step['title'])}',\")\n        lines.append(f\"        detail: '{escape_single(step['detail'])}'\")\n        lines.append(f\"      }}{comma}\")\n    lines.append(\"    ],\")\n    write_list(\"dos\")\n    write_list(\"donts\")\n    write_list(\"pitfalls\")\n    write_list(\"tips\")\n    lines.append(\"    resources: [\")\n    for idx, res in enumerate(topic[\"resources\"]):\n        comma = \\",\\" if idx < len(topic[\"resources\"]) - 1 else \"\"\n        lines.append(\"      {\")\n        lines.append(f\"        label: '{escape_single(res['label'])}',\")\n        if res.get(\"url\"):\n            lines.append(f\"        url: '{escape_single(res['url'])}',\")\n        lines.append(f\"        note: '{escape_single(res['note'])}'\")\n        lines.append(f\"      }}{comma}\")\n    lines.append(\"    ],\")\n    lines.append(\"    extras: [\")\n    for idx, extra in enumerate(topic[\"extras\"]):\n        comma = \\",\\" if idx < len(topic[\"extras\"]) - 1 else \"\"\n        lines.append(\"      {\")\n        lines.append(f\"        type: '{escape_single(extra['type'])}',\")\n        lines.append(f\"        title: '{escape_single(extra['title'])}',\")\n        lines.append(\"        body: [\")\n        for j, item in enumerate(extra[\"body\"]):\n            c2 = \\",\\" if j < len(extra[\"body\"]) - 1 else \"\"\n            lines.append(f\"          '{escape_single(item)}'{c2}\")\n        lines.append(\"        ]\")\n        lines.append(f\"      }}{comma}\")\n    lines.append(\"    ],\")\n    lines.append(f\"    updatedAt: '{escape_single(topic['updatedAt'])}'\")\n    lines.append(\"  }\")\n    return \"\\n\".join(lines)\n\n\ndef append_topics_js() -> None:\n    text = TOPICS_PATH.read_text(encoding=\"utf-8\")\n    if any(f\"id: '{t['id']}'\" in text for t in NEW_TOPICS):\n        return\n    formatted = [format_js_topic(t) for t in NEW_TOPICS]\n    head, tail = text.rsplit(\"\\n];\", 1)\n    new_text = head + \",\\n\\n\" + \"\\n\\n\".join(formatted) + \"\\n];\" + tail\n    TOPICS_PATH.write_text(new_text, encoding=\"utf-8\")\n\n\ndef update_backlog() -> None:\n    data = json.loads(BACKLOG_PATH.read_text(encoding=\"utf-8\"))\n    existing_ids = {item[\"id\"] for item in data[\"items\"]}\n    for topic in NEW_TOPICS:\n        if topic[\"id\"] in existing_ids:\n            continue\n        data[\"items\"].append({\n            \"id\": topic[\"id\"],\n            \"title\": topic[\"title\"],\n            \"categoryId\": topic[\"categoryId\"],\n            \"tags\": topic[\"tags\"],\n            \"priority\": topic[\"priority\"],\n            \"status\": \"ready\",\n            \"owner\": \"\",\n            \"notes\": topic[\"intro\"],\n            \"linkedTopics\": [],\n            \"createdAt\": \"2025-10-31\",\n            \"updatedAt\": \"2025-10-31\"\n        })\n    data[\"meta\"][\"updatedAt\"] = \"2025-10-31\"\n    BACKLOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + \"\\n\", encoding=\"utf-8\")\n\n\ndef update_next_batch() -> None:\n    data = json.loads(NEXT_BATCH_PATH.read_text(encoding=\"utf-8\"))\n    existing_ids = {item[\"id\"] for item in data[\"items\"]}\n    for topic in NEW_TOPICS:\n        if topic[\"id\"] in existing_ids:\n            continue\n        data[\"items\"].append({\n            \"id\": topic[\"id\"],\n            \"title\": topic[\"title\"],\n            \"categoryId\": topic[\"categoryId\"],\n            \"tags\": topic[\"tags\"],\n            \"priority\": topic[\"priority\"],\n            \"notes\": topic[\"intro\"],\n            \"status\": \"completed\",\n            \"activatedAt\": \"2025-10-31\",\n            \"completedAt\": \"2025-10-31\"\n        })\n    NEXT_BATCH_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + \"\\n\", encoding=\"utf-8\")\n\n\ndef update_script() -> None:\n    text = SCRIPT_PATH.read_text(encoding=\"utf-8\")\n    if any(f\"\\\"id\\\": \\\"{t['id']}\\\"\" in text for t in NEW_TOPICS):\n        return\n    entries = []\n    for topic in NEW_TOPICS:\n        payload = deepcopy(topic)\n        payload.pop(\"priority\", None)\n        raw = json.dumps(payload, ensure_ascii=False, indent=4)\n        raw = raw.replace(\"false\", \"False\").replace(\"true\", \"True\")\n        indented = \"\\n\".join(\"    \" + line for line in raw.splitlines())\n        entries.append(indented)\n    head, tail = text.rsplit(\"\\n]\", 1)\n    new_text = head + \",\\n\" + \",\\n\".join(entries) + \"\\n]\" + tail\n    SCRIPT_PATH.write_text(new_text, encoding=\"utf-8\")\n\n\ndef update_taxonomy() -> None:\n    # 本批次主题使用的分类和标签均已存在，无需更新。\n    return\n\n\ndef main() -> None:\n    append_topics_js()\n    update_backlog()\n    update_next_batch()\n    update_script()\n    update_taxonomy()\n\n\nif __name__ == \"__main__\":\n    main()\n"""
    topic_blocks = [format_topic(t) for t in topics]
    body = "NEW_TOPICS: list[dict[str, Any]] = [\n" + ",\n\n".join(topic_blocks) + "\n]\n"
    return header + body + footer


if __name__ == "__main__":
    script_text = build_script(TOPICS)
    Path("scripts/tmp_add_topics.py").write_text(script_text, encoding="utf-8")
    print(f"Wrote scripts/tmp_add_topics.py with {len(TOPICS)} topics")
