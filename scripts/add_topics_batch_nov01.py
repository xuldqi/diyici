#!/usr/bin/env python3
"""
Generate and append a batch of 100 new topics (2025-11-01) across
low-coverage categories, then sync backlog/queue meta files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parents[1]
TOPICS_PATH = ROOT / "data" / "topics.js"
BACKLOG_PATH = ROOT / "data" / "backlog.json"
QUEUE_PATH = ROOT / "data" / "next_batch.json"

UPDATED_AT = "2025-11-01"


# ---------------------------------------------------------------------------
# Helpers for formatting JS blocks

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
    lines.append(f"{indent}    body: [")
    for jdx, body in enumerate(extra["body"]):
      c2 = "," if jdx < len(extra["body"]) - 1 else ""
      lines.append(f"{indent}      {q(body)}{c2}")
    lines.append(f"{indent}    ]")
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


def append_topics(topics: List[Dict]) -> int:
  existing = load_existing_topic_ids()
  fresh = [topic for topic in topics if topic["id"] not in existing]
  if not fresh:
    print("All topics already exist, nothing to append.")
    return 0

  text = TOPICS_PATH.read_text(encoding="utf-8")
  if not text.rstrip().endswith("]);"):
    raise RuntimeError("topics.js ending not as expected.")

  blocks = []
  for idx, topic in enumerate(fresh):
    block = build_topic_block(topic)
    if idx < len(fresh) - 1:
      block += ","
    blocks.append(block)

  insertion = "\n\n".join(blocks)
  base = text.rstrip()[:-3].rstrip()
  new_text = f"{base},\n{insertion}\n]);\n"
  TOPICS_PATH.write_text(new_text, encoding="utf-8")
  print(f"Appended {len(fresh)} topics to topics.js")
  return len(fresh)


def sync_backlog(topics: List[Dict]) -> int:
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
  return added


def sync_queue(topics: List[Dict]) -> int:
  queue = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
  existing_ids = {item["id"] for item in queue["items"]}
  added = 0
  for topic in topics:
    if topic["id"] in existing_ids:
      continue
    queue["items"].append(
      {
        "id": topic["id"],
        "title": topic["title"],
        "categoryId": topic["categoryId"],
        "tags": topic["tags"],
        "priority": "medium",
        "notes": topic["intro"],
        "status": "completed",
        "activatedAt": UPDATED_AT,
        "completedAt": UPDATED_AT
      }
    )
    added += 1

  if added:
    QUEUE_PATH.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
  print(f"next_batch.json synchronized, added {added} entries.")
  return added


# ---------------------------------------------------------------------------
# Topic builders

def build_ip_topic(base: Dict) -> Dict:
  focus = base["focus"]
  materials = focus["materials"]
  risks = focus["risks"]
  resources = focus["resources"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"确认{base['title']}的适用范围，聚焦{focus['scope']}并判断是否符合申请条件。",
      f"整理纸质与电子材料：{'、'.join(materials)}，逐项核对签章、页码与格式要求。",
      f"登录{focus['office']}或拨打热线，了解受理时间、缴费方式与补正渠道。"
    ],
    "steps": [
      {
        "title": "建立资料包",
        "detail": f"按清单分类整理{materials[0]}、{materials[1]}等文件，命名版本并准备扫描件。"
      },
      {
        "title": "提交申请",
        "detail": f"通过线上系统或现场窗口递交申请，重点阐述{focus['scope']}与权属来源。"
      },
      {
        "title": "补正与缴费",
        "detail": f"关注受理通知与补正要求，按时补交缺漏资料并完成官费支付、留存回执。"
      },
      {
        "title": "公告与领证",
        "detail": f"跟进审查进度，留意{focus['timeline']}节点，及时领取证书并更新档案。"
      }
    ],
    "dos": [
      focus["quality_tip"],
      focus["communication_tip"]
    ],
    "donts": [
      f"不要{risks[0]}，以免被退回或驳回。",
      f"不要{risks[1]}，确保权利链条清晰可信。"
    ],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": resources,
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_dorm_topic(base: Dict) -> Dict:
  focus = base["focus"]
  materials = focus["materials"]
  partners = focus["partners"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"梳理宿舍当前状况，明确{focus['scenario']}涉及的主要矛盾与诉求。",
      f"准备所需工具：{'、'.join(materials)}，并提前安排公共区域使用时段。",
      f"与{partners}确认会议或执行时间，约定讨论规则与记录方式。"
    ],
    "steps": [
      {
        "title": "收集信息",
        "detail": focus["step_collect"]
      },
      {
        "title": "制定方案",
        "detail": focus["step_plan"]
      },
      {
        "title": "落实行动",
        "detail": focus["step_execute"]
      },
      {
        "title": "复盘与巩固",
        "detail": focus["step_review"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_negotiation_topic(base: Dict) -> Dict:
  focus = base["focus"]
  prep_notes = focus["prep_notes"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"界定谈判目标与可接受底线，整理{prep_notes[0]}。",
      f"分析对方立场与激励，收集{prep_notes[1]}支撑观点。",
      f"设计让步策略与时间表，准备{prep_notes[2]}以应对突发情况。"
    ],
    "steps": [
      {
        "title": "启动沟通",
        "detail": focus["step_open"]
      },
      {
        "title": "陈述方案",
        "detail": focus["step_present"]
      },
      {
        "title": "处理分歧",
        "detail": focus["step_handle"]
      },
      {
        "title": "达成与跟进",
        "detail": focus["step_close"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_emergency_digital_topic(base: Dict) -> Dict:
  focus = base["focus"]
  supplies = focus["tools"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"梳理关键信息系统与受影响范围，明确{focus['scenario']}的潜在入口。",
      f"准备工具与脚本：{'、'.join(supplies)}，确保可在隔离环境运行。",
      f"确认沟通链路，通知{focus['stakeholders']}进入待命状态。"
    ],
    "steps": [
      {
        "title": "发现与初判",
        "detail": focus["step_detect"]
      },
      {
        "title": "隔离与遏制",
        "detail": focus["step_contain"]
      },
      {
        "title": "排查与修复",
        "detail": focus["step_recover"]
      },
      {
        "title": "复盘与强化",
        "detail": focus["step_review"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_emergency_public_health_topic(base: Dict) -> Dict:
  focus = base["focus"]
  supplies = focus["supplies"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"梳理{focus['scenario']}的监测指标与触发条件，建立值班与上报流程。",
      f"准备物资：{'、'.join(supplies)}，并检查有效期与库存位置。",
      f"与{focus['partners']}明确职责分工，组织桌面推演或培训。"
    ],
    "steps": [
      {
        "title": "预警与启动",
        "detail": focus["step_activate"]
      },
      {
        "title": "现场处置",
        "detail": focus["step_response"]
      },
      {
        "title": "信息发布",
        "detail": focus["step_communicate"]
      },
      {
        "title": "复盘改进",
        "detail": focus["step_review"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_emergency_shelter_topic(base: Dict) -> Dict:
  focus = base["focus"]
  supplies = focus["supplies"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"确认避难场所基础条件与容量，绘制{focus['scenario']}的疏散路线与平面图。",
      f"整理物资：{'、'.join(supplies)}，贴上标签并建立领用台账。",
      f"与{focus['partners']}演练交接流程，明确登记、安置与安保岗位。"
    ],
    "steps": [
      {
        "title": "快速启用",
        "detail": focus["step_activate"]
      },
      {
        "title": "人员登记与分区",
        "detail": focus["step_register"]
      },
      {
        "title": "保障运行",
        "detail": focus["step_operate"]
      },
      {
        "title": "收尾归档",
        "detail": focus["step_close"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_estate_topic(base: Dict) -> Dict:
  focus = base["focus"]
  documents = focus["documents"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"梳理家庭资产、债务与受益人名单，确认{focus['scope']}的核心目标。",
      f"准备资料：{'、'.join(documents)}，必要时预约律师或公证处咨询。",
      f"设置时间线，安排与{focus['partners']}的沟通或家族会议。"
    ],
    "steps": [
      {
        "title": "信息盘点",
        "detail": focus["step_inventory"]
      },
      {
        "title": "方案设计",
        "detail": focus["step_design"]
      },
      {
        "title": "签署与备案",
        "detail": focus["step_execute"]
      },
      {
        "title": "跟进与维护",
        "detail": focus["step_follow"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_sleep_topic(base: Dict) -> Dict:
  focus = base["focus"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"记录至少一周的作息、咖啡因摄入与睡眠困扰，了解{focus['issue']}的触发因素。",
      f"整理{focus['assessment']}，准备向医生或睡眠教练提供的数据。",
      f"布置卧室环境，调整{focus['environment']}，为干预做准备。"
    ],
    "steps": [
      {
        "title": "建立基线",
        "detail": focus["step_baseline"]
      },
      {
        "title": "实施干预",
        "detail": focus["step_action"]
      },
      {
        "title": "跟踪反馈",
        "detail": focus["step_track"]
      },
      {
        "title": "评估与调整",
        "detail": focus["step_review"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_home_digital_topic(base: Dict) -> Dict:
  focus = base["focus"]
  tools = focus["tools"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"绘制家庭网络与智能设备拓扑，找出{focus['scenario']}的风险点。",
      f"准备工具：{'、'.join(tools)}，并确认账号、密码管理方式。",
      f"设置维护窗口，提前通知家庭成员并备份关键配置。"
    ],
    "steps": [
      {
        "title": "盘点现状",
        "detail": focus["step_inventory"]
      },
      {
        "title": "实施升级",
        "detail": focus["step_upgrade"]
      },
      {
        "title": "安全加固",
        "detail": focus["step_secure"]
      },
      {
        "title": "沟通与交接",
        "detail": focus["step_share"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_home_renting_topic(base: Dict) -> Dict:
  focus = base["focus"]
  docs = focus["documents"]
  checklist = focus["checklist"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": [
      f"确认{focus['scenario']}涉及的时间点与义务，列出租赁合同关键条款。",
      f"整理资料：{'、'.join(docs)}，并核对原件与复印件是否齐全。",
      f"联系{focus['contacts']}，预约现场办理或线上确认的时间。"
    ],
    "steps": [
      {
        "title": "复核合同",
        "detail": focus["step_review"]
      },
      {
        "title": "现场查验",
        "detail": focus["step_inspect"]
      },
      {
        "title": "办理手续",
        "detail": focus["step_process"]
      },
      {
        "title": "资料归档",
        "detail": focus["step_archive"]
      }
    ],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": [
      {
        "type": "checklist",
        "title": focus["checklist_title"],
        "body": checklist
      }
    ],
    "updatedAt": UPDATED_AT
  }


def build_precomposed_topic(base: Dict) -> Dict:
  focus = base["focus"]
  return {
    "id": base["id"],
    "title": base["title"],
    "category": base["category"],
    "categoryId": base["categoryId"],
    "tags": base["tags"],
    "featured": base.get("featured", False),
    "keywords": base["keywords"],
    "intro": base["intro"],
    "stats": base["stats"],
    "prep": focus["prep"],
    "steps": focus["steps"],
    "dos": focus["dos"],
    "donts": focus["donts"],
    "pitfalls": focus["pitfalls"],
    "tips": focus["tips"],
    "resources": focus["resources"],
    "extras": focus["extras"],
    "updatedAt": base.get("updatedAt", UPDATED_AT)
  }


BUILDERS = {
  "civic-ip": build_ip_topic,
  "campus-dorm": build_dorm_topic,
  "career-negotiation": build_negotiation_topic,
  "career-interview": build_precomposed_topic,
  "career-networking": build_precomposed_topic,
  "emergency-digital": build_emergency_digital_topic,
  "emergency-public-health": build_emergency_public_health_topic,
  "emergency-shelter": build_emergency_shelter_topic,
  "finance-estate": build_estate_topic,
  "finance-tax": build_precomposed_topic,
  "health-sleep": build_sleep_topic,
  "health-fitness": build_precomposed_topic,
  "health-mental": build_precomposed_topic,
  "home-digital": build_home_digital_topic,
  "home-cleaning": build_precomposed_topic,
  "home-parenting": build_precomposed_topic,
  "home-renting": build_home_renting_topic,
  "social-volunteering": build_precomposed_topic,
  "travel-abroad": build_precomposed_topic
}


# ---------------------------------------------------------------------------
# Base topic definitions (100 entries)

BASE_TOPICS: List[Dict] = []

# --- 知识产权类（civic-ip） --------------------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-integrated-circuit-layout-filing",
      "title": "第一次申请集成电路布图设计登记",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["知识产权", "布图设计", "权利登记"],
      "keywords": ["集成电路", "布图设计", "权属证明", "登记申请"],
      "intro": "抢在两年期限内完成布图设计登记，保护芯片布局的原创成果。",
      "stats": {
        "duration": "准备 2 周，审查 3–4 个月",
        "cost": "官费 0 元（邮寄/公证另计）",
        "difficulty": "较高",
        "safety": "涉密图纸需加密存储，避免未经授权外泄"
      },
      "focus": {
        "scope": "芯片拓扑、连接关系及外观标识的原创设计",
        "materials": [
          "登记申请表",
          "布图设计图样或照片",
          "说明书或样品照片",
          "权属声明与授权书"
        ],
        "office": "国家知识产权局集成电路布图设计登记处",
        "risks": [
          "忽视首次商业利用后两年的申请期限",
          "未能提供合法的开发授权或权属证明"
        ],
        "timeline": "首次商业利用或完成日起两年内须提交",
        "quality_tip": "为涉及技术细节的材料添加保密标识，图样需标明层级与比例。",
        "communication_tip": "与合作方签署保密及授权协议，确保申请人主体一致。",
        "pitfalls": [
          "图样页码与目录不一致，导致补正退件。",
          "样品照片未突出创新点，审查难以确认原创性。"
        ],
        "tips": [
          "同步整理英文版资料，方便后续海外布局或许可。",
          "建立电子台账记录证书编号、公告日期与后续维权节点。"
        ],
        "resources": [
          {
            "label": "国家知识产权局｜布图设计登记指南",
            "url": "https://www.cnipa.gov.cn",
            "note": "下载申请表、填写说明与受理地址"
          },
          {
            "label": "12330 知识产权维权援助热线",
            "note": "咨询补正要求与权属争议处理"
          }
        ],
        "checklist_title": "布图设计登记准备表",
        "checklist": [
          "确认是否在两年期限内递交申请",
          "准备布图图样并标注比例、层次",
          "核对申请人主体、授权委托与签章",
          "选择邮寄或现场递交方式并保留回执"
        ]
      }
    },
    {
      "id": "first-geographical-indication-application",
      "title": "第一次申报地理标志产品保护",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["地理标志", "农产品", "集体品牌"],
      "keywords": ["地理标志", "产地证明", "行业协会", "技术规范"],
      "intro": "联合产区协会与监管部门，完成地理标志产品保护申请，建立专属品牌。",
      "stats": {
        "duration": "准备 1–2 个月，审查 6–12 个月",
        "cost": "检测、公证与专家评审约 2–6 万元",
        "difficulty": "较高",
        "safety": "确保材料真实可靠，注意公示期间的信息公开风险"
      },
      "focus": {
        "scope": "产区自然条件、人文历史及产品品质特征",
        "materials": [
          "地理标志保护申请书",
          "产品技术规范与使用管理办法",
          "产地证明及主体资格文件",
          "质量检测与检验报告"
        ],
        "office": "国家知识产权局地理标志保护司或省级市场监管局",
        "risks": [
          "缺少行业组织或消费者代表的支持文件",
          "技术规范与实际生产流程不一致"
        ],
        "timeline": "地方初审后上报国家局，公告期 2 个月需关注异议",
        "quality_tip": "收集代表性样品与生产流程记录，确保技术规范可执行、可监管。",
        "communication_tip": "与县级政府、行业协会召开协调会，统一申报口径与品牌使用规则。",
        "pitfalls": [
          "忽视产品追溯体系建设，难以满足后续监督要求。",
          "宣传资料与申报名称不一致，可能引发异议或退回。"
        ],
        "tips": [
          "邀请第三方机构辅导材料排版、检测指标和现场核查。",
          "提前制定标识授权与年度检查机制，利于品牌推广。"
        ],
        "resources": [
          {
            "label": "国家知识产权局｜地理标志产品申报指南",
            "url": "https://www.cnipa.gov.cn",
            "note": "获取申请流程、材料模板与审查要点"
          },
          {
            "label": "当地市场监管局质量发展科",
            "note": "了解初审安排、现场踏勘与异议处理"
          }
        ],
        "checklist_title": "地理标志申报材料清单",
        "checklist": [
          "确认申请主体资格与行业协会成员名单",
          "准备产品技术规范、使用管理办法草案",
          "完成近三年质量检测与溯源系统说明",
          "制定公示与异议应对预案，并明确联系人"
        ]
      }
    },
    {
      "id": "first-ip-pledge-registration",
      "title": "第一次办理知识产权质押登记",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["知识产权", "质押融资", "专利"],
      "keywords": ["IP 质押", "专利质押", "登记系统", "融资公示"],
      "intro": "用专利、商标等无形资产作抵押时，首次完成质押登记并确保融资合规。",
      "stats": {
        "duration": "准备 1 周，登记 3–5 个工作日",
        "cost": "0 元（如需公证评估则额外计费）",
        "difficulty": "中等",
        "safety": "审慎管理权属证明，防止质押期间权利变动"
      },
      "focus": {
        "scope": "专利、商标、著作权等可用于质押的权利及其权属情况",
        "materials": [
          "质押合同与贷款协议",
          "知识产权权属证书复印件",
          "权利状态与权属声明",
          "双方主体资格证件"
        ],
        "office": "国家知识产权局质押登记系统（或地方知识产权局）",
        "risks": [
          "忽略权利负担或许可状态，导致质押无效",
          "未在规定时间内办理登记，影响质押效力"
        ],
        "timeline": "质押合同签署后 7 日内办理登记，解除时需同步注销",
        "quality_tip": "核对权利状态、年费缴纳与专利有效期，确保质押资产处于有效状态。",
        "communication_tip": "与金融机构、知识产权代理保持信息同步，明确解押流程与联系人。",
        "pitfalls": [
          "质押合同未明确质押范围或违约处理，后续易起纠纷。",
          "只完成线上登记，忽视公告或通知相关许可方。"
        ],
        "tips": [
          "提前准备资产评估报告，提高谈判能力。",
          "设置提醒监控质押期间的年费、续展与法定期限。"
        ],
        "resources": [
          {
            "label": "国家知识产权局质押登记在线服务平台",
            "url": "https://www.cnipa.gov.cn",
            "note": "办理质押登记、变更和注销"
          },
          {
            "label": "地方知识产权公共服务中心",
            "note": "获取评估、融资对接与补正辅导"
          }
        ],
        "checklist_title": "IP 质押登记事项",
        "checklist": [
          "确认权利状态、无其他质押或许可限制",
          "签署质押合同并完成必要公证/评估",
          "在 7 日内提交登记材料并保存回执",
          "建立质押期内的年费与续展提醒机制"
        ]
      }
    },
    {
      "id": "first-customs-ip-recordal",
      "title": "第一次办理海关知识产权备案",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["知识产权", "海关备案", "侵权防控"],
      "keywords": ["海关备案", "权利人保护", "进出口", "侵权查验"],
      "intro": "将专利、商标或版权在海关备案，启用进出口环节的侵权拦截保护机制。",
      "stats": {
        "duration": "准备 1 周，备案 10 个工作日内反馈",
        "cost": "0 元（委托代理另计）",
        "difficulty": "中等",
        "safety": "谨慎上传授权文件，避免泄露商业敏感信息"
      },
      "focus": {
        "scope": "在华有效的专利、商标、著作权等权利及合法授权信息",
        "materials": [
          "知识产权权属证书及翻译件",
          "权利人/代理人主体证明",
          "合法使用/授权合同",
          "重点侵权线索与典型产品图片"
        ],
        "office": "中国海关知识产权保护系统",
        "risks": [
          "上传资料缺少英文名称或 HS 编码，影响口岸识别",
          "未及时更新续展或权利变更，导致备案失效"
        ],
        "timeline": "备案有效期 10 年，可在权利续展后及时更新",
        "quality_tip": "提供高清产品图与包装细节，便于海关辨识正品与仿冒差异。",
        "communication_tip": "与海关联系点保持沟通，建立侵权线索反馈与快速响应机制。",
        "pitfalls": [
          "未覆盖主要出口口岸，导致执法信息不通畅。",
          "忽略授权经销商名单，正品被误扣风险上升。"
        ],
        "tips": [
          "同步准备境外授权证明，支持多语种执法联动。",
          "建立侵权举报模板，方便海关快速核查。"
        ],
        "resources": [
          {
            "label": "中国海关知识产权保护系统",
            "url": "http://202.127.48.221",
            "note": "线上提交备案申请与续展"
          },
          {
            "label": "12360 海关热线",
            "note": "咨询口岸联系点、补正材料与侵权举报流程"
          }
        ],
        "checklist_title": "海关备案资料清单",
        "checklist": [
          "确认权利有效期与续展状态",
          "准备中文与英文的产品描述、包装照片",
          "列出主要进出口企业及授权名单",
          "建立侵权线索反馈与更新机制"
        ]
      }
    },
    {
      "id": "first-plant-variety-protection",
      "title": "第一次申请植物新品种权保护",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["知识产权", "植物新品种", "农业科技"],
      "keywords": ["植物新品种权", "DUS 测试", "授权申请", "育种创新"],
      "intro": "完成 DUS 测试与材料备案，首次为育成植物申请新品种权保护。",
      "stats": {
        "duration": "准备 3–6 个月，审查 2–3 年",
        "cost": "测试与年费约 1.5–3 万元",
        "difficulty": "较高",
        "safety": "妥善保存种子/种苗，注意运输保密与检疫要求"
      },
      "focus": {
        "scope": "新品种的特异性、一致性、稳定性及育成过程",
        "materials": [
          "植物新品种权申请书",
          "技术说明与育种报告",
          "种苗样品及照片",
          "DUS 测试申请与委托协议"
        ],
        "office": "农业农村部或国家林草局植物新品种保护办公室",
        "risks": [
          "忽略提交育种材料来源与授权证明",
          "错过补交种子样品或测试补差费用的期限"
        ],
        "timeline": "申请后需按通知提交样品，测试期 2–3 年，授权后按年缴费",
        "quality_tip": "提前联系合格测试机构，准备足量符合检疫要求的种子或种苗。",
        "communication_tip": "指定专人跟进测试进度，与科研伙伴共享数据与通知。",
        "pitfalls": [
          "技术说明缺少对比品种数据，无法证明特异性。",
          "忽视授权后年费与品种推广情况记录。"
        ],
        "tips": [
          "同步布局国内外保护策略，评估市场推广计划。",
          "建立田间试验日志，为新品种授予后宣传提供素材。"
        ],
        "resources": [
          {
            "label": "农业农村部植物新品种保护系统",
            "url": "http://www.moagri.gov.cn",
            "note": "提交申请、查询公告与缴费"
          },
          {
            "label": "植物新品种测试站",
            "note": "咨询 DUS 测试样品要求与时间安排"
          }
        ],
        "checklist_title": "新品种权申请任务",
        "checklist": [
          "确认育成权属与授权链条",
          "准备技术说明、对比品种与照片",
          "完成 DUS 测试申请与样品寄送",
          "建立测试进度与年费提醒表"
        ]
      }
    },
    {
      "id": "first-copyright-voluntary-registration",
      "title": "第一次办理作品自愿登记",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["著作权", "作品登记", "版权保护"],
      "keywords": ["版权登记", "作品存证", "自愿登记", "版权证书"],
      "intro": "为原创文本、图片或软件办理自愿登记，建立权属证据链。",
      "stats": {
        "duration": "准备 3 天，官方受理 30 个工作日",
        "cost": "官费 40–300 元/件，快递与代理另计",
        "difficulty": "容易",
        "safety": "提交作品需脱敏处理，避免泄露商业机密"
      },
      "focus": {
        "scope": "原创作品基本信息、创作时间及作者权属声明",
        "materials": [
          "作品登记申请表",
          "作品样本（纸质或电子）",
          "作者身份证明或法人证明",
          "权属说明及授权协议"
        ],
        "office": "中国版权保护中心或地方版权局登记大厅",
        "risks": [
          "样本未脱敏导致商业信息外泄",
          "创作时间缺乏证据支撑，被要求补充"
        ],
        "timeline": "受理后 30 个工作日发证，急件可申请加急服务",
        "quality_tip": "样本需标注页码与水印，明确作品类别并附创作说明。",
        "communication_tip": "保留受理回执与EMS 单号，方便查询进度与补正。",
        "pitfalls": [
          "多作者作品未提交权属协议，导致证书仅写单一作者。",
          "PDF 样本体积过大无法上传，需提前压缩或拆分。"
        ],
        "tips": [
          "同步进行电子存证或区块链存证，增强举证能力。",
          "领取证书后扫描备份，按项目建立版权档案夹。"
        ],
        "resources": [
          {
            "label": "中国版权保护中心在线服务平台",
            "url": "https://www.ccopyright.com.cn",
            "note": "提交申请、缴费与进度查询"
          },
          {
            "label": "12318 文化市场举报热线",
            "note": "版权维权与侵权举报咨询"
          }
        ],
        "checklist_title": "作品登记资料清单",
        "checklist": [
          "确认作品类别与创作完成时间",
          "准备带水印的作品样本与纸质备份",
          "整理作者身份证明及权属说明",
          "提交申请后保留受理回执与邮寄单号"
        ]
      }
    },
    {
      "id": "first-software-license-recordation",
      "title": "第一次备案软件著作权许可合同",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["著作权", "软件许可", "合同备案"],
      "keywords": ["软件许可备案", "版权合同", "权利授权", "备案证书"],
      "intro": "将软件著作权许可合同进行备案，明确权利授权范围与收益分配。",
      "stats": {
        "duration": "准备 5 天，备案 20 个工作日左右",
        "cost": "官费 0 元（公证、翻译另计）",
        "difficulty": "中等",
        "safety": "留意合同商业条款保密，提交时作必要遮盖"
      },
      "focus": {
        "scope": "软件著作权许可方式、期限、地域与费用结算条款",
        "materials": [
          "软件著作权登记证书",
          "许可合同或协议原件",
          "双方主体资格与授权文件",
          "合同执行情况说明或发票复印件"
        ],
        "office": "中国版权保护中心版权合同备案窗口",
        "risks": [
          "合同条款与著作权证书信息不一致",
          "未区分独占、排他或普通许可类型"
        ],
        "timeline": "合同签订后 90 日内办理备案，变更或终止需重新提交",
        "quality_tip": "核对软件名称、版本号、著作权人信息与合同一致。",
        "communication_tip": "与法务、财务确认税费、开票与收入归属后，再提交备案。",
        "pitfalls": [
          "许可范围描述模糊，备案机关要求补充说明。",
          "忽视多语言版本，导致境外被许可人无法使用备案材料。"
        ],
        "tips": [
          "将里程碑验收文件、发票收据整理成附件，方便未来审计。",
          "建立授权台账，标记合同到期时间与续签提醒。"
        ],
        "resources": [
          {
            "label": "中国版权保护中心｜版权合同登记",
            "url": "https://www.ccopyright.com.cn",
            "note": "下载备案指南、表格与所需材料"
          },
          {
            "label": "地方版权局服务窗口",
            "note": "咨询线下提交、补正要求与取件流程"
          }
        ],
        "checklist_title": "软件许可备案要点",
        "checklist": [
          "确认软件著作权证书状态有效",
          "明确许可类型、期限与地域范围",
          "整理合同文本及双方签章、授权书",
          "提交备案后保存回执与备案证明"
        ]
      }
    },
    {
      "id": "first-open-source-compliance-review",
      "title": "第一次完成开源合规审查",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["开源合规", "软件治理", "知识产权"],
      "keywords": ["开源合规", "许可证识别", "SBOM", "合规流程"],
      "intro": "首次搭建开源合规机制，识别许可证风险并建立发行前审查流程。",
      "stats": {
        "duration": "准备 2 周，落地巡检 1 个月",
        "cost": "内部投入为主（如购买扫描工具需额外预算）",
        "difficulty": "中等",
        "safety": "涉密代码与凭证需脱敏处理，注意供应链安全"
      },
      "focus": {
        "scope": "开源组件使用、许可证义务与分发方式",
        "materials": [
          "项目依赖清单（SBOM）",
          "许可证对照表",
          "合规审查流程文档",
          "贡献者授权与外部组件来源证明"
        ],
        "office": "企业内部开源治理小组（可参考工信部开源治理指南）",
        "risks": [
          "误用 GPL/AGPL 组件却未满足开源义务",
          "缺乏第三方组件的安全补丁与版本管理"
        ],
        "timeline": "产品发布前完成审查，后续每次重大更新复核",
        "quality_tip": "维护最新 SBOM，并标注许可证、风险等级与使用场景。",
        "communication_tip": "与研发、法务、安全团队建立例会，明确审批门槛与整改时限。",
        "pitfalls": [
          "仅关注许可证文本，忽视二次分发和 SaaS 条款的区别。",
          "缺少记录与证据留档，审计时无法追溯决策。"
        ],
        "tips": [
          "引入自动化扫描工具，结合人工复核提高准确性。",
          "制定外部贡献指引和 CLA，保障代码引入可追溯。"
        ],
        "resources": [
          {
            "label": "工信部开源生态白皮书",
            "note": "了解国内开源治理与合规要求"
          },
          {
            "label": "OpenChain 规范",
            "url": "https://www.openchainproject.org",
            "note": "参考国际标准建立合规体系"
          }
        ],
        "checklist_title": "开源合规巡检表",
        "checklist": [
          "生成并核对 SBOM，确认许可证类型",
          "评估许可证义务与冲突风险",
          "记录第三方组件来源与授权凭证",
          "完成整改后出具合规审查报告"
        ]
      }
    },
    {
      "id": "first-trade-secret-classification",
      "title": "第一次建立商业秘密分级保护清单",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["商业秘密", "信息分级", "合规"],
      "keywords": ["商业秘密", "分级保护", "访问控制", "保密制度"],
      "intro": "识别企业核心资料，首次建立商业秘密分级与管控清单，降低泄密风险。",
      "stats": {
        "duration": "准备 2 周，评估与上线 1 个月",
        "cost": "0–2 万元（如引入外部咨询则增加）",
        "difficulty": "中等",
        "safety": "保密目录仅限关键人员知晓，注意权限管理"
      },
      "focus": {
        "scope": "技术方案、客户数据、运营策略等涉密信息的分类标准",
        "materials": [
          "现有资料目录与访问权限表",
          "保密协议与员工签署情况",
          "信息系统日志与审计记录",
          "分级保护制度与培训材料"
        ],
        "office": "企业法务/合规部门牵头，参考市场监管总局商业秘密指南",
        "risks": [
          "缺乏明确分级标准，判定受到主观影响",
          "制度制定后未落实到系统权限与实体管理"
        ],
        "timeline": "完成目录与分级后需定期复盘，每年至少更新一次",
        "quality_tip": "采用定性+定量指标，结合商业价值、可替代性、泄露损失评估分级。",
        "communication_tip": "与 HR、IT、安全部门协同，覆盖人、制度、技术三重措施。",
        "pitfalls": [
          "仅出纸面制度，未在合同与培训中落实具体要求。",
          "忽视供应商或外包团队的保密义务管理。"
        ],
        "tips": [
          "引入 DLP 或水印系统，强化技术层面的取证能力。",
          "建立泄密应急预案与取证流程，明确责任人。"
        ],
        "resources": [
          {
            "label": "市场监管总局商业秘密保护指引",
            "note": "获取分级管理与执法案例"
          },
          {
            "label": "国家标准《信息安全技术 商业秘密保护指南》",
            "note": "参考技术与管理要求"
          }
        ],
        "checklist_title": "商业秘密分级任务",
        "checklist": [
          "梳理重要信息资产目录与责任部门",
          "确定分级标准与审批流程",
          "修订保密协议、访客与外包管理制度",
          "在系统与实体场所落实访问控制"
        ]
      }
    },
    {
      "id": "first-technology-transfer-contract-recordation",
      "title": "第一次登记技术合同认定",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["技术合同", "知识产权", "税收优惠"],
      "keywords": ["技术合同登记", "认定登记表", "税收减免", "合同备案"],
      "intro": "完成技术开发/转让合同的认定登记，享受税收优惠与政策补贴。",
      "stats": {
        "duration": "准备 1 周，登记 5–10 个工作日",
        "cost": "0 元（邮寄与代理费用另计）",
        "difficulty": "中等",
        "safety": "注意合同商业条款保密，仅提交必要附件"
      },
      "focus": {
        "scope": "技术开发、转让、咨询、服务类合同的标的、成果归属与收益安排",
        "materials": [
          "技术合同复印件与电子版",
          "技术成果或项目简介",
          "发票/收款凭证或付款计划",
          "相关知识产权证明或研发记录"
        ],
        "office": "所在地科学技术局（技术市场管理办公室）",
        "risks": [
          "合同未明确技术成果归属与保密条款",
          "提交材料缺发票或收入证明，影响享受优惠"
        ],
        "timeline": "合同签署后可随时认定，建议在开具发票前完成登记",
        "quality_tip": "以附件形式摘要核心技术方案，避免泄露机密细节。",
        "communication_tip": "与财务、税务顾问沟通享受免税或减税政策的凭证需求。",
        "pitfalls": [
          "只提交纸质材料，忽视在线系统备案导致流程延迟。",
          "合同附带设备采购等内容未拆分，达不到技术合同认定要求。"
        ],
        "tips": [
          "同步收集项目验收证明，为申报研发补贴打基础。",
          "建立合同台账，标记登记编号、优惠政策与到期提醒。"
        ],
        "resources": [
          {
            "label": "科技部技术合同认定登记系统",
            "url": "https://www.ctex.cn",
            "note": "在线填报认定登记表、打印凭证"
          },
          {
            "label": "地方科技局技术市场管理办公室",
            "note": "咨询材料受理、补正与政策解读"
          }
        ],
        "checklist_title": "技术合同登记准备",
        "checklist": [
          "确认合同标的属于技术开发/转让/咨询/服务",
          "准备合同文本、权属证明与成果简介",
          "提供收入凭证或付款计划明细",
          "完成系统填报并加盖单位公章后提交"
        ]
      }
    }
  ]
)

# --- 租房与搬家（home-renting） ---------------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-rental-viewing-checklist",
      "title": "第一次携清单看房",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "看房准备",
        "租房技巧",
        "信息核验"
      ],
      "keywords": [
        "看房清单",
        "水电气检测",
        "噪音评估",
        "房东核验"
      ],
      "intro": "首次独立看房，使用清单核对结构、安全、水电与周边配套，减少踩坑。",
      "stats": {
        "duration": "准备 1 天，看房单次 1 小时",
        "cost": "0–100 元（测量工具与交通）",
        "difficulty": "容易",
        "safety": "与朋友或中介结伴看房，注意人身安全"
      },
      "focus": {
        "scenario": "租客首次线下看房，需要系统记录房屋状况与风险",
        "documents": [
          "房屋信息截图与权属证明",
          "看房记录表或 App",
          "测距仪/卷尺、插排、电笔",
          "周边配套与通勤时间表"
        ],
        "contacts": "房东/中介、物业、邻居或门卫、同住人",
        "step_review": "出发前确认房源资料、交通路线与看房注意事项。",
        "step_inspect": "现场核实房屋结构、朝向、采光、通风、水电表、燃气报警器，拍照记录。",
        "step_process": "与房东核对押一付三、物业费、水电气过户流程；询问维修与宠物政策。",
        "step_archive": "看房后整理照片与评分，对比多套房源，决定复看或谈价。",
        "dos": [
          "开关水龙头、马桶、燃气和空调，测试是否正常。",
          "观察楼道安防与邻居噪音，评估生活便利度。"
        ],
        "donts": [
          "不要只看装修忽视物业或周边环境。",
          "不要当场交订金，回家复盘后再决定。"
        ],
        "pitfalls": [
          "看房时忘记记录细节，后续难以比较。",
          "忽略合同主体、房东身份核验。"
        ],
        "tips": [
          "使用表格或 Notion 创建房源评分体系。",
          "在早晚高峰分别查看通勤情况。"
        ],
        "resources": [
          {
            "label": "住房租赁风险提示",
            "note": "核验房东与合同主体"
          },
          {
            "label": "住建部门房源备案系统",
            "note": "查询权属与备案信息"
          }
        ],
        "checklist_title": "第一次看房清单",
        "checklist": [
          "核对房源权属与联系信息",
          "现场检查结构、水电气与安全设施",
          "记录噪音、采光与配套评分",
          "看房后整理照片与谈判要点"
        ]
      }
    },
    {
      "id": "first-rental-move-in-inspection",
      "title": "第一次办理租房入住验收",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "入住验收",
        "押金保护",
        "物品清单"
      ],
      "keywords": [
        "交接表",
        "水电读数",
        "钥匙清点",
        "物业登记"
      ],
      "intro": "签约后第一次入住，通过交接清单核对家具、设备与水电读数，保护押金。",
      "stats": {
        "duration": "准备 1 天，验收 1–2 小时",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "留意破损或安全隐患，及时反馈"
      },
      "focus": {
        "scenario": "租客与房东交接钥匙、物品与水电，确保后续责任明确",
        "documents": [
          "房屋交接清单模板",
          "合同/补充条款",
          "水电气读数照片",
          "房屋及家具现状照片或视频"
        ],
        "contacts": "房东/中介、物业、社区居委会、宽带/燃气客服",
        "step_review": "提前打印交接清单，准备检查工具（手电、插排、电笔）。",
        "step_inspect": "现场逐项核对家具、家电、墙面、地板与设施状况，拍照并标注瑕疵。",
        "step_process": "记录水、电、燃气表读数，确认钥匙数量、门禁卡、停车位、快递柜等权限。",
        "step_archive": "双方签字确认交接表，电子版存入共享云盘；完成物业登记与户口/租赁备案。",
        "dos": [
          "拍摄带时间戳的照片或视频，作为押金凭证。",
          "询问维修流程与联系电话，记录在交接表。"
        ],
        "donts": [
          "不要遗漏隐蔽角落（天花板、床底、卫生间角落）。",
          "不要在瑕疵未记录前签字确认。"
        ],
        "pitfalls": [
          "忽视墙面/家电旧损，退租时难以证明原状。",
          "未记录钥匙数量，丢失难以界定责任。"
        ],
        "tips": [
          "使用共享表格，房东和租客各留一份云端副本。",
          "顺便申请宽带、燃气过户，避免后续排队。"
        ],
        "resources": [
          {
            "label": "住房租赁交接表范本",
            "note": "下载标准模板"
          },
          {
            "label": "物业报修/客服电话",
            "note": "记录常用联系渠道"
          }
        ],
        "checklist_title": "租房入住验收清单",
        "checklist": [
          "准备交接清单与工具",
          "逐项检查拍照并记录瑕疵",
          "登记水电气读数与钥匙数量",
          "签字归档并完成物业/备案手续"
        ]
      }
    },
    {
      "id": "first-rental-lease-negotiation",
      "title": "第一次谈判租房合同条款",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "租房谈判",
        "合同条款",
        "费用解析"
      ],
      "keywords": [
        "租金议价",
        "押金条款",
        "违约责任",
        "签约清单"
      ],
      "intro": "签约前首次系统梳理租金、押金、维修与违约条款，准备谈判策略。",
      "stats": {
        "duration": "准备 2 天，谈判 1 小时",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "所有修改需写入合同或补充协议，避免口头承诺"
      },
      "focus": {
        "scenario": "租客对租金、免租期或押金方式有诉求，需要与房东/中介谈判",
        "documents": [
          "合同范本与条款标注",
          "周边同类房源价格分析",
          "押金/违约条款对照表",
          "谈判议题与备选方案列表"
        ],
        "contacts": "房东/中介、室友、物业、法律咨询渠道",
        "step_review": "列出必须争取、可让步与不可接受的条款，确定底线。",
        "step_inspect": "核实合同主体、权属证明、租赁期限与费用结构，标记疑问点。",
        "step_process": "与房东沟通租金调整、免租期、维修响应时间、宠物条款等，并实时记录修改。",
        "step_archive": "形成书面补充协议或改动条款，双方签字盖章，保存电子照片和原件。",
        "dos": [
          "准备两个以上备选房源，增强议价底气。",
          "坚持所有承诺写入补充协议，附经双方签字。"
        ],
        "donts": [
          "不要交现金订金，优先使用有凭证方式。",
          "不要在未看清细则情况下匆忙签字。"
        ],
        "pitfalls": [
          "忽视龙头条款（提前解约金、维修责任），后续争议多。",
          "口头承诺未落地，退租时无凭证。"
        ],
        "tips": [
          "可提出一次性支付多月租金换取折扣。",
          "引用同小区成交价或维权案例增强说服力。"
        ],
        "resources": [
          {
            "label": "住建部门租赁合同范本",
            "note": "对照检查必备条款"
          },
          {
            "label": "租客法律援助热线",
            "note": "了解押金与违约纠纷处理"
          }
        ],
        "checklist_title": "租房谈判要点清单",
        "checklist": [
          "明确底线与备选方案",
          "核实合同主体与权属",
          "逐条谈判并记录修改",
          "签署补充协议并做好备份"
        ]
      }
    },
    {
      "id": "first-rental-utility-setup",
      "title": "第一次完成租房水电网过户",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "水电过户",
        "燃气开通",
        "宽带办理"
      ],
      "keywords": [
        "过户材料",
        "网上预约",
        "押金退还",
        "代缴平台"
      ],
      "intro": "搬入新租房后，首次梳理水、电、燃气、宽带或有线电视的过户与缴费流程。",
      "stats": {
        "duration": "准备 1 天，办理 1–3 天",
        "cost": "0–500 元（押金/安装费）",
        "difficulty": "容易",
        "safety": "办理燃气时注意安全检查，避免违规操作"
      },
      "focus": {
        "scenario": "租客希望以自己名义缴费，避免欠费影响使用或押金纠纷",
        "documents": [
          "租赁合同或备案证明",
          "身份证与房东授权书",
          "水电燃气表照片、表号",
          "宽带账户信息与设备 SN"
        ],
        "contacts": "水务、电力、燃气营业厅或线上 App、运营商客服、物业",
        "step_review": "了解社区支持的线上/线下办理方式，预约时间并准备材料。",
        "step_inspect": "入户检查表具状态和读数，拍照存档，确认是否存在欠费与违章。",
        "step_process": "在营业厅或 App 完成过户/新装，缴纳押金或安装费，保存发票与账单账号。",
        "step_archive": "将账号、缴费方式、提醒周期录入共享表格，设置自动扣费或提醒，通知房东。",
        "dos": [
          "先在 App 查询是否支持在线过户或远程办理。",
          "燃气开通务必到场陪同，检查灶具与报警器。"
        ],
        "donts": [
          "不要忽略旧欠费，需与房东确认并 get 书面说明。",
          "不要把原装光猫或解码器随意改动，避免赔偿。"
        ],
        "pitfalls": [
          "宽带未留存账号密码，退租时难以销户。",
          "未记录押金收据，退费时无凭证。"
        ],
        "tips": [
          "使用支付平台设置自动缴费，避免因忘记导致停水停电。",
          "保留物业和维修电话，出现故障及时报修。"
        ],
        "resources": [
          {
            "label": "市政服务 App",
            "note": "查询过户流程与营业厅排队情况"
          },
          {
            "label": "运营商装维服务",
            "note": "预约宽带迁移或续约优惠"
          }
        ],
        "checklist_title": "水电网过户清单",
        "checklist": [
          "确认办理渠道与所需材料",
          "拍照记录表具读数与欠费情况",
          "完成过户并保存账号/押金凭证",
          "设置自动缴费或提醒并通知房东"
        ]
      }
    },
    {
      "id": "first-rental-maintenance-request",
      "title": "第一次规范提报租房维修工单",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "维修报修",
        "工单管理",
        "租客维权"
      ],
      "keywords": [
        "报修流程",
        "房东沟通",
        "维修凭证",
        "费用承担"
      ],
      "intro": "租房遇到设施故障，首次使用工单模板与证据收集流程，保护自身权益。",
      "stats": {
        "duration": "准备 1 小时，维修周期 1–7 天",
        "cost": "0 元（特殊维修需预付）",
        "difficulty": "容易",
        "safety": "涉及漏水、燃气、电路请先排除安全风险"
      },
      "focus": {
        "scenario": "家电、管道或门锁损坏，需要快速报修并确认费用归属",
        "documents": [
          "工单模板或报修邮件范本",
          "故障照片/视频与时间记录",
          "合同条款中维修责任划分",
          "支付凭证与维修发票"
        ],
        "contacts": "房东/中介、物业、第三方维修、12345/住建投诉渠道",
        "step_review": "确认故障类型是否属于房东、物业或租客责任，阅读合同条款。",
        "step_inspect": "拍照/录像记录故障状态，必要时写下临时处理措施和安全风险。",
        "step_process": "通过微信/邮件/工单平台提交报修，注明时间线、期望解决日期和费用承担。",
        "step_archive": "维修完成后收集发票、修理记录与对话截图，更新押金风险清单。",
        "dos": [
          "优先书面报修，保留截图与时间戳。",
          "紧急故障先处理安全，再通知房东补流程。"
        ],
        "donts": [
          "不要私自找维修后要求报销，需提前告知房东。",
          "不要忽视小问题（渗水/插座松动），可能演变为更大损失。"
        ],
        "pitfalls": [
          "维修延误未跟进，导致损失扩大。",
          "未收集费用凭证，退租时难以抵扣。"
        ],
        "tips": [
          "建立共享维修表格，记录处理时间与责任人。",
          "了解城市投诉渠道，遇到拒修可依法维权。"
        ],
        "resources": [
          {
            "label": "地方住建局维修责任指引",
            "note": "明确租赁双方责任"
          },
          {
            "label": "12345 政务热线",
            "note": "遇到拒修/拖延可提报"
          }
        ],
        "checklist_title": "租房维修工单清单",
        "checklist": [
          "确认责任归属并查合同条款",
          "拍照留证并提交书面报修",
          "跟进维修进度与费用承担",
          "保存凭证并更新押金风险记录"
        ]
      }
    },
    {
      "id": "first-roommate-agreement-workshop",
      "title": "第一次与室友达成合租公约",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "室友沟通",
        "合租协议",
        "家务分工"
      ],
      "keywords": [
        "室友合同",
        "公共费用",
        "访客规则",
        "冲突调解"
      ],
      "intro": "首次与室友合租，通过公约明确费用、访客、卫生与安静时间，减少后续矛盾。",
      "stats": {
        "duration": "准备 2 天，会议 1 小时",
        "cost": "0–100 元（打印、共享工具）",
        "difficulty": "容易",
        "safety": "尊重隐私，避免敏感信息外泄"
      },
      "focus": {
        "scenario": "多名室友共同租房，需要建立生活规则与沟通机制",
        "documents": [
          "合租协议模板",
          "费用 AA 记账工具",
          "卫生轮值表",
          "冲突调解流程与联系人"
        ],
        "contacts": "室友、房东/中介、物业、紧急联系人",
        "step_review": "会前分享议题：费用分摊、家务、访客、安静时间、共享物品。",
        "step_inspect": "会议上逐条讨论并记录共识，对敏感条款（宠物、恋人留宿）形成明文约定。",
        "step_process": "签署电子/纸质合租公约，建立共享日历与记账表，指定沟通渠道与月度复盘。",
        "step_archive": "将公约存入共享云盘，记录修改历史；约定发现问题时的反馈流程。",
        "dos": [
          "采用正向表达，明确期待而非指责。",
          "设置应急联系人和夜间安静时间，保障安全。"
        ],
        "donts": [
          "不要忽视公共费用结算周期，防止拖欠。",
          "不要绕过公约私下做决定，保持透明。"
        ],
        "pitfalls": [
          "公约过于笼统，无法执行；需具体到时间、频率。",
          "缺少冲突调解机制，矛盾积压。"
        ],
        "tips": [
          "使用投票或评分工具，公平分配家务。",
          "设定季度室友聚餐或活动，增强关系。"
        ],
        "resources": [
          {
            "label": "合租协议范本",
            "note": "下载并自定义条款"
          },
          {
            "label": "合租记账 App 推荐",
            "note": "追踪水电网与共享订阅"
          }
        ],
        "checklist_title": "室友公约制定清单",
        "checklist": [
          "确定会议议题与底线",
          "讨论费用、家务、访客、安静时间",
          "签署合租公约并建立共享工具",
          "设定复盘频率与冲突调解流程"
        ]
      }
    },
    {
      "id": "first-rental-deposit-protection",
      "title": "第一次为租房押金做保护备案",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "押金保护",
        "资金安全",
        "租客维权"
      ],
      "keywords": [
        "押金收据",
        "第三方托管",
        "退租流程",
        "凭证存档"
      ],
      "intro": "交押金前首次确认收据、托管方式与退租条件，避免押金纠纷。",
      "stats": {
        "duration": "准备 1 天，办理 1 天",
        "cost": "0–200 元（托管服务）",
        "difficulty": "容易",
        "safety": "避免现金交易，使用可追溯方式"
      },
      "focus": {
        "scenario": "租客担心押金被扣或难退，需要收据与第三方担保",
        "documents": [
          "押金收据或银行转账凭证",
          "押金托管平台协议",
          "退租条件与违约条款",
          "入住房屋照片/交接清单"
        ],
        "contacts": "房东/中介、第三方托管平台、住建/住房租赁监管平台",
        "step_review": "确认押金金额、退租条件，了解当地是否提供政府或平台托管。",
        "step_inspect": "向房东索取收据或转账截图，收据需写明金额、日期、房源地址与房东信息。",
        "step_process": "如支持托管，注册官方平台，双方签署托管协议；同时备份水电表数与房屋原状。",
        "step_archive": "收据与托管协议存入云端与纸质文件夹，设置退租前提醒，确保押金退还清晰。",
        "dos": [
          "优先使用银行转账或托管账户，备注房源信息。",
          "提前了解退租提前通知期与违约金。"
        ],
        "donts": [
          "不要交现金或莫名“钥匙押金”却无收据。",
          "不要在未确认合同条款前付全额押金。"
        ],
        "pitfalls": [
          "未登记押金收据，房东更换后难以退回。",
          "退租未提前拍照或清点，押金遭扣减。"
        ],
        "tips": [
          "使用共享文件夹保存押金凭证与沟通记录。",
          "退租前两周发邮件确认退还流程与时间。"
        ],
        "resources": [
          {
            "label": "地方住房租赁监管平台",
            "note": "了解押金托管与备案政策"
          },
          {
            "label": "消费者协会维权热线",
            "note": "押金被扣时寻求帮助"
          }
        ],
        "checklist_title": "押金保护清单",
        "checklist": [
          "确认押金金额与退租条件",
          "通过可追溯方式支付并索取收据",
          "了解托管或监管平台并完成备案",
          "妥善保存凭证并设置退租提醒"
        ]
      }
    },
    {
      "id": "first-lease-renewal-prep",
      "title": "第一次准备租房续约谈判",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "租约续签",
        "租金调整",
        "搬家决策"
      ],
      "keywords": [
        "续租评估",
        "对比房源",
        "涨价谈判",
        "退租准备"
      ],
      "intro": "合同即将到期，首次系统比较续租与搬家的成本，并准备和房东的续约谈判。",
      "stats": {
        "duration": "准备 2 周，谈判 1 小时",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "提前保留沟通记录，避免逼签"
      },
      "focus": {
        "scenario": "租约即将到期，需要评估是否续租并与房东沟通租金和条款",
        "documents": [
          "当前合同与补充条款",
          "租金收据与维修记录",
          "周边同类房源报价",
          "搬家成本与时间表"
        ],
        "contacts": "房东/中介、同住人、搬家公司、公司人事（如报销）",
        "step_review": "提前 30–60 天提醒房东讨论续约，评估生活便利度与涨幅可接受范围。",
        "step_inspect": "梳理入住期间的维修事项、押金风险与房屋状态，为续约谈判提供筹码。",
        "step_process": "沟通租金调整、装修维护、合同期限等条款，必要时准备搬家备选方案。",
        "step_archive": "续约成功则签署新合同或补充协议，若准备退租则制定搬家与交接时间表。",
        "dos": [
          "利用周边同类房源数据支持议价。",
          "提出延长合同或一次性多付几个月租金换取优惠。"
        ],
        "donts": [
          "不要在没有备选方案的情况下被动接受涨价。",
          "不要忽视押金结算与新合同的衔接。"
        ],
        "pitfalls": [
          "沟通太晚错过找新房源时间。",
          "续约后忘记确认押金沿用与条款变更。"
        ],
        "tips": [
          "制作续租/搬家对比表（租金、交通、押金、搬家成本）。",
          "提前预约搬家公司或换租渠道，保留主动权。"
        ],
        "resources": [
          {
            "label": "租赁市场行情报告",
            "note": "掌握涨幅区间与房源供给"
          },
          {
            "label": "租客维权社区",
            "note": "参考续租谈判案例与注意事项"
          }
        ],
        "checklist_title": "续约准备清单",
        "checklist": [
          "评估生活满意度与周边价格",
          "梳理押金风险与维修记录",
          "与房东谈判租金及条款",
          "签署新协议或规划搬家步骤"
        ]
      }
    },
    {
      "id": "first-sublet-compliance-check",
      "title": "第一次核查转租合规流程",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "转租管理",
        "合同合规",
        "房东沟通"
      ],
      "keywords": [
        "转租审批",
        "租赁备案",
        "责任划分",
        "补充协议"
      ],
      "intro": "因实习或出差需要转租时，首次确认房东许可、法律要求与押金风险。",
      "stats": {
        "duration": "准备 1 周，审批 1–2 周",
        "cost": "0–200 元（公证/备案）",
        "difficulty": "中等",
        "safety": "未经许可私自转租可能构违约风险"
      },
      "focus": {
        "scenario": "租客想转租部分或全部房屋，需要合规手续与风险控制",
        "documents": [
          "原租赁合同与押金条款",
          "房东书面许可或补充协议",
          "转租合同范本",
          "身份证、租赁备案证明"
        ],
        "contacts": "房东/中介、转租人、物业、住建备案窗口",
        "step_review": "确认合同是否允许转租，收集房东授权与当地备案要求。",
        "step_inspect": "挑选转租人并做背景核验，核对押金与租期、家具清单。",
        "step_process": "与房东、转租人签署三方协议或授权书，办理备案与交接，明确水电缴费与责任。",
        "step_archive": "将授权、交接表与押金分配收据存档，设置退租提醒。",
        "dos": [
          "向房东提交书面申请并取得签字或盖章。",
          "转租人入住前再次验房拍照，保护自身押金。"
        ],
        "donts": [
          "不要未经许可在平台发布转租，防止合同解除。",
          "不要收取高额转租费，避免违法。"
        ],
        "pitfalls": [
          "交接不清导致水电欠费、押金赔偿纠纷。",
          "转租人违约拖欠，原租客需承担责任。"
        ],
        "tips": [
          "优先寻找信誉可靠的转租人，可通过朋友或公司内部渠道。",
          "保留沟通记录，必要时通过邮件确认。"
        ],
        "resources": [
          {
            "label": "住房租赁备案平台",
            "note": "了解转租备案要求与流程"
          },
          {
            "label": "合同法律援助热线",
            "note": "咨询转租条款与权利义务"
          }
        ],
        "checklist_title": "转租合规清单",
        "checklist": [
          "核查合同与房东许可",
          "筛选转租人并核验身份",
          "签署三方协议并办理备案",
          "保存交接凭证并设置提醒"
        ]
      }
    },
    {
      "id": "first-rental-move-out-cleaning",
      "title": "第一次执行退租清洁与验收计划",
      "category": "居家与生活",
      "categoryId": "home-renting",
      "tags": [
        "退租清洁",
        "押金结算",
        "交接验收"
      ],
      "keywords": [
        "深度清洁",
        "维修补漆",
        "验房交接",
        "押金退还"
      ],
      "intro": "退租前首次制定清洁和交接计划，确保房东验收顺利、押金顺利退还。",
      "stats": {
        "duration": "准备 1 周，清洁 1–2 天",
        "cost": "100–800 元（清洁用品或家政）",
        "difficulty": "中等",
        "safety": "使用清洁剂注意通风和防护"
      },
      "focus": {
        "scenario": "退租需要恢复房屋原状并通过房东验收",
        "documents": [
          "入住时的交接清单与照片",
          "清洁任务表与家政报价",
          "维修发票与材料收据",
          "退租验收签收表"
        ],
        "contacts": "房东/中介、家政/保洁、维修师傅、物业押金窗口",
        "step_review": "回看入住照片与交接清单，列出需恢复的损耗项目与清洁范围。",
        "step_inspect": "提前修补墙面钉孔、家电滤网、门窗密封，并安排深度清洁或蒸汽消毒。",
        "step_process": "与房东约定验收时间，现场核对水电气读数，签署退租验收单。",
        "step_archive": "收集交接签字、押金转账凭证与清洁发票，更新搬家记录。",
        "dos": [
          "使用分房间清单，逐项打勾，避免遗漏。",
          "提前 3 天预约家政或租赁设备，留出返工时间。"
        ],
        "donts": [
          "不要在验收前大件垃圾未处理，影响印象。",
          "不要忽视下水、排风等卫生死角。"
        ],
        "pitfalls": [
          "忽视墙面和家电旧损，验收被扣押金。",
          "未获取验收单据，退还押金时无凭证。"
        ],
        "tips": [
          "准备“退租工具箱”（刮刀、补漆笔、清洁剂）。",
          "如时间紧，可选择押金保险或第三方深清。"
        ],
        "resources": [
          {
            "label": "家政深度清洁服务平台",
            "note": "比较价格与可用时间"
          },
          {
            "label": "退租押金维权指南",
            "note": "了解法律支持与投诉渠道"
          }
        ],
        "checklist_title": "退租清洁交接清单",
        "checklist": [
          "对照入住照片列出清洁与修复任务",
          "安排家政/维修并保留凭证",
          "与房东核对水电气与钥匙",
          "收集验收单与押金转账记录"
        ]
      }
    }
  ]
)
# --- 家庭数字管理（home-digital） -------------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-router-security-hardening",
      "title": "第一次加固家用路由安全配置",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "网络安全",
        "路由器",
        "家庭网络"
      ],
      "keywords": [
        "默认密码",
        "固件更新",
        "WPA3",
        "访客网络"
      ],
      "intro": "首次系统检查家用路由器的固件、密码与网络设置，减少被入侵风险。",
      "stats": {
        "duration": "准备 1 小时，执行 2 小时",
        "cost": "0–200 元（必要时更换新路由）",
        "difficulty": "中等",
        "safety": "执行前备份配置，避免停网"
      },
      "focus": {
        "scenario": "家庭路由器长期使用默认配置，缺乏安全防护",
        "tools": [
          "路由管理后台/手机 App",
          "固件下载链接",
          "密码管理器或加密记事",
          "网络扫描工具（Fing/Nmap）"
        ],
        "step_inventory": "记录当前路由型号、固件版本、SSID 与密码强度，识别连接设备数量。",
        "step_upgrade": "下载并安装最新固件，启用自动更新或定期提醒；关闭不必要的远程管理。",
        "step_secure": "设置强密码与密码管理器记录，启用 WPA3/WPA2-AES、关闭 WPS，并建立访客网络。",
        "step_share": "更新家庭成员连接信息，创建记录表格，提醒半年安全复查。",
        "dos": [
          "启用路由日志与通知，及时发现未知设备。",
          "结合家长控制或时间段限速，保护儿童上网安全。"
        ],
        "donts": [
          "不要使用弱密码或重复旧密码。",
          "不要开启不必要的 UPnP 或 DMZ 功能。"
        ],
        "pitfalls": [
          "固件更新造成配置丢失，未提前备份。",
          "访客网络未设置限速与密码，造成滥用。"
        ],
        "tips": [
          "使用 UPS 或稳压器，避免更新过程中断电。",
          "关注厂商安全公告，订阅漏洞通知。"
        ],
        "resources": [
          {
            "label": "路由器厂商支持中心",
            "note": "固件下载与安全公告"
          },
          {
            "label": "CNCERT 家庭网络安全指南",
            "note": "参考配置建议与防护清单"
          }
        ],
        "checklist_title": "路由安全加固清单",
        "checklist": [
          "备份路由配置与固件版本",
          "更新固件并启用自动升级",
          "设置强密码、禁用 WPS，开启 WPA3/WPA2",
          "建立访客网络并记录半年复查提醒"
        ]
      }
    },
    {
      "id": "first-mesh-wifi-upgrade",
      "title": "第一次升级家庭 Mesh Wi-Fi",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "家庭网络",
        "Mesh Wi-Fi",
        "弱网优化"
      ],
      "keywords": [
        "网络盲区",
        "信号测试",
        "回程链路",
        "节点部署"
      ],
      "intro": "家中出现网络盲区时，第一次规划 Mesh Wi-Fi 升级与节点布局，提升信号覆盖。",
      "stats": {
        "duration": "准备 2 天，部署 1 天",
        "cost": "1500–4000 元（节点硬件）",
        "difficulty": "中等",
        "safety": "布线时注意用电与防跌落"
      },
      "focus": {
        "scenario": "多层或大户型房屋现有路由穿墙弱、设备多",
        "tools": [
          "Wi-Fi 信号强度测试 App",
          "平面图或 CAD 草图",
          "Mesh 节点硬件与网线",
          "路由管理 App"
        ],
        "step_inventory": "测量家中关键区域的信号强度与网速，标注盲区与设备密集位置。",
        "step_upgrade": "选择支持有线回程或 Wi-Fi 6 的 Mesh 套装，规划主路由与节点摆放及供电。",
        "step_secure": "部署后统一 SSID 与密码，开启自动更新与安全加固（防火墙/访客网络）。",
        "step_share": "制作家庭网络示意图与节点维护文档，约定季度检查与固件升级。",
        "dos": [
          "优先使用有线回程提升稳定性，如条件不允许确保节点间 LOS。",
          "节点放置在开放区域，避免金属/镜面阻挡。"
        ],
        "donts": [
          "不要将节点放在地面或封闭柜中。",
          "不要混用不同品牌 Mesh，确保互通。"
        ],
        "pitfalls": [
          "节点过多造成干扰，忽视频道规划。",
          "升级后未同步智能设备，导致离线。"
        ],
        "tips": [
          "设置自动重启与健康检测，避免长时间卡顿。",
          "保留旧路由作为备份或专用 IoT 网络。"
        ],
        "resources": [
          {
            "label": "SmallNetBuilder 测评",
            "note": "比较 Mesh 路由性能与回程模式"
          },
          {
            "label": "运营商宽带自助平台",
            "note": "查看兼容性与上门布线服务"
          }
        ],
        "checklist_title": "Mesh 升级步骤",
        "checklist": [
          "绘制房屋平面与信号热力图",
          "选择支持有线回程的 Mesh 套装",
          "部署节点并统一 Wi-Fi 设置",
          "记录维护文档并安排定期检查"
        ]
      }
    },
    {
      "id": "first-family-device-policy",
      "title": "第一次制定家庭终端使用公约",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "家庭规则",
        "设备管理",
        "数字健康"
      ],
      "keywords": [
        "终端清单",
        "屏幕时间",
        "家长控制",
        "责任分工"
      ],
      "intro": "家庭设备越来越多，首次梳理终端清单并制定使用、公约与维护分工。",
      "stats": {
        "duration": "准备 2 天，会议 2 小时",
        "cost": "0–200 元（标签、收纳）",
        "difficulty": "容易",
        "safety": "注意保护隐私与设备登录信息"
      },
      "focus": {
        "scenario": "家庭成员共用多台手机、平板、电脑与主机，需要明确使用规范",
        "tools": [
          "设备清单模板",
          "屏幕时间/家长控制 App",
          "共享日历与责任表",
          "收纳盒与标签"
        ],
        "step_inventory": "列出所有终端、序列号、系统版本与负责人，标记重要账户与保修情况。",
        "step_upgrade": "更新系统与安全补丁，启用家长控制、屏幕时间与备份策略。",
        "step_secure": "制定设备借用、公用账户和数据备份规则，明确遗失应急流程。",
        "step_share": "召开家庭会议，发布“设备公约”与值班表，约定季度复查。",
        "dos": [
          "为儿童账号设置适龄内容与时段限制。",
          "提供共用充电站与收纳区，防止乱放。"
        ],
        "donts": [
          "不要共享个人密码或关闭锁屏。",
          "不要忽视老旧设备的数据清理与报废。"
        ],
        "pitfalls": [
          "只制定规则无监督执行，导致形同虚设。",
          "未记录保修与配件，维修时手忙脚乱。"
        ],
        "tips": [
          "设置“月度设备日”，集中更新、清洁与备份。",
          "使用共享待办工具追踪电池更换、配件采购。"
        ],
        "resources": [
          {
            "label": "数字健康家庭工具包",
            "note": "提供家长控制与屏幕时间建议"
          },
          {
            "label": "设备保修查询平台",
            "note": "快速获取保修与维修信息"
          }
        ],
        "checklist_title": "家庭设备公约清单",
        "checklist": [
          "完成设备清单与负责人标注",
          "更新系统补丁与安全设置",
          "制定借用、备份与遗失流程",
          "安排季度复查与资料归档"
        ]
      }
    },
    {
      "id": "first-family-photo-backup-plan",
      "title": "第一次建立家庭照片备份方案",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "数据备份",
        "家庭照片",
        "云存储"
      ],
      "keywords": [
        "3-2-1 备份",
        "NAS",
        "云相册",
        "硬盘整理"
      ],
      "intro": "整理多设备照片与视频，首次建立 3-2-1 备份策略防止珍贵记忆丢失。",
      "stats": {
        "duration": "准备 1 周，执行周末 1 天",
        "cost": "500–2500 元（硬盘、NAS 或云存储）",
        "difficulty": "中等",
        "safety": "传输过程中注意加密与隐私设置"
      },
      "focus": {
        "scenario": "家庭照片散落在手机、相机、云服务难以管理，存在丢失风险",
        "tools": [
          "云相册/云盘服务",
          "外接硬盘或 NAS",
          "重复文件清理工具",
          "命名与标签模板"
        ],
        "step_inventory": "统计所有照片存放设备与容量，清点重复与损坏文件。",
        "step_upgrade": "制定 3-2-1 备份策略（云、主硬盘、离线硬盘），配置自动同步或定期导入。",
        "step_secure": "为云服务开启双重认证，硬盘加密并记录存放位置，规划年度离线检测。",
        "step_share": "创建家庭共享相册或年份文件夹，约定每季度整理与命名规则。",
        "dos": [
          "使用统一命名格式（YYYYMMDD_事件_地点）。",
          "定期清理模糊或重复照片，释放空间。"
        ],
        "donts": [
          "不要只依赖单一云服务，防止账号问题。",
          "不要将离线备份与主硬盘放同一地点。"
        ],
        "pitfalls": [
          "未测试恢复流程，出现损坏时不会操作。",
          "遗漏视频或 Live Photo，备份不完整。"
        ],
        "tips": [
          "设定家庭“照片整理日”，边整理边回顾。",
          "使用 AI 标签或人脸识别提高检索效率。"
        ],
        "resources": [
          {
            "label": "3-2-1 备份策略指南",
            "note": "了解多副本存储原则"
          },
          {
            "label": "NAS 入门社区",
            "note": "获取设备选型与自动化脚本"
          }
        ],
        "checklist_title": "家庭照片备份清单",
        "checklist": [
          "罗列所有照片存储设备",
          "配置云同步与离线硬盘备份",
          "设置统一命名与整理规则",
          "每季度执行备份测试与整理"
        ]
      }
    },
    {
      "id": "first-smart-home-privacy-audit",
      "title": "第一次做智能家居隐私体检",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "智能家居",
        "隐私保护",
        "数据安全"
      ],
      "keywords": [
        "语音助手",
        "摄像头审计",
        "权限管理",
        "日志导出"
      ],
      "intro": "智能设备越来越多，第一次系统检查联网权限、语音记录与视频存储，保护家庭隐私。",
      "stats": {
        "duration": "准备 1 天，执行周末半天",
        "cost": "0–300 元（隐私贴片、存储扩展）",
        "difficulty": "中等",
        "safety": "注意摄像头角度与家人知情"
      },
      "focus": {
        "scenario": "家中布置多台智能摄像头、音箱与传感器，担心数据泄露",
        "tools": [
          "智能家居中枢/云平台 App",
          "路由器在线设备列表",
          "摄像头隐私遮罩或贴片",
          "日志导出/权限报表"
        ],
        "step_inventory": "列出所有智能设备、云账号与绑定家庭成员，标记摄像头位置与语音助手。",
        "step_upgrade": "更新固件与密码，开启双重认证，关闭不必要的第三方技能与远程访问。",
        "step_secure": "检查摄像头视角与隐私遮罩，配置自动关闭或非必要时断电；导出日志备份。",
        "step_share": "建立隐私政策文档，说明数据保留与删除周期，提醒家人注意语音唤醒词。",
        "dos": [
          "定期清空语音记录与截图，撤销未使用应用授权。",
          "为智能门锁与摄像头设置独立访客密码。"
        ],
        "donts": [
          "不要在卧室或卫生间安装无遮挡的摄像头。",
          "不要忽视第三方技能或云端共享权限。"
        ],
        "pitfalls": [
          "多个品牌平台分散，未集中管理账号。",
          "忽略本地存储的加密与备份。"
        ],
        "tips": [
          "使用 Home Assistant/Tuya 等集中管理，统一更新。",
          "设置季度隐私检查日，与家人确认舒适度。"
        ],
        "resources": [
          {
            "label": "智能家居隐私白皮书",
            "note": "了解语音记录与视频权限建议"
          },
          {
            "label": "智能音箱/摄像头厂商隐私中心",
            "note": "查看数据导出与删除流程"
          }
        ],
        "checklist_title": "智能家居隐私体检清单",
        "checklist": [
          "罗列设备、账号与绑定成员",
          "更新固件并启用双重认证",
          "调整摄像头视角与日志留存策略",
          "制定隐私文档并设定复查周期"
        ]
      }
    },
    {
      "id": "first-firmware-update-day",
      "title": "第一次举办家庭固件更新日",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "固件更新",
        "设备维护",
        "数字家务"
      ],
      "keywords": [
        "更新清单",
        "补丁日程",
        "自动升级",
        "设备健康"
      ],
      "intro": "把家中设备集中在一天升级固件与补丁，首次建立“数字家务日”流程。",
      "stats": {
        "duration": "准备 1 天，执行周末半天",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "更新前备份数据，避免断电"
      },
      "focus": {
        "scenario": "家庭设备（路由、NAS、打印机、摄像头）长期不更新存在漏洞风险",
        "tools": [
          "设备固件网址或 App",
          "配置备份工具",
          "检查清单模板",
          "日历提醒/自动化脚本"
        ],
        "step_inventory": "列出所有需要更新的设备与软件版本，确认管理员账号权限。",
        "step_upgrade": "按优先级（网络设备→存储→摄像头→物联网）逐个更新，记录版本号。",
        "step_secure": "验证升级后服务是否恢复，清理旧备份，确保自动更新或提醒开启。",
        "step_share": "与家人共享更新日志和下次提醒日期，培训关键步骤。",
        "dos": [
          "更新前备份配置或拍照记录设置。",
          "优先使用有线连接或 UPS 确保稳定。"
        ],
        "donts": [
          "不要同时更新所有设备，避免冲突。",
          "不要忽视失败提示，应回滚或联系厂商。"
        ],
        "pitfalls": [
          "忘记重启或验证功能，导致服务停用。",
          "未记录版本历史，下次难以追踪问题。"
        ],
        "tips": [
          "创建家庭群提醒“固件日”并分派任务。",
          "将脚本化任务写入自动化平台（Home Assistant）。"
        ],
        "resources": [
          {
            "label": "CVE 漏洞预警订阅",
            "note": "及时了解安全补丁"
          },
          {
            "label": "厂商固件更新日志",
            "note": "查看修复内容与注意事项"
          }
        ],
        "checklist_title": "家庭固件更新清单",
        "checklist": [
          "收集设备与当前固件版本",
          "备份配置并排定更新顺序",
          "逐项更新并验证功能",
          "记录日志与下次提醒日期"
        ]
      }
    },
    {
      "id": "first-parental-control-dashboard",
      "title": "第一次搭建家长控制仪表盘",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "家长控制",
        "屏幕时间",
        "内容过滤"
      ],
      "keywords": [
        "统一管理",
        "设备监控",
        "上网时间",
        "APP 白名单"
      ],
      "intro": "孩子开始独立用网，首次整合家长控制工具，统一配置内容过滤与时间限制。",
      "stats": {
        "duration": "准备 3 天，配置 2 小时",
        "cost": "0–300 元（月费/订阅）",
        "difficulty": "中等",
        "safety": "与孩子沟通目的，尊重隐私边界"
      },
      "focus": {
        "scenario": "家庭使用多种设备，需要统一管理儿童上网权限与屏幕时间",
        "tools": [
          "系统自带家长控制（iOS/Google Family Link）",
          "路由层过滤或 DNS 服务",
          "内容分级标准与学习计划",
          "仪表盘模板（Notion/表格）"
        ],
        "step_inventory": "统计孩子使用的设备、账号与常用 App，确认学校/培训平台需求。",
        "step_upgrade": "在设备、路由与 DNS 层启用家长控制，设置时间段、内容分级与应用白名单。",
        "step_secure": "配置紧急绕行规则与家长通知渠道，记录密码与安全问题。",
        "step_share": "召开家庭会议说明规则，设置仪表盘记录周屏幕时间与达成奖励。",
        "dos": [
          "与孩子共同制定规则并解释原因。",
          "使用正向奖励，如额外户外活动或家庭电影夜。"
        ],
        "donts": [
          "不要突然封禁全部娱乐内容，应渐进调整。",
          "不要忽视学校或在线课程的访问例外。"
        ],
        "pitfalls": [
          "多个系统重复设置导致冲突或断网。",
          "忘记更新内容分级，孩子成长后权限不足。"
        ],
        "tips": [
          "设置周报邮件或 Notion 数据库自动统计。",
          "引导孩子记录线下活动，平衡线上线下时间。"
        ],
        "resources": [
          {
            "label": "国家网信办未成年人网络保护指南",
            "note": "了解合规建议与分级标准"
          },
          {
            "label": "Family Link / Screen Time 教学",
            "note": "快速配置常用家长控制功能"
          }
        ],
        "checklist_title": "家长控制仪表盘清单",
        "checklist": [
          "整理儿童设备与学习需求",
          "配置设备、路由与 DNS 限制",
          "搭建屏幕时间统计仪表盘",
          "与孩子复盘并定期调整规则"
        ]
      }
    },
    {
      "id": "first-automation-scene-testing",
      "title": "第一次回归测试家庭自动化场景",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "智能家居",
        "自动化测试",
        "场景维护"
      ],
      "keywords": [
        "Home Assistant",
        "自动化脚本",
        "回归测试",
        "故障排查"
      ],
      "intro": "智能家居场景越来越复杂，首次建立回归测试清单，确保关键自动化可靠运行。",
      "stats": {
        "duration": "准备 2 天，执行半天",
        "cost": "0–200 元（备用传感器/电池）",
        "difficulty": "中等",
        "safety": "测试前告知家人，避免误触警报或门锁"
      },
      "focus": {
        "scenario": "灯光、安防、空调等自动化脚本更新后需要验证是否正常触发",
        "tools": [
          "智能家居中枢（Home Assistant、HomeKit 等）",
          "测试用例表格或自动化测试插件",
          "备用电池与传感器",
          "日志查看工具"
        ],
        "step_inventory": "列出所有关键自动化（离家模式、夜间守护、温控等）与触发条件。",
        "step_upgrade": "为每个场景编写测试用例，安排手动触发或模拟事件；根据需要创建临时通知。",
        "step_secure": "执行测试，将日志与传感器状态记录在表格中，修复失败的自动化并重跑。",
        "step_share": "更新自动化文档与 Git/备份仓库，告知家人新功能或变更点。",
        "dos": [
          "备份自动化配置，使用版本控制方便回滚。",
          "设置测试模式避免真正触发报警或门锁。"
        ],
        "donts": [
          "不要在高峰用电或家人睡觉时测试噪音设备。",
          "不要忽略依赖服务（天气 API、网络）的状态。"
        ],
        "pitfalls": [
          "多个自动化互相触发造成循环，需要加条件。",
          "传感器电量不足导致测试结果失真。"
        ],
        "tips": [
          "使用 YAML/Lovelace 注释记录测试结果与 TODO。",
          "创建季度“自动化回归日”，集中排查。"
        ],
        "resources": [
          {
            "label": "Home Assistant 测试脚本教程",
            "note": "掌握自动化测试方法"
          },
          {
            "label": "智能家居论坛案例库",
            "note": "参考他人失败与修复经验"
          }
        ],
        "checklist_title": "自动化场景测试清单",
        "checklist": [
          "列出关键自动化与触发条件",
          "编写测试用例并备份配置",
          "执行测试记录日志与异常",
          "修复后更新文档与回归计划"
        ]
      }
    },
    {
      "id": "first-guest-network-rollout",
      "title": "第一次上线家庭访客网络",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "访客网络",
        "网络安全",
        "家居接待"
      ],
      "keywords": [
        "SSID 分离",
        "带宽限速",
        "二维码分享",
        "网络隔离"
      ],
      "intro": "亲友来访频繁，首次搭建独立访客网络，保障安全的同时提升接待体验。",
      "stats": {
        "duration": "准备 1 小时，配置 1 小时",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "确保与主网络隔离，防止访问 NAS/打印机"
      },
      "focus": {
        "scenario": "需要给访客提供 Wi-Fi 访问但又担心主网络安全",
        "tools": [
          "路由器/挂墙 AP 管理后台",
          "二维码生成器",
          "带宽限速或定时功能",
          "访客使用说明卡片"
        ],
        "step_inventory": "确认路由支持访客网络或 VLAN，记录主网络配置与带宽。",
        "step_upgrade": "创建访客 SSID，启用独立密码、带宽限速和自动关闭计划。",
        "step_secure": "配置访客隔离和禁止访问内网设备，开启连接通知与日志。",
        "step_share": "打印或电子发送二维码，制作访客 welcome 卡，提醒使用条款。",
        "dos": [
          "为访客网络设置与主网不同的密码与 IP 段。",
          "开启自动定时关闭，离场后自动断开。"
        ],
        "donts": [
          "不要将 NAS、打印机等内网资源暴露给访客。",
          "不要使用与主密码相似的简单密码。"
        ],
        "pitfalls": [
          "忘记带宽限速，访客下载造成主网卡顿。",
          "访客网络长期开启导致安全隐患。"
        ],
        "tips": [
          "创建“派对模式”自动开启访客网与智能灯光。",
          "设置访客登出提醒，掌握使用情况。"
        ],
        "resources": [
          {
            "label": "路由厂商访客网络教程",
            "note": "快速配置隔离与限速"
          },
          {
            "label": "网信办家庭 Wi-Fi 安全指南",
            "note": "了解网络安全注意事项"
          }
        ],
        "checklist_title": "访客网络部署清单",
        "checklist": [
          "确认路由支持访客网络或 VLAN",
          "设置独立 SSID/密码与限速",
          "启用隔离并配置日志通知",
          "制作二维码或 Welcome 卡片"
        ]
      }
    },
    {
      "id": "first-home-data-disaster-drill",
      "title": "第一次演练家庭数据灾备恢复",
      "category": "居家与生活",
      "categoryId": "home-digital",
      "tags": [
        "数据恢复",
        "备份演练",
        "家庭 IT"
      ],
      "keywords": [
        "3-2-1",
        "恢复演练",
        "NAS 备份",
        "离线存储"
      ],
      "intro": "备份未必可靠，第一次模拟硬盘损坏或误删，验证家庭数据灾备恢复流程。",
      "stats": {
        "duration": "准备 1 天，演练半天",
        "cost": "0–500 元（备用硬盘/软件）",
        "difficulty": "中等",
        "safety": "演练前确保有完整备份，避免真实数据丢失"
      },
      "focus": {
        "scenario": "照片、财务文件误删或硬盘损坏，需要快速恢复",
        "tools": [
          "备份管理软件/云服务",
          "备用硬盘或 NAS 快照",
          "灾难恢复脚本或手册",
          "日志记录模板"
        ],
        "step_inventory": "确认 3-2-1 备份存在并可访问，记录备份位置与校验码。",
        "step_upgrade": "制定演练场景（误删、硬盘故障、勒索），复制测试数据并模拟恢复。",
        "step_secure": "执行恢复流程，验证数据完整性与权限，记录耗时与问题。",
        "step_share": "更新灾备手册与家人分工，安排下一次演练和备份健康检查。",
        "dos": [
          "准备只读测试账户，避免误改真实数据。",
          "记录演练过程中的每一步与耗时。"
        ],
        "donts": [
          "不要在没有额外备份情况下直接操作原始数据。",
          "不要忽视恢复后的权限与加密状态。"
        ],
        "pitfalls": [
          "备份可恢复但未包含最新文件。",
          "恢复后路径错乱，应用无法识别。"
        ],
        "tips": [
          "使用校验和验证文件完整性。",
          "将演练结果纳入家庭年终总结，方便持续改进。"
        ],
        "resources": [
          {
            "label": "3-2-1 备份策略案例",
            "note": "参考灾备最佳实践"
          },
          {
            "label": "备份软件官方教程",
            "note": "学习灾备演练脚本与 CLI 命令"
          }
        ],
        "checklist_title": "灾备恢复演练清单",
        "checklist": [
          "确认最新备份与校验码",
          "设计误删或硬盘故障演练场景",
          "执行恢复并校验数据完整性",
          "更新灾备文档并安排下次演练"
        ]
      }
    }
  ]
)
# --- 睡眠与作息管理（health-sleep） ----------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-sleep-journal-setup",
      "title": "第一次建立睡眠日志系统",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": ["睡眠日志", "行为调整", "自我管理"],
      "keywords": ["睡眠记录", "入睡时间", "日间嗜睡", "睡眠效率"],
      "intro": "通过两周的睡眠日志捕捉入睡时间、醒来频次与影响因素，为后续干预做准备。",
      "stats": {
        "duration": "准备 1 天，记录 14 天",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "坚持记录即可，无额外风险"
      },
      "focus": {
        "issue": "入睡耗时长、夜间醒来影响白天精力",
        "assessment": "睡眠日记、智能手环数据与咖啡因摄入记录",
        "environment": "卧室光线、噪音、温度与床品舒适度",
        "step_baseline": "下载或打印睡眠日志模板，记录睡前活动、入睡时间与夜间醒来情况。",
        "step_action": "每天早晨填写前一夜数据，标注咖啡因、运动和情绪评分。",
        "step_track": "每周统计平均入睡时长、睡眠效率与日间嗜睡等级。",
        "step_review": "14 天后与睡眠教练或自行分析趋势，制定下一步改进计划。",
        "dos": [
          "在固定时间记录，避免遗忘或回忆偏差。",
          "同时记录日间打盹与能量水平，找到关联。"
        ],
        "donts": [
          "不要在深夜补填大量数据，准确性会下降。",
          "不要忽视药物或健康状况的影响，应在备注中说明。"
        ],
        "pitfalls": [
          "只记录时间不记录感受，难以分析。",
          "未坚持满两周，趋势结论不可靠。"
        ],
        "tips": [
          "使用电子表格自动计算睡眠效率。",
          "结合可穿戴设备心率、呼吸数据提升精度。"
        ],
        "resources": [
          {
            "label": "CBT-I 官方睡眠日志模板",
            "note": "标准化记录字段"
          },
          {
            "label": "国家卫健委睡眠健康指南",
            "note": "了解推荐睡眠时长与生活习惯"
          }
        ],
        "checklist_title": "睡眠日志执行步骤",
        "checklist": [
          "准备纸质/电子日志模板",
          "每日固定时间记录核心指标",
          "每周汇总平均值与波动",
          "两周后分析趋势并制定改进计划"
        ]
      }
    },
    {
      "id": "first-cbt-i-evening-routine",
      "title": "第一次执行 CBT-I 晚间流程",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": ["CBT-I", "行为疗法", "睡眠优化"],
      "keywords": ["认知行为疗法", "睡前例行", "刺激控制", "睡眠效率"],
      "intro": "跟随认知行为疗法（CBT-I）首次制定固定睡前流程，改善入睡时间与睡眠效率。",
      "stats": {
        "duration": "准备 3 天，执行 4 周",
        "cost": "0–800 元（课程或书籍）",
        "difficulty": "中等",
        "safety": "必要时咨询专业睡眠治疗师"
      },
      "focus": {
        "issue": "长期入睡困难、睡前焦虑",
        "assessment": "CBT-I 自测问卷、睡眠效率计算",
        "environment": "卧室仅用于睡眠/亲密活动，移除屏幕与工作用品",
        "step_baseline": "确定目标就寝与起床时间，保证固定起床时间。",
        "step_action": "安排60分钟“放松过渡区”，包括热水澡、呼吸练习与笔记。",
        "step_track": "使用睡眠日志记录执行情况和入睡耗时，将床上清醒时间限制在20分钟内。",
        "step_review": "每周评估睡眠效率，逐步调整就寝时间并保留有效习惯。",
        "dos": [
          "若20分钟未入睡，起床到柔光区域进行安静活动。",
          "建立固定起床时间，周末也不要大幅睡懒觉。"
        ],
        "donts": [
          "不要在床上刷手机或处理工作事项。",
          "不要喝酒助眠，反而会降低深度睡眠。"
        ],
        "pitfalls": [
          "过度补觉或午睡，破坏刺激控制。",
          "未坚持日志记录，难以调整处方。"
        ],
        "tips": [
          "搭配放松音频或冥想 APP 增强效果。",
          "参加 CBT-I 线上课程或小组，获得督导反馈。"
        ],
        "resources": [
          {
            "label": "CBT-I 在线课程",
            "note": "提供标准化练习与反馈"
          },
          {
            "label": "睡眠医学科门诊",
            "note": "需要药物或专业评估时咨询"
          }
        ],
        "checklist_title": "CBT-I 晚间流程清单",
        "checklist": [
          "设定固定起床与就寝时间",
          "设计 60 分钟放松过渡流程",
          "执行刺激控制——无法入睡就离床",
          "每周复盘睡眠效率并微调计划"
        ]
      }
    },
    {
      "id": "first-jet-lag-recovery-plan",
      "title": "第一次制定跨时区倒时差计划",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": [
        "倒时差",
        "出行健康",
        "睡眠计划"
      ],
      "keywords": [
        "时差反应",
        "光照管理",
        "褪黑素",
        "航班准备"
      ],
      "intro": "首次长途旅行前，用光照、作息和营养策略降低时差带来的睡眠紊乱。",
      "stats": {
        "duration": "准备 5 天，调整期 3–4 天",
        "cost": "0–300 元（保健品与眼罩）",
        "difficulty": "中等",
        "safety": "必要时咨询医生使用褪黑素或睡眠药物"
      },
      "focus": {
        "issue": "跨越 5 小时以上时差导致入睡困难、日间疲惫",
        "assessment": "行程时间表、睡眠日志、既往旅行经验",
        "environment": "旅行前后调整光照、温度与噪音，准备眼罩耳塞和便携枕",
        "step_baseline": "确认目的地时区，规划到达后 72 小时的睡眠与光照窗口。",
        "step_action": "出发前 3–5 天逐步调整就寝/起床时间，每天提前或延后 30–60 分钟，控制咖啡因摄入。",
        "step_track": "旅途中运用光照策略：目标时区白天尽量接触自然光，夜晚佩戴蓝光阻隔眼镜，遵医嘱使用褪黑素。",
        "step_review": "落地后记录 3 天睡眠状况，若仍严重失眠，联系医生或重复调整计划。",
        "dos": [
          "航班上按照目的地时间安排睡眠与进食，保持水分。",
          "落地第一天安排轻量户外运动，帮助昼夜节律对齐。"
        ],
        "donts": [
          "不要在目的地夜间摄入大量咖啡因或酒精。",
          "不要白天长时间补觉，午睡控制在 20 分钟内。"
        ],
        "pitfalls": [
          "忽视返程调整导致复工困扰。",
          "未考虑儿童或老人的作息差异。"
        ],
        "tips": [
          "使用时差计算 App 制定光照计划。",
          "随身准备镁粉或舒缓茶饮辅助放松。"
        ],
        "resources": [
          {
            "label": "IATA 倒时差建议",
            "note": "获取航空医学科普与光照表"
          },
          {
            "label": "睡眠医学学会 Jet Lag 指南",
            "note": "下载倒时差计划模板"
          }
        ],
        "checklist_title": "倒时差准备清单",
        "checklist": [
          "确认出发与返程时区差",
          "制定就寝/起床调整时间表",
          "准备光照、眼罩、褪黑素方案",
          "落地后三天记录睡眠与能量水平"
        ]
      }
    },
    {
      "id": "first-shift-work-sleep-schedule",
      "title": "第一次建立轮班睡眠时间表",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": [
        "轮班工作",
        "睡眠健康",
        "作息管理"
      ],
      "keywords": [
        "夜班排班",
        "睡眠窗口",
        "光照调节",
        "午睡策略"
      ],
      "intro": "首次进入轮班工作，通过锚定睡眠、光照控制和营养策略降低昼夜节律冲突。",
      "stats": {
        "duration": "准备 3 天，执行 4 周评估",
        "cost": "0–500 元（遮光帘、白噪音机）",
        "difficulty": "较高",
        "safety": "注意疲劳驾驶与药物相互作用"
      },
      "focus": {
        "issue": "夜班或轮班导致白天难以入睡、夜间疲劳",
        "assessment": "班次时间表、睡眠日志、疲劳评分与咖啡因摄入量",
        "environment": "改善卧室遮光、降噪与温度，准备遮光眼镜与白噪音",
        "step_baseline": "绘制一周班表，标注主睡眠窗口和辅助小憩时间。",
        "step_action": "采用“锚定睡眠”策略，每天至少保持 4 小时固定主睡眠段，其余依班次调整；夜班结束前补充少量蛋白与碳水。",
        "step_track": "使用睡眠日志记录睡眠时长、疲劳程度与咖啡因摄入，评估午睡对夜班表现的影响。",
        "step_review": "4 周后与健康顾问或主管复盘睡眠效率，必要时申请固定班次或调整任务。",
        "dos": [
          "夜班结束佩戴太阳镜回家，减少晨光影响。",
          "利用 15–20 分钟“安全午睡”提升警觉，但避免晚间入睡过晚。"
        ],
        "donts": [
          "不要班前大量摄入油腻食物或酒精，避免影响消化与睡眠。",
          "不要在休息日大幅睡懒觉，保持锚定睡眠段。"
        ],
        "pitfalls": [
          "忽视社交与家庭安排，导致压力增加。",
          "更换班次时未及时调整睡眠计划。"
        ],
        "tips": [
          "与同事互相监督疲劳程度，合理分配高风险任务。",
          "关注公司健康计划，申请定期体检与心理支持。"
        ],
        "resources": [
          {
            "label": "NIOSH 轮班工作指南",
            "note": "科学管理夜班与健康"
          },
          {
            "label": "职业健康门诊",
            "note": "获取个性化睡眠与营养建议"
          }
        ],
        "checklist_title": "轮班睡眠执行清单",
        "checklist": [
          "绘制班次表与主睡眠窗口",
          "准备遮光、降噪与放松工具",
          "记录睡眠长度与疲劳评分",
          "每月复盘并调整锚定睡眠段"
        ]
      }
    },
    {
      "id": "first-sleep-apnea-screening",
      "title": "第一次完成睡眠呼吸暂停筛查",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": [
        "睡眠呼吸暂停",
        "健康筛查",
        "医疗检查"
      ],
      "keywords": [
        "鼾声评估",
        "多导睡眠",
        "居家监测",
        "CPAP"
      ],
      "intro": "出现大声打鼾、晨起乏力时，首次通过问卷和居家监测评估是否存在睡眠呼吸暂停风险。",
      "stats": {
        "duration": "准备 3 天，监测 1–2 夜",
        "cost": "200–1000 元（居家监测或医院挂号）",
        "difficulty": "中等",
        "safety": "按医嘱使用监测设备，保持卫生"
      },
      "focus": {
        "issue": "长期打鼾、晨起口干并伴随白天嗜睡",
        "assessment": "STOP-BANG 问卷、Epworth 嗜睡量表、居家呼吸监测",
        "environment": "与伴侣协作记录打鼾与呼吸暂停，保持卧室通风",
        "step_baseline": "填写风险问卷，记录打鼾频率和白天精神状态。",
        "step_action": "预约睡眠医学门诊或租借居家呼吸监测设备，熟悉佩戴位置和注意事项。",
        "step_track": "完成监测后整理报告，标注呼吸暂停指数（AHI）与最低血氧值。",
        "step_review": "携带报告就医，讨论 CPAP、牙套或体重管理方案，并安排复查时间。",
        "dos": [
          "监测当晚避免饮酒和镇静剂，保持平常作息。",
          "提前练习设备佩戴，确保监测时数据稳定。"
        ],
        "donts": [
          "不要自行诊断或购买治疗设备，需医生评估。",
          "不要忽视伴侣反馈的呼吸暂停现象。"
        ],
        "pitfalls": [
          "监测当晚睡姿异常导致假阴性。",
          "完成初诊后未坚持复查，错过治疗窗口。"
        ],
        "tips": [
          "结合体重管理、侧睡训练减少症状。",
          "加入患者互助群获取 CPAP 适应技巧。"
        ],
        "resources": [
          {
            "label": "三甲医院睡眠医学中心",
            "note": "预约多导睡眠检查"
          },
          {
            "label": "中国睡眠研究会",
            "note": "了解呼吸暂停患者支持资源"
          }
        ],
        "checklist_title": "呼吸暂停筛查步骤",
        "checklist": [
          "填写风险问卷并记录症状",
          "预约睡眠监测或使用居家设备",
          "整理监测报告并就医评估",
          "遵医嘱治疗并安排复查"
        ]
      }
    },
    {
      "id": "first-bedroom-environment-reset",
      "title": "第一次重置卧室睡眠环境",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": [
        "睡眠环境",
        "卧室整理",
        "睡眠卫生"
      ],
      "keywords": [
        "卧室改造",
        "温湿度控制",
        "光照噪音",
        "床垫枕头"
      ],
      "intro": "通过测量光照、噪音与温湿度，第一次系统改造卧室环境，提升睡眠质量。",
      "stats": {
        "duration": "准备 2 天，改造 1 天",
        "cost": "400–2000 元（遮光帘、白噪音、寝具）",
        "difficulty": "容易",
        "safety": "注意电器安全与空气流动"
      },
      "focus": {
        "issue": "睡眠浅易醒，卧室光线、温度或噪音干扰入睡",
        "assessment": "照度计/手机 App、噪音计、温湿度计与睡眠满意度评分",
        "environment": "卧室保持整洁、仅保留睡眠相关物品，优化光照与空气质量",
        "step_baseline": "记录一周卧室数据与夜间醒来次数，确定主要干扰因素。",
        "step_action": "安装遮光窗帘、白噪音设备，调整空调/加湿器，清理杂物并更新床垫枕头。",
        "step_track": "改造后继续记录一周睡眠日志，比对醒来次数与主观评分。",
        "step_review": "若仍受噪音或光线影响，考虑进一步隔音或更换卧室布局。",
        "dos": [
          "定期清洗寝具与滤网，保持空气清洁。",
          "将手机放置充电站或客厅，减轻蓝光刺激。"
        ],
        "donts": [
          "不要在卧室处理工作或用餐，保持空间与睡眠关联。",
          "不要忽视空气质量，可加入绿植或空气净化。"
        ],
        "pitfalls": [
          "只购买新家具却未改变睡前习惯。",
          "忽视室内湿度，导致干燥或潮湿问题。"
        ],
        "tips": [
          "使用香薰或白噪音营造放松氛围。",
          "尝试低蓝光灯光或智能灯光场景。"
        ],
        "resources": [
          {
            "label": "国家睡眠健康科普平台",
            "note": "了解环境对睡眠的影响"
          },
          {
            "label": "家居空气质量检测服务",
            "note": "评估 VOC 与湿度问题"
          }
        ],
        "checklist_title": "卧室环境改造清单",
        "checklist": [
          "记录光照、噪音与温湿度数据",
          "安装遮光、降噪与温控设备",
          "更新床垫枕头与寝具",
          "改造后记录睡眠变化并调整"
        ]
      }
    },
    {
      "id": "first-digital-curfew-challenge",
      "title": "第一次实施睡前数字戒断挑战",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": [
        "数字戒断",
        "睡眠卫生",
        "电子设备"
      ],
      "keywords": [
        "屏幕时间",
        "蓝光限制",
        "睡眠拖延",
        "睡前仪式"
      ],
      "intro": "为解决睡前刷手机拖延，第一次执行 21 天数字宵禁计划，建立稳定睡前仪式。",
      "stats": {
        "duration": "准备 2 天，挑战 21 天",
        "cost": "0–200 元（纸质书、物理闹钟）",
        "difficulty": "中等",
        "safety": "涉及监控 App 时注意隐私与电量消耗"
      },
      "focus": {
        "issue": "睡前长时间使用电子设备导致入睡延迟、焦虑",
        "assessment": "屏幕时间统计、睡眠日志、情绪记录",
        "environment": "设置卧室外充电站，准备阅读角、冥想音频和香薰",
        "step_baseline": "统计当前睡前 2 小时的屏幕使用时长与平均入睡时间。",
        "step_action": "设定夜间数字宵禁（如 22:00），使用屏幕时间限制 App 与家人提醒，替换为阅读或写日记。",
        "step_track": "每日记录宵禁执行成功率、入睡耗时与心情评分，并与责任伙伴分享。",
        "step_review": "21 天后比较睡眠延迟与夜间焦虑变化，决定继续保留或调整规则。",
        "dos": [
          "列出无屏幕替代活动（呼吸练习、泡脚、写 gratitude）。",
          "晚间启用‘勿扰模式’与低蓝光模式，自动屏蔽通知。"
        ],
        "donts": [
          "不要把手机放在枕边或开启震动提示。",
          "不要以“工作需要”为由长期破例，提前处理紧急事务。"
        ],
        "pitfalls": [
          "挑战设定过于严格导致放弃，可逐步提前宵禁时间。",
          "缺少责任伙伴或奖励机制，动机不足。"
        ],
        "tips": [
          "公开挑战进度至社交媒体或搭档群，获取监督。",
          "结合晚间日记或冥想，建立放松仪式。"
        ],
        "resources": [
          {
            "label": "数字健康管理 App 推荐",
            "note": "统计屏幕时间并设置宵禁"
          },
          {
            "label": "睡眠冥想播放列表",
            "note": "使用音频替代视频内容"
          }
        ],
        "checklist_title": "数字戒断挑战清单",
        "checklist": [
          "统计基线屏幕时间与入睡延迟",
          "设定宵禁时间和替代活动列表",
          "每日记录执行情况与情绪",
          "21 天后复盘成果并持续优化"
        ]
      }
    },
    {
      "id": "first-postpartum-sleep-coordination",
      "title": "第一次制定产后睡眠协作计划",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": [
        "产后恢复",
        "家庭协作",
        "婴儿照护"
      ],
      "keywords": [
        "夜间喂养",
        "搭班睡眠",
        "家庭支持",
        "睡眠银行"
      ],
      "intro": "新生儿到来后第一次与伴侣或家人设计值班表，避免产后长期睡眠剥夺。",
      "stats": {
        "duration": "准备 3 天，执行 6 周评估",
        "cost": "0–200 元（助眠耳塞、母乳冷藏袋）",
        "difficulty": "较高",
        "safety": "注意母乳喂养与用药安全，有抑郁症状及时就医"
      },
      "focus": {
        "issue": "夜间频繁喂养与照护导致父母持续睡眠不足",
        "assessment": "记录婴儿喂养时间、哭闹频次、父母睡眠日志",
        "environment": "准备安静喂奶角、柔光灯与舒适座椅，确保卧室通风",
        "step_baseline": "统计一周内婴儿的夜间喂养与醒来时间，评估父母睡眠缺口。",
        "step_action": "制定轮班表（如 3 小时一个窗口），明确主夜班与备用支援，准备奶瓶、安抚物品。",
        "step_track": "使用共享表格记录夜班执行情况、母体身体状态与情绪评分。",
        "step_review": "每周家庭会议复盘，调整喂养工具、添加亲友支援或聘请月嫂。",
        "dos": [
          "使用“睡眠银行”理念，休班一方提前补眠。",
          "安排白天短暂户外散步，维持昼夜节律。"
        ],
        "donts": [
          "不要忽视产后抑郁信号，如持续低落或无助。",
          "不要在极度疲惫时独自抱娃入睡，防止危险。"
        ],
        "pitfalls": [
          "轮班分工模糊，导致冲突或负担不均。",
          "过度依赖咖啡因影响哺乳与睡眠。"
        ],
        "tips": [
          "利用智能音箱设置喂养提醒，减少忘记。",
          "准备“夜班物资篮”放置尿布、保温杯、轻食。"
        ],
        "resources": [
          {
            "label": "产后恢复门诊",
            "note": "获取睡眠与情绪管理建议"
          },
          {
            "label": "国家卫健委产后健康指南",
            "note": "参考喂养、睡眠与心理支持规范"
          }
        ],
        "checklist_title": "产后睡眠协作清单",
        "checklist": [
          "记录婴儿夜醒与喂养频次",
          "制定轮班表与支援名单",
          "配备夜班物资与放松工具",
          "每周复盘调整并关注情绪状态"
        ]
      }
    },
    {
      "id": "first-child-sleep-routine-coaching",
      "title": "第一次打造幼儿睡眠仪式",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": [
        "幼儿睡眠",
        "家庭教育",
        "作息养成"
      ],
      "keywords": [
        "睡前仪式",
        "正向养育",
        "夜醒安抚",
        "固定作息"
      ],
      "intro": "针对 2–6 岁幼儿首次建立稳定睡前仪式，减少入睡拖延与夜醒。",
      "stats": {
        "duration": "准备 5 天，执行 4 周评估",
        "cost": "0–300 元（绘本、夜灯）",
        "difficulty": "中等",
        "safety": "保证安全陪伴，避免惩罚式训练"
      },
      "focus": {
        "issue": "幼儿拖延睡觉、夜间频繁爬起或寻找家长",
        "assessment": "记录幼儿睡前行为与夜醒次数、家长情绪反应",
        "environment": "打造安静舒适的卧室环境，准备柔光灯与陪伴玩偶",
        "step_baseline": "用一周观察表记录幼儿睡前流程、夜醒次数与安抚方式。",
        "step_action": "设计 30–40 分钟睡前仪式（洗澡、刷牙、阅读、拥抱/唱歌），逐步减少屏幕。",
        "step_track": "使用奖励贴纸或进度表记录成功天数，与孩子共同庆祝。",
        "step_review": "每周复盘困难点，邀请另一照护者或儿童睡眠教练提供建议。",
        "dos": [
          "保持温柔但坚定的边界，引导孩子留在床上。",
          "运用正向语言强化期待，如“当故事讲完我们就关灯睡觉”。"
        ],
        "donts": [
          "不要临时更改规则或随意延长故事时间。",
          "不要以恐吓或惩罚方式逼迫入睡。"
        ],
        "pitfalls": [
          "忽视白天活动，精力未释放导致晚上难安定。",
          "家长之间执行不一致，孩子容易反复测试边界。"
        ],
        "tips": [
          "选用启发式绘本讲述睡意概念，让孩子参与制定流程。",
          "准备“夜醒应对卡”，提前商定喝水、上厕所或拥抱的信号。"
        ],
        "resources": [
          {
            "label": "儿童睡眠行为指南（AAP）",
            "note": "了解科学作息与安全建议"
          },
          {
            "label": "亲子睡眠教练课程",
            "note": "获取个性化调整方案"
          }
        ],
        "checklist_title": "幼儿睡眠仪式清单",
        "checklist": [
          "记录基线睡前行为与夜醒次数",
          "设计 30–40 分钟固定睡前流程",
          "使用奖励表记录执行情况",
          "每周复盘调整，并保持照护者一致性"
        ]
      }
    },
    {
      "id": "first-menopause-sleep-adjustment",
      "title": "第一次调适围绝经期睡眠",
      "category": "健康与安全",
      "categoryId": "health-sleep",
      "tags": [
        "围绝经期",
        "女性健康",
        "睡眠障碍"
      ],
      "keywords": [
        "潮热夜汗",
        "激素变化",
        "睡眠困扰",
        "生活方式调整"
      ],
      "intro": "面对围绝经期潮热、夜醒等困扰，首次制定睡眠与生活方式调整计划。",
      "stats": {
        "duration": "准备 1 周，执行 6 周评估",
        "cost": "300–2000 元（体检、营养补充）",
        "difficulty": "中等",
        "safety": "涉及激素或药物需遵医嘱，关注慢病情况"
      },
      "focus": {
        "issue": "激素波动导致夜间潮热、难入睡、凌晨醒来",
        "assessment": "更年期问卷、睡眠日志、体重与情绪记录",
        "environment": "准备降温寝具、风扇或降温垫，保持卧室通风",
        "step_baseline": "记录 2 周潮热发生时间、睡眠质量与咖啡因/酒精摄入。",
        "step_action": "建立固定作息、睡前拉伸与呼吸练习，饮食增加蛋白质和钙镁，减少刺激物。",
        "step_track": "每周记录潮热频率、睡眠时长与情绪波动，与体重和月经周期对照。",
        "step_review": "6 周后携日志就医，讨论激素治疗、植物雌激素或 CBT-I 等方案。",
        "dos": [
          "准备降温工具（冰袋、喷雾），夜间潮热时快速降温。",
          "加入阻力训练与有氧运动，改善代谢与睡眠。"
        ],
        "donts": [
          "不要自行购买激素或保健品，需医生评估。",
          "不要忽视情绪低落、焦虑等心理信号。"
        ],
        "pitfalls": [
          "只关注夜间症状，忽略白天咖啡因或压力管理。",
          "不记录数据导致医生无法精准判断。"
        ],
        "tips": [
          "与伴侣沟通夜间换床单或降温安排，减少尴尬。",
          "加入女性更年期支持社群，获取同伴经验。"
        ],
        "resources": [
          {
            "label": "更年期健康管理门诊",
            "note": "咨询激素治疗或非药物方案"
          },
          {
            "label": "国家妇幼保健指南",
            "note": "了解围绝经期生活方式建议"
          }
        ],
        "checklist_title": "围绝经期睡眠调适清单",
        "checklist": [
          "记录潮热与睡眠日志至少 2 周",
          "建立固定作息与降温措施",
          "安排运动、营养与情绪支持",
          "就诊评估并定期更新计划"
        ]
      }
    }
  ]
)
# --- 财富传承与遗产规划（finance-estate） ---------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-will-drafting-workshop",
      "title": "第一次与家人起草遗嘱草案",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["遗嘱", "家庭沟通", "法律咨询"],
      "keywords": ["遗嘱起草", "财产分配", "见证人", "法律效力"],
      "intro": "首次安排遗嘱草案会议，梳理资产、继承人与法律要件，为公证做准备。",
      "stats": {
        "duration": "准备 1 周，会议半天",
        "cost": "500–3000 元（法律咨询与见证费用）",
        "difficulty": "中等",
        "safety": "敏感信息保密，注意家庭沟通节奏"
      },
      "focus": {
        "scope": "明确遗嘱适用范围、受益人和执行人，梳理动产、不动产与债务",
        "documents": [
          "资产清单与估值证明",
          "家庭成员身份证明与关系证明",
          "债务、保单与投资合同",
          "遗嘱草稿模板与法律条款说明"
        ],
        "partners": "律师、公证处、家族成员、财务顾问",
        "step_inventory": "整理资产、债务与特殊物品，确认可处分财产范围。",
        "step_design": "讨论继承人份额、备用方案与指定执行人，记录家庭共识。",
        "step_execute": "根据讨论内容起草遗嘱草案，安排见证人及签署流程，并规划公证时间。",
        "step_follow": "保管遗嘱副本，定期回顾资产变化，安排公证与数字备份。",
        "dos": [
          "邀请专业律师或公证员参与，确保法律效力。",
          "提前向家人解释目的，营造开放沟通氛围。"
        ],
        "donts": [
          "不要遗忘小额资产或数字资产，避免后续争议。",
          "不要在情绪激动时讨论分配，必要时暂缓会议。"
        ],
        "pitfalls": [
          "草案缺少备用受益人或特殊情况说明。",
          "未指定遗嘱执行人，导致执行困难。"
        ],
        "tips": [
          "制作资产时间线，结合家庭成长阶段定期更新。",
          "可借助在线遗产管理工具，集中存放证据与文件。"
        ],
        "resources": [
          {
            "label": "中华遗嘱库/公证处咨询",
            "note": "了解遗嘱登记、公证流程与费用"
          },
          {
            "label": "家庭资产清单模板",
            "note": "快速整理资产、债务与受益人信息"
          }
        ],
        "checklist_title": "遗嘱草案准备清单",
        "checklist": [
          "整理资产、债务与相关证明",
          "列出继承人与备用受益人",
          "确定遗嘱执行人与见证人",
          "初稿完成后预约法律审阅/公证"
        ]
      }
    },
    {
      "id": "first-family-trust-setup",
      "title": "第一次筹备家族信托计划",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["家族信托", "资产隔离", "财富传承"],
      "keywords": ["家族信托", "托管人选择", "受益人", "信托合同"],
      "intro": "计划设立家族信托时，首次梳理资产结构、受益人需求与托管机构。",
      "stats": {
        "duration": "准备 3 周，落地 1–3 个月",
        "cost": "2–10 万元（法律、评估与管理费用）",
        "difficulty": "较高",
        "safety": "注意合规与税务风险，避免违规转移资产"
      },
      "focus": {
        "scope": "明确信托目的（教育、养老、慈善）、资产类型与管理期限",
        "documents": [
          "资产估值报告与现金流",
          "潜在受益人基本信息",
          "信托计划书与风险揭示",
          "托管机构资质与费用报价"
        ],
        "partners": "信托公司、律师、税务顾问、家族成员",
        "step_inventory": "筛选可纳入信托的资产与债务，评估风险与收益。",
        "step_design": "与信托公司讨论受益人安排、分配规则、退出机制与应急条款。",
        "step_execute": "签署信托合同、完成资产过户或质押，安排信息披露与监督机制。",
        "step_follow": "定期审查信托运作，更新家族成员需求与税务政策。",
        "dos": [
          "提前沟通信托管理费、绩效费结构。",
          "设立监督人或家族委员会，保障透明度。"
        ],
        "donts": [
          "不要将流动性差且难估值的资产全部纳入信托。",
          "不要忽视受益人教育和风险说明。"
        ],
        "pitfalls": [
          "合同条款过于复杂，未设置调整机制。",
          "信托资产现金流不足，难以支付管理费用。"
        ],
        "tips": [
          "采用“先试点后扩容”的策略，逐步注入资产。",
          "在合同中设定定期报告与审计节点。"
        ],
        "resources": [
          {
            "label": "信托公司产品说明会",
            "note": "比较不同模式与费用结构"
          },
          {
            "label": "税务筹划顾问",
            "note": "评估资产转入信托的税务影响"
          }
        ],
        "checklist_title": "家族信托筹备清单",
        "checklist": [
          "明确信托目标与受益人需求",
          "整理可纳入资产与估值报告",
          "筛选信托公司、律师与税务顾问",
          "完成合同签署、资产交割与监督安排"
        ]
      }
    },
    {
      "id": "first-estate-inventory-audit",
      "title": "第一次完成遗产资产盘点审计",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["遗产盘点", "资产审计", "继承准备"],
      "keywords": ["遗产盘点", "资产审计", "债务清单", "数字资产"],
      "intro": "在遗嘱执行前首次开展家族资产盘点与审计，明确继承范围。",
      "stats": {
        "duration": "准备 2 周，盘点 1 个月内完成",
        "cost": "2000–8000 元（审计与评估费用）",
        "difficulty": "中等",
        "safety": "对敏感数据加密存储，遵守隐私与税务规定"
      },
      "focus": {
        "scope": "梳理动产、不动产、股权、保单、数字资产与债务，形成审计报告",
        "documents": [
          "银行、证券、基金流水",
          "房产证、车辆登记、保险单",
          "公司股权或合伙协议",
          "负债明细、担保协议与数字资产清单"
        ],
        "partners": "注册会计师、律师、财富管理顾问、家族成员",
        "step_inventory": "收集资产与债务文件，建立电子台账与纸质备份。",
        "step_design": "核对估值、税务状态与所有权，分类标注清晰可处分资产。",
        "step_execute": "出具盘点报告、证明文件与遗嘱附件，确认债务偿付计划。",
        "step_follow": "每年更新盘点结果，结合重大事件（购房、生意、转让）及时修订。",
        "dos": [
          "使用专业审计工具或服务，保证数据准确。",
          "核对社保、公积金、养老金等潜在受益。"
        ],
        "donts": [
          "不要忽略数字资产、订阅或云储存账户。",
          "不要遗漏担保或连带责任，避免后续纠纷。"
        ],
        "pitfalls": [
          "盘点标准不统一，继承人无法理解分类。",
          "未设更新机制，报告很快过时。"
        ],
        "tips": [
          "建立资产二维码或链接，方便家族查看。",
          "借助家族会议说明盘点结果，增加透明度。"
        ],
        "resources": [
          {
            "label": "注册会计师协会资产盘点指南",
            "note": "规范盘点流程与表格格式"
          },
          {
            "label": "数字资产管理工具",
            "note": "集中记录密码库、订阅与云服务"
          }
        ],
        "checklist_title": "遗产资产盘点清单",
        "checklist": [
          "收集所有资产与债务证明",
          "核对估值、税务与所有权状态",
          "形成盘点报告并附遗嘱草案",
          "设定年度复核与通知机制"
        ]
      }
    },
    {
      "id": "first-guardian-appointment-filing",
      "title": "第一次办理未成年监护人指定备案",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["监护人", "家庭协议", "法律备案"],
      "keywords": ["监护指定", "家庭协议", "公证备案", "应急监护"],
      "intro": "为未成年子女首次指定备用监护人，办理家庭协定与法律备案。",
      "stats": {
        "duration": "准备 1 周，办理 1 天",
        "cost": "500–2000 元（公证与律师费用）",
        "difficulty": "容易",
        "safety": "明确监护范围与应急联系，避免纠纷"
      },
      "focus": {
        "scope": "指定在父母无法履职时的临时/长期监护安排",
        "documents": [
          "父母与监护候选人的身份证明",
          "子女出生证明与户口簿",
          "监护意向书与家庭协议",
          "公证预约材料与紧急联络卡"
        ],
        "partners": "律师、公证处、监护候选人、学校或社区",
        "step_inventory": "列出潜在监护人名单，评估其居住地、健康与愿意程度。",
        "step_design": "与候选人讨论监护范围、教育理念及费用承担，形成书面意向。",
        "step_execute": "签署监护协议，在公证处备案，更新学校和社区紧急联系人。",
        "step_follow": "每两年复盘监护人情况，关键事件（搬迁、健康变化）及时更新。",
        "dos": [
          "与候选监护人坦诚沟通责任与预期支援。",
          "同时准备短期临时监护与长期监护方案。"
        ],
        "donts": [
          "不要在未征得同意情况下填写对方信息。",
          "不要忽视跨境或异地监护的法律限制。"
        ],
        "pitfalls": [
          "协议内容含糊，没有约定教育、医疗决策权限。",
          "备案后未通知学校或社区，紧急情况无法调用。"
        ],
        "tips": [
          "制作随身卡片，列出紧急联系人与监护顺序。",
          "结合遗嘱或信托设置资金保障，减轻监护人压力。"
        ],
        "resources": [
          {
            "label": "公证处监护协议范本",
            "note": "了解法律要素与办理流程"
          },
          {
            "label": "社区儿童福利部门",
            "note": "查询监护备案与应急照护政策"
          }
        ],
        "checklist_title": "监护人指定清单",
        "checklist": [
          "评估并确认监护候选人意愿",
          "准备证件、协议与公证材料",
          "完成公证备案并更新紧急联系人",
          "定期复核监护安排与法律政策"
        ]
      }
    },
    {
      "id": "first-living-will-discussion",
      "title": "第一次完成预立医疗指示讨论",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["预立医疗指示", "生前决策", "家庭沟通"],
      "keywords": ["医疗自主", "临终决定", "家属沟通", "医疗委托"],
      "intro": "与家人首次交流预立医疗指示（生前预嘱），明确医疗委托与生命支持意愿。",
      "stats": {
        "duration": "准备 1 周，讨论 2 小时",
        "cost": "0–1500 元（法律咨询/签署费用）",
        "difficulty": "中等",
        "safety": "尊重个人隐私与宗教信仰，讨论环境需舒适"
      },
      "focus": {
        "scope": "明确临终或重大医疗情境下的治疗意愿与替代决策人",
        "documents": [
          "预立医疗指示模板",
          "医疗委托代理人授权书",
          "既往病史与慢病管理资料",
          "医院/公证处备案要求"
        ],
        "partners": "家庭成员、医生、律师/公证员、信任的朋友或监护人",
        "step_inventory": "了解医疗预嘱法律要求，准备个人病史与医疗偏好。",
        "step_design": "与家人沟通生命支持（插管、复苏、人工营养）意愿，选择代理决策人。",
        "step_execute": "填写并签署预立医疗指示，可选择见证、公证或医院备案。",
        "step_follow": "每两年或健康状况变化时更新文件，告知家人和主治医生。",
        "dos": [
          "提前与医生或专业人士讨论医疗选项及后果。",
          "提供书面和电子版本，存放于易获取位置。"
        ],
        "donts": [
          "不要忽视代理人感受和能力，需征得同意。",
          "不要仅口头约定，缺乏法律效力。"
        ],
        "pitfalls": [
          "文件语言模糊，在实际场景难以执行。",
          "未及时更新，导致代理人与本人意愿不一致。"
        ],
        "tips": [
          "结合遗嘱、保险等文件，形成完整生命规划。",
          "可录制视频阐述意愿，帮助家人理解。"
        ],
        "resources": [
          {
            "label": "各地预立医疗照护指示平台",
            "note": "在线填报与备案指南"
          },
          {
            "label": "医疗机构伦理委员会",
            "note": "获取专业咨询与示范案例"
          }
        ],
        "checklist_title": "预立医疗指示步骤",
        "checklist": [
          "了解法律要求与医疗选项",
          "与家人/医生讨论个人意愿",
          "指定代理人并签署文件",
          "定期更新并通知家人及主治医生"
        ]
      }
    },
    {
      "id": "first-estate-tax-consultation",
      "title": "第一次与税务顾问讨论遗产税筹划",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["税务筹划", "遗产税", "财务规划"],
      "keywords": ["遗产税筹划", "赠与税", "纳税申报", "跨境资产"],
      "intro": "首次约见税务顾问，评估遗产与赠与税影响并制定合法筹划方案。",
      "stats": {
        "duration": "准备 1 周，咨询 2 小时",
        "cost": "1000–5000 元（专业顾问费用）",
        "difficulty": "中等",
        "safety": "遵守税法，避免违规避税"
      },
      "focus": {
        "scope": "分析跨地区资产的税务义务与合规策略",
        "documents": [
          "资产估值报告与现金流",
          "近年纳税记录",
          "赠与、保险与信托文件",
          "跨境资产证明与账号信息"
        ],
        "partners": "税务顾问、会计师、律师、家族成员",
        "step_inventory": "准备资产负债摘要与历史赠与记录，列出关切问题。",
        "step_design": "与顾问讨论合理的赠与节奏、保险/信托工具与跨境申报要求。",
        "step_execute": "形成筹划备忘录，必要时调整资产结构或设立专项账户。",
        "step_follow": "每年与顾问复盘政策变化，落实申报和缴税计划。",
        "dos": [
          "提前了解居住地与资产所在地税率。",
          "保留咨询纪要与预算，以便执行阶段参考。"
        ],
        "donts": [
          "不要隐瞒资产或收入来源，影响方案准确性。",
          "不要执行未经验证的“灰色操作”。"
        ],
        "pitfalls": [
          "忽视配偶与子女的税务身份差异。",
          "未预留现金流支付税费，导致资产被迫出售。"
        ],
        "tips": [
          "使用可视化图表展示税率与预计支出。",
          "结合保险或捐赠等工具，达成家庭与公益目标。"
        ],
        "resources": [
          {
            "label": "税务机关遗产与赠与税指南",
            "note": "了解申报时限与表格要求"
          },
          {
            "label": "注册税务师协会",
            "note": "查询合规顾问与行业实践"
          }
        ],
        "checklist_title": "遗产税筹划准备",
        "checklist": [
          "汇总资产、赠与与纳税记录",
          "列出关注问题与目标",
          "咨询后形成筹划备忘录",
          "设定年度复盘与执行提醒"
        ]
      }
    },
    {
      "id": "first-joint-property-transfer",
      "title": "第一次办理夫妻共同财产过户",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["房产过户", "财产约定", "法律手续"],
      "keywords": ["夫妻财产协议", "房产更名", "公证过户", "婚前婚后财产"],
      "intro": "为遗产和风险隔离首次办理夫妻共同财产过户或份额调整。",
      "stats": {
        "duration": "准备 1 周，办理 1–2 天",
        "cost": "1000–5000 元（税费、公证、评估）",
        "difficulty": "中等",
        "safety": "遵循地方政策，注意税费与贷款变更"
      },
      "focus": {
        "scope": "明确过户目的（保障、离婚、继承规划），办理房产或股权等财产份额调整",
        "documents": [
          "不动产证/股权证明",
          "婚姻关系证明与身份证",
          "贷款合同与银行同意函",
          "夫妻财产协议、公证预约材料"
        ],
        "partners": "房管局、公证处、银行、律师、会计师",
        "step_inventory": "确认资产现状、贷款情况与抵押限制，评估税费。",
        "step_design": "签署夫妻财产协议或补充协议，明确过户后的权利责任。",
        "step_execute": "办理公证、评估与房管局过户手续，及时更新银行贷款与保险受益人。",
        "step_follow": "更新家庭资产台账、遗嘱/信托文件，并通知相关单位（居委会、物业）。",
        "dos": [
          "提前咨询税费优惠政策，准备现金。",
          "保留双方签字的书面协议，避免日后争议。"
        ],
        "donts": [
          "不要忽视贷款银行的同意文件，否则无法过户。",
          "不要忽略财产协议的法律效力，需公证或律师见证。"
        ],
        "pitfalls": [
          "忽视资产评估价与实际成交价差额，导致补税。",
          "过户后未更新保险、受益人等关联文件。"
        ],
        "tips": [
          "结合遗嘱与信托规划，避免重复办理。",
          "使用共享电子文档记录流程、费用与联系人。"
        ],
        "resources": [
          {
            "label": "房管局办事指南",
            "note": "了解过户所需材料、时限与税费"
          },
          {
            "label": "专业律师事务所",
            "note": "起草夫妻财产协议与风险提示"
          }
        ],
        "checklist_title": "共同财产过户步骤",
        "checklist": [
          "核查资产、贷款与抵押状态",
          "签署财产协议并准备公证材料",
          "办理评估、公证与房管过户",
          "更新银行、保险与资产台账"
        ]
      }
    },
    {
      "id": "first-digital-asset-estate-plan",
      "title": "第一次制定数字资产遗产计划",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["数字资产", "密码管理", "遗产规划"],
      "keywords": ["数字资产", "云盘", "加密货币", "账号交接"],
      "intro": "首次整理社交账号、云存储与加密资产的继承方案，确保安全交接。",
      "stats": {
        "duration": "准备 1 周，维护长期进行",
        "cost": "0–1000 元（密码管理工具）",
        "difficulty": "容易",
        "safety": "使用加密手段，限定授权范围"
      },
      "focus": {
        "scope": "总结数字资产种类（网银、社交、订阅、加密货币）及交接方式",
        "documents": [
          "账号清单与安全级别",
          "密码管理器或密封信封",
          "冷钱包或备份助记词",
          "授权说明与执行人指南"
        ],
        "partners": "家族成员、遗嘱执行人、律师、IT 顾问",
        "step_inventory": "列出所有数字资产和账号，标注重要程度与访问方式。",
        "step_design": "设置密码管理器、紧急访问功能或密封信封，指定执行人。",
        "step_execute": "更新遗嘱/信托条款，说明数字资产如何交接与销毁。",
        "step_follow": "定期更新账号、双重认证信息，测试紧急访问流程。",
        "dos": [
          "使用可信的密码管理工具并启用紧急访问。",
          "将助记词、私钥存放在安全位置并设置提醒。"
        ],
        "donts": [
          "不要通过电子邮件明文发送密码或密钥。",
          "不要忽视订阅、网盘等‘小’资产。"
        ],
        "pitfalls": [
          "忽略双因素认证设备或手机更换，导致继承人无法登录。",
          "密封信封未及时更新，密码失效。"
        ],
        "tips": [
          "为执行人录制操作指引或写明客服流程。",
          "设置触发条件（如失联天数）自动共享紧急访问。"
        ],
        "resources": [
          {
            "label": "密码管理器紧急访问指南",
            "note": "学习授权与撤销机制"
          },
          {
            "label": "加密资产托管服务",
            "note": "评估为家人预留托管渠道"
          }
        ],
        "checklist_title": "数字资产交接清单",
        "checklist": [
          "列出所有数字账号与资产",
          "配置密码管理/紧急访问方式",
          "在遗嘱/信托中写明交接流程",
          "定期验证和更新账号信息"
        ]
      }
    },
    {
      "id": "first-life-insurance-beneficiary-review",
      "title": "第一次复核寿险受益人配置",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["寿险", "受益人", "家庭保障"],
      "keywords": ["寿险受益人", "保单管理", "受益顺序", "家庭变动"],
      "intro": "家庭结构变化后首次全面复核寿险保单受益人，避免理赔纠纷。",
      "stats": {
        "duration": "准备 3 天，办理 1–2 天",
        "cost": "0 元（涉及加保或变更另计）",
        "difficulty": "容易",
        "safety": "更改受益人需本人签署，注意保单隐私"
      },
      "focus": {
        "scope": "盘点所有寿险、意外险保单的受益人顺序与份额",
        "documents": [
          "保单合同与电子副本",
          "已指定受益人名单",
          "家庭成员身份证明",
          "保险公司受益人变更申请表"
        ],
        "partners": "保险公司、保险代理人、家族成员、律师（如需）",
        "step_inventory": "整理所有保单，确认受益类型（法定、指定）和份额。",
        "step_design": "结合婚姻、子女、父母赡养情况调整受益顺序与比例。",
        "step_execute": "向保险公司提交变更申请，留存确认函并更新遗嘱/信托。",
        "step_follow": "每年或家庭事件（结婚、离婚、出生）后复核，保持一致。",
        "dos": [
          "与配偶和成年子女沟通意图，增加透明度。",
          "为备用受益人设定合理份额，防止全部失效。"
        ],
        "donts": [
          "不要忽视合同附加条款（受益人不可撤销等限制）。",
          "不要忘记更新意外险、团险等附属保单。"
        ],
        "pitfalls": [
          "离婚或再婚后未更新，导致理赔纠纷。",
          "受益人已故却没有备用，理赔需走法定继承流程。"
        ],
        "tips": [
          "使用保单管理表格记录变更时间与联系人。",
          "结合遗嘱、信托确保受益安排一致。"
        ],
        "resources": [
          {
            "label": "保险公司受益人变更指南",
            "note": "了解所需材料与审批时间"
          },
          {
            "label": "保险代理人咨询",
            "note": "评估保障缺口与追加保额方案"
          }
        ],
        "checklist_title": "寿险受益人复核清单",
        "checklist": [
          "汇总所有寿险、意外险保单",
          "核对受益人顺序、份额与备用",
          "向保险公司提交变更并留存确认",
          "每年及重大事件后定期复核"
        ]
      }
    },
    {
      "id": "first-executor-readiness-briefing",
      "title": "第一次与遗嘱执行人做准备会",
      "category": "财务与公共服务",
      "categoryId": "finance-estate",
      "tags": ["遗嘱执行", "资料交接", "角色培训"],
      "keywords": ["遗嘱执行人", "角色说明", "文件交接", "紧急联系"],
      "intro": "首次邀请遗嘱执行人开会，讲解职责、文件存放与紧急流程。",
      "stats": {
        "duration": "准备 3 天，会议 2 小时",
        "cost": "0–500 元（资料打印与小礼）",
        "difficulty": "容易",
        "safety": "会后需回收或加密敏感资料"
      },
      "focus": {
        "scope": "介绍遗嘱执行人的权限、任务清单与协作对象",
        "documents": [
          "遗嘱副本与资产清单",
          "重要联系人与顾问名单",
          "执行时间线与费用报销说明",
          "紧急情境应对指南"
        ],
        "partners": "遗嘱执行人（亲友/专业人士）、律师、公证处、家族成员",
        "step_inventory": "整理所有需要执行的信息与文件，准备演示材料。",
        "step_design": "会中梳理执行流程（通知、清点、支付、分配），说明与家族沟通方式。",
        "step_execute": "交付资料存储方式（保险柜、密码管理器），约定定期沟通与更新机制。",
        "step_follow": "每年发出状态更新邮件，如执行人无法胜任需指定备用执行人。",
        "dos": [
          "提供书面角色说明，含法律责任与报销流程。",
          "设定密码或信封交接协议，避免滥用。"
        ],
        "donts": [
          "不要在多人场合公开敏感分配细节。",
          "不要忽视执行人健康或居住地变化，需定期确认。"
        ],
        "pitfalls": [
          "执行人不了解资金存放位置，执行效率低。",
          "缺乏他人支持，单人执行压力过大。"
        ],
        "tips": [
          "准备常见问答与流程图，帮助执行人快速上手。",
          "邀请备选执行人旁听，避免临时找人。"
        ],
        "resources": [
          {
            "label": "遗嘱执行人职责手册",
            "note": "明确法律责任与操作节点"
          },
          {
            "label": "家庭资产信息包",
            "note": "集中保存账户、顾问、文件位置"
          }
        ],
        "checklist_title": "执行人准备会要点",
        "checklist": [
          "整理遗嘱、资产与联系人信息",
          "安排会议讲解执行流程",
          "交付文件存放与安全措施",
          "设置定期沟通与备用执行人机制"
        ]
      }
    }
  ]
)
# --- 避难与临时安置类（emergency-shelter） ---------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-temporary-shelter-opening",
      "title": "第一次启用临时避难所",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["临时避难", "灾害应对", "后勤保障"],
      "keywords": ["避难所开启", "登记流程", "物资发放", "秩序维护"],
      "intro": "面对突发灾害，首次按照预案开放临时避难所并保障安置秩序。",
      "stats": {
        "duration": "准备 1 天，避难所运行 3–7 天",
        "cost": "1–5 万元（床位、餐饮与安全）",
        "difficulty": "较高",
        "safety": "必须符合消防、卫生与防疫标准"
      },
      "focus": {
        "scenario": "台风或洪水导致居民需紧急转移至体育馆或学校避难",
        "supplies": [
          "折叠床、毛毯与洗漱包",
          "饮用水、热食供应与特殊人群餐食",
          "登记表、腕带与信息公告栏",
          "安全巡逻、消防器材与医务点"
        ],
        "partners": "应急管理局、民政、公安、卫健委、志愿者与物业",
        "step_activate": "完成场地消杀与设施检查，设置出入口动线并安排志愿者岗位。",
        "step_register": "居民抵达后完成身份登记、腕带发放、分区引导，并告知避难规则。",
        "step_operate": "提供餐饮、医疗、心理支持及夜间巡逻，定时公布天气和返家信息。",
        "step_close": "灾害解除后，协助居民撤离、清点物资并对场地进行终末清洁。",
        "dos": [
          "设置老人、儿童及残障人士优先区域与专人照护。",
          "建立居民意见箱和热线，及时处理纠纷。"
        ],
        "donts": [
          "不要将易燃物或大功率电器带入避难区。",
          "不要忽视避难者与宠物安置需求，应提前说明政策。"
        ],
        "pitfalls": [
          "登记信息与实际人数不符，影响物资分配。",
          "垃圾和污水处理不及时，引发卫生隐患。"
        ],
        "tips": [
          "使用二维码登记与广播系统，快速传递信息。",
          "与本地 NGO 合作提供心理疏导与儿童活动。"
        ],
        "resources": [
          {
            "label": "国家避难场所管理指南",
            "note": "对照开放条件、人员配置与安全标准"
          },
          {
            "label": "属地民政物资储备中心",
            "note": "领取床位、毛毯与应急食品"
          }
        ],
        "checklist_title": "避难所启用清单",
        "checklist": [
          "完成场地安全检查与消杀",
          "设置登记、生活与医疗分区",
          "准备餐饮、物资及信息公告栏",
          "安排夜间值班与撤离流程"
        ]
      }
    },
    {
      "id": "first-community-evacuation-drill",
      "title": "第一次开展社区疏散演练",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["疏散演练", "社区治理", "灾害预防"],
      "keywords": ["社区疏散", "路线规划", "居民动员", "集合点管理"],
      "intro": "在汛期或地震高发季，首次组织居民疏散演练，熟悉逃生路线与集合点。",
      "stats": {
        "duration": "准备 5 天，演练半天",
        "cost": "0–3000 元（宣传与后勤）",
        "difficulty": "中等",
        "safety": "演练期间注意交通管制与医疗待命"
      },
      "focus": {
        "scenario": "灾害预警发出后，社区需在短时间内组织居民转移至避难所",
        "supplies": [
          "疏散路线图与指示牌",
          "对讲机与扩音器",
          "居民签到与家庭联系卡",
          "应急背包示范与宣传资料"
        ],
        "partners": "社区居委会、物业、派出所、消防、志愿者与学校",
        "step_activate": "制定演练脚本、分组与集合点，提前一周发放通知并举行动员会。",
        "step_register": "演练当天按楼栋集合，清点人数并引导沿指定路线撤离到集合点。",
        "step_operate": "模拟签到、医疗救护与困难人群协助，演示如何前往避难所。",
        "step_close": "演练结束后开展讲评，收集团队反馈并修订疏散路线图。",
        "dos": [
          "安排应急救护和交通疏导，确保安全。",
          "将真实案例嵌入讲解，提高居民参与感。"
        ],
        "donts": [
          "不要临时变更路线导致迷路。",
          "不要忽视行动不便人士，需要专人陪同。"
        ],
        "pitfalls": [
          "演练时间与居民上班冲突，参与率低。",
          "签到表未到户，事后无法评估覆盖率。"
        ],
        "tips": [
          "结合社区积分或奖励，鼓励居民参与。",
          "制作视频回顾，方便未到场居民学习。"
        ],
        "resources": [
          {
            "label": "应急管理部疏散演练指南",
            "note": "了解演练脚本、组织与安全要点"
          },
          {
            "label": "社区三色图与应急广播系统",
            "note": "用于宣传路线与集合点"
          }
        ],
        "checklist_title": "社区疏散演练任务",
        "checklist": [
          "发布演练通知与路线图",
          "安排志愿者、医护与交通协助",
          "现场签到并演示避难流程",
          "演练后复盘并更新家庭应急卡"
        ]
      }
    },
    {
      "id": "first-shelter-supply-inventory",
      "title": "第一次盘点避难所物资储备",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["物资管理", "库存盘点", "后勤保障"],
      "keywords": ["避难物资", "库存盘点", "保质期管理", "补充计划"],
      "intro": "在汛前首次对避难所物资进行全面盘点，确认数量、保质期与缺口。",
      "stats": {
        "duration": "准备 2 天，盘点 1 天",
        "cost": "0–1000 元（标签与维护）",
        "difficulty": "容易",
        "safety": "搬运重物时注意劳保与堆码安全"
      },
      "focus": {
        "scenario": "在灾害季前盘点避难所储备物资，制定补充和更新计划",
        "supplies": [
          "物资清单模板与条码扫码器",
          "保质期记录表与温湿度记录仪",
          "损耗物资处理与捐赠流程",
          "补货申请表与预算汇总"
        ],
        "partners": "民政后勤、仓储管理、志愿者、财务与供应商",
        "step_activate": "组建盘点小组，划分区域并准备扫码、拍照等记录工具。",
        "step_register": "逐项核对数量、状态与保质期，对损耗物资进行分类处理。",
        "step_operate": "更新电子台账，标注警戒库存和补充时限，完成补货申请。",
        "step_close": "向主管部门报告盘点结果，安排物资轮换和后续抽检计划。",
        "dos": [
          "采用条码或 RFID 提高准确度和效率。",
          "对即将过期的食品、药品安排优先使用或捐赠。"
        ],
        "donts": [
          "不要忽视防潮、防鼠措施，盘点后需恢复整洁。",
          "不要仅记录数量，应更新保质期和状态。"
        ],
        "pitfalls": [
          "台账与实物不一致，缺乏历史记录可追溯。",
          "补货申请未同步预算，导致缺口无法及时弥补。"
        ],
        "tips": [
          "建立物资轮换制度，将储备与平时福利结合避免过期。",
          "引入数字化仓储系统，与应急平台联动。"
        ],
        "resources": [
          {
            "label": "民政应急物资管理规范",
            "note": "参考台账格式与保质期要求"
          },
          {
            "label": "政府采购/供应商联系表",
            "note": "快速完成补货与维修" 
          }
        ],
        "checklist_title": "避难物资盘点清单",
        "checklist": [
          "准备盘点工具与分工表",
          "核对数量、保质期与完好状态",
          "更新台账并提交补货申请",
          "恢复仓储环境并安排抽查"
        ]
      }
    },
    {
      "id": "first-shelter-volunteer-training",
      "title": "第一次培训避难所志愿者队伍",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["志愿者培训", "避难所运营", "服务技能"],
      "keywords": ["志愿者管理", "服务流程", "心理支持", "安全演练"],
      "intro": "在汛期前第一次为避难所志愿者开展集中培训，明确职责与服务流程。",
      "stats": {
        "duration": "准备 3 天，培训 1 天",
        "cost": "0–2000 元（教材与餐饮）",
        "difficulty": "容易",
        "safety": "培训场地需符合消防与防疫要求"
      },
      "focus": {
        "scenario": "建立常备志愿者团队，掌握登记、发放、心理安抚等技能",
        "supplies": [
          "培训教材与场景剧本",
          "志愿者手册与值班表",
          "模拟物资、腕带与登记设备",
          "考核表与证书"
        ],
        "partners": "民政、志愿者协会、心理咨询师、红十字会",
        "step_activate": "招募志愿者并分组，准备培训日程与讲师，发放预习材料。",
        "step_register": "开展理论课程（避难所流程、规则、保密要求）并进行应对场景演练。",
        "step_operate": "模拟登记、物资发放、冲突调解与特殊人群照护，进行实操考核。",
        "step_close": "收集反馈，完善值班排班和联系群，建立后续复训计划。",
        "dos": [
          "邀请心理专家讲解情绪识别与转介。",
          "准备真实案例让志愿者分角色演练。"
        ],
        "donts": [
          "不要忽视个人防护、院感知识培训。",
          "不要只授课缺少实操，难以真正上手。"
        ],
        "pitfalls": [
          "培训资料发放不及时，志愿者缺乏预习。",
          "缺少考核与持证要求，导致出勤不稳定。"
        ],
        "tips": [
          "建立网上学习资源，便于后续复训。",
          "设置激励机制，如积分、表彰或志愿服务时长认证。"
        ],
        "resources": [
          {
            "label": "红十字会避难所志愿服务手册",
            "note": "了解标准服务流程与注意事项"
          },
          {
            "label": "心理急救培训课程",
            "note": "提升危机沟通与情绪安抚能力"
          }
        ],
        "checklist_title": "志愿者培训清单",
        "checklist": [
          "确定培训目标、课程与讲师",
          "准备教材、模拟道具与考核表",
          "进行实操演练与情景模拟",
          "建立值班排班与复训计划"
        ]
      }
    },
    {
      "id": "first-pet-friendly-shelter-plan",
      "title": "第一次制定宠物友好避难方案",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["宠物安置", "避难管理", "人宠共处"],
      "keywords": ["宠物避难", "分区管理", "疫苗证明", "志愿照护"],
      "intro": "为携宠家庭首次制定避难所安置方案，兼顾安全与卫生需求。",
      "stats": {
        "duration": "准备 4 天，执行期间与避难所同步",
        "cost": "1000–4000 元（笼具与消毒用品）",
        "difficulty": "中等",
        "safety": "确保宠物分区管理，避免噪音和过敏影响"
      },
      "focus": {
        "scenario": "灾害避难中有大量携宠家庭，需要提供统一管理方案",
        "supplies": [
          "宠物笼、牵引绳与垫料",
          "宠物食品、饮水与清洁工具",
          "疫苗/免疫证明核验表",
          "志愿者值班记录与紧急兽医联络单"
        ],
        "partners": "民政、动物保护组织、志愿者团队、兽医站",
        "step_activate": "划定宠物安置区并设置隔音、通风和防逃脱措施，准备登记流程。",
        "step_register": "检查宠物免疫证明、登记联系人与健康状况，发放识别标签。",
        "step_operate": "安排定时喂养、卫生清理与隔离区，对于攻击性或特殊宠物制定专门措施。",
        "step_close": "撤离前核对宠物清单，清洁消毒安置区并记录搬迁情况。",
        "dos": [
          "为无证宠物提供临时隔离与免疫检查通道。",
          "准备宠物心理安抚和活动区域，减少噪音。"
        ],
        "donts": [
          "不要让宠物进入主避难区生活区，避免卫生和过敏问题。",
          "不要忽视饲主与工作人员的防护，包括手部卫生与防咬器具。"
        ],
        "pitfalls": [
          "未提前说明携宠流程，导致现场争执。",
          "宠物排泄物处理不及时，影响卫生。"
        ],
        "tips": [
          "提供宠物寄养合作点名单，满足不愿携宠入住的居民需求。",
          "建立宠物物资互助群，鼓励志愿者支援。"
        ],
        "resources": [
          {
            "label": "动物保护组织避难指南",
            "note": "了解宠物安置标准与疫苗要求"
          },
          {
            "label": "当地兽医协会值班表",
            "note": "需要紧急救助时快速联系" 
          }
        ],
        "checklist_title": "宠物友好避难准备",
        "checklist": [
          "划定宠物专属区并准备笼具",
          "设计登记表与识别标签",
          "安排志愿者喂养与清洁计划",
          "与兽医及寄养渠道建立联络"
        ]
      }
    },
    {
      "id": "first-accessible-shelter-upgrade",
      "title": "第一次完善避难所无障碍设施",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["无障碍", "避难所改造", "特殊人群"],
      "keywords": ["无障碍改造", "轮椅通道", "信息无障碍", "照护服务"],
      "intro": "在汛期前首次对避难所进行无障碍改造，确保残障人士安全入住。",
      "stats": {
        "duration": "准备 7 天，施工 2 天",
        "cost": "5000–15000 元（坡道、扶手与标识）",
        "difficulty": "中等",
        "safety": "改造期间注意施工隔离和消防通道畅通"
      },
      "focus": {
        "scenario": "避难场所原设施不适合轮椅或视障人士，需要快速提升无障碍水平",
        "supplies": [
          "移动坡道、扶手与防滑垫",
          "轮椅和助行器备用",
          "盲文与大字标识、语音播报设备",
          "志愿者轮班表与照护培训材料"
        ],
        "partners": "残联、城建、物业、志愿者、无障碍设计专家",
        "step_activate": "现场勘查现有设施，与残障人士代表沟通需求并出改造计划。",
        "step_register": "施工安装坡道、扶手与照明，设置无障碍卫生间、洗浴区和安全通道。",
        "step_operate": "安排志愿者提供引导、手语翻译和夜间陪护，定期巡查设施状态。",
        "step_close": "建立设备维护台账，规划长期升级与反馈渠道。",
        "dos": [
          "与残障人士或照护者实地测试，确保设施可用。",
          "设置信息无障碍服务，如大字公告和语音提醒。"
        ],
        "donts": [
          "不要使用临时坡道但未固定，存在倾倒风险。",
          "不要忽视无障碍卫生间的洗护需求。"
        ],
        "pitfalls": [
          "仅改造入口，室内通道仍有台阶或障碍。",
          "缺少志愿者轮班，无法提供持续帮助。"
        ],
        "tips": [
          "制作无障碍设施地图，张贴在公告栏和二维码中。",
          "引入智能手环或定位服务，确保照护人员可快速寻人。"
        ],
        "resources": [
          {
            "label": "残联无障碍改造指南",
            "note": "参考设施标准与补贴政策"
          },
          {
            "label": "无障碍设计专家或社会组织",
            "note": "获取专业评估与志愿者资源"
          }
        ],
        "checklist_title": "避难所无障碍改造清单",
        "checklist": [
          "勘查动线与重点设施，确定改造方案",
          "安装坡道、扶手、防滑垫与无障碍卫生间",
          "设置信息无障碍标识与语音提示",
          "安排志愿者照护与设施维护计划"
        ]
      }
    },
    {
      "id": "first-shelter-intake-protocol",
      "title": "第一次编制避难所入住分级流程",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["入住流程", "信息管理", "分级服务"],
      "keywords": ["避难所登记", "风险评估", "分区管理", "信息化"],
      "intro": "首次建立避难所入住分级流程，明确登记、分区与特殊人群服务。",
      "stats": {
        "duration": "准备 3 天，运行与避难所同步",
        "cost": "0–1500 元（打印、设备与培训）",
        "difficulty": "容易",
        "safety": "注意保护个人信息，遵循隐私法规"
      },
      "focus": {
        "scenario": "避难所启用后大量居民涌入，需要有序登记并分配区域",
        "supplies": [
          "数字化登记系统或纸质表格",
          "腕带/编号标签与家庭信息卡",
          "分区平面图与引导标识",
          "特殊人群服务记录（孕妇、慢病、残障）"
        ],
        "partners": "民政信息中心、社区、志愿者、公安与医护",
        "step_activate": "设计登记台流程、分级标准（普通/重点/医疗区），培训工作人员。",
        "step_register": "现场采集身份信息、健康状况与特殊需求，分配床位并发放腕带。",
        "step_operate": "建立信息系统与纸质备份同步，定时更新入住与离站情况，确保数据准确。",
        "step_close": "整理登记数据、保护隐私并迁移至档案系统，为保险或救助提供凭证。",
        "dos": [
          "设置家庭聚合流程，保证亲友能迅速找到彼此。",
          "对重点人群（孕妇、慢病）设立跟踪表，由医护每日巡查。"
        ],
        "donts": [
          "不要收集超出必要的信息，符合最小化原则。",
          "不要只用单一系统，需准备纸质备份防故障。"
        ],
        "pitfalls": [
          "入住与离站未同步登记，导致名单混乱。",
          "未设置隐私隔断，现场问询引发尴尬。"
        ],
        "tips": [
          "使用二维码腕带快速核验身份和房间。",
          "设立信息咨询台，减少重复问询。"
        ],
        "resources": [
          {
            "label": "避难所信息化管理系统",
            "note": "提供登记模板与数据报送接口"
          },
          {
            "label": "个人信息保护合规指南",
            "note": "确保登记过程符合法规要求"
          }
        ],
        "checklist_title": "避难所入住流程清单",
        "checklist": [
          "设计分级标准和登记表格",
          "准备腕带、信息卡与引导标识",
          "培训工作人员完成登记与分区",
          "建立离站登记与档案归档机制"
        ]
      }
    },
    {
      "id": "first-shelter-night-shift-rotation",
      "title": "第一次建立避难所夜班值守制度",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["夜间值守", "安全巡查", "避难管理"],
      "keywords": ["夜班轮值", "巡逻计划", "突发事件", "志愿者协调"],
      "intro": "避难所长时间运行时，首次设立夜班轮值与巡逻机制，保障安宁。",
      "stats": {
        "duration": "准备 2 天，执行与避难所运行同步",
        "cost": "0–2000 元（夜班补贴与设备）",
        "difficulty": "容易",
        "safety": "夜间巡逻需两人一组，携带通讯设备"
      },
      "focus": {
        "scenario": "避难所夜间需要维持秩序、防火、防盗与紧急响应",
        "supplies": [
          "对讲机、手电与巡更打卡器",
          "夜班值守表与交接日志",
          "紧急联系人列表与应急包",
          "安静提示牌与灯光控制方案"
        ],
        "partners": "民政、公安、志愿者队伍、医疗与后勤团队",
        "step_activate": "制定夜班规则、巡逻路线和交接流程，分配工作人员与志愿者。",
        "step_register": "夜班开始前完成交接，检查消防通道、电源与安全设备。",
        "step_operate": "按路线巡查，处理突发状况、协助需要帮助的居民并记录事件。",
        "step_close": "夜班结束后汇报情况，更新交接日志并调整次日计划。",
        "dos": [
          "设置夜间安静时段，提醒居民减少噪音。",
          "夜班人员需掌握基本急救和心理安抚技巧。"
        ],
        "donts": [
          "不要单独巡逻或离岗，应两人同行。",
          "不要忽视电源、厨房等重点区域的检查。"
        ],
        "pitfalls": [
          "交接记录不完整，导致信息断档。",
          "夜班志愿者疲劳，没有休息安排。"
        ],
        "tips": [
          "采用电子巡更系统，提高可追溯性。",
          "为夜班提供轻食与热饮，保持状态。"
        ],
        "resources": [
          {
            "label": "应急避难所运行手册",
            "note": "参考夜间值守、安全与服务规范"
          },
          {
            "label": "公安巡逻指导建议",
            "note": "获取巡逻路线、报警与协同机制"
          }
        ],
        "checklist_title": "夜班值守清单",
        "checklist": [
          "制定夜班排班与巡逻计划",
          "准备通讯设备与交接日志",
          "巡查重点区域并处理事件",
          "夜班结束后完成交接与复盘"
        ]
      }
    },
    {
      "id": "first-shelter-health-screening",
      "title": "第一次实施避难所健康筛查流程",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["健康筛查", "公共卫生", "传染病防控"],
      "keywords": ["健康监测", "体温筛查", "医疗巡诊", "隔离流程"],
      "intro": "避难所启用后，首次建立入驻与日常健康筛查机制，防止传染风险。",
      "stats": {
        "duration": "准备 2 天，执行期与避难所同步",
        "cost": "1000–3000 元（检测工具与药品）",
        "difficulty": "中等",
        "safety": "遵守传染病防控要求，保护医护人员"
      },
      "focus": {
        "scenario": "避难所人口密集，需要实施健康筛查与隔离管理",
        "supplies": [
          "体温枪、血压计与血氧仪",
          "健康问询表与个人病史登记",
          "临时隔离区与医疗耗材",
          "医疗巡诊时间表与转诊联系单"
        ],
        "partners": "卫健委、医院、社区医生、志愿医护、疾病预防部门",
        "step_activate": "制定入场健康问询、体温筛查与病史登记流程，配置隔离区。",
        "step_register": "新入住人员完成筛查，发放健康提示卡，对慢病或孕妇建立跟踪档案。",
        "step_operate": "安排每日巡诊与健康宣教，发现症状及时隔离并联系医院评估。",
        "step_close": "汇总健康数据，评估防疫成效并更新未来避难所卫生规范。",
        "dos": [
          "为慢病患者准备常用药物和复诊指引。",
          "建立儿童与老年人重点观察名单，安排随访。"
        ],
        "donts": [
          "不要公开个人病史，保护隐私。",
          "不要忽视心理健康筛查，可提供一对一咨询。"
        ],
        "pitfalls": [
          "筛查数据未记录电子档，难以追踪趋势。",
          "隔离区距离主区域过远，转运效率低。"
        ],
        "tips": [
          "与在线问诊平台合作，提供远程医生支持。",
          "在公告栏发布健康科普，提醒每日注意事项。"
        ],
        "resources": [
          {
            "label": "避难场所卫生防疫指南",
            "note": "掌握健康监测与消杀要求"
          },
          {
            "label": "地区医院急诊/感染科值班电话",
            "note": "突发症状时便于转诊"
          }
        ],
        "checklist_title": "健康筛查执行表",
        "checklist": [
          "准备筛查设备与登记表",
          "对新入住人员完成问询与测量",
          "每日巡诊并记录异常",
          "必要时启动隔离和转诊流程"
        ]
      }
    },
    {
      "id": "first-shelter-closure-audit",
      "title": "第一次完成避难所关闭与审计",
      "category": "应急与求助",
      "categoryId": "emergency-shelter",
      "tags": ["避难所关闭", "审计", "善后工作"],
      "keywords": ["避难所善后", "物资清点", "费用审计", "满意度调查"],
      "intro": "避难行动结束后，首次系统整理避难所数据、物资与费用审计。",
      "stats": {
        "duration": "准备 2 天，审计 3 天",
        "cost": "0–2000 元（文档整理与清洁）",
        "difficulty": "中等",
        "safety": "封场前完成终末消杀与安全检查"
      },
      "focus": {
        "scenario": "避难所关闭后需要统计物资、人次与费用，完成善后与评估",
        "supplies": [
          "物资回收与损耗记录表",
          "志愿者与居民满意度问卷",
          "费用支出与发票汇总",
          "整改建议和改进事项跟踪表"
        ],
        "partners": "民政财务、审计、卫生部门、物业、志愿者代表",
        "step_activate": "制定关闭日程，提前通知居民、志愿者和合作单位准备撤场。",
        "step_register": "清点物资归还与损耗，收集发票与费用凭证，完成设备回库。",
        "step_operate": "组织满意度调查与座谈，整理存在问题和改进建议。",
        "step_close": "提交总结报告、费用审计与改进计划，归档资料并恢复场地。",
        "dos": [
          "对志愿者和捐赠者发送感谢信，维护长期合作关系。",
          "保留详细照片和记录，为保险、补偿提供依据。"
        ],
        "donts": [
          "不要忽视医废与垃圾的规范处理。",
          "不要丢失手写记录和签收单，影响审计。"
        ],
        "pitfalls": [
          "物资回收登记不全，出现账实不符。",
          "总结报告缺乏改进计划，难以被采纳。"
        ],
        "tips": [
          "设立电子资料夹，集中存放照片、表格和音频。",
          "邀请第三方或上级部门旁听复盘，提高客观性。"
        ],
        "resources": [
          {
            "label": "避难所运行总结报告模板",
            "note": "规范统计口径与呈现格式"
          },
          {
            "label": "财政/审计部门咨询热线",
            "note": "确认报销、审计与票据要求"
          }
        ],
        "checklist_title": "避难所关闭审计清单",
        "checklist": [
          "提前通知撤场并安排终末清洁",
          "清点物资、费用与捐赠",
          "开展满意度调查与复盘会议",
          "归档资料并提交总结审计报告"
        ]
      }
    }
  ]
)
# --- 公共卫生应急类（emergency-public-health） -----------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-campus-outbreak-drill",
      "title": "第一次组织校园传染病应急演练",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["校园防疫", "应急演练", "公共卫生"],
      "keywords": ["疫情演练", "隔离流程", "健康上报", "学校防疫"],
      "intro": "在校内模拟传染病暴发，练习隔离、上报与环境消杀流程。",
      "stats": {
        "duration": "准备 2 周，演练 1 天",
        "cost": "0–3000 元（防护物资与消杀用品）",
        "difficulty": "较高",
        "safety": "遵循防疫规范，演练场所保持通风"
      },
      "focus": {
        "scenario": "校园出现疑似传染病个案，需要快速隔离、上报与转运",
        "supplies": [
          "一次性口罩、防护服与手套",
          "体温计、健康码/行程码扫码设备",
          "消杀物资与环境采样工具",
          "临时隔离区布置与演练通知材料"
        ],
        "partners": "校医院、学生处、保卫处、后勤、志愿者与属地疾控",
        "step_activate": "制定病例设定与时间线，向师生说明演练目的并确认参与角色。",
        "step_response": "模拟病例发现、健康排查、隔离转运、环境消杀及数据上报等关键步骤。",
        "step_communicate": "通过广播、短信与家校平台同步信息，安排舆情监测与家长答疑。",
        "step_review": "整理演练记录与问题清单，统一在 24 小时内完成复盘会议与改进计划。",
        "dos": [
          "提前获得属地疾控机构的指导，保证流程符合最新政策。",
          "演练过程中记录时间节点、责任人和物资消耗，便于复盘。"
        ],
        "donts": [
          "不要发布夸张或未确认的信息，避免造成恐慌。",
          "不要忽视特殊群体（残障学生、留学生），需提前准备辅助手段。"
        ],
        "pitfalls": [
          "演练只关注医护流程，忽略舆情和舱外秩序管理。",
          "物资发放混乱，导致真实场景难以复制。"
        ],
        "tips": [
          "使用数字化打卡或二维码完成健康状态登记，提高效率。",
          "邀请疾控专家或校医院进行现场点评，增强专业性。"
        ],
        "resources": [
          {
            "label": "属地疾控中心演练指南",
            "note": "获取最新传染病应急流程与报告要求"
          },
          {
            "label": "教育部门校园防疫手册",
            "note": "对照防疫物资、隔离区设置与舆情处理规范"
          }
        ],
        "checklist_title": "校园防疫演练准备表",
        "checklist": [
          "确定演练场景、时间线与参与角色",
          "准备防护物资、隔离区与消杀设备",
          "沟通家长与舆情应对口径",
          "演练后 24 小时内完成复盘与整改计划"
        ]
      }
    },
    {
      "id": "first-community-vaccination-drive",
      "title": "第一次筹备社区集中接种日",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["疫苗接种", "社区健康", "公共卫生"],
      "keywords": ["社区接种", "疫苗预约", "冷链管理", "人群动员"],
      "intro": "在社区首次组织集中接种，协调人力、冷链与居民动员，保证现场秩序。",
      "stats": {
        "duration": "准备 10 天，接种日 1–2 天",
        "cost": "1000–3000 元（物资与后勤补贴）",
        "difficulty": "中等",
        "safety": "遵守疫苗冷链与留观要求，准备应急药品"
      },
      "focus": {
        "scenario": "社区需在短期内完成重点人群的疫苗集中接种",
        "supplies": [
          "冷链设备与温度监测记录",
          "接种知情同意书与健康筛查表",
          "留观区座椅、饮水与应急药品",
          "人流引导标识与宣传物料"
        ],
        "partners": "社区卫生服务中心、居委会、志愿者、物业与公安协助维护秩序",
        "step_activate": "确定接种疫苗种类、目标人群与日程，开放预约并发放知情同意书。",
        "step_response": "按批次组织登记、健康问询、接种、留观与不良反应处理，做好冷链记录。",
        "step_communicate": "通过社区公告、微信群与老年协会通知居民，设置咨询点与热线。",
        "step_review": "统计接种覆盖率与不良事件，向卫生部门上报并优化下一次流程。",
        "dos": [
          "提前进行场地演练，设置单向流线减少交叉。",
          "安排多语种或图文说明，照顾老年人和外籍居民。"
        ],
        "donts": [
          "不要忽视留观区舒适度，需备饮水和遮阳。",
          "不要让志愿者处理医疗判断，必须由专业医护负责。"
        ],
        "pitfalls": [
          "预约信息与现场名单不一致，导致排队混乱。",
          "冷链记录不完整，后续审计难通过。"
        ],
        "tips": [
          "设置绿色通道照顾行动不便人群或重点岗位。",
          "接种结束后及时通过短信推送观察提示与反馈问卷。"
        ],
        "resources": [
          {
            "label": "卫生健康委疫苗接种工作手册",
            "note": "查看接种流程、冷链与不良反应处置要求"
          },
          {
            "label": "社区卫生服务中心联系人",
            "note": "获取医护排班、疫苗配送与应急药品" 
          }
        ],
        "checklist_title": "社区接种准备清单",
        "checklist": [
          "确认疫苗种类与接种计划",
          "布置动线、留观区与冷链设备",
          "安排志愿者与医护排班",
          "接种后统计数据并发送健康提醒"
        ]
      }
    },
    {
      "id": "first-school-quarantine-setup",
      "title": "第一次搭建校园临时隔离点",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["隔离管理", "校园防疫", "临时设施"],
      "keywords": ["临时隔离", "宿舍改造", "健康监测", "物资保障"],
      "intro": "在学校首次启用临时隔离区，确保住宿、监测与后勤保障到位。",
      "stats": {
        "duration": "准备 5 天，可运行 14 天以上",
        "cost": "5000–15000 元（床位、消杀与餐饮配送）",
        "difficulty": "较高",
        "safety": "严格执行三区两通道，防止交叉感染"
      },
      "focus": {
        "scenario": "校园出现密接或次密接人员，需要在校内设置临时隔离点",
        "supplies": [
          "折叠床、床品与个人洗漱包",
          "测温仪、血氧仪与健康观测表",
          "封闭垃圾桶、消杀用品与医废收集箱",
          "独立供餐、饮水与心理支持物资"
        ],
        "partners": "校医院、后勤、保卫处、物业与心理咨询中心",
        "step_activate": "选择通风良好区域改造隔离房间，设置单人单间并安排出入口动线。",
        "step_response": "实施健康监测、物资配送与垃圾处理，安排医护每日巡诊并记录。",
        "step_communicate": "建立信息通报与求助渠道，向学生和家长说明隔离安排与关怀措施。",
        "step_review": "隔离结束后进行终末消杀，收集反馈并更新隔离流程与物资清单。",
        "dos": [
          "设置值班电话与视频连线，保障隔离人员心理健康。",
          "与校外医院建立绿色转运通道，应对突发症状。"
        ],
        "donts": [
          "不要混用生活物资，避免隔离区和常规区交叉。",
          "不要忽视垃圾分类与医废收集规范。"
        ],
        "pitfalls": [
          "隔离点餐饮供应不及时，影响体验与健康。",
          "防护物资产出和登记混乱，后续补给困难。"
        ],
        "tips": [
          "采用电子健康打卡系统，降低人工统计压力。",
          "安排线上课程或书籍，帮助隔离学生维持学习节奏。"
        ],
        "resources": [
          {
            "label": "教育部门校园隔离设置指南",
            "note": "参考隔离区选址、防护标准与流程"
          },
          {
            "label": "属地疾控与定点医院联系人",
            "note": "遇到症状可快速转诊和上报"
          }
        ],
        "checklist_title": "校园隔离点搭建清单",
        "checklist": [
          "确认隔离房间、动线与撤离预案",
          "准备床品、洗漱包与日常用品",
          "建立健康监测与物资配送机制",
          "隔离结束后执行终末消杀并复盘"
        ]
      }
    },
    {
      "id": "first-public-health-press-briefing",
      "title": "第一次召开公共卫生新闻发布会",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["新闻发布会", "信息透明", "风险沟通"],
      "keywords": ["公共卫生通报", "媒体沟通", "危机公关", "风险沟通"],
      "intro": "面对突发公共卫生事件，首次牵头召开发布会，透明沟通防控措施。",
      "stats": {
        "duration": "准备 2 天，发布会 1 小时",
        "cost": "0–2000 元（场地与设备）",
        "difficulty": "中等",
        "safety": "确保信息准确、统一，避免泄露隐私"
      },
      "focus": {
        "scenario": "地区出现公共卫生事件，需要向社会公开通报与答疑",
        "supplies": [
          "病例与防控数据公报",
          "问答脚本与关键词澄清",
          "图表、PPT 与手语翻译",
          "多渠道直播与录音录影设备"
        ],
        "partners": "卫健委、疾控中心、宣传部门、媒体联络人、翻译与手语服务",
        "step_activate": "确定核心信息、发言人和会议时间，对接媒体名单并发送邀请。",
        "step_response": "发布事实数据、应对措施与公众建议，安排专家回答媒体提问。",
        "step_communicate": "同步更新官方网站、社交媒体与短信平台，确保重点人群覆盖。",
        "step_review": "监测舆情反馈，收集问题清单并在 24 小时内补充答疑或纠偏。",
        "dos": [
          "提前彩排，确保发言顺序、设备与字幕无误。",
          "准备多语种或手语翻译，照顾听障与外籍人士。"
        ],
        "donts": [
          "不要在信息未核实时仓促发布，避免反复修正。",
          "不要对敏感问题回避，应提供明确的后续答复渠道。"
        ],
        "pitfalls": [
          "忽视线上渠道，导致谣言扩散更快。",
          "回答中引用未经确认的数字，引发质疑。"
        ],
        "tips": [
          "制作信息图与要点卡，帮助记者准确引用。",
          "安排同日 FAQ 文章，减轻客服和热线压力。"
        ],
        "resources": [
          {
            "label": "国家卫健委新闻发布指南",
            "note": "参考信息披露、答疑流程与案例"
          },
          {
            "label": "属地宣传部门媒体名单",
            "note": "获取媒体联络方式与发布渠道"
          }
        ],
        "checklist_title": "公共卫生发布会准备",
        "checklist": [
          "确定发言人、议程与核心信息",
          "准备数据图表、问答脚本与翻译服务",
          "对接媒体、测试直播与录制设备",
          "发布会后监测舆情并补充答疑"
        ]
      }
    },
    {
      "id": "first-contact-tracing-activation",
      "title": "第一次启动流调与密接排查",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["流调", "密接排查", "信息采集"],
      "keywords": ["流调排查", "密接管理", "数据核验", "信息采集"],
      "intro": "发现确诊病例后，首次启动流行病学调查与密接排查流程，确保信息完整。",
      "stats": {
        "duration": "准备 1 天，排查 24 小时内完成首轮",
        "cost": "0–1000 元（通信与交通补贴）",
        "difficulty": "较高",
        "safety": "注意信息保密与访谈人员防护"
      },
      "focus": {
        "scenario": "确诊病例产生多名密接，需要快速追踪行程与接触者",
        "supplies": [
          "流调问卷与案例访谈指南",
          "健康码、行程码及消费记录核验权限",
          "录音设备、防护用品与加密存储介质",
          "密接通知模板与隔离指令"
        ],
        "partners": "疾控中心、公安大数据、通信运营商、社区街道与交通部门",
        "step_activate": "成立流调小组，分配病例、安排访谈顺序与信息汇总模板。",
        "step_response": "开展一对一访谈，结合票务、视频、刷卡等数据核实行程，迅速锁定密接。",
        "step_communicate": "向相关社区、单位发布密接隔离通知，并指导信息上报与健康监测。",
        "step_review": "核对流调链条是否完整，复盘数据协同、反馈效率与保密措施。",
        "dos": [
          "访谈前做好心理安抚，语气友好、问题具体。",
          "信息同步使用加密表格或系统，避免泄露。"
        ],
        "donts": [
          "不要将原始名单在非授权群组传播。",
          "不要仅依赖单一数据源，需交叉验证。"
        ],
        "pitfalls": [
          "数据录入滞后，导致密接通知延误。",
          "忽视夜间或跨区协作，造成追踪断层。"
        ],
        "tips": [
          "使用可视化链路图快速展示传染链。",
          "建立热线或二维码让市民主动报备可能接触。"
        ],
        "resources": [
          {
            "label": "国家流调技术指南",
            "note": "规范访谈流程、问卷设计与隐私保护"
          },
          {
            "label": "属地公安/交通数据接口",
            "note": "快速调取刷卡、轨迹等辅助信息"
          }
        ],
        "checklist_title": "流调密接排查清单",
        "checklist": [
          "成立流调小组并分配病例",
          "完成访谈、数据核验与链路图绘制",
          "下发密接通知与隔离指令",
          "复盘信息缺口与协作机制"
        ]
      }
    },
    {
      "id": "first-mass-testing-site",
      "title": "第一次启用大规模核酸采样点",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["核酸检测", "现场管理", "公共卫生"],
      "keywords": ["核酸采样", "排队管理", "样本转运", "人员调度"],
      "intro": "应对全员或重点区域检测需求，首次搭建大型核酸采样点并保障转运。",
      "stats": {
        "duration": "准备 2 天，采样 1–3 天",
        "cost": "3000–8000 元（帐篷、设备与后勤）",
        "difficulty": "较高",
        "safety": "严格区分清洁区、缓冲区与污染区，保障医废处理"
      },
      "focus": {
        "scenario": "需要对社区或校园大规模核酸采样，避免聚集与交叉感染",
        "supplies": [
          "采样帐篷、手消与防护物资",
          "扫码登记设备与备用纸质表",
          "样本转运冷箱与标签",
          "导向标识、广播与移动厕所"
        ],
        "partners": "卫健委、街道、社区卫生服务中心、公安维持秩序、志愿者",
        "step_activate": "根据人流估算采样点数量与班次，布置动线并测试信息系统。",
        "step_response": "按“登记-采样-封管-留观”流程实施，控制节奏并及时转运样本。",
        "step_communicate": "通过短信、社交媒体发布分时段安排，提醒个人防护与携带证件。",
        "step_review": "统计采样量与阳性结果反馈时效，更新下一轮排班与物资计划。",
        "dos": [
          "对老年人、残障人士设置绿色通道。",
          "安排休息区和饮水点，保障医护连续作业。"
        ],
        "donts": [
          "不要让待采样人群与已采样人群交叉行走。",
          "不要忽视医废、废弃防护用品的分类收集。"
        ],
        "pitfalls": [
          "信息系统宕机导致排队混乱，应准备纸质备份。",
          "样本转运不及时，影响实验室出结果。"
        ],
        "tips": [
          "使用大屏或广播实时显示等待时间，降低焦躁情绪。",
          "引入扫码打卡和身份证读卡器，提高登记效率。"
        ],
        "resources": [
          {
            "label": "国家核酸检测组织指南",
            "note": "对照采样流程、人员配置与物资要求"
          },
          {
            "label": "实验室转运服务商",
            "note": "对接样本转运时效与冷链标准"
          }
        ],
        "checklist_title": "核酸采样点搭建清单",
        "checklist": [
          "测算采样量与分时段安排",
          "布置动线与防护区并测试系统",
          "准备防护、采样与转运物资",
          "安排志愿者、秩序维护与后勤保障"
        ]
      }
    },
    {
      "id": "first-hospital-surge-plan",
      "title": "第一次启动医院床位扩容计划",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["医院扩容", "床位调配", "公共卫生"],
      "keywords": ["床位扩容", "医疗资源调配", "应急病区", "人力补充"],
      "intro": "面对患者激增，首次执行医院床位扩容与人力调配计划。",
      "stats": {
        "duration": "准备 3 天，扩容计划运行 2 周",
        "cost": "2–10 万元（场地改造、加班与租赁设备）",
        "difficulty": "较高",
        "safety": "遵守院感标准，区分清洁区与污染区"
      },
      "focus": {
        "scenario": "疫情或事故导致住院需求激增，需临时扩充病区",
        "supplies": [
          "备用病床与床旁监护设备",
          "氧气供应、吸痰与输液设备",
          "人力排班表与志愿者名单",
          "医废处理、餐饮与患者陪护管理材料"
        ],
        "partners": "医院运营管理、护理部、后勤、供应链、属地卫健委",
        "step_activate": "评估现有空床与可改造空间，制定扩容目标与优先级。",
        "step_response": "调配人力、搬入设备、设置隔离与流程标识，确保院感要求达标。",
        "step_communicate": "通知急诊、转诊平台与上级主管部门，更新床位信息供链接系统调用。",
        "step_review": "跟踪床位使用率、医护负荷与患者满意度，调整扩容方案或分流策略。",
        "dos": [
          "设置分级收治标准，优先保障重症与急诊。",
          "安排心理支持团队照顾医护和患者家属。"
        ],
        "donts": [
          "不要忽视医护休息，需设立合理轮班。",
          "不要临时启用设备而不做安全校验。"
        ],
        "pitfalls": [
          "扩容后缺乏后勤支持（餐饮、清洁），影响运行。",
          "忽视医废处置能力，导致环境风险。"
        ],
        "tips": [
          "与周边医院建立协同机制，分享床位数据。",
          "使用数字化仪表板监控床位、人员与耗材。"
        ],
        "resources": [
          {
            "label": "国家卫健委医院应急管理手册",
            "note": "对照床位扩容、人员调配与院感要求"
          },
          {
            "label": "省级医疗资源调度平台",
            "note": "实时更新床位数据并申请支援"
          }
        ],
        "checklist_title": "医院扩容执行清单",
        "checklist": [
          "评估可用床位与可改造空间",
          "调配医护人力与关键设备",
          "完善院感动线与后勤保障",
          "每日统计床位使用率并调整策略"
        ]
      }
    },
    {
      "id": "first-heatwave-emergency-plan",
      "title": "第一次落地城市高温应急预案",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["高温预警", "公共卫生", "易感人群"],
      "keywords": ["高温应急", "避暑中心", "健康宣教", "物资发放"],
      "intro": "气象部门发布红色高温预警后，首次启动应急预案保护老幼与户外劳动者。",
      "stats": {
        "duration": "准备 3 天，应急期 1–2 周",
        "cost": "1–5 万元（降温物资与避暑点运营）",
        "difficulty": "中等",
        "safety": "注意避暑点通风与防疫，防止次生风险"
      },
      "focus": {
        "scenario": "连续高温威胁居民健康，需要提供降温、医疗与宣传措施",
        "supplies": [
          "避暑中心空调、饮用水与应急药品",
          "便携冰袋、遮阳伞、防暑宣传单",
          "户外劳动者防护物资与补贴",
          "社区健康随访表与热线脚本"
        ],
        "partners": "气象局、卫生健康委、民政、城管、社区、媒体平台",
        "step_activate": "根据气象红色预警启动联动机制，公布避暑点名单与服务时间。",
        "step_response": "开展户外巡诊、发放防暑物资，监督工地与环卫单位调整作息。",
        "step_communicate": "通过电视、广播、短信、社交平台发布防暑知识与紧急求助方式。",
        "step_review": "统计避暑点使用率与中暑救治数据，评估物资消耗并调整储备。",
        "dos": [
          "优先关注老年人、慢病患者与户外劳动者，建立名单。",
          "设置移动饮水站和流动降温车，覆盖交通枢纽。"
        ],
        "donts": [
          "不要忽视夜间持续热浪，应延长避暑中心开放时间。",
          "不要仅发布线上信息，应派员上门提醒独居老人。"
        ],
        "pitfalls": [
          "避暑点选址偏远，真正需要的人无法到达。",
          "物资发放无登记，后续统计困难。"
        ],
        "tips": [
          "与社区商家合作提供降温空间，扩大覆盖面。",
          "通过健康码或社区 APP 推送个性化提醒。"
        ],
        "resources": [
          {
            "label": "应急管理部高温防范指南",
            "note": "参考应急分级、人员保障与宣传要点"
          },
          {
            "label": "当地气象局与120 指挥中心",
            "note": "获取预警信息与急救转运支持"
          }
        ],
        "checklist_title": "高温应急部署清单",
        "checklist": [
          "确认避暑点、物资与值班表",
          "发布高温预警与健康提示",
          "开展户外巡诊和物资派发",
          "统计使用数据并优化储备计划"
        ]
      }
    },
    {
      "id": "first-water-contamination-response",
      "title": "第一次应对饮用水污染通报",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["饮用水安全", "环境卫生", "风险沟通"],
      "keywords": ["水污染", "饮水通报", "临时供水", "健康监测"],
      "intro": "自来水检测异常时，首次启动停水通报、临时供水与健康指导措施。",
      "stats": {
        "duration": "准备 1 天，应急持续 3–7 天",
        "cost": "2–6 万元（临时供水与检测）",
        "difficulty": "较高",
        "safety": "确保信息准确，避免恐慌和哄抢"
      },
      "focus": {
        "scenario": "检测发现饮用水细菌或化学指标超标，需要紧急停水并提供替代方案",
        "supplies": [
          "水质检测结果与样本数据",
          "应急供水车辆或瓶装水储备",
          "健康提醒与煮沸指南",
          "医疗机构监测报告和问诊流程"
        ],
        "partners": "水务局、卫健委、环保局、街道社区、媒体与志愿者",
        "step_activate": "启动停水通告，明确受影响区域、预计恢复时间与应急供水点位。",
        "step_response": "部署应急供水、发放安全用水指南，安排重点人群（医院、学校）优先保障。",
        "step_communicate": "通过官方渠道持续更新检测进展，提醒居民煮沸饮水并关注症状。",
        "step_review": "水质达标后恢复供水，总结问题根源并加强监测频次。",
        "dos": [
          "提供热线与在线问答，收集居民反馈和异常症状。",
          "与医院建立快速报告机制，监测腹泻等相关病例。"
        ],
        "donts": [
          "不要在未确认数据时指责企业或个人，避免法律风险。",
          "不要忽视农村或偏远片区供水需求。"
        ],
        "pitfalls": [
          "供水点宣传不到位，居民长时间排队。",
          "恢复供水后未进行管网冲洗，造成二次污染。"
        ],
        "tips": [
          "与商超合作设置应急供水货架，保障弱势群体优先购买。",
          "建立 SMS/APP 提醒机制，及时推送检测与恢复进度。"
        ],
        "resources": [
          {
            "label": "城市供水应急预案范本",
            "note": "明确停水通报、应急供水与恢复流程"
          },
          {
            "label": "环保局水质检测实验室",
            "note": "加速复检并提供第三方公信力"
          }
        ],
        "checklist_title": "饮用水污染应对清单",
        "checklist": [
          "确认超标指标与影响范围",
          "发布停水公告并部署应急供水",
          "开展健康宣教与症状监测",
          "达标后恢复供水并复盘原因"
        ]
      }
    },
    {
      "id": "first-mental-health-crisis-hotline-activation",
      "title": "第一次开通心理危机干预热线",
      "category": "应急与求助",
      "categoryId": "emergency-public-health",
      "tags": ["心理危机", "热线运营", "公共服务"],
      "keywords": ["心理危机干预", "热线脚本", "志愿者培训", "转介机制"],
      "intro": "突发事件导致情绪压力上升时，首次建立心理危机热线并完善转介。",
      "stats": {
        "duration": "准备 7 天，运营 1 个月起",
        "cost": "1–4 万元（线路、培训与督导）",
        "difficulty": "中等",
        "safety": "确保值班人员获得专业督导，保护来电隐私"
      },
      "focus": {
        "scenario": "面对灾害或社会事件，需为居民提供心理危机干预与倾听",
        "supplies": [
          "热线电话系统与录音设备",
          "接听脚本、分级评估与转介表",
          "值班排班表与督导安排",
          "宣传海报、二维码与社交媒体模板"
        ],
        "partners": "卫健委、心理学会、志愿者组织、医院精神科与社区",
        "step_activate": "招募并培训志愿者，搭建热线系统、制定话术与危机分级流程。",
        "step_response": "上线热线并监控接听质量，对严重风险来电启动报警或转介机制。",
        "step_communicate": "通过媒体、社区、学校宣传热线渠道，提供线上预约与回访机制。",
        "step_review": "每周汇总通话数据、典型案例与改进建议，更新培训内容。",
        "dos": [
          "建立双人值班或督导制度，及时帮助接线员舒压。",
          "为来电者提供多种转介资源（医院、社工、法律援助）。"
        ],
        "donts": [
          "不要在未评估风险时擅自结束通话。",
          "不要记录可识别个人隐私的信息，对数据脱敏处理。"
        ],
        "pitfalls": [
          "缺少督导与复盘，接线员容易倦怠。",
          "宣传渠道单一，目标人群不知道热线。"
        ],
        "tips": [
          "结合线上匿名聊天室或文字咨询，降低求助门槛。",
          "与教育机构、企事业单位合作，推广员工及学生援助。"
        ],
        "resources": [
          {
            "label": "国家心理援助热线运营指南",
            "note": "获取值班、记录与转介规范"
          },
          {
            "label": "专业心理督导团队",
            "note": "提供案例督导与志愿者支持"
          }
        ],
        "checklist_title": "心理危机热线清单",
        "checklist": [
          "搭建热线系统与录音安全方案",
          "培训志愿者并准备分级脚本",
          "建立转介名单与紧急报警流程",
          "宣传热线并定期复盘接听质量"
        ]
      }
    }
  ]
)
# --- 数字安全应急类（emergency-digital） ------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-phishing-incident-response",
      "title": "第一次应对钓鱼邮件事件",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["钓鱼邮件", "安全响应", "信息安全"],
      "keywords": ["钓鱼应急", "邮件安全", "账号重置", "安全培训"],
      "intro": "当大量钓鱼邮件袭来时，首次组织识别、阻断与员工通知，避免账号被盗。",
      "stats": {
        "duration": "准备 1 天，响应 4 小时内完成初步处置",
        "cost": "0–3000 元（如需第三方取证或服务）",
        "difficulty": "中等",
        "safety": "保留取证材料，避免泄露调查细节"
      },
      "focus": {
        "scenario": "员工收到钓鱼邮件导致账号被盗或数据泄露风险",
        "tools": [
          "钓鱼邮件样本收集表",
          "安全网关与 SIEM 日志",
          "终端杀软/EDR 扫描工具",
          "员工通知与重置密码模板"
        ],
        "stakeholders": "安全团队、IT 运维、HR、受影响业务负责人",
        "step_detect": "通过员工举报或安全网关告警确认钓鱼样本，定位受影响账号与邮件数量。",
        "step_contain": "封禁恶意域名与 IP，更新网关策略，通知全员删除邮件并强制高危账号重置密码。",
        "step_recover": "对点击链接的终端执行全面扫描，审查登陆日志并启用 MFA 或临时权限管控。",
        "step_review": "整理事件复盘报告，纳入培训案例并计划模拟钓鱼演练。",
        "dos": [
          "准备邮件、IM、公告栏等多渠道通知模板，提高响应效率。",
          "保存完整头信息、附件与日志，满足后续取证和监管汇报。"
        ],
        "donts": [
          "不要在未确认前公开攻击细节，避免造成恐慌或泄露调查线索。",
          "不要忽略未点开邮件的员工，也要提醒改密码并加强警觉。"
        ],
        "pitfalls": [
          "仅删除邮件而未封禁域名，攻击者很快再次投递。",
          "缺乏受影响账号清单，导致后续业务账号继续被盗。"
        ],
        "tips": [
          "建立钓鱼举报邮箱或一键转发功能，加速发现。",
          "定期开展模拟钓鱼演练，提升员工识别能力。"
        ],
        "resources": [
          {
            "label": "国家互联网应急中心钓鱼通报",
            "note": "掌握近期钓鱼手法与防范建议"
          },
          {
            "label": "公司安全应急手册",
            "note": "查看内部升级路径与汇报模板"
          }
        ],
        "checklist_title": "钓鱼事件响应清单",
        "checklist": [
          "收集并分析钓鱼邮件样本",
          "更新安全网关策略并封禁恶意域名",
          "通知员工删除邮件并重置密码",
          "完成终端扫描与事件复盘报告"
        ]
      }
    },
    {
      "id": "first-cloud-outage-playbook",
      "title": "第一次处理云服务大规模宕机",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["云服务", "灾难恢复", "业务连续性"],
      "keywords": ["云宕机", "应急预案", "业务切换", "RTO RPO"],
      "intro": "公有云区域故障时，首次按预案切换业务并安抚客户。",
      "stats": {
        "duration": "准备 1 周，故障处置 4–12 小时",
        "cost": "0–1 万元（备用资源与通信费用）",
        "difficulty": "较高",
        "safety": "谨防误操作二次故障，所有变更需双人复核"
      },
      "focus": {
        "scenario": "云服务商区域宕机导致核心业务不可用",
        "tools": [
          "云监控与告警平台",
          "灾备切换脚本",
          "业务优先级清单",
          "客户与内部通知模板"
        ],
        "stakeholders": "云架构师、运维团队、业务负责人、客户成功团队",
        "step_detect": "通过监控告警与服务商公告确认宕机范围，评估影响系统与 SLA。",
        "step_contain": "冻结生产变更，启动应急会议，决定是否进入灾备切换或降级模式。",
        "step_recover": "按运行手册执行跨区域切换或本地容灾，验证数据一致性与关键功能。",
        "step_review": "汇总事件线索、耗时与损失，更新预案并向管理层和客户出具报告。",
        "dos": [
          "建立战情群和会议桥，实时同步状态与决策。",
          "优先保证高价值业务，可临时关闭非关键功能减轻负载。"
        ],
        "donts": [
          "不要在未收集证据前责怪云厂商，先聚焦恢复业务。",
          "不要忘记通知客户和内部销售，避免产生更多工单。"
        ],
        "pitfalls": [
          "未定期演练灾备切换，关键脚本或凭证失效。",
          "忽略数据一致性校验，恢复后出现订单缺失。"
        ],
        "tips": [
          "设计分层恢复策略：读业务先恢复，写业务再上线。",
          "记录所有临时操作，便于事后审计和回滚。"
        ],
        "resources": [
          {
            "label": "云服务商状态页与公告",
            "note": "实时了解故障进展与恢复 ETA"
          },
          {
            "label": "公司业务连续性计划（BCP）",
            "note": "确认各系统优先级与恢复目标"
          }
        ],
        "checklist_title": "云宕机应急步骤",
        "checklist": [
          "确认故障范围与影响系统",
          "启动应急会议并冻结变更",
          "执行灾备切换或降级方案",
          "复盘并更新 BCP 与演练计划"
        ]
      }
    },
    {
      "id": "first-credential-leak-containment",
      "title": "第一次应对凭证泄露事件",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["账号安全", "凭证泄露", "应急响应"],
      "keywords": ["凭证泄露", "密码重置", "日志审计", "安全公告"],
      "intro": "发现公司账号出现在泄露库时，首次组织排查、重置与告警，防止进一步入侵。",
      "stats": {
        "duration": "准备 1 天，应急 24 小时内完成主要处置",
        "cost": "0–2000 元（如需第三方监测服务）",
        "difficulty": "中等",
        "safety": "处理敏感账号时遵循最小知情原则"
      },
      "focus": {
        "scenario": "在暗网或监测平台发现公司账号密码遭泄露",
        "tools": [
          "泄露凭证监测报告",
          "身份管理/SSO 控制台",
          "日志审计与行为分析平台",
          "员工通知与培训模板"
        ],
        "stakeholders": "安全团队、身份管理管理员、HR、法律与合规",
        "step_detect": "确认泄露来源与样本，核对账号是否仍在使用，判断风险级别。",
        "step_contain": "对相关账号强制重置密码、注销会话并启用多因素认证，封禁异常来源 IP。",
        "step_recover": "审计登录日志与关键系统访问，排查是否已有数据外泄或权限提升。",
        "step_review": "更新密码策略、员工培训与监测范围，并向管理层提交事件总结。",
        "dos": [
          "分级处理账号（高危/普通），优先保障生产与财务系统。",
          "使用脚本批量重置并通知用户，减少人工操作失误。"
        ],
        "donts": [
          "不要忽视历史账号或离职人员，需同步清理。",
          "不要在内部群中传播完整泄露列表，防止二次扩散。"
        ],
        "pitfalls": [
          "仅重置密码，未检查是否启用了 MFA，导致风险仍存。",
          "未及时通知受影响员工，继续使用旧密码被攻击。"
        ],
        "tips": [
          "接入自动化泄露监测服务，实时接收告警。",
          "建立账号分级与紧急联系人列表，提升响应效率。"
        ],
        "resources": [
          {
            "label": "CNVD 或暗网监测报告",
            "note": "跟踪最新泄露事件与威胁情报"
          },
          {
            "label": "身份管理平台操作手册",
            "note": "快速批量重置与禁用账号"
          }
        ],
        "checklist_title": "凭证泄露处置清单",
        "checklist": [
          "确认泄露账号列表与风险等级",
          "批量重置密码并启用 MFA",
          "审计关键系统日志与异常访问",
          "更新密码策略与员工安全培训"
        ]
      }
    },
    {
      "id": "first-ddos-mitigation-drill",
      "title": "第一次组织 DDoS 防护演练",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["DDoS", "网络安全", "演练"],
      "keywords": ["DDoS 演练", "流量清洗", "黑洞路由", "应急预案"],
      "intro": "模拟大流量攻击，首次验证清洗、限流与业务降级流程。",
      "stats": {
        "duration": "准备 2 周，演练 1 天",
        "cost": "3–10 万元（如采购测试流量或第三方服务）",
        "difficulty": "较高",
        "safety": "演练需在隔离环境或与服务商协调，避免影响真实业务"
      },
      "focus": {
        "scenario": "面临 DDoS 攻击导致网站或 API 不可用",
        "tools": [
          "流量清洗/高防平台",
          "边界防火墙与 WAF 配置",
          "网络流量监控仪表板",
          "业务降级与限流脚本"
        ],
        "stakeholders": "网络运维、安全团队、云服务商、业务负责人",
        "step_detect": "模拟高流量攻击触发监控告警，确认阈值与攻击特征。",
        "step_contain": "按预案启用流量清洗、黑洞路由或限流策略，保障核心接口可用。",
        "step_recover": "监控恢复情况，逐步放开限流并校验业务指标，记录所有配置改动。",
        "step_review": "复盘指标、沟通效率与供应商响应 SLA，更新阈值与联系方式。",
        "dos": [
          "提前与 ISP/云厂商沟通演练计划，确保配合。",
          "准备业务降级方案，如只开放关键接口或静态页。"
        ],
        "donts": [
          "不要直接在生产环境做未备案演练，需隔离或窗口期。",
          "不要忽视日志记录与证据留存，影响事后追责。"
        ],
        "pitfalls": [
          "演练只验证了清洗未测试业务降级，真实攻击时仍崩溃。",
          "缺少与客服、客户成功团队的同步，导致误判。"
        ],
        "tips": [
          "将演练结果纳入供应商评估和 SLA 偏差分析。",
          "建立自动化 runbook，关键操作一键执行。"
        ],
        "resources": [
          {
            "label": "运营商/云厂商 DDoS 防护指南",
            "note": "了解流量清洗、黑洞等能力与流程"
          },
          {
            "label": "公司灾备演练计划",
            "note": "确认演练审批、通知与复盘模版"
          }
        ],
        "checklist_title": "DDoS 防护演练任务",
        "checklist": [
          "与服务商确认演练时间与范围",
          "配置监控与告警阈值，准备仪表板",
          "模拟攻击并执行清洗/限流方案",
          "复盘指标、沟通与改进项"
        ]
      }
    },
    {
      "id": "first-malware-outbreak-response",
      "title": "第一次处置内网恶意软件爆发",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["恶意软件", "内网安全", "隔离响应"],
      "keywords": ["恶意软件爆发", "终端隔离", "补丁推送", "应急响应"],
      "intro": "终端大面积被木马感染时，首次组织隔离、查杀和补丁修复，防止横向扩散。",
      "stats": {
        "duration": "准备 1 天，响应 24 小时内控制风险",
        "cost": "0–5000 元（专业查杀工具或外部服务）",
        "difficulty": "较高",
        "safety": "隔离终端前确认业务影响，避免误杀关键系统"
      },
      "focus": {
        "scenario": "多台终端出现异常进程或勒索提示，疑似恶意软件爆发",
        "tools": [
          "EDR/杀毒集中管理平台",
          "资产清单与网络拓扑",
          "补丁与配置管理系统",
          "用户通知与指导模板"
        ],
        "stakeholders": "安全团队、IT 运维、受影响业务负责人、供应商技术支持",
        "step_detect": "根据告警或员工报障收集 IOC，定位感染终端和初始入侵点。",
        "step_contain": "隔离受感染终端或子网，禁用恶意进程并阻断可疑域名/IP。",
        "step_recover": "批量推送补丁、查杀工具，恢复系统并校验关键业务功能。",
        "step_review": "梳理传播路径，更新补丁合规率、账户策略和备份方案。",
        "dos": [
          "事先准备离线查杀工具和 U 盘，断网环境也能处理。",
          "记录每台终端处理步骤，便于统计影响范围。"
        ],
        "donts": [
          "不要让感染终端继续联网，防止横向传播。",
          "不要仓促重装系统而忽略证据留存。"
        ],
        "pitfalls": [
          "缺少资产清单，无法快速找出高危终端。",
          "只查杀不修补补丁，次日再次爆发。"
        ],
        "tips": [
          "使用网络隔离或 VLAN 限制横向扩散，加快定位。",
          "将案例整理成知识库，提升员工安全意识。"
        ],
        "resources": [
          {
            "label": "国家互联网应急中心恶意代码年报",
            "note": "了解最新恶意软件趋势与处置建议"
          },
          {
            "label": "EDR/杀毒厂商应急支持",
            "note": "获取专用清除工具与技术指导"
          }
        ],
        "checklist_title": "恶意软件爆发应急清单",
        "checklist": [
          "收集 IOC 与感染终端信息",
          "隔离受影响主机或子网",
          "执行查杀、补丁更新与配置加固",
          "复盘传播路径并加强培训"
        ]
      }
    },
    {
      "id": "first-data-breach-notification",
      "title": "第一次发布数据泄露通告",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["数据泄露", "合规通报", "公关"],
      "keywords": ["数据泄露通报", "监管报告", "公关危机", "客户通知"],
      "intro": "确认敏感数据泄露后，首次协调法律、公关与业务发出合规通告。",
      "stats": {
        "duration": "准备 2 天，通报需在法定期限内完成",
        "cost": "0–2 万元（法律、公关咨询）",
        "difficulty": "较高",
        "safety": "通告前确保事实准确，避免夸大或隐瞒"
      },
      "focus": {
        "scenario": "用户或合作方数据遭外泄，需要对外披露并安抚",
        "tools": [
          "事件调查报告",
          "受影响客户名单",
          "监管报送模板",
          "媒体 Q&A 与客服口径"
        ],
        "stakeholders": "安全团队、法律合规、公关、客服/销售、管理层",
        "step_detect": "确认泄露数据类型、数量与风险等级，明确是否触发法定通报要求。",
        "step_contain": "在通报前完成主要风险控制，制定补救措施（如重置密码、补偿方案）。",
        "step_recover": "发布通告、通知受影响用户、提交监管报告，并安排客服答疑。",
        "step_review": "更新隐私保护流程、演练通报模板，并评估品牌影响与补救效果。",
        "dos": [
          "提前准备 FAQ 与多渠道口径，避免客服信息不一致。",
          "在通告中列出补救措施和联系方式，展示诚意。"
        ],
        "donts": [
          "不要拖延或隐瞒，可能触犯监管条款并失去信任。",
          "不要在未核实情况下推卸责任，影响合作关系。"
        ],
        "pitfalls": [
          "通告与实际调查结果不一致，后续需要二次澄清。",
          "忽视社交媒体舆情监控，导致信息扩散失控。"
        ],
        "tips": [
          "建立跨部门通报工作组（安全+法务+公关）常态化运作。",
          "使用预先准备的模板（含时间线、责任人、审批流程）提高效率。"
        ],
        "resources": [
          {
            "label": "个人信息保护法通报要求",
            "note": "确定法定时间、内容与报送渠道"
          },
          {
            "label": "公关危机应对手册",
            "note": "准备发言稿、媒体问答与社交媒体策略"
          }
        ],
        "checklist_title": "数据泄露通告流程",
        "checklist": [
          "确认泄露范围与是否触发法定报告",
          "准备法律、公关、客服统一口径",
          "向用户、监管与合作伙伴发送通告",
          "记录反馈并更新整改计划"
        ]
      }
    },
    {
      "id": "first-third-party-integration-suspension",
      "title": "第一次因第三方安全事件暂停集成",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["第三方风险", "接口管控", "供应链安全"],
      "keywords": ["第三方集成", "供应商安全", "API 暂停", "风险通知"],
      "intro": "当合作方曝出安全事件时，首次迅速暂停接口并通知客户，降低连坐风险。",
      "stats": {
        "duration": "准备 1 天，响应 4 小时内完成接口处置",
        "cost": "0 元（如需法律咨询另计）",
        "difficulty": "中等",
        "safety": "停用前评估业务影响，避免误伤关键功能"
      },
      "focus": {
        "scenario": "第三方 SaaS/供应商发生泄露或入侵，需临时断开接口",
        "tools": [
          "供应商风险评估报告",
          "API 网关与权限管理控制台",
          "客户通知模板",
          "法律与合同条款清单"
        ],
        "stakeholders": "安全团队、法务、业务负责人、客户成功、供应商接口人",
        "step_detect": "从公告、情报或供应商通知中确认事件等级与影响范围。",
        "step_contain": "评估依赖系统，执行临时断开、限流或只读模式，并记录变更。",
        "step_recover": "与供应商确认修复措施，通过安全验证后再逐步恢复接口，通知客户。",
        "step_review": "更新供应商评估档案，完善合同安全条款与监测机制。",
        "dos": [
          "提前准备接口开关脚本和访问白名单，快速执行。",
          "同步客服与销售口径，解释暂停原因与补救措施。"
        ],
        "donts": [
          "不要直接对外抹黑供应商，先确认事实与合同约定。",
          "不要忽视备份计划，避免接口恢复时出现数据缺口。"
        ],
        "pitfalls": [
          "未提前准备替代方案，暂停后核心流程中断。",
          "忽视合同通知义务，后续索赔缺乏依据。"
        ],
        "tips": [
          "建立供应商分级与应急联系人清单，缩短响应时间。",
          "在合同中约定安全事件通报时限与联合演练。"
        ],
        "resources": [
          {
            "label": "供应商安全审计记录",
            "note": "了解对方的整改能力与历史问题"
          },
          {
            "label": "API 网关操作手册",
            "note": "快速配置限流、断连与审计日志"
          }
        ],
        "checklist_title": "第三方事件响应清单",
        "checklist": [
          "确认事件等级与受影响接口",
          "执行暂停或降级并记录变更",
          "通知客户、法务及管理层",
          "复盘供应商管理与合同条款"
        ]
      }
    },
    {
      "id": "first-security-patch-hotfix",
      "title": "第一次紧急推送安全补丁",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["补丁管理", "零日漏洞", "应急变更"],
      "keywords": ["安全补丁", "零日漏洞", "变更控制", "回滚计划"],
      "intro": "收到零日漏洞通报时，首次组织紧急补丁测试与推送，避免服务中断。",
      "stats": {
        "duration": "准备 1 天，补丁在 24 小时内上线",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "严格执行变更流程，准备回滚方案"
      },
      "focus": {
        "scenario": "官方发布高危漏洞补丁，需在短时间内全网部署",
        "tools": [
          "漏洞通报与补丁说明",
          "测试环境与自动化测试脚本",
          "配置管理/补丁分发平台",
          "变更审批与回滚计划模板"
        ],
        "stakeholders": "安全团队、运维、QA、业务负责人、客户成功",
        "step_detect": "分析漏洞严重级别与受影响系统，评估是否需要停机窗口。",
        "step_contain": "在测试环境验证补丁，确定回滚策略并获取快速审批。",
        "step_recover": "分批次推送补丁，监控关键指标与日志，必要时执行回滚。",
        "step_review": "统计补丁覆盖率，更新补丁基线并优化自动化流程。",
        "dos": [
          "使用蓝绿/灰度发布，降低一次性推送风险。",
          "提前通知受影响业务，安排观察窗口。"
        ],
        "donts": [
          "不要跳过测试直接上线，至少完成核心用例验证。",
          "不要忽视回滚计划，防止补丁引发新问题时无法恢复。"
        ],
        "pitfalls": [
          "补丁仅覆盖服务器，忽视终端或容器镜像。",
          "升级后未验证安全控制是否仍生效，如 WAF 规则。"
        ],
        "tips": [
          "将补丁管理纳入 CMDB，保持资产信息准确。",
          "构建自动化合规报表，方便向管理层汇报。"
        ],
        "resources": [
          {
            "label": "CNVD/CVE 漏洞通报",
            "note": "了解漏洞细节与官方补丁指引"
          },
          {
            "label": "配置管理与补丁工具文档",
            "note": "掌握批量分发与回滚操作"
          }
        ],
        "checklist_title": "紧急补丁推送清单",
        "checklist": [
          "确认受影响系统与风险等级",
          "在测试环境验证补丁并制定回滚方案",
          "分阶段推送并监控关键指标",
          "盘点补丁覆盖率并更新报告"
        ]
      }
    },
    {
      "id": "first-bec-incident-response",
      "title": "第一次处理商业邮件诈骗（BEC）",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["BEC", "邮件安全", "财务防骗"],
      "keywords": ["商业邮件诈骗", "财务欺诈", "邮箱被劫持", "支付拦截"],
      "intro": "发现员工邮箱被冒用要求转账时，首次联动财务与安全团队拦截损失。",
      "stats": {
        "duration": "准备 1 天，响应应在 2 小时内完成核心措施",
        "cost": "0–5000 元（可能涉及银行止付费用）",
        "difficulty": "较高",
        "safety": "涉及资金操作需双重确认，避免误指令"
      },
      "focus": {
        "scenario": "财务或销售邮箱被冒用，客户收到伪造付款指令",
        "tools": [
          "邮件日志与审计工具",
          "身份验证与 MFA 管理平台",
          "银行/支付渠道紧急联系名单",
          "客户通知模板"
        ],
        "stakeholders": "安全团队、财务、法务、销售、银行联系人",
        "step_detect": "核实邮件来源、邮件头和登录日志，确认是否为 BEC 攻击。",
        "step_contain": "立即冻结相关邮箱账户、强制重置密码与启用 MFA，通知财务暂停支付。",
        "step_recover": "联系银行/支付平台止付，通知受影响客户，检查是否存在转发规则或后门。",
        "step_review": "总结事件、更新财务审批流程，并进行反欺诈培训。",
        "dos": [
          "建立资金指令二次验证机制（电话确认/审批流）。",
          "快速通知客户与合作伙伴，告知正确的付款渠道。"
        ],
        "donts": [
          "不要仅修改密码未检查转发规则或 API Token。",
          "不要忽视与银行的止付窗口，一旦错过很难追回。"
        ],
        "pitfalls": [
          "缺少紧急联系人，导致止付流程拖延。",
          "只保护受害邮箱，忽视攻击者可能控制的其他账号。"
        ],
        "tips": [
          "在财务团队推行安全口令或口头代码，防止冒名。",
          "使用 DMARC、DKIM、SPF 提升邮件防护能力。"
        ],
        "resources": [
          {
            "label": "公安/银行反诈热线",
            "note": "及时报案并申请止付"
          },
          {
            "label": "公司财务审批制度",
            "note": "评估是否需要升级双人审批或限额"
          }
        ],
        "checklist_title": "BEC 快速处置列表",
        "checklist": [
          "确认受影响邮箱与可疑邮件",
          "冻结账号、重置密码并开启 MFA",
          "联系银行/客户阻断错误付款",
          "复盘并强化资金审批流程"
        ]
      }
    },
    {
      "id": "first-shadow-it-investigation",
      "title": "第一次排查 Shadow IT 与未授权 SaaS",
      "category": "应急与求助",
      "categoryId": "emergency-digital",
      "tags": ["Shadow IT", "SaaS 管理", "数据合规"],
      "keywords": ["Shadow IT", "未授权 SaaS", "数据外流", "资产盘点"],
      "intro": "发现团队使用未备案 SaaS 后，首次执行排查、评估与下线流程。",
      "stats": {
        "duration": "准备 1 天，排查 1 周内完成动作",
        "cost": "0–2000 元（如采购云访问日志分析工具）",
        "difficulty": "中等",
        "safety": "注意沟通方式，避免打击团队积极性"
      },
      "focus": {
        "scenario": "员工使用未授权 SaaS/云存储，存在数据泄露风险",
        "tools": [
          "CASB 或云访问日志",
          "资产台账与应用白名单",
          "风险评估与合规打分表",
          "替代方案与迁移计划"
        ],
        "stakeholders": "安全团队、IT、业务负责人、法务合规",
        "step_detect": "通过日志或账单识别未备案应用，评估涉及的数据类型与用户数量。",
        "step_contain": "临时限制高风险应用访问，与业务确认业务依赖及替代方案。",
        "step_recover": "指导数据迁移至合规平台，或完成供应商安全评估后纳入白名单。",
        "step_review": "更新应用管理流程，建立 Shadow IT 报告与审批机制。",
        "dos": [
          "与业务充分沟通需求，提供合规替代方案。",
          "建立应用上线审批与定期资产盘点制度。"
        ],
        "donts": [
          "不要未先沟通就粗暴封禁，影响业务连续性。",
          "不要忽视数据迁移后的销毁与权限收回。"
        ],
        "pitfalls": [
          "仅关停服务未迁移数据，导致资料丢失。",
          "缺少持续监测，Shadow IT 很快再次出现。"
        ],
        "tips": [
          "引入 CASB 或 SSO 统一管理 SaaS。",
          "开展合规宣讲，鼓励员工主动报备新工具。"
        ],
        "resources": [
          {
            "label": "公司信息系统管理制度",
            "note": "了解应用备案、审批与风险等级要求"
          },
          {
            "label": "云访问安全代理（CASB）服务",
            "note": "获取未授权 SaaS 的使用统计"
          }
        ],
        "checklist_title": "Shadow IT 处置清单",
        "checklist": [
          "识别未授权应用与用户规模",
          "评估数据类型与合规风险",
          "制定迁移或关停计划并落实",
          "更新应用台账与培训流程"
        ]
      }
    }
  ]
)
# --- 谈判与协作类（career-negotiation） ---------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-vendor-contract-renewal",
      "title": "第一次与供应商谈续约",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["供应商管理", "合同谈判", "成本控制"],
      "keywords": ["供应商续约", "价格谈判", "服务水平协议", "风险条款"],
      "intro": "供应合同到期前首次谈续约，掌握数据与备选方案才能稳住价格与服务质量。",
      "stats": {
        "duration": "准备 1 周，谈判 1–2 轮",
        "cost": "0 元（视差旅或评估费用而定）",
        "difficulty": "中等",
        "safety": "遵守公司采购权限，保密报价与合规条款"
      },
      "focus": {
        "prep_notes": [
          "供应商历史交付数据与 KPI 表现",
          "市场报价、替代供应商与竞价结果",
          "公司审批流程、合同权限与合规要求"
        ],
        "step_open": "安排启动会议回顾合作成果与痛点，明确续约目标、时间表和双方联系人。",
        "step_present": "基于绩效数据提出价格、库存和服务水平的改进要求，说明双方收益与风险分担。",
        "step_handle": "对供应商的涨价或交期诉求提出反问，拿出替代方案、分阶段目标或附加价值换取让步。",
        "step_close": "确认共识条款，安排法务审阅合同并设定试运行/评估节点，留存会议纪要。",
        "dos": [
          "提前与财务确认预算上限、付款条件与税务影响。",
          "准备“必须/可谈/放弃”条款清单，掌握谈判节奏。"
        ],
        "donts": [
          "不要越权承诺额外业务量或授信额度。",
          "不要仅盯价格忽视服务、备货和违约赔偿条款。"
        ],
        "pitfalls": [
          "未做供应风险评估，续约后遇到断供或质量下降。",
          "谈判过程未存档，执行中对责任分工模糊。"
        ],
        "tips": [
          "携带第三方市场数据或竞价结果，增强议价筹码。",
          "设置季度评估或试用期，保留调整空间。"
        ],
        "resources": [
          {
            "label": "公司采购制度手册",
            "note": "了解审批节点、合规要求与合同模板"
          },
          {
            "label": "行业采购价格指数",
            "note": "掌握市场价格波动和竞争态势"
          }
        ],
        "checklist_title": "供应商续约谈判准备",
        "checklist": [
          "收集供应商绩效、投诉与风险记录",
          "对比市场报价并评估备选供应商",
          "确认预算、付款周期与合规底线",
          "准备会议议程与纪要模板，设定时间线"
        ]
      }
    },
    {
      "id": "first-cross-team-scope-negotiation",
      "title": "第一次跨团队明确项目边界",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["跨团队协作", "项目管理", "范围界定"],
      "keywords": ["项目边界", "责任矩阵", "跨部门协作", "OKR 对齐"],
      "intro": "面对项目职责不清或互相推诿时，首次牵头与友邻团队对齐范围和资源。",
      "stats": {
        "duration": "准备 3 天，会议 1–2 次",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "尊重对方目标，避免公开指责导致关系紧张"
      },
      "focus": {
        "prep_notes": [
          "现有责任矩阵、项目目标与 KPI",
          "对方团队资源状况与痛点",
          "历史冲突记录、决策背景和高层要求"
        ],
        "step_open": "发出议程邀请，提前分享问题清单和目标，营造共赢氛围。",
        "step_present": "用事实列出职责重叠或缺口，提出对宿主团队、对方团队的理想分工草案。",
        "step_handle": "倾听对方顾虑，针对人手、排期或绩效考核等障碍提出替代方案或联合指标。",
        "step_close": "整理责任矩阵（RACI）、更新里程碑并确认复盘时间，确保双方负责人签字或邮件确认。",
        "dos": [
          "先对接关键意见领袖，掌握他们的底线与诉求。",
          "将讨论焦点聚焦在用户价值或公司目标，而非个人喜好。"
        ],
        "donts": [
          "不要在会议中翻旧账或情绪化指责，专注解决方案。",
          "不要口头承诺超出团队能力的资源与指标。"
        ],
        "pitfalls": [
          "会议后未形成文档，造成理解偏差或执行落空。",
          "忽视后续复盘，问题在下个项目再次爆发。"
        ],
        "tips": [
          "使用可视化看板展示边界和接口，便于新人快速上手。",
          "邀请 PMO 或上级作为见证人，提高执行力。"
        ],
        "resources": [
          {
            "label": "RACI 模板",
            "note": "明确责任归属与沟通角色"
          },
          {
            "label": "公司项目管理手册",
            "note": "了解跨团队协作流程和升级路径"
          }
        ],
        "checklist_title": "跨团队对齐准备",
        "checklist": [
          "整理问题清单、数据与用户反馈证据",
          "了解对方团队结构与 KPI",
          "准备责任矩阵和目标草案",
          "会议后 24 小时内发送纪要与行动项"
        ]
      }
    },
    {
      "id": "first-client-scope-creep-negotiation",
      "title": "第一次与客户沟通需求膨胀",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["客户管理", "需求控制", "范围蔓延"],
      "keywords": ["范围蔓延", "变更控制", "客户谈判", "项目管理"],
      "intro": "面对客户不断追加需求时，首次通过谈判控制范围、保障交付与利润。",
      "stats": {
        "duration": "准备 2 天，沟通 1 次主会 + 跟进",
        "cost": "0 元",
        "difficulty": "较高",
        "safety": "保持专业语气，避免情绪化回应或私自承诺"
      },
      "focus": {
        "prep_notes": [
          "原合同/工作说明书中的范围与交付物",
          "新增需求的影响评估（成本、工期、风险）",
          "客户价值与可能的替代方案"
        ],
        "step_open": "向客户发送会议邀请，提前说明议题与需要准备的背景资料。",
        "step_present": "复盘原始范围与里程碑，量化新增需求对成本、工期、质量的影响。",
        "step_handle": "提出替代方案，如拆分版本、追加费用、延后上线或减少其他需求。",
        "step_close": "确认双方同意的变更方案，更新合同或变更单并同步项目团队。",
        "dos": [
          "用数据和案例说明影响，展示对客户业务的同理心。",
          "准备可选方案（加价、减项、延时），让客户参与决策。"
        ],
        "donts": [
          "不要直接拒绝或情绪化反应，应先理解真实需求场景。",
          "不要在未更新合同的情况下开始额外工作。"
        ],
        "pitfalls": [
          "口头承诺后未留书面记录，导致后续纠纷。",
          "忽视内部团队产能，外部答应后内部无法交付。"
        ],
        "tips": [
          "应用 MoSCoW、KANO 等优先级工具，与客户共创方案。",
          "会后将变更单同步到项目管理系统，确保所有人收到提醒。"
        ],
        "resources": [
          {
            "label": "变更控制流程模板",
            "note": "规范需求评估与审批步骤"
          },
          {
            "label": "客户成功团队经验库",
            "note": "参考类似案例的谈判策略与话术"
          }
        ],
        "checklist_title": "需求变更沟通步骤",
        "checklist": [
          "复盘原合同与交付范围",
          "评估新增需求对成本/工期的影响",
          "设计多个备选方案供客户选择",
          "更新变更单并同步团队执行"
        ]
      }
    },
    {
      "id": "first-remote-work-arrangement-negotiation",
      "title": "第一次与领导谈远程办公安排",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["远程办公", "弹性工作", "上级沟通"],
      "keywords": ["远程办公申请", "混合办公", "绩效评估", "工作安排"],
      "intro": "首次向主管提出远程或混合办公需求，确保方案兼顾产出与信任。",
      "stats": {
        "duration": "准备 2 天，沟通 30 分钟",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "遵守公司人事政策，提前了解审批权限"
      },
      "focus": {
        "prep_notes": [
          "公司政策、成功案例与审批流程",
          "自身岗位的可远程任务与关键交付物",
          "可量化的产出目标与沟通节奏"
        ],
        "step_open": "预约与主管的一对一，先强调当前贡献与希望优化的工作方式。",
        "step_present": "呈现远程办公的具体方案：工作时间表、交付节奏、会议参与方式与联络工具。",
        "step_handle": "回应主管对协作、保密或绩效的担忧，提供试行期或周报机制。",
        "step_close": "确认试行时长、评估指标与复盘时间，邮件记录结论并抄送 HR（如需）。",
        "dos": [
          "用数据展示过往交付稳定性，增强主管信心。",
          "提出固定汇报节奏，保证信息同步与反馈闭环。"
        ],
        "donts": [
          "不要以个人困难为唯一理由，应强调对团队的整体益处。",
          "不要忽视跨时区或会议协作需求，需要提前规划。"
        ],
        "pitfalls": [
          "没有明确指标导致试行期结束难以评估效果。",
          "忽略 IT/安全要求，远程访问权限未提前申请。"
        ],
        "tips": [
          "提供替代计划，如每月固定返岗日或共享工位安排。",
          "准备“失败预案”，说明若不适合将如何迅速恢复原模式。"
        ],
        "resources": [
          {
            "label": "公司远程办公政策 FAQ",
            "note": "了解申请条件、审批链路与保密要求"
          },
          {
            "label": "成功案例或导师经验分享",
            "note": "学习有效的沟通话术与产出衡量方式"
          }
        ],
        "checklist_title": "远程办公沟通准备",
        "checklist": [
          "梳理公司政策与审批流程",
          "列出可远程完成的任务与交付节奏",
          "制定可量化的绩效指标与沟通频率",
          "与主管确认试行周期和复盘节点"
        ]
      }
    },
    {
      "id": "first-equity-offer-counter",
      "title": "第一次与雇主谈判股权方案",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["薪酬谈判", "股权激励", "offer 管理"],
      "keywords": ["股权谈判", "期权", "限制性股票", "归属期"],
      "intro": "拿到含股权的 offer 后，首次谈判行权价格、归属期与保护条款，保障长期收益。",
      "stats": {
        "duration": "准备 1 周，沟通 2–3 轮",
        "cost": "0 元（如需律师咨询另计）",
        "difficulty": "较高",
        "safety": "注意保密协议与竞业限制，必要时咨询专业律师"
      },
      "focus": {
        "prep_notes": [
          "现有薪酬结构与市场股权激励水平",
          "公司估值、稀释情况与历史增资记录",
          "个人职业规划、风险承受能力和现金需求"
        ],
        "step_open": "与招聘方约定谈判时间，表达加入意愿并说明希望优化股权激励的原因。",
        "step_present": "提出期望的股权数量、行权价格、归属节奏及解锁条件，提供市场数据支持。",
        "step_handle": "针对公司提出的限制（如长归属期、绩效门槛）讨论替代方案或补充现金补偿。",
        "step_close": "确认双方认可的条款，要求在正式 offer 或股权协议中体现，并设定签署期限。",
        "dos": [
          "了解股权类型（期权/限制性股票）和退出机制，确保概念准确。",
          "明确试用期、离职、被裁对股权的影响，把关键条款写入协议。"
        ],
        "donts": [
          "不要只谈股份百分比，忽视估值与未来稀释。",
          "不要忽略税务与行权成本，必要时咨询专业人士。"
        ],
        "pitfalls": [
          "未要求书面文件，口头承诺后难以维权。",
          "忽视竞业或回购条款，离职后股权被低价回收。"
        ],
        "tips": [
          "提出阶段性归属或绩效里程碑，降低双方风险。",
          "与现金薪酬搭配，确保短期生活与长期收益平衡。"
        ],
        "resources": [
          {
            "label": "股权激励协议模板",
            "note": "了解常见条款、归属期与回购机制"
          },
          {
            "label": "专业律师或财务顾问",
            "note": "评估税务、法律风险及谈判策略"
          }
        ],
        "checklist_title": "股权谈判准备",
        "checklist": [
          "研究公司估值、股权池与历史融资情况",
          "明确期望的股权数量、行权价与归属期",
          "准备替代方案（现金补偿、晋升承诺等）",
          "要求在 offer 和股权协议中写明关键条款"
        ]
      }
    },
    {
      "id": "first-project-deadline-negotiation",
      "title": "第一次与领导调整项目上线期限",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["项目管理", "时间管理", "跨部门沟通"],
      "keywords": ["延期申请", "项目节奏", "风险评估", "上线计划"],
      "intro": "当项目出现风险时，首次向领导或客户申请调整上线期限，确保质量与团队健康。",
      "stats": {
        "duration": "准备 2 天，沟通 1 次主会 + 跟进",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "如涉及对外通告，需同步公关与法务，避免信息外泄"
      },
      "focus": {
        "prep_notes": [
          "当前项目进度与关键风险清单",
          "延期对质量、风险、客户满意度的影响分析",
          "可行的替代方案或阶段性交付计划"
        ],
        "step_open": "向领导提前发送风险报告，请求召开专门会议说明情况。",
        "step_present": "用数据展示现状，说明继续按原计划会带来的质量或合规风险。",
        "step_handle": "提出多套调整方案（延长时间、增加人手、缩减范围），并评估优缺点。",
        "step_close": "确认选定方案、负责人与对外沟通口径，更新项目计划与监控节奏。",
        "dos": [
          "提供风险模型或 burn-down chart，让管理层看到趋势与事实。",
          "提前沟通受影响的相关方（销售、客服），统一对外说法。"
        ],
        "donts": [
          "不要等到最后一刻才提出延期申请，增加信任成本。",
          "不要只提出问题没有备选方案，容易被认为缺乏掌控力."
        ],
        "pitfalls": [
          "延期后没有持续跟进导致再次延期。",
          "忽视合同或 SLA 约定的违约责任，未提前沟通赔偿方案。"
        ],
        "tips": [
          "同步提交“风险削减计划”，展示团队积极性。",
          "将延期原因归类（需求变更、依赖延迟等），为复盘积累数据。"
        ],
        "resources": [
          {
            "label": "项目风险评估模板",
            "note": "帮助量化风险概率与影响"
          },
          {
            "label": "公司项目治理流程",
            "note": "确认延期审批、对外公告与法律合规要求"
          }
        ],
        "checklist_title": "项目延期沟通清单",
        "checklist": [
          "收集当前进度与关键风险数据",
          "评估延期或替代方案的成本与收益",
          "提前协调受影响部门与客户联络人",
          "会议后更新项目计划并持续跟踪"
        ]
      }
    },
    {
      "id": "first-service-level-agreement-negotiation",
      "title": "第一次谈制定服务级别协议",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["SLA", "客户成功", "服务管理"],
      "keywords": ["服务级别协议", "响应时间", "赔偿条款", "运维保障"],
      "intro": "面对企业客户首次谈 SLA，明确响应时间、赔偿机制与升级流程。",
      "stats": {
        "duration": "准备 1 周，谈判 2 次",
        "cost": "0 元（可能涉及法律审阅费用）",
        "difficulty": "较高",
        "safety": "注意法律责任与赔偿上限，必要时请法务审核"
      },
      "focus": {
        "prep_notes": [
          "现有服务能力、团队排班与监控工具",
          "客户业务场景与风险承受范围",
          "行业常见 SLA 指标与赔偿模型"
        ],
        "step_open": "收集客户痛点与期望指标，双方预先交换草案与案例。",
        "step_present": "明确服务范围、响应时间、修复目标和监控方式，展示实现手段。",
        "step_handle": "对客户提出的高标准逐项评估成本，如超出能力则提出折中方案或附加费用。",
        "step_close": "确定指标、违约责任与升级流程，写入合同并安排上线演练。",
        "dos": [
          "邀请运维与技术负责人参与，确保指标可执行。",
          "设置监控与报告机制，承诺透明化的月度/季度报表。"
        ],
        "donts": [
          "不要承诺无法监测或无成本评估的数据指标。",
          "不要忽视假期、夜间值守的排班成本。"
        ],
        "pitfalls": [
          "SLA 指标与内部 KPI 脱节，执行时资源不足。",
          "未约定客户责任（如提供必要访问权），导致指标失衡。"
        ],
        "tips": [
          "引入分级服务（基础/高级），让客户按需选择。",
          "在协议中预留回顾周期，定期根据数据调整指标。"
        ],
        "resources": [
          {
            "label": "ITIL 服务管理指南",
            "note": "理解行业标准 SLA 指标与流程"
          },
          {
            "label": "公司法务/合规顾问",
            "note": "审核赔偿条款与责任界限"
          }
        ],
        "checklist_title": "SLA 谈判准备",
        "checklist": [
          "整理内部服务能力与监控手段",
          "收集客户业务场景及关键时段",
          "设计多个 SLA 档位与对应费用",
          "确认违约责任、升级流程与报告节奏"
        ]
      }
    },
    {
      "id": "first-freelance-rate-negotiation",
      "title": "第一次和客户谈自由职业报价",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["自由职业", "报价谈判", "客户沟通"],
      "keywords": ["自由职业报价", "按时计费", "需求澄清", "合同条款"],
      "intro": "拿到自由职业项目时，首次与客户谈价格、交付内容和付款节奏。",
      "stats": {
        "duration": "准备 2 天，谈判 1–2 次",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "确认合同与付款方式，避免垫资或拖欠"
      },
      "focus": {
        "prep_notes": [
          "个人能力、过往案例与基础时薪/日薪",
          "客户行业预算、项目价值与竞品定价",
          "合同条款（付款节点、版权归属、税费）"
        ],
        "step_open": "感谢客户信任，简要复述需求并确认目标与交付物。",
        "step_present": "说明报价结构（小时/阶段/套餐），强调经验价值和预估工时。",
        "step_handle": "对压价或加需求的请求提出替代方案，如分阶段交付、缩减范围或增加里程碑费用。",
        "step_close": "确认报价、交付、付款与版权条款，发送书面合同或报价单待客户签署。",
        "dos": [
          "展示作品集与案例，证明价值与专业度。",
          "在报价内写清包含与不包含的内容，避免需求蔓延。"
        ],
        "donts": [
          "不要轻易降价，可通过减少范围或分阶段满足预算。",
          "不要上线工作前不收定金，避免付款风险。"
        ],
        "pitfalls": [
          "未计入修改次数与沟通时间，导致低估工时。",
          "只与单个客户沟通，缺乏备选导致议价力弱。"
        ],
        "tips": [
          "准备不同层级的报价套餐，提供选择余地。",
          "建立报价与合同模板，提升专业度与效率。"
        ],
        "resources": [
          {
            "label": "自由职业者报价计算器",
            "note": "根据预期收入、工时与税费快速估价"
          },
          {
            "label": "自由职业合同模板",
            "note": "规范付款、版权与保密条款"
          }
        ],
        "checklist_title": "自由职业报价必做事项",
        "checklist": [
          "确认客户需求与交付范围",
          "估算工时并计算底线报价",
          "准备报价单与合同条款模板",
          "谈成后收取定金并启动项目"
        ]
      }
    },
    {
      "id": "first-stakeholder-priority-alignment",
      "title": "第一次协调多方需求优先级",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["利益相关方", "需求管理", "优先级"],
      "keywords": ["Stakeholder 对齐", "需求排序", "产品路线图", "决策会议"],
      "intro": "面对多位干系人同时提需求时，首次主持优先级对齐会议，找出平衡方案。",
      "stats": {
        "duration": "准备 3 天，会议 1 次",
        "cost": "0 元",
        "difficulty": "较高",
        "safety": "保持中立，避免站队或承诺超出权限的资源"
      },
      "focus": {
        "prep_notes": [
          "干系人名单、影响力与关键诉求",
          "产品愿景、业务指标与用户数据",
          "可用资源、团队产能与前置依赖"
        ],
        "step_open": "分别访谈关键干系人，了解业务目标与痛点，发送会前资料与议程。",
        "step_present": "在会议上展示数据与用户反馈，给出当前资源预算与可执行范围。",
        "step_handle": "运用优先级模型（RICE/ICE/KANO）引导讨论，针对冲突提出分阶段或实验方案。",
        "step_close": "确认排序结果、责任人和评估时间，记录未满足诉求及后续计划。",
        "dos": [
          "用统一的评分标准和事实数据，避免主观争执。",
          "会后发送纪要并标注下次回顾日期，保持透明。"
        ],
        "donts": [
          "不要当场否决某方诉求，可列入备选池并说明条件。",
          "不要忽视执行团队产能，导致排期无法兑现。"
        ],
        "pitfalls": [
          "只排优先级不定义验收标准，执行后难以评估成效。",
          "未同步与会外部人员，导致重复争议。"
        ],
        "tips": [
          "使用可视化路线图展示排序结果和里程碑。",
          "设置‘冷静期’或反馈渠道，让不同意见可持续输入。"
        ],
        "resources": [
          {
            "label": "产品优先级模型指南",
            "note": "学习 RICE、MoSCoW 等评分方法"
          },
          {
            "label": "公司战略目标与 OKR 文档",
            "note": "确保需求排序符合年度目标"
          }
        ],
        "checklist_title": "优先级对齐准备清单",
        "checklist": [
          "列出干系人诉求与关键指标",
          "整理用户数据与业务影响分析",
          "选择统一的优先级评估模型",
          "会议后发送纪要与复盘时间"
        ]
      }
    },
    {
      "id": "first-budget-increase-pitch",
      "title": "第一次为项目争取追加预算",
      "category": "职场与求职",
      "categoryId": "career-negotiation",
      "tags": ["预算申请", "商业论证", "高层沟通"],
      "keywords": ["预算追加", "ROI", "商业案例", "高层汇报"],
      "intro": "项目推进遇到资源瓶颈时，首次向管理层陈述追加预算的商业价值。",
      "stats": {
        "duration": "准备 1 周，汇报 30 分钟",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "确保数据准确、遵守公司财务审计要求"
      },
      "focus": {
        "prep_notes": [
          "项目现状、里程碑与资源缺口",
          "潜在收益或风险降低的量化数据",
          "可替代方案（缩减范围、阶段交付等）"
        ],
        "step_open": "预约管理层或预算委员会，提前发送简版商业案例与关键指标。",
        "step_present": "阐述现有成果与阻碍，展示追加预算后的 ROI、NPS 或风险减少数据。",
        "step_handle": "针对质疑准备数据备份，如财务测算、行业基准或客户反馈，提出分期拨付方案增强信任。",
        "step_close": "确认获批金额、使用范围与验收指标，同时说明若未获批的备选计划。",
        "dos": [
          "用图表突出投入与收益对比，让高层快速 grasp 重点。",
          "邀请关键合作部门背书，展示跨部门一致性。"
        ],
        "donts": [
          "不要夸大数据或忽略风险假设，应给出区间估计。",
          "不要只强调团队辛苦，应聚焦业务价值。"
        ],
        "pitfalls": [
          "未准备决策所需的财务模型或回收周期，被要求补资料。",
          "忽视后续跟踪，追加预算使用没有透明度。"
        ],
        "tips": [
          "附上阶段性路标，承诺在关键节点复盘投入产出。",
          "准备 2 页以内的执行摘要，方便管理层快速审批。"
        ],
        "resources": [
          {
            "label": "公司预算申请模板",
            "note": "符合财务审核格式与审批流程"
          },
          {
            "label": "行业基准数据或独立研究报告",
            "note": "用第三方数据支撑 ROI 预测"
          }
        ],
        "checklist_title": "预算追加陈述要点",
        "checklist": [
          "汇总现状、阻碍与待解决问题",
          "量化追加预算带来的收益或风险缓解",
          "设计多套方案及预算使用计划",
          "会后跟进审批结果并更新项目计划"
        ]
      }
    }
  ]
)
# --- 宿舍生活类（campus-dorm） ------------------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-dorm-move-out-inspection",
      "title": "第一次组织宿舍搬离验收",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍管理", "搬离", "验收"],
      "keywords": ["搬宿舍", "退房验收", "宿舍检查", "钥匙交接"],
      "intro": "期末搬离前组织首次宿舍验收，确保公共设施完好、卫生达标。",
      "stats": {
        "duration": "准备 3 天，现场验收 1 天",
        "cost": "0–200 元（清洁与修补工具）",
        "difficulty": "容易",
        "safety": "使用梯子和清洁用品时注意防滑、防化学刺激"
      },
      "focus": {
        "scenario": "毕业或调宿时的房间清点与设施交接",
        "materials": [
          "学校搬离验收清单",
          "手机或相机",
          "清洁与简易修补工具",
          "钥匙/门卡交接表"
        ],
        "partners": "宿舍长、楼管老师、保洁人员",
        "step_collect": "收集学校搬离要求与赔偿标准，统计各寝室遗留物与维修情况。",
        "step_plan": "编制验收日程和分工，提前通知室友准备自行清洁、打包并归还公物。",
        "step_execute": "按房间逐项检查家具、电器、卫生与钥匙，拍照记录并现场提醒整改。",
        "step_review": "整理验收表并请全员签字，向宿管提交结果并说明待处理事项。",
        "dos": [
          "验收前 48 小时发放清单，帮助室友自检与互助完成清洁。",
          "拍摄完好与损坏状态，建立图文档案避免后续争议。"
        ],
        "donts": [
          "不要突然夜间验收或强制收走物品，应与室友协商时间。",
          "不要擅自处理遗留物品，需确认所有成员意见或交由楼管处理。"
        ],
        "pitfalls": [
          "验收表未签字确认，导致责任不清或重复扣费。",
          "公共区域遗漏读取电表或清理垃圾，被收取额外费用。"
        ],
        "tips": [
          "将搬离流程制作成明信片或海报，张贴在宿舍楼公告栏提醒大家。",
          "准备共享工具箱（垃圾袋、胶带、标记笔），鼓励宿舍互相支援。"
        ],
        "resources": [
          {
            "label": "学生处宿舍搬离指引",
            "note": "了解官方验收标准、赔偿细则与时间安排"
          },
          {
            "label": "宿舍楼管中心服务热线",
            "note": "预约终检时间与钥匙交接方式"
          }
        ],
        "checklist_title": "宿舍搬离验收要点",
        "checklist": [
          "检查门锁、床架、桌椅等固定设施是否完好",
          "确认公共区域无垃圾和遗留私人物品",
          "读取水电表并拍照存档，核对充值记录",
          "收集钥匙、门卡并填写交接签收单"
        ]
      }
    },
    {
      "id": "first-dorm-energy-saving-plan",
      "title": "第一次制定宿舍节能公约",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍管理", "节能减排", "团队协作"],
      "keywords": ["宿舍节能", "用电管理", "公约制定", "积分奖励"],
      "intro": "以数据为基准，为宿舍制定首份节能公约，降低水电开支又兼顾舒适度。",
      "stats": {
        "duration": "准备 1 周，执行 1 个月",
        "cost": "0–100 元（打印与奖励）",
        "difficulty": "容易",
        "safety": "注意用电安全，避免频繁插拔导致火花或损耗"
      },
      "focus": {
        "scenario": "宿舍用水用电的节能计划与行为提醒",
        "materials": [
          "近三个月水电账单",
          "节能目标统计表",
          "提示海报与贴纸",
          "共用电器使用说明"
        ],
        "partners": "宿舍全体成员、楼栋节能志愿者、辅导员",
        "step_collect": "整理最近三个月用水用电数据，与同楼层平均值对比找出高耗时段。",
        "step_plan": "召集宿舍会议设定目标，列出空调温度、热水时段、插排集中管理等具体做法，并制作提示海报。",
        "step_execute": "张贴提示、设置节能打卡表，安排轮值检查空调、灯光与插座状态。",
        "step_review": "月底汇总用量变化，复盘执行成效并公布奖励或改进项。",
        "dos": [
          "将实时用量公示在宿舍白板或群公告，提醒大家关注数据。",
          "设计积分或小奖励机制，鼓励节能行为与经验分享。"
        ],
        "donts": [
          "不要制定无法执行的极端规定，应尊重休息与学习需求。",
          "不要忽视夏季或考试周的 comfort 需求，可设置弹性调整条款。"
        ],
        "pitfalls": [
          "仅在会议上口头约定，缺少后续记录与监督导致计划流于形式。",
          "忽略待机电器和充电器管理，节能效果不明显。"
        ],
        "tips": [
          "与楼栋节能竞赛挂钩，争取额外加分或表扬。",
          "使用智能插座或定时器，自动断电避免遗忘。"
        ],
        "resources": [
          {
            "label": "学校后勤节能办统计平台",
            "note": "查询宿舍楼水电用量与节能排名"
          },
          {
            "label": "学生会节能宣传资料",
            "note": "获取节能海报模板与案例分享"
          }
        ],
        "checklist_title": "宿舍节能执行表",
        "checklist": [
          "记录基线水电用量与费用",
          "确定节能目标与具体行为限制",
          "制作提醒海报和积分统计表",
          "月末复盘用量并公布改进计划"
        ]
      }
    },
    {
      "id": "first-dorm-quiet-hours-mediation",
      "title": "第一次制定宿舍夜间安静约定",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍公约", "沟通协调", "作息管理"],
      "keywords": ["宿舍噪音", "夜间安静", "公约制定", "冲突调解"],
      "intro": "针对夜间噪音、外来访客等冲突，首次制定宿舍安静约定并落实执行。",
      "stats": {
        "duration": "准备 3 天，执行 2 周观察",
        "cost": "0–50 元（耳塞、提示牌）",
        "difficulty": "中等",
        "safety": "沟通时保持尊重，避免激化矛盾或人身冲突"
      },
      "focus": {
        "scenario": "熄灯后噪音、语音通话或外带朋友扰宿",
        "materials": [
          "宿舍公约模板",
          "噪音记录表或二维码",
          "提示贴纸与门口告示",
          "备用耳塞或白噪音设备"
        ],
        "partners": "宿舍成员、楼层值班助理、辅导员",
        "step_collect": "匿名收集室友痛点与期望，记录具体时间段、噪音来源与影响。",
        "step_plan": "召集圆桌会讨论可接受的安静时段、访客规则与语音区，形成共识草案。",
        "step_execute": "张贴公约、设置噪音提醒卡，指定轮值提醒人并准备访客登记表。",
        "step_review": "两周后复盘执行情况，更新公约并向辅导员反馈持续冲突点。",
        "dos": [
          "用“我感受到……”等非指责表达描述问题，尊重彼此需求。",
          "设立‘安静提醒’暗号或贴纸，方便温和提醒不尴尬。"
        ],
        "donts": [
          "不要在宿舍群公开点名指责，冲动留言会放大矛盾。",
          "不要忽视特殊情况（备考、电话求助），需提供临时协调方案。"
        ],
        "pitfalls": [
          "公约内容太笼统，缺少具体时间与执行流程。",
          "只有部分人参会，未覆盖关键人员导致执行力不足。"
        ],
        "tips": [
          "将公约拍照发到宿舍群置顶，提醒大家随时查阅。",
          "引入‘安静奖励’或互助积分，强化积极行为。"
        ],
        "resources": [
          {
            "label": "学生发展中心沟通技巧工作坊",
            "note": "学习非暴力沟通与冲突调解技巧"
          },
          {
            "label": "宿管值班电话",
            "note": "遇到严重扰宿可求助第三方介入"
          }
        ],
        "checklist_title": "夜间安静公约执行表",
        "checklist": [
          "匿名收集诉求并整理会议议题",
          "确认安静时段、访客与通话规则",
          "张贴提示与设定提醒方式",
          "每两周复盘并记录改进行动"
        ]
      }
    },
    {
      "id": "first-dorm-shared-appliance-policy",
      "title": "第一次制定宿舍共用电器使用规范",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍管理", "电器安全", "共用物品"],
      "keywords": ["宿舍电器", "使用规范", "安全用电", "责任轮值"],
      "intro": "明确吹风机、电锅等共用电器的使用与保养规则，降低安全风险。",
      "stats": {
        "duration": "准备 4 天，执行 1 个月",
        "cost": "0–150 元（安全插排、定时器）",
        "difficulty": "容易",
        "safety": "注意功率限制与防潮，避免线路过载"
      },
      "focus": {
        "scenario": "共用电器借用、清洁与损坏责任分配",
        "materials": [
          "电器登记与预约表",
          "安全使用须知贴纸",
          "专用插线板/定时器",
          "清洁与收纳工具"
        ],
        "partners": "宿舍成员、宿舍长、楼管电工",
        "step_collect": "统计宿舍现有共用电器类型与功率，确认学校用电规定与禁限列表。",
        "step_plan": "制定预约/借用流程、清洁频率与损坏赔偿标准，设计可视化提醒标签。",
        "step_execute": "张贴使用须知，设置借用登记表并安排每周保养轮值。",
        "step_review": "每月检查设备状况与登记记录，评估是否需要增减电器或更新规则。",
        "dos": [
          "为高功率电器单独配置插座与定时器，避免线路过载。",
          "使用后立即清洁与归位，拍照上传群内作为完成记录。"
        ],
        "donts": [
          "不要跨宿舍借用或外借他人，避免责任不清。",
          "不要在湿手或通风差的环境使用电器，防止触电。"
        ],
        "pitfalls": [
          "未审批电器合法性，被查到后全宿舍断电处罚。",
          "登记表无人维护，损坏责任无法界定。"
        ],
        "tips": [
          "准备备用保险丝或电源线，出现故障可快速处理。",
          "将电器排班与卫生轮值结合，提高执行效率。"
        ],
        "resources": [
          {
            "label": "学校宿舍安全用电规定",
            "note": "确认可使用的电器功率与审批流程"
          },
          {
            "label": "楼栋电工维修电话",
            "note": "电器异常时第一时间报修或登记"
          }
        ],
        "checklist_title": "共用电器管理清单",
        "checklist": [
          "列出共用电器清单及功率",
          "制定借用、清洁与赔偿流程",
          "张贴安全须知与定时器提醒",
          "月度巡检并更新登记记录"
        ]
      }
    },
    {
      "id": "first-dorm-weekly-cleaning-roster",
      "title": "第一次建立宿舍公共区清洁轮值表",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍卫生", "轮值制度", "团队协作"],
      "keywords": ["宿舍打扫", "卫生轮值", "任务分配", "公共区管理"],
      "intro": "通过轮值表让卫生任务透明化，第一次让宿舍公共区维持稳定整洁。",
      "stats": {
        "duration": "准备 2 天，执行 1 个月",
        "cost": "0–60 元（清洁用品与日历）",
        "difficulty": "容易",
        "safety": "使用清洁剂时佩戴手套，注意地面防滑"
      },
      "focus": {
        "scenario": "卫生死角无人处理导致异味或扣分",
        "materials": [
          "清洁轮值表与日历贴",
          "清洁工具箱（抹布、消毒剂、垃圾袋）",
          "检查清单",
          "奖励或提醒贴纸"
        ],
        "partners": "宿舍成员、楼层卫生监督志愿者",
        "step_collect": "确认学校卫生考核标准，列出宿舍公共区域与高频任务。",
        "step_plan": "根据课程表安排轮值顺序，明确每日/每周需完成的清洁项目。",
        "step_execute": "张贴轮值表，配备统一清洁工具，并要求完成人签字或拍照上传。",
        "step_review": "每周检查落实情况，收集反馈并更新任务分配或工具补充。",
        "dos": [
          "根据课程与实习安排做弹性调整，避免任务与考试冲突。",
          "为完成最好的宿舍成员准备小奖励或表扬，提高积极性。"
        ],
        "donts": [
          "不要把卫生任务长期压在一人身上，需公平轮换。",
          "不要忽略垃圾分类与回收规定，防止被扣分。"
        ],
        "pitfalls": [
          "轮值表贴在不起眼位置，导致大家忘记检查。",
          "清洁工具缺失或损坏，影响执行效率。"
        ],
        "tips": [
          "建立微信群提醒，用表情包或打卡照片增加趣味性。",
          "与楼层卫生评比绑定，争取“文明宿舍”称号。"
        ],
        "resources": [
          {
            "label": "宿舍文明卫生评分细则",
            "note": "明确扣分点与检查频率，便于对照执行"
          },
          {
            "label": "后勤保洁物资领用点",
            "note": "定期补充垃圾袋与消毒剂"
          }
        ],
        "checklist_title": "宿舍卫生轮值清单",
        "checklist": [
          "列出每日/每周必做卫生任务",
          "制定公平的轮值顺序与替补机制",
          "准备统一的清洁工具与存放位置",
          "建立打卡反馈渠道并定期复盘"
        ]
      }
    },
    {
      "id": "first-dorm-maintenance-drive",
      "title": "第一次集中报修宿舍设施",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍报修", "设施维护", "信息收集"],
      "keywords": ["宿舍报修", "设施维护", "线上报修系统", "照片留存"],
      "intro": "集中梳理宿舍设施故障，首次批量提交报修并跟进进度。",
      "stats": {
        "duration": "准备 2 天，报修与跟进 1 周",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "遇到电器或漏水故障时注意断电、关阀，避免二次损坏"
      },
      "focus": {
        "scenario": "寝室内灯具、桌椅、插座等老化需统一报修",
        "materials": [
          "线上报修系统账号",
          "故障拍照工具",
          "报修问题汇总表",
          "跟进记录表"
        ],
        "partners": "宿舍成员、楼栋维修师傅、后勤报修中心",
        "step_collect": "逐项检查灯具、插座、门窗等设施，拍照记录故障并归类优先级。",
        "step_plan": "确定报修顺序与联系人，准备好房间号、故障描述、照片与可维修时间段。",
        "step_execute": "通过线上系统或电话提交报修工单，确认工单编号并分享给室友。",
        "step_review": "跟进维修结果，检查是否修复到位并在系统中评价或再次报修。",
        "dos": [
          "报修描述写清位置、故障状态与是否存在安全隐患。",
          "维修人员上门时保持现场干净，并准备照明方便操作。"
        ],
        "donts": [
          "不要自行改装线路或私拉电线，避免造成安全事故。",
          "不要忘记在系统关闭工单前验收，防止重复报修。"
        ],
        "pitfalls": [
          "仅口头报修未留下记录，后续工单难追踪。",
          "维修安排与大家课表冲突，师傅多次扑空。"
        ],
        "tips": [
          "在宿舍群置顶报修清单，提醒未完成的项目。",
          "整理常见报修类型和解决时效，为新生提供参考。"
        ],
        "resources": [
          {
            "label": "学校后勤报修平台",
            "note": "提交工单、查询进度与评价"
          },
          {
            "label": "楼栋维修值班电话",
            "note": "紧急情况或寒暑假可直接联系"
          }
        ],
        "checklist_title": "宿舍报修任务单",
        "checklist": [
          "拍照记录所有故障并分类优先级",
          "收集房间号与可上门时间",
          "提交报修并记录工单编号",
          "维修完成后验收并更新记录"
        ]
      }
    },
    {
      "id": "first-dorm-network-troubleshoot",
      "title": "第一次排查宿舍网络故障",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["网络故障", "技术支持", "自助排障"],
      "keywords": ["宿舍网络", "Wi-Fi 诊断", "路由器", "工单报修"],
      "intro": "当宿舍网络突然变慢或掉线时，首次组织排查并协调后勤解决。",
      "stats": {
        "duration": "准备 1 天，排查 1 晚",
        "cost": "0–80 元（备用网线、适配器）",
        "difficulty": "中等",
        "safety": "操作路由器时注意断电，避免使用破损网线"
      },
      "focus": {
        "scenario": "Wi-Fi 掉线、认证失败或多人同用带宽不足",
        "materials": [
          "网络排障清单",
          "备用网线与水晶头",
          "路由器/光猫重置说明",
          "测速与抓包工具 App"
        ],
        "partners": "宿舍成员、校园网客服、楼栋网络维护员",
        "step_collect": "记录故障时间、错误提示与受影响设备，测速并截图留存证据。",
        "step_plan": "按照排障清单检查线路、路由器设置与认证账号，安排分工执行。",
        "step_execute": "执行重启、更新固件、校验账号等步骤，必要时更换网线或恢复出厂设置。",
        "step_review": "整理排查过程与结果，如仍未恢复，携带记录提交报修工单。",
        "dos": [
          "先测试有线网络判断问题源头，再定位是否路由器或账号问题。",
          "保存拨号日志、报错截图，便于客服快速定位。"
        ],
        "donts": [
          "不要频繁重置设备导致配置丢失，确保备份账号与密码。",
          "不要私接无线路由或交换机超出功率，遵守学校网络政策。"
        ],
        "pitfalls": [
          "只排查单个设备忽视全局，导致重复故障。",
          "报修时描述模糊，客服无法远程诊断。"
        ],
        "tips": [
          "建立网络故障记录表，下次出现类似问题可快速复用方案。",
          "为学习和会议准备手机热点或校园 VPN 作为应急方案。"
        ],
        "resources": [
          {
            "label": "校园网服务大厅",
            "note": "查询报修工单、账号状态与流量统计"
          },
          {
            "label": "网络运维值班电话",
            "note": "紧急故障或认证失败可直接求助"
          }
        ],
        "checklist_title": "宿舍网络排障清单",
        "checklist": [
          "记录故障时间、提示信息与测速结果",
          "检查路由器、光猫与网线连接状态",
          "验证账号密码与设备接入数量限制",
          "未解决时提交工单并附日志截图"
        ]
      }
    },
    {
      "id": "first-dorm-sick-roommate-care",
      "title": "第一次照顾宿舍生病室友",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍互助", "健康照护", "生活技能"],
      "keywords": ["宿舍照护", "发烧请假", "物资准备", "就医陪同"],
      "intro": "当室友突发发烧或生病时，首次组织宿舍照护流程与医院陪同安排。",
      "stats": {
        "duration": "准备 1 天，照护 3–7 天",
        "cost": "50–200 元（常备药品与外卖）",
        "difficulty": "中等",
        "safety": "注意自身防护，必要时佩戴口罩、手套并通风"
      },
      "focus": {
        "scenario": "室友突发发烧或肠胃炎等短期疾病需要照料",
        "materials": [
          "基础药箱与体温计",
          "紧急联系人信息卡",
          "陪诊/请假流程清单",
          "消毒湿巾与垃圾袋"
        ],
        "partners": "宿舍成员、辅导员、校医院或附近医院",
        "step_collect": "了解室友症状、既往病史与过敏史，联系辅导员确认请假流程。",
        "step_plan": "分工安排采购药品、准备清淡餐食与垃圾处理，确定陪诊与夜间值班人员。",
        "step_execute": "按医嘱给药与测温，记录症状变化并保持宿舍通风、消毒。",
        "step_review": "病情稳定后总结经验，将备用物资清单与紧急联系人更新到宿舍手册。",
        "dos": [
          "提前备好常用药、体温计与口罩，确保每人知晓放置位置。",
          "与辅导员沟通病假与课程安排，帮助室友协调作业。"
        ],
        "donts": [
          "不要擅自给药或使用未经确认的偏方，需遵照医生建议。",
          "不要忽视高烧或呼吸困难等警示信号，应即时送医。"
        ],
        "pitfalls": [
          "未记录药物使用时间，导致重复服药或漏服。",
          "忽视垃圾分类与清理，增加二次感染风险。"
        ],
        "tips": [
          "制作宿舍应急联系表（辅导员、校医院、家长），贴在门后方便查找。",
          "建立“照护轮值表”，避免某位室友长期熬夜照顾。"
        ],
        "resources": [
          {
            "label": "学校校医院值班电话",
            "note": "咨询症状、挂号与陪诊流程"
          },
          {
            "label": "宿舍心理委员或朋辈辅导员",
            "note": "关注病中情绪，提供心理支持"
          }
        ],
        "checklist_title": "宿舍照护准备清单",
        "checklist": [
          "确认病情、过敏史与紧急联系人",
          "准备药箱、体温计、口罩等防护物资",
          "安排陪诊、买药和请假分工",
          "每日记录体温与用药，定时通风消毒"
        ]
      }
    },
    {
      "id": "first-dorm-storage-rotation",
      "title": "第一次整理宿舍储物与换季收纳",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍整理", "换季收纳", "空间管理"],
      "keywords": ["宿舍收纳", "储物计划", "换季", "共享空间"],
      "intro": "在换季前首次规划宿舍收纳与物品轮换，让公共空间保持整洁。",
      "stats": {
        "duration": "准备 2 天，整理 1 天",
        "cost": "0–120 元（收纳盒、标签）",
        "difficulty": "容易",
        "safety": "搬动大件时注意配合，避免砸伤或跌落"
      },
      "focus": {
        "scenario": "换季衣物、行李与公共物品占用空间",
        "materials": [
          "收纳箱与真空压缩袋",
          "标签机或彩色贴纸",
          "共享物品登记表",
          "垃圾分类袋"
        ],
        "partners": "宿舍成员、楼层值班阿姨（寄存咨询）",
        "step_collect": "统计每人换季物品、公共物资与闲置物品，评估可用储物空间。",
        "step_plan": "划分储物区域（上铺、床下、公共柜），约定标签颜色与摆放顺序。",
        "step_execute": "同步整理、拍照记录标签位置，清理不再使用的物品安排转赠或回收。",
        "step_review": "建立共享物品清单与借用规则，约定下一次整理时间与负责人。",
        "dos": [
          "标签上写明姓名与内容，方便快速找到需要的物品。",
          "为常用物品留出易取空间，减少翻找造成的凌乱。"
        ],
        "donts": [
          "不要将食物或易变质物品长期堆放在高温、潮湿处。",
          "不要擅自移动他人物品或丢弃未确认的物件。"
        ],
        "pitfalls": [
          "收纳盒尺寸不合适，占用反而更多空间。",
          "未做好共享物品登记，借用频繁导致遗失。"
        ],
        "tips": [
          "将换季物品按“本季”“下季”“偶尔使用”分区，结合颜色标签快速识别。",
          "对比线上收纳案例，学习折叠、竖放等节省空间技巧。"
        ],
        "resources": [
          {
            "label": "宿舍整理达人分享视频",
            "note": "获取折叠、收纳与标签设计灵感"
          },
          {
            "label": "学校寄存服务或快递站",
            "note": "临时存放大件物品，释放宿舍空间"
          }
        ],
        "checklist_title": "宿舍换季整理清单",
        "checklist": [
          "统计换季与闲置物品数量",
          "规划储物分区与标签颜色",
          "同步整理、拍照记录最终摆放",
          "更新共享物品清单与借用规则"
        ]
      }
    },
    {
      "id": "first-dorm-safety-spotcheck",
      "title": "第一次开展宿舍安全自查巡检",
      "category": "校园生活",
      "categoryId": "campus-dorm",
      "tags": ["宿舍安全", "隐患排查", "应急管理"],
      "keywords": ["宿舍安全检查", "隐患整改", "巡检记录", "安全教育"],
      "intro": "在学期中主动巡检宿舍安全隐患，完善整改和应急联系机制。",
      "stats": {
        "duration": "准备 3 天，巡检 1 天",
        "cost": "0–80 元（安全标签、收纳材料）",
        "difficulty": "容易",
        "safety": "检查电器时务必断电，远离水源与易燃物"
      },
      "focus": {
        "scenario": "宿舍存在私拉电线、堆放杂物等安全隐患",
        "materials": [
          "宿舍安全检查表",
          "绝缘胶带与理线工具",
          "灭火器与逃生路线图",
          "整改记录表"
        ],
        "partners": "宿舍成员、楼栋安全员、辅导员",
        "step_collect": "学习宿舍安全手册，列出重点排查项（电器、通道、消防器材）。",
        "step_plan": "划分检查区域与责任人，准备整改所需工具并确认时间。",
        "step_execute": "按清单检查线路、插座、灭火器与逃生通道，现场整改可处理的问题。",
        "step_review": "汇总隐患、标注整改期限，并与辅导员确认复查时间与反馈方式。",
        "dos": [
          "检查完毕后拍照存档，作为整改前后的对比。",
          "为高风险项目设置明显提示，提醒大家保持警觉。"
        ],
        "donts": [
          "不要在检查时随意移动他人物品，需提前告知并征得同意。",
          "不要忽视电气异味或发热，发现异常应立即断电并报修。"
        ],
        "pitfalls": [
          "只做一次行动，缺乏复查导致隐患反弹。",
          "整改责任未明确，回访时无人跟进。"
        ],
        "tips": [
          "制作安全提示卡贴在插排和门口，养成随手检查习惯。",
          "邀请楼栋安全员分享灭火器使用和逃生要领，提升应对能力."
        ],
        "resources": [
          {
            "label": "学校保卫处宿舍安全手册",
            "note": "掌握重点隐患与整改要求"
          },
          {
            "label": "消防安全值班电话",
            "note": "如遇火情或高风险情况及时求助"
          }
        ],
        "checklist_title": "宿舍安全巡检清单",
        "checklist": [
          "检查插座、延长线与大功率电器使用情况",
          "确认灭火器、应急灯和逃生通道畅通",
          "清理堆放物和易燃物，保持通风",
          "记录隐患整改期限与责任人"
        ]
      }
    }
  ]
)



BASE_TOPICS.extend(
  [
    {
      "id": "first-madrid-trademark-application",
      "title": "第一次提交马德里商标国际申请",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["国际商标", "马德里体系", "知识产权"],
      "keywords": ["涉外商标", "国际注册", "原属局", "优先期"],
      "intro": "计划拓展海外市场时，首次通过马德里体系提交国际商标申请，集中覆盖多国。",
      "stats": {
        "duration": "准备 3–4 周，官方审查 12–18 个月",
        "cost": "官方费 3000 瑞郎起（依指定国家而定）",
        "difficulty": "较高",
        "safety": "基础商标五年内被撤销将牵连国际注册，需确保权利稳定"
      },
      "focus": {
        "scope": "基于国内商标向多个马德里成员国申请保护",
        "materials": [
          "基础商标注册证或受理通知书",
          "尼斯分类商品/服务列表",
          "申请人身份证明与委托书",
          "指定国家清单与费用预算"
        ],
        "office": "国家知识产权局商标局与 WIPO 国际局",
        "risks": [
          "基础商标处于异议或驳回阶段可能导致国际申请被中止",
          "指定国家遗漏核心市场，后续追加成本更高"
        ],
        "timeline": "原属局形式审查后约 2 个月转交 WIPO，各指定国再进行实审",
        "quality_tip": "提前核查基础商标分类与使用情况，必要时同步提交新的国内申请。",
        "communication_tip": "与海外代理保持信息同步，了解各国补正、语言和续展要求。",
        "pitfalls": [
          "费用计算错误导致申请退回",
          "分类描述不规范被要求补正"
        ],
        "tips": [
          "使用 WIPO 费用计算器估算预算",
          "设置续展提醒管理国际注册期限"
        ],
        "resources": [
          {
            "label": "WIPO 马德里体系指南",
            "note": "下载申请表与操作说明"
          },
          {
            "label": "中国商标网涉外服务平台",
            "note": "了解原属局受理流程"
          }
        ],
        "checklist_title": "马德里国际申请清单",
        "checklist": [
          "确认基础商标状态与分类",
          "选择指定国家并计算费用",
          "提交国际申请并监控补正",
          "记录续展与变更提醒"
        ]
      }
    },
    {
      "id": "first-patent-priority-claim",
      "title": "第一次主张专利优先权",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["专利申请", "优先权", "国际布局"],
      "keywords": ["巴黎公约", "优先权证明", "补交期限", "涉外专利"],
      "intro": "准备在国外提交专利时，首次在国内申请中主张优先权，延续首次申请日。",
      "stats": {
        "duration": "准备 2 周，需在 12 个月内完成",
        "cost": "官费 80–200 元",
        "difficulty": "中等",
        "safety": "逾期无补救措施，必须严格计算优先期"
      },
      "focus": {
        "scope": "利用巴黎公约优先期，在后续申请中沿用首次申请日期",
        "materials": [
          "首次申请受理通知书或证书",
          "优先权证明及译文",
          "优先权声明表",
          "申请人身份证明与委托书"
        ],
        "office": "国家知识产权局及目标国家专利局",
        "risks": [
          "申请人主体不一致导致优先权无效",
          "补交期限内未提交证明文件"
        ],
        "timeline": "首次申请日起 12 个月内提交后续申请并声明优先权",
        "quality_tip": "使用 WIPO DAS 获取电子证明，降低邮寄时间风险。",
        "communication_tip": "与海外代理同步受理号格式与补交要求，防止信息遗漏。",
        "pitfalls": [
          "声明信息填写错误影响受理",
          "忽视共同申请人签名或授权"
        ],
        "tips": [
          "建立优先期提醒日历管理多个项目",
          "同步准备翻译件保持一致性"
        ],
        "resources": [
          {
            "label": "国家知识产权局优先权指南",
            "note": "掌握声明格式与注意事项"
          },
          {
            "label": "WIPO DAS 平台",
            "note": "在线调取优先权证明"
          }
        ],
        "checklist_title": "专利优先权申报清单",
        "checklist": [
          "记录首次申请日期与受理号",
          "准备优先权证明与译文",
          "提交新申请并声明优先权",
          "按期补交证明并确认受理"
        ]
      }
    },
    {
      "id": "first-industrial-design-overseas-filing",
      "title": "第一次向海外提交外观设计申请",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["外观设计", "国际申请", "海牙体系"],
      "keywords": ["设计专利", "多国保护", "图样制作", "优先权"],
      "intro": "产品出海前，首次通过海牙体系或当地代理提交外观设计申请，保护外观权。",
      "stats": {
        "duration": "准备 3–4 周，审查 6–12 个月",
        "cost": "官方费 1500 瑞郎起（依指定国与设计数量）",
        "difficulty": "较高",
        "safety": "需在公开展示前完成申请，避免新颖性失效"
      },
      "focus": {
        "scope": "为产品外观在多国申请保护，防止抄袭或仿冒",
        "materials": [
          "多视角外观图与线稿",
          "洛迦诺分类与设计说明",
          "申请人身份证明与委托书",
          "优先权文件（若主张）"
        ],
        "office": "WIPO 海牙体系或指定国家专利局",
        "risks": [
          "图样背景复杂或比例不一致被驳回",
          "指定国家遗漏关键市场"
        ],
        "timeline": "提交后约 6 个月收到形式审查，随后各国实质审查",
        "quality_tip": "聘请专业绘图团队保证图样质量和统一尺寸。",
        "communication_tip": "与设计、市场团队沟通保密时间，避免提前发布。",
        "pitfalls": [
          "单个申请包含差异过大的设计不被受理",
          "忽视续展费用导致权利中断"
        ],
        "tips": [
          "关键市场可同步提交本地申请",
          "使用表格管理续展时间与国家列表"
        ],
        "resources": [
          {
            "label": "WIPO 海牙用户指南",
            "note": "了解图样与费用要求"
          },
          {
            "label": "洛迦诺分类检索",
            "note": "确认正确分类号"
          }
        ],
        "checklist_title": "外观设计国际申请清单",
        "checklist": [
          "准备标准化的多视角图样",
          "确认目标国家与预算",
          "提交申请并跟进补正",
          "计划续展与维权步骤"
        ]
      }
    },
    {
      "id": "first-copyright-collective-filing",
      "title": "第一次加入著作权集体管理组织",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["著作权", "集体管理", "版权分配"],
      "keywords": ["音乐版权", "授权收益", "入会指南", "报酬分配"],
      "intro": "作品上线前，首次办理集体管理登记，委托机构代收使用费并分配收益。",
      "stats": {
        "duration": "准备 1–2 周，审核 30 个工作日内",
        "cost": "0–500 元（公证/邮寄）",
        "difficulty": "中等",
        "safety": "明确授权范围与分配规则，避免重复授权"
      },
      "focus": {
        "scope": "授权集体管理组织统一许可并收取报酬",
        "materials": [
          "作品登记证书或原创证明",
          "创作者身份证明与收款账号",
          "作品目录与授权范围说明",
          "委托协议与补充条款"
        ],
        "office": "中国音著协、中演协等集体管理机构",
        "risks": [
          "授权期限模糊，后续调整困难",
          "未按要求填报使用数据导致收益漏记"
        ],
        "timeline": "提交材料后机构审核并签约，列入分配计划",
        "quality_tip": "仔细核对收益分配周期和税费扣缴规则。",
        "communication_tip": "与合作平台同步授权信息，避免重复授权。",
        "pitfalls": [
          "新增作品未及时更新目录",
          "忽视税务申报导致收益延迟"
        ],
        "tips": [
          "建立作品台账按季度更新",
          "定期对账并保存收益记录"
        ],
        "resources": [
          {
            "label": "国家版权局集体管理组织目录",
            "note": "核实合法组织"
          },
          {
            "label": "著作权集体管理入会指南",
            "note": "下载申请表与办事说明"
          }
        ],
        "checklist_title": "集体管理入会清单",
        "checklist": [
          "准备作品与身份材料",
          "填写授权协议与作品目录",
          "提交申请并完成验证",
          "定期更新作品与收益记录"
        ]
      }
    },
    {
      "id": "first-patent-license-recordation",
      "title": "第一次办理专利许可备案",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["专利许可", "备案", "知识产权运营"],
      "keywords": ["许可合同", "备案通知", "收益分配", "质押限制"],
      "intro": "与合作方签署专利许可后，首次向专利局备案合同，保障合同效力并利于维权。",
      "stats": {
        "duration": "准备 1 周，备案 10 个工作日内",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "合同需符合反垄断和技术许可规定"
      },
      "focus": {
        "scope": "备案专利许可合同，确立对抗第三人的效力",
        "materials": [
          "专利许可合同与附件",
          "专利证书或登记簿摘录",
          "双方主体资格证明",
          "备案申请表与电子文件"
        ],
        "office": "国家知识产权局专利局许可备案处",
        "risks": [
          "合同含排他条款可能触发反垄断审查",
          "共有专利未取得全部权利人同意"
        ],
        "timeline": "审核通过后发放备案通知书，用于对外证明",
        "quality_tip": "明确许可范围、期限、地域及技术改进归属。",
        "communication_tip": "与财务部门同步许可收入核算和发票开具计划。",
        "pitfalls": [
          "许可变更或终止未及时注销备案",
          "缺少电子备份，难以追溯"
        ],
        "tips": [
          "使用网上办事平台提交，提高效率",
          "定期复核备案状态，确保信息准确"
        ],
        "resources": [
          {
            "label": "专利许可备案指南",
            "note": "了解申请节点与材料要求"
          },
          {
            "label": "典型许可合同范本",
            "note": "参考条款设置与风险提示"
          }
        ],
        "checklist_title": "专利许可备案清单",
        "checklist": [
          "核对专利权状态与共有情况",
          "准备合同、证明与申请表",
          "提交备案并关注通知书",
          "许可变更或终止及时更新"
        ]
      }
    },
    {
      "id": "first-trademark-renewal-online",
      "title": "第一次在线办理商标续展",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["商标续展", "在线办理", "知识产权"],
      "keywords": ["续展期限", "宽展期", "电子签章", "缴费凭证"],
      "intro": "十年有效期将届满时，首次在商标局网上服务系统完成续展。",
      "stats": {
        "duration": "准备 3 天，审查 6 个月内",
        "cost": "官费 1000 元/件",
        "difficulty": "容易",
        "safety": "错过宽展期需重新申请，成本更高"
      },
      "focus": {
        "scope": "延长商标权有效期 10 年，保持持续使用权",
        "materials": [
          "商标注册证扫描件",
          "续展申请表与委托书",
          "电子签章或 UKEY",
          "缴费凭证"
        ],
        "office": "中国商标网网上服务系统",
        "risks": [
          "宽展期内未续展导致权利终止",
          "系统操作错误引发驳回"
        ],
        "timeline": "有效期届满前 12 个月至到期当日均可办理，宽展期 6 个月需加倍费用",
        "quality_tip": "提前测试浏览器环境与签章驱动，避开系统高峰。",
        "communication_tip": "与市场团队沟通续展后的品牌使用计划。",
        "pitfalls": [
          "续展后未更新授权文件和合作合同",
          "错过宽展期导致权利中断"
        ],
        "tips": [
          "建立商标续展台账，标记负责人和提醒日期",
          "若需更新图样，应另行提交新申请而非在续展中修改"
        ],
        "resources": [
          {
            "label": "商标续展常见问题",
            "note": "了解宽展期与补救措施"
          },
          {
            "label": "中国商标网帮助中心",
            "note": "获取系统操作指南"
          }
        ],
        "checklist_title": "商标续展执行清单",
        "checklist": [
          "核对续展截止日期并设置提醒",
          "准备注册证与电子签章",
          "在线提交续展并保存凭证",
          "更新内部授权与档案"
        ]
      }
    },
    {
      "id": "first-ip-due-diligence-checklist",
      "title": "第一次编制知识产权尽调清单",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["知识产权", "尽职调查", "投融资"],
      "keywords": ["IP 尽调", "权利链", "质押查询", "合规披露"],
      "intro": "企业投融资或并购前，首次建立知识产权尽调台账，确保权利链清晰可证。",
      "stats": {
        "duration": "准备 2 周，整理 4 周",
        "cost": "500–5000 元（律师或代理费用）",
        "difficulty": "中等",
        "safety": "涉及商业秘密时需签署保密协议"
      },
      "focus": {
        "scope": "梳理专利、商标、著作权、域名等资产的权属与风险",
        "materials": [
          "各类 IP 证书与申请文件",
          "许可、转让、质押合同",
          "诉讼与行政处罚记录",
          "员工保密与竞业协议"
        ],
        "office": "内部 IP 部门协调律师和代理人",
        "risks": [
          "权属链断裂或质押未披露影响估值",
          "存在重大侵权纠纷或诉讼"
        ],
        "timeline": "尽调回复一般 2–6 周，需满足投资方时间表",
        "quality_tip": "建立电子索引和共享盘，标注敏感等级和访问权限。",
        "communication_tip": "指定单一联系人集中答疑，避免重复提供材料。",
        "pitfalls": [
          "忽视软件、域名等无形资产的续费与权属",
          "文档更新滞后导致披露不准确"
        ],
        "tips": [
          "结合年度内审同步更新资产台账",
          "提前核查质押与许可状态，避免信息冲突"
        ],
        "resources": [
          {
            "label": "IP 尽调清单模板",
            "note": "参考披露目录与格式"
          },
          {
            "label": "知识产权质押登记系统",
            "note": "查询质押、变更与许可记录"
          }
        ],
        "checklist_title": "知识产权尽调清单",
        "checklist": [
          "分类整理各类 IP 资产",
          "收集授权、诉讼与质押资料",
          "建立电子索引与访问控制",
          "定期更新并补齐缺失文件"
        ]
      }
    },
    {
      "id": "first-ip-evidence-preservation",
      "title": "第一次办理侵权证据保全公证",
      "category": "证件与政务",
      "categoryId": "civic-ip",
      "tags": ["证据保全", "公证", "侵权维权"],
      "keywords": ["公证取证", "电商侵权", "证据链", "司法存证"],
      "intro": "维权前首次办理公证取证，确保证据具备诉讼效力。",
      "stats": {
        "duration": "准备 3 天，公证 7–10 个工作日",
        "cost": "500–2000 元",
        "difficulty": "中等",
        "safety": "严格遵循公证流程，避免证据无效"
      },
      "focus": {
        "scope": "对侵权网页、实物或广告进行公证保全，为诉讼或投诉提供证据",
        "materials": [
          "权属证明（商标/专利/版权证书）",
          "侵权线索截图或实物",
          "公证申请书与委托书",
          "取证脚本与费用票据"
        ],
        "office": "公证处或司法行政取证中心",
        "risks": [
          "流程不规范导致证据被法院否认",
          "取证不及时，侵权页面下架"
        ],
        "timeline": "公证处受理后安排取证，通常 3–5 个工作日完成",
        "quality_tip": "与律师制定取证脚本，包含网址路径、操作流程与录屏方式。",
        "communication_tip": "取证完成后及时向电商平台/监管部门投诉，形成闭环证据链。",
        "pitfalls": [
          "自行截图缺乏可信度，未做公证",
          "未保留快递包装、发票等辅助证据"
        ],
        "tips": [
          "准备 U 盘或云盘存放公证视频，方便提交",
          "持续侵权可定期复查取证建立时间链"
        ],
        "resources": [
          {
            "label": "公证处知识产权取证指南",
            "note": "了解办事流程与注意事项"
          },
          {
            "label": "电商平台知识产权投诉中心",
            "note": "配合公证证据快速下架侵权链接"
          }
        ],
        "checklist_title": "侵权证据保全清单",
        "checklist": [
          "准备权属证明与侵权线索",
          "预约公证并提交申请材料",
          "配合完成线上/线下取证",
          "存档公证书并推进维权流程"
        ]
      }
    }
  ]
)

# --- 求职面试类（career-interview） ------------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-video-interview-setup",
      "title": "第一次准备远程视频面试",
      "category": "职场与求职",
      "categoryId": "career-interview",
      "tags": ["视频面试", "远程求职", "设备调试"],
      "keywords": ["视频面试", "线上面试", "背景布置", "设备调试", "网络测试"],
      "intro": "提前测试设备、布置环境并掌握线上礼仪，让第一次远程视频面试稳定专业。",
      "stats": {
        "duration": "准备 2–3 天，面试 30–60 分钟",
        "cost": "0–200 元（补光、耳机等设备）",
        "difficulty": "中等",
        "safety": "注意摄像头取景范围与隐私信息安全"
      },
      "focus": {
        "prep": [
          "确认面试平台与登录方式，更新电脑系统、摄像头、麦克风和会议账号。",
          "布置安静明亮的背景，准备补光灯、降噪耳机、备用电源与移动热点。",
          "预约测试，与朋友或同事进行全程彩排，检查屏幕共享和文档权限。"
        ],
        "steps": [
          {
            "title": "核对流程",
            "detail": "阅读 HR 提供的议程、面试官名单与会议链接，设置日历提醒并准备紧急联系方式。"
          },
          {
            "title": "调试设备",
            "detail": "提前 24 小时完成软硬件更新，测试摄像头构图、音质和网络带宽，确保光线均匀。"
          },
          {
            "title": "彩排演练",
            "detail": "模拟开场自我介绍、作品展示和 STAR 回答，截屏检查画面效果并优化手势与视线。"
          },
          {
            "title": "上线面试",
            "detail": "提前 5 分钟进入会议室，关闭干扰通知，面试中适度点头回应并主动记录跟进事项。"
          }
        ],
        "dos": [
          "准备备用方案，包括第二台设备、电话拨入与同步 PPT 的链接。",
          "将手机设为勿扰模式并告知家人安排，避免突发噪音或闯入。"
        ],
        "donts": [
          "不要使用杂乱背景或逆光环境，必要时开启虚化或背景板。",
          "不要边看手机或四处张望，保持镜头高度与目光稳定。"
        ],
        "pitfalls": [
          "临时更新系统或安装插件导致无法进会，应提前锁定版本并完成测试。",
          "忽视网络负载，家人同时看视频造成卡顿，建议预约独占时间段。"
        ],
        "tips": [
          "在屏幕后粘贴关键词卡片，帮助回答逻辑清晰又不露痕迹。",
          "把面试记录表放在手边，结束后立即补充反馈和待办。"
        ],
        "resources": [
          {
            "label": "远程面试礼仪清单",
            "note": "熟悉线上沟通注意事项"
          },
          {
            "label": "常见视频面试平台测试页",
            "note": "提前检查摄像头、麦克风与带宽"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "远程视频面试检查表",
            "body": [
              "会议链接与 HR 紧急联系方式",
              "电脑、摄像头、耳机、备用电源与移动热点",
              "PPT/作品演示授权并预打开需要展示的文件",
              "房间门窗关闭、手机静音、背景整洁"
            ]
          }
        ]
      }
    },
    {
      "id": "first-technical-panel-interview",
      "title": "第一次参加技术面试小组答辩",
      "category": "职场与求职",
      "categoryId": "career-interview",
      "tags": ["技术面试", "面试准备", "系统设计"],
      "keywords": ["技术面", "系统设计", "代码题", "面试官分工", "复盘"],
      "intro": "梳理题库、准备案例和复盘话术，让第一次技术面试小组答辩更沉着。",
      "stats": {
        "duration": "准备 1–2 周，当天 2–3 小时",
        "cost": "0–300 元（题库、白板工具）",
        "difficulty": "较高",
        "safety": "遵守面试保密协议，勿泄露公司机密代码"
      },
      "focus": {
        "prep": [
          "根据 JD 整理核心技术栈，复习算法、系统设计、性能优化与安全等高频问题。",
          "搭建本地样板工程、白板工具和在线绘图，准备可分享的架构图与数据指标。",
          "安排模拟面试，熟悉项目故事、失败经历与反问问题，记录反馈持续迭代。"
        ],
        "steps": [
          {
            "title": "制定复习计划",
            "detail": "按模块拆解知识点，设置每日题量与系统设计演练节奏，避免临时抱佛脚。"
          },
          {
            "title": "建立案例库",
            "detail": "整理 5–6 个项目案例，突出挑战、解决方案与量化结果，并准备可视化材料。"
          },
          {
            "title": "现场表现",
            "detail": "听清面试官角色，必要时确认提问意图；回答时用 STAR 或 PREP 结构保证逻辑。"
          },
          {
            "title": "复盘跟进",
            "detail": "记录问题与待改进点，48 小时内发送感谢邮件或补充材料，展示专业度。"
          }
        ],
        "dos": [
          "明确每位面试官关注点，提前准备对应深挖问题与补充细节。",
          "必要时主动写出伪代码或画图解释思路，帮助对方理解。"
        ],
        "donts": [
          "不要对不会的问题强行作答，可坦诚说明并展示思考方向。",
          "不要否定前同事或公司，聚焦事实与收获。"
        ],
        "pitfalls": [
          "忽视行为面问题，只准备技术细节，导致软技能表现不足。",
          "项目案例过多但缺乏亮点，建议提前拆出最能体现价值的两个故事。"
        ],
        "tips": [
          "准备纸质笔记或 ipad，面试中快速列大纲再展开回答。",
          "与朋友互换面试官角色，体验被追问的节奏并优化表达。"
        ],
        "resources": [
          {
            "label": "技术面试题库整理",
            "note": "按语言与岗位筛选高频题"
          },
          {
            "label": "系统设计画图工具",
            "note": "练习在白板或在线工具中演示架构"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "技术面试随身清单",
            "body": [
              "岗位 JD 与技能矩阵",
              "项目案例亮点与量化指标",
              "常见反问问题与公司调研笔记",
              "面试当天行程与联系信息"
            ]
          }
        ]
      }
    },
    {
      "id": "first-behavioral-story-bank",
      "title": "第一次搭建行为面试故事库",
      "category": "职场与求职",
      "categoryId": "career-interview",
      "tags": ["行为面试", "STAR 故事", "经验复盘"],
      "keywords": ["行为面试", "STAR", "故事库", "能力模型", "复盘"],
      "intro": "梳理关键经历、用 STAR 格式写作并练习输出，让第一次行为面故事库经得起追问。",
      "stats": {
        "duration": "准备 3–5 天，持续迭代更新",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "隐藏敏感信息，避免披露商业机密或个人隐私"
      },
      "focus": {
        "prep": [
          "收集过去两年的项目、团队协作、冲突解决等体验，标注个人角色与成果。",
          "查阅目标公司的胜任力模型或常见行为提问，确定需要覆盖的能力维度。",
          "使用 STAR 模板撰写初稿，邀请朋友或导师审阅，补充量化数据。"
        ],
        "steps": [
          {
            "title": "列出关键情境",
            "detail": "将经历按问题解决、跨部门协作、领导力等标签分类，确保覆盖面广。"
          },
          {
            "title": "编写故事脚本",
            "detail": "每个故事控制在 2 分钟内，突出行动与结果，对齐岗位价值。"
          },
          {
            "title": "模拟问答",
            "detail": "针对“最大的失败”“冲突处理”等高频问题，自问自答并录音检查节奏。"
          },
          {
            "title": "定期更新",
            "detail": "面试后根据反馈调整故事顺序与细节，维护一份云端文档。"
          }
        ],
        "dos": [
          "强调个人贡献同时体现协作，说明如何影响团队与业务指标。",
          "准备备用故事，防止被追问更多例子时无话可说。"
        ],
        "donts": [
          "不要只描述任务经过，忽略具体行动与结果。",
          "不要杜撰经历，面试官通常会交叉验证细节。"
        ],
        "pitfalls": [
          "故事过长或结构散乱，建议控制在 200–250 字并练习停顿。",
          "遗漏失败与反思案例，无法体现学习能力。"
        ],
        "tips": [
          "可将故事做成卡片或表格，按能力分类快速检索。",
          "记录关键数字与具体成果，增强可信度。"
        ],
        "resources": [
          {
            "label": "STAR 故事模板",
            "note": "套用情境、任务、行动、结果结构"
          },
          {
            "label": "行为面试题库",
            "note": "挑选高频问题对照故事库练习"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "故事库覆盖清单",
            "body": [
              "至少 3 个业务成果型案例",
              "1–2 个冲突或危机处理案例",
              "强调学习迭代的失败经历",
              "对应岗位核心能力的反问问题"
            ]
          }
        ]
      }
    },
    {
      "id": "first-assessment-center-day",
      "title": "第一次参加测评中心 Assessment Center",
      "category": "职场与求职",
      "categoryId": "career-interview",
      "tags": ["测评中心", "无领导小组", "案例讨论"],
      "keywords": ["测评中心", "无领导小组", "演讲", "角色扮演", "时间管理"],
      "intro": "熟悉流程、调节节奏与分工，让第一次测评中心体验既自信又专业。",
      "stats": {
        "duration": "准备 1 周，当天 4–6 小时",
        "cost": "0–200 元（练习教材、差旅）",
        "difficulty": "较高",
        "safety": "注意身体状态与饮食安排，避免长时间紧张"
      },
      "focus": {
        "prep": [
          "阅读邀请函，了解测评项目（小组讨论、演讲、角色扮演、案例分析等）与评分指标。",
          "练习计时发言、结构表达和快速记笔记，可与同伴模拟无领导讨论。",
          "准备自我介绍、过往案例与常见问答，调节作息保证充沛体力。"
        ],
        "steps": [
          {
            "title": "确认行程",
            "detail": "提前到场熟悉环境，带齐证件、文具与饮水小食，遵循签到流程。"
          },
          {
            "title": "把握讨论节奏",
            "detail": "主动提出结构与时间分配，适度倾听他人观点并总结共识。"
          },
          {
            "title": "展示个人亮点",
            "detail": "在演讲或角色扮演环节结合数据与故事，突显分析力与协作态度。"
          },
          {
            "title": "收尾反馈",
            "detail": "活动结束后记录考题、表现亮点与待改进点，向评估官表达感谢。"
          }
        ],
        "dos": [
          "保持笔记整洁，方便总结发言时快速引用。",
          "主动协调团队节奏，帮助推动议程并尊重他人发言。"
        ],
        "donts": [
          "不要抢话或否定队友，应以问题引导或补充证据的方式回应。",
          "不要忽略非语言表现，如坐姿、眼神和时间掌控。"
        ],
        "pitfalls": [
          "只关注自己发言，忽视倾听评分，导致团队印象欠佳。",
          "忽略个人体能补给，长时间高压状态容易心态失衡。"
        ],
        "tips": [
          "携带模拟题在途中轻度热身，保持思路活跃。",
          "准备统一格式的总结话术，例如“问题-分析-方案-风险”。"
        ],
        "resources": [
          {
            "label": "测评中心评分维度参考",
            "note": "提前了解沟通、协作、领导力指标"
          },
          {
            "label": "无领导小组讨论示例视频",
            "note": "观察优秀表现与常见失误"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "测评中心出行准备",
            "body": [
              "签到时间、地点与证件",
              "黑蓝签字笔、便利贴、秒表",
              "简短自我介绍与案例提纲",
              "补水与能量补给食品"
            ]
          }
        ]
      }
    },
    {
      "id": "first-executive-interview-briefing",
      "title": "第一次面对高管面谈",
      "category": "职场与求职",
      "categoryId": "career-interview",
      "tags": ["高管面试", "战略沟通", "商业洞察"],
      "keywords": ["高管面谈", "商业洞察", "自我介绍", "提问策略", "面试准备"],
      "intro": "厘清公司战略、准备高层关心的问题，让第一次高管面谈更有底气。",
      "stats": {
        "duration": "准备 1 周，面谈 45–60 分钟",
        "cost": "0–100 元（资料采购）",
        "difficulty": "较高",
        "safety": "注意分享信息的边界，尊重公司机密"
      },
      "focus": {
        "prep": [
          "研究公司年报、投资者关系材料与媒体访谈，掌握业务重点和挑战。",
          "梳理个人价值主张，用三段式概括经验、案例与未来计划。",
          "准备具有深度的问题，聚焦战略方向、组织文化与成功衡量标准。"
        ],
        "steps": [
          {
            "title": "建立背景感知",
            "detail": "了解高管理念、部门目标与近期项目，形成谈话假设。"
          },
          {
            "title": "设计叙事结构",
            "detail": "用“背景-行动-影响”结构讲述关键案例，对齐公司战略关键词。"
          },
          {
            "title": "输出洞见与提问",
            "detail": "结合行业趋势提出见解，设计反问展示思考深度。"
          },
          {
            "title": "收尾承诺",
            "detail": "总结你能带来的价值，确认后续流程并表达期待。"
          }
        ],
        "dos": [
          "保持双向沟通，先确认对方关注点再展开回答。",
          "准备精炼数据和图表，如必要可携带一页纸备忘。"
        ],
        "donts": [
          "不要用过多技术细节堆砌，应上升到战略与影响层面。",
          "不要批评前雇主或团队，保持专业中立。"
        ],
        "pitfalls": [
          "缺乏行业洞察只能复述官网信息，建议准备 2–3 个行业观察。",
          "时间把控不好，导致反问环节被压缩，提前规划节奏。"
        ],
        "tips": [
          "可请求 HR 提前分享高管的关注话题，进行针对性准备。",
          "用录音或镜子练习，保证语速与停顿显得沉稳。"
        ],
        "resources": [
          {
            "label": "公司年报与投资者材料",
            "note": "了解战略重点与财务表现"
          },
          {
            "label": "高管访谈或公开演讲",
            "note": "捕捉关键词与价值观"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "高管面谈要点卡",
            "body": [
              "三句话电梯自我介绍",
              "两个可量化成果案例",
              "三个深度反问问题",
              "对公司近期新闻的观点"
            ]
          }
        ]
      }
    },
    {
      "id": "first-group-interview-facilitation",
      "title": "第一次参与群面并承担推动角色",
      "category": "职场与求职",
      "categoryId": "career-interview",
      "tags": ["群面", "团队协作", "沟通技巧"],
      "keywords": ["群面", "小组讨论", "时间管理", "角色分工", "总结发言"],
      "intro": "学会分配时间、激发观点并产出结论，让第一次群面发挥核心推动力。",
      "stats": {
        "duration": "准备 3 天，现场 30–45 分钟",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "善用尊重与包容，避免冲突升级"
      },
      "focus": {
        "prep": [
          "熟悉群面常见题型（市场进入、产品方案、危机处理），准备结构化分析框架。",
          "练习 1 分钟开场与总结，掌握时间节点提醒话术。",
          "与朋友模拟小组讨论，体验推动、记录与总结等不同角色。"
        ],
        "steps": [
          {
            "title": "确认题目与目标",
            "detail": "快速复述题干并确认交付物，建议提出初步流程与分工。"
          },
          {
            "title": "组织讨论",
            "detail": "引导大家轮流发言，用白板或便签记录要点，及时总结共识。"
          },
          {
            "title": "形成方案",
            "detail": "聚焦可执行建议，补充数据或风险，协调分工准备汇报。"
          },
          {
            "title": "总结呈现",
            "detail": "代表小组梳理结论、关键依据与行动步骤，感谢团队并回应提问。"
          }
        ],
        "dos": [
          "善用时间提醒，例如“还剩 10 分钟，我们确认方案结构”。",
          "积极倾听并引用队友观点，体现协作态度。"
        ],
        "donts": [
          "不要为了突出自己而压过他人发言。",
          "不要忽略记录，导致结论散乱或遗漏。"
        ],
        "pitfalls": [
          "讨论跑题或深陷细节，需适时拉回目标。",
          "仅有观点无数据支撑，提前准备估算方法。"
        ],
        "tips": [
          "携带便签或 A4 纸，现场快速整理逻辑。",
          "设置 2 分钟缓冲，预留回答评委提问的时间。"
        ],
        "resources": [
          {
            "label": "群面高频题型集合",
            "note": "了解常见情境与评价维度"
          },
          {
            "label": "结构化思维框架",
            "note": "提升讨论效率与结论质量"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "群面角色准备",
            "body": [
              "1 分钟开场自我介绍",
              "时间提醒话术与分段节点",
              "记录工具：笔、纸、便签或平板",
              "结论结构：背景-方案-执行-风险"
            ]
          }
        ]
      }
    },
    {
      "id": "first-offsite-interview-trip",
      "title": "第一次跨城参加线下面试",
      "category": "职场与求职",
      "categoryId": "career-interview",
      "tags": ["差旅安排", "面试行程", "时间管理"],
      "keywords": ["差旅面试", "行程规划", "车票酒店", "备选方案", "报销"],
      "intro": "规划交通、预留缓冲与准备备选方案，让第一次跨城面试既从容又专业。",
      "stats": {
        "duration": "准备 3–5 天，行程 1–2 天",
        "cost": "500–2000 元（交通住宿，可由公司报销）",
        "difficulty": "中等",
        "safety": "注意差旅安全与重要证件保管"
      },
      "focus": {
        "prep": [
          "确认面试地点、时间与报销政策，提前预订可改签的交通与靠近公司的酒店。",
          "准备纸质简历、多份作品集与备用服装，使用行李清单排查遗忘项。",
          "规划行程缓冲，包括抵达后的熟悉路线、餐饮安排与紧急联系人。"
        ],
        "steps": [
          {
            "title": "完善行程表",
            "detail": "制作包含航班/高铁信息、酒店地址、联系人和时间节点的行程表。"
          },
          {
            "title": "现场踩点",
            "detail": "抵达后查看面试地点与路程时间，预判早晚高峰和备用路线。"
          },
          {
            "title": "保持状态",
            "detail": "控制饮食与休息，面试当天提前 15 分钟抵达，携带所有材料。"
          },
          {
            "title": "结算与复盘",
            "detail": "保留票据照片，按公司要求提交报销；总结面试感受与后续跟进。"
          }
        ],
        "dos": [
          "把所有文件同步到云端，防止纸质材料遗失。",
          "与 HR 确认突发情况的联系人与应急预案。"
        ],
        "donts": [
          "不要把行程安排得过满，预留交通延误缓冲时间。",
          "不要最后一刻打印简历，提前准备多份并放在硬质文件夹。"
        ],
        "pitfalls": [
          "忽视当地天气或着装要求，建议提前查看并准备备用鞋服。",
          "忘记保存发票与电子凭证，报销时无法提交。"
        ],
        "tips": [
          "选择靠近面试地点的住宿，减轻当天通勤风险。",
          "安排简单的放松活动，如散步或轻度拉伸，缓解旅途疲劳。"
        ],
        "resources": [
          {
            "label": "面试差旅行程模板",
            "note": "整理交通、住宿与联系人信息"
          },
          {
            "label": "常见差旅报销清单",
            "note": "了解票据拍照与提交要求"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "跨城面试携带物品",
            "body": [
              "身份证、工牌或通行证",
              "纸质简历、作品集与笔记本",
              "正装外套、备用衬衫和鞋袜",
              "交通票据、酒店确认函与报销说明"
            ]
          }
        ]
      }
    },
    {
      "id": "first-portfolio-interview-demo",
      "title": "第一次在面试中演示作品集",
      "category": "职场与求职",
      "categoryId": "career-interview",
      "tags": ["作品集", "演示", "面试表达"],
      "keywords": ["作品集面试", "演示技巧", "案例讲解", "时间控制", "互动提问"],
      "intro": "精选案例、搭建逻辑与演练互动，让第一次作品集演示既精彩又聚焦价值。",
      "stats": {
        "duration": "准备 1–2 周，演示 20–30 分钟",
        "cost": "0–300 元（设计工具订阅）",
        "difficulty": "中等",
        "safety": "注意客户或公司敏感数据脱敏处理"
      },
      "focus": {
        "prep": [
          "筛选 3–4 个最能代表能力的项目，确保数据脱敏并突出个人贡献。",
          "搭建演示框架：背景、目标、过程、结果与反思，控制每个案例时间。",
          "准备互动环节，设计可能的问题与追加材料，彩排语速与切换动作。"
        ],
        "steps": [
          {
            "title": "整理素材",
            "detail": "统一视觉风格，准备高清图片、原型或代码片段，必要时制作实体备份。"
          },
          {
            "title": "搭建演示文档",
            "detail": "使用故事线串起案例，加入量化指标与用户反馈，突出业务价值。"
          },
          {
            "title": "演练与计时",
            "detail": "录屏彩排，关注语速、停顿与切换逻辑，优化讲述顺序。"
          },
          {
            "title": "现场互动",
            "detail": "根据面试官反馈调整深度，及时展示附加材料并收集问题。"
          }
        ],
        "dos": [
          "提前准备离线版本，防止网络问题导致无法展示。",
          "给每个案例设置“我贡献了什么”总结，强化个人价值。"
        ],
        "donts": [
          "不要使用未经允许的内部资料，必要时打码或抽象化描述。",
          "不要过度展示工具操作细节，应聚焦思考过程和结果。"
        ],
        "pitfalls": [
          "案例数量过多导致时间不够，建议精选少数代表作。",
          "忽视反思与复盘，让面试官难以看到成长轨迹。"
        ],
        "tips": [
          "准备一页纸摘要，在开场或结束时递给面试官加深印象。",
          "演示时适度提问，了解对方关注点以便调整篇幅。"
        ],
        "resources": [
          {
            "label": "作品集演示模板",
            "note": "快速搭建背景-过程-结果结构"
          },
          {
            "label": "案例脱敏指南",
            "note": "检查是否涉及保密协议内容"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "作品集演示准备",
            "body": [
              "精选案例列表与核心指标",
              "线上/离线双份演示文件",
              "附加材料：原型、数据图表、用户反馈",
              "预设 Q&A 与补充素材链接"
            ]
          }
        ]
      }
    }
  ]
)

 # (Data to be populated below)

# --- 职场人脉拓展类（career-networking） --------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-informational-interview-outreach",
      "title": "第一次向业内前辈发出资讯访谈邀请",
      "category": "职场与求职",
      "categoryId": "career-networking",
      "tags": ["资讯访谈", "人脉拓展", "沟通礼仪"],
      "keywords": ["资讯访谈", "邀请邮件", "问题设计", "目标人选", "跟进"],
      "intro": "筛选目标、撰写诚恳邀请并准备问题清单，让第一次资讯访谈礼貌且高效。",
      "stats": {
        "duration": "准备 3 天，访谈 30–45 分钟",
        "cost": "0–100 元（咖啡或礼品卡）",
        "difficulty": "中等",
        "safety": "尊重对方隐私与时间，未经许可勿传播访谈内容"
      },
      "focus": {
        "prep": [
          "明确想了解的岗位或行业，列出 5–10 位目标前辈并记录共同话题。",
          "准备个性化邀请信，简述自身背景、访谈目的与可选时间段。",
          "设计 6–8 个开放式问题，涵盖职业路径、日常职责与行业趋势。"
        ],
        "steps": [
          {
            "title": "锁定对象",
            "detail": "通过校友、社群或 LinkedIn 逐一确认对方背景与最近动态，避免误邀。"
          },
          {
            "title": "发送邀请",
            "detail": "使用邮件或领英私信发送个性化邀请，附上日程链接或灵活时间选择。"
          },
          {
            "title": "开展访谈",
            "detail": "准时到场，先感谢对方，再按照议程提问并做好记录。",
          },
          {
            "title": "跟进致谢",
            "detail": "24 小时内发送感谢信，总结收获并说明后续行动，必要时提供回访机会。"
          }
        ],
        "dos": [
          "在邀请中点出对方经历中启发你的具体案例，体现真诚。",
          "访谈前再次确认时间、会议工具与是否允许录音。"
        ],
        "donts": [
          "不要直接索要内推或推荐信，先建立关系并评估时机。",
          "不要频繁催促未回复的对象，可在一周后礼貌提醒一次。"
        ],
        "pitfalls": [
          "邀请信息过于模板化导致被忽视，建议使用对方最新成果切入。",
          "访谈现场全凭即兴，缺乏结构让对方感到时间被浪费。"
        ],
        "tips": [
          "准备一页纸总结，记录对方建议与可跟进的资源链接。",
          "建立访谈后 30、60 天的提醒，分享学习成果维系关系。"
        ],
        "resources": [
          {
            "label": "资讯访谈邮件模板",
            "note": "参考结构撰写个性化邀请"
          },
          {
            "label": "行业访谈问题清单",
            "note": "按职位挑选合适的问题"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "资讯访谈准备清单",
            "body": [
              "目标列表与共同话题备注",
              "邀请信草稿与可选时间段",
              "访谈问题结构与笔记模板",
              "感谢信与后续跟进提醒"
            ]
          }
        ]
      }
    },
    {
      "id": "first-linkedin-networking-sprint",
      "title": "第一次发起 LinkedIn 人脉拓展冲刺",
      "category": "职场与求职",
      "categoryId": "career-networking",
      "tags": ["LinkedIn", "个人品牌", "线上社交"],
      "keywords": ["LinkedIn", "连接请求", "内容运营", "跟进提醒", "个人品牌"],
      "intro": "优化个人主页、设定周目标与跟进节奏，让第一次 LinkedIn 拓展冲刺产出可量化成果。",
      "stats": {
        "duration": "准备 2 天，执行 7 天",
        "cost": "0–50 元（订阅统计工具）",
        "difficulty": "中等",
        "safety": "遵守平台规则，避免滥发模板消息"
      },
      "focus": {
        "prep": [
          "更新头像、背景图与 About 段落，突出关键技能与正在寻求的机会。",
          "列出目标行业/职位关键词，用搜索过滤潜在联系人并保存链接。",
          "安排每日 30 分钟固定时段，准备 3 套邀请与跟进话术。"
        ],
        "steps": [
          {
            "title": "优化主页",
            "detail": "完善经历要点，添加作品链接与推荐，确保中英文关键词兼顾。"
          },
          {
            "title": "批量筛选对象",
            "detail": "通过校友网络、共同社群或公司搜索锁定待连接名单，记录在表格中。"
          },
          {
            "title": "发送定制邀请",
            "detail": "每天发送 5–10 条带备注的邀请，强调共同点与期待交流的话题。"
          },
          {
            "title": "发布内容与跟进",
            "detail": "同步发布短内容或转发行业洞察，7 天内回访回复对象并安排深入沟通。"
          }
        ],
        "dos": [
          "给每条邀请附上一句话说明缘由，如共同母校、活动或研究兴趣。",
          "记录对方回复时间与下一步动作，保持节奏感。"
        ],
        "donts": [
          "不要连续发送推销式信息，可先建立信任再介绍需求。",
          "不要复制粘贴完全一致的模板，平台可能判定为垃圾行为。"
        ],
        "pitfalls": [
          "忽视时区与节假日，导致消息在对方离线时发送效果差。",
          "未设定量化目标（如新增连接数、约到的对话数），难以衡量成效。"
        ],
        "tips": [
          "使用任务管理工具设置提醒，防止遗漏回复。",
          "将动态更新同步到简体中文和英文，覆盖更多受众。"
        ],
        "resources": [
          {
            "label": "LinkedIn 高级搜索语法指南",
            "note": "掌握布尔搜索组合关键词"
          },
          {
            "label": "个人品牌文案示例",
            "note": "优化 About 段落与标题写法"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "LinkedIn 冲刺计划表",
            "body": [
              "更新头像、标题与 About",
              "目标名单与共同点注释",
              "每日发送与跟进数量目标",
              "内容发布计划与复盘问题"
            ]
          }
        ]
      }
    },
    {
      "id": "first-alumni-network-reconnect",
      "title": "第一次系统维护校友人脉",
      "category": "职场与求职",
      "categoryId": "career-networking",
      "tags": ["校友网络", "社群运营", "名录管理"],
      "keywords": ["校友会", "名录整理", "社群活动", "隐私合规", "跟进机制"],
      "intro": "整理名录、建立沟通渠道并策划首场互动，让第一次校友网络维护有章可循。",
      "stats": {
        "duration": "准备 1 周，执行 1 个月",
        "cost": "200–800 元（茶歇、场地或平台费用）",
        "difficulty": "中等",
        "safety": "遵守隐私保护与信息使用同意"
      },
      "focus": {
        "prep": [
          "从校友会、社交媒体或班委处收集最新名单，确认联系方式来源与更新时间。",
          "按行业、城市、毕业年份标注标签，识别潜在志愿者或资源人。",
          "撰写首封问候信，包含信息用途说明与退订方式。"
        ],
        "steps": [
          {
            "title": "清洗联系人",
            "detail": "核对重复或失效信息，记录隐私授权并建立版本管理。"
          },
          {
            "title": "搭建沟通渠道",
            "detail": "创建邮件列表或社群，制定群规和发布频率，邀请核心成员入驻。"
          },
          {
            "title": "设计首场互动",
            "detail": "通过问卷收集兴趣，策划线上分享或线下茶叙，设置 RSVP 表单。"
          },
          {
            "title": "复盘与持续跟进",
            "detail": "记录参与度与反馈，制定季度通讯或主题活动计划。"
          }
        ],
        "dos": [
          "在沟通中说明数据来源与使用范围，尊重个人选择。",
          "设置志愿者或轮值小组，分担运营任务。"
        ],
        "donts": [
          "不要公开共享未授权的手机号或邮箱，可使用密送或社群内私聊。",
          "不要一次性计划过多活动，应根据资源逐步推进。"
        ],
        "pitfalls": [
          "名单长期不更新，导致邀约失败，需设定定期校验计划。",
          "缺少人手支持，活动后无人跟进，建议建立协作表格。"
        ],
        "tips": [
          "寻找院系老师或班主任背书，提高信任度。",
          "准备中英文双语模板，方便海外校友参与。"
        ],
        "resources": [
          {
            "label": "校友联系信模板",
            "note": "包含问候语、隐私声明与活动预告"
          },
          {
            "label": "社群工具对比表",
            "note": "评估微信群、邮件列表、Slack 等渠道"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "校友网络启动清单",
            "body": [
              "联系人名单与标签字段",
              "隐私同意记录与退订方式",
              "沟通频率与内容规划",
              "首场活动预算与物料安排"
            ]
          }
        ]
      }
    },
    {
      "id": "first-professional-association-joining",
      "title": "第一次加入行业协会并参与社群",
      "category": "职场与求职",
      "categoryId": "career-networking",
      "tags": ["行业协会", "职业发展", "社群参与"],
      "keywords": ["行业协会", "入会申请", "会员权益", "活动参与", "人脉拓展"],
      "intro": "评估协会价值、完成入会手续并规划参与方式，让第一次加入行业组织收获最大化。",
      "stats": {
        "duration": "准备 3 天，审核 1–2 周",
        "cost": "300–1500 元（年费与活动费）",
        "difficulty": "中等",
        "safety": "留意章程与职业道德条款，避免利益冲突"
      },
      "focus": {
        "prep": [
          "筛选目标协会，比较认证度、会员结构与提供的培训/活动资源。",
          "准备个人履历、推荐信或作品集，确认是否需要现有会员背书。",
          "规划第一年的参与目标，例如每季度至少参加一次活动或申请志愿者岗位。"
        ],
        "steps": [
          {
            "title": "提交申请",
            "detail": "按照要求上传材料并缴纳年费，记录会员编号与期限。"
          },
          {
            "title": "参与入会活动",
            "detail": "参加新人欢迎会或线上说明会，认识理事与志愿者。"
          },
          {
            "title": "规划资源使用",
            "detail": "根据兴趣报名专项委员会、导师项目或行业调研。"
          },
          {
            "title": "持续贡献",
            "detail": "主动分享案例或担任志愿角色，建立个人可见度并拓展人脉。"
          }
        ],
        "dos": [
          "明确自己能提供的价值，例如讲座、文章或志愿服务。",
          "与资深会员预约咖啡聊天，了解潜在机会。"
        ],
        "donts": [
          "不要忽视章程或道德守则，避免未经允许使用会员名录做销售。",
          "不要只在需要帮助时出现，应保持稳定参与。"
        ],
        "pitfalls": [
          "忽略续费提醒导致会员资格中断，可设置日历提醒。",
          "只参加大型活动，错过小范围深度交流机会。"
        ],
        "tips": [
          "准备 30 秒自我介绍，突出所在行业与正在寻找的资源。",
          "利用协会目录寻找互补伙伴，共同发起主题活动。"
        ],
        "resources": [
          {
            "label": "行业协会名录",
            "note": "比较不同组织的规模与认可度"
          },
          {
            "label": "会员权益对照表",
            "note": "梳理培训、认证、活动等差异"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "入会前准备",
            "body": [
              "协会名单与选择理由",
              "申请材料与推荐人",
              "年度预算与活动计划",
              "续费提醒与退出机制"
            ]
          }
        ]
      }
    },
    {
      "id": "first-peer-mentorship-launch",
      "title": "第一次发起同伴导师小组",
      "category": "职场与求职",
      "categoryId": "career-networking",
      "tags": ["同伴学习", "导师制度", "成长计划"],
      "keywords": ["同伴导师", "成长小组", "会议节奏", "保密约定", "行动计划"],
      "intro": "确定目标、挑选成员与制定节奏，让第一次同伴导师小组可持续运作。",
      "stats": {
        "duration": "准备 5 天，试运行 6 周",
        "cost": "0–200 元（线上工具或场地）",
        "difficulty": "中等",
        "safety": "制定保密协议，避免敏感信息外泄"
      },
      "focus": {
        "prep": [
          "明确小组目的（如职业转型、管理能力、产品技能），确定衡量指标。",
          "挑选 4–6 名背景互补的成员，确保时间与承诺度匹配。",
          "拟定会议频率、时长与基本规则，准备共享文档记录。"
        ],
        "steps": [
          {
            "title": "共创章程",
            "detail": "首场会议确认目标、角色分工与保密约定，建立打分或反馈机制。"
          },
          {
            "title": "轮值主持",
            "detail": "设定主题轮值，主持人提前发布资料与问题，引导讨论。"
          },
          {
            "title": "行动追踪",
            "detail": "每次会议收尾时写下行动项，下一次回顾成果与障碍。"
          },
          {
            "title": "复盘迭代",
            "detail": "每 6 周收集反馈，调整节奏或成员结构，保持活力。"
          }
        ],
        "dos": [
          "确保成员多样性，覆盖不同视角与经验。",
          "记录会议纪要与行动项，方便追踪进度。"
        ],
        "donts": [
          "不要把问题都交给单一导师，鼓励每个人贡献经验。",
          "不要忽略迟到、缺席等情况，需及时沟通调整。"
        ],
        "pitfalls": [
          "会议过长缺乏重点，建议控制在 60–75 分钟并设置计时。",
          "目标不清晰导致动力不足，可将年度目标拆解到季度与月度。"
        ],
        "tips": [
          "采用“热座”形式，轮流帮助一位成员解决当前挑战。",
          "使用共享笔记工具（Notion、飞书文档）沉淀资源。"
        ],
        "resources": [
          {
            "label": "同伴导师会议模板",
            "note": "包含议程、记录与行动项"
          },
          {
            "label": "成长伙伴协议范本",
            "note": "约定出勤、保密与反馈方式"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "同伴导师启动要点",
            "body": [
              "小组使命与成功指标",
              "成员名单与背景简介",
              "会议频率与工具选择",
              "保密协议与冲突处理机制"
            ]
          }
        ]
      }
    },
    {
      "id": "first-community-lightning-talk",
      "title": "第一次在行业社区进行 Lightning Talk",
      "category": "职场与求职",
      "categoryId": "career-networking",
      "tags": ["演讲分享", "行业社区", "内容输出"],
      "keywords": ["Lightning Talk", "演讲练习", "幻灯片", "互动提问", "反馈"],
      "intro": "挑选主题、打磨 10 分钟内容并设置互动，让第一次社区闪电演讲留下好印象。",
      "stats": {
        "duration": "准备 1 周，演讲 10–15 分钟",
        "cost": "0–200 元（设计或场地成本）",
        "difficulty": "中等",
        "safety": "注意数据与案例脱敏，尊重公司政策"
      },
      "focus": {
        "prep": [
          "选择与你经验相关、可在 10 分钟内讲清的主题，提炼 3–4 个核心观点。",
          "制作图像化幻灯片或 Demo，避免大量文字，准备关键数据支持论点。",
          "彩排演练，邀请朋友计时并测试投影、音频或直播设备。"
        ],
        "steps": [
          {
            "title": "确定结构",
            "detail": "使用“故事-方法-收获”结构，结合案例和可执行建议。"
          },
          {
            "title": "准备素材",
            "detail": "整理 demo、代码片段或产品截图，必要时制作备用截图。"
          },
          {
            "title": "现场执行",
            "detail": "提前 15 分钟到场调试设备，演讲时控制节奏并和观众互动。"
          },
          {
            "title": "收集反馈",
            "detail": "演讲后提供问卷或二维码，获取建议并主动与感兴趣的观众交流。"
          }
        ],
        "dos": [
          "使用故事引入，再给出具体方法与资源链接。",
          "准备一页纸或二维码，方便观众保存资料。"
        ],
        "donts": [
          "不要在幻灯片堆叠文字，保持可视化与字体一致。",
          "不要超时，提前设置计时提醒。"
        ],
        "pitfalls": [
          "忽略设备兼容问题，建议携带各类转换器与备份文件。",
          "紧张导致语速过快，彩排时刻意放慢并加入停顿。"
        ],
        "tips": [
          "请同伴录制视频，事后复盘姿态与肢体语言。",
          "在开场提问题或调研，提升参与感。"
        ],
        "resources": [
          {
            "label": "Lightning Talk 幻灯片模板",
            "note": "快速搭建 10 张以内的结构"
          },
          {
            "label": "演讲计时工具推荐",
            "note": "手机或网页计时器帮助掌控节奏"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "闪电演讲随身包",
            "body": [
              "最终版幻灯片与备用 PDF",
              "转换头、激光笔或遥控器",
              "观众反馈表或二维码",
              "自我介绍卡片与社交媒体链接"
            ]
          }
        ]
      }
    },
    {
      "id": "first-online-roundtable-hosting",
      "title": "第一次主持线上行业圆桌",
      "category": "职场与求职",
      "categoryId": "career-networking",
      "tags": ["线上活动", "主持技巧", "行业交流"],
      "keywords": ["线上圆桌", "主持流程", "嘉宾邀约", "互动设计", "复盘"],
      "intro": "策划议题、邀请嘉宾并掌握节奏，让第一次线上行业圆桌顺利且高效。",
      "stats": {
        "duration": "准备 2 周，活动 60–90 分钟",
        "cost": "100–400 元（平台或宣传成本）",
        "difficulty": "中等偏高",
        "safety": "确认直播权限与录制合规，避免泄露商业机密"
      },
      "focus": {
        "prep": [
          "明确目标受众与议题，拟定议程和预期产出（如案例分享、合作机会）。",
          "锁定 3–4 位嘉宾并发送邀请函，说明角色、时间线与权益。",
          "选择会议平台，安排技术彩排与备用链接，准备提纲与破冰问题。"
        ],
        "steps": [
          {
            "title": "发布报名",
            "detail": "制作活动页或海报，设置报名表收集问题与需求。"
          },
          {
            "title": "彩排确认",
            "detail": "与嘉宾进行 30 分钟彩排，测试设备并统一发言顺序、时间控制。"
          },
          {
            "title": "正式主持",
            "detail": "按议程引导讨论，使用聊天区或投票提问，适时总结并引导互动。"
          },
          {
            "title": "复盘输出",
            "detail": "活动后整理笔记、录音剪辑与关键洞见，发送感谢邮件并计划后续合作。"
          }
        ],
        "dos": [
          "会前发送议程与嘉宾介绍，帮助与会者预热。",
          "设计 2–3 个深度问题，提前征求嘉宾意见。"
        ],
        "donts": [
          "不要忽视技术彩排，网络或权限问题会影响体验。",
          "不要让单个嘉宾长时间独占麦克风，需及时引导。"
        ],
        "pitfalls": [
          "参与者缺乏互动，建议设置实时问答或分组讨论。",
          "未预留结尾总结与 CTA，导致行动无落地。"
        ],
        "tips": [
          "使用共享白板或协作文档，实时记录观点。",
          "活动后发布摘要文章或短视频，提高影响力。"
        ],
        "resources": [
          {
            "label": "线上圆桌主持指引",
            "note": "涵盖流程、话术与控场技巧"
          },
          {
            "label": "协作白板工具推荐",
            "note": "如 Miro、飞书白板便于共同记录"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "线上圆桌筹备要点",
            "body": [
              "议题与嘉宾名单确认",
              "活动报名表与宣传物料",
              "技术彩排与备用方案",
              "复盘文档与感谢邮件模板"
            ]
          }
        ]
      }
    },
    {
      "id": "first-networking-crm-tracker",
      "title": "第一次搭建人脉管理 CRM",
      "category": "职场与求职",
      "categoryId": "career-networking",
      "tags": ["人脉管理", "数据整理", "复盘"],
      "keywords": ["人脉 CRM", "标签管理", "跟进提醒", "数据备份", "行动计划"],
      "intro": "梳理联系人、建立标签体系与提醒机制，让第一次人脉 CRM 既易用又安全。",
      "stats": {
        "duration": "准备 2 天，导入 1 周",
        "cost": "0–99 元（月）",
        "difficulty": "中等",
        "safety": "遵循数据隐私原则，避免存储敏感信息"
      },
      "focus": {
        "prep": [
          "确立管理目标，例如跟进潜在客户、维系导师或追踪合作机会。",
          "选择工具（表格、Notion、Airtable 等），设计字段：来源、标签、上次联系时间、下一步。",
          "整理现有名片、通讯录与社交平台联系人，计划导入顺序。"
        ],
        "steps": [
          {
            "title": "建立字段与标签",
            "detail": "定义行业、地区、关系强度等标签，准备下拉选项保持一致性。"
          },
          {
            "title": "导入与清洗",
            "detail": "分批导入联系人，去重并补充缺失信息，记录来源与备注。"
          },
          {
            "title": "设置提醒",
            "detail": "为重要联系人添加跟进日期，同步到日历或任务工具。"
          },
          {
            "title": "运营与复盘",
            "detail": "每周更新联系记录，每月复盘触达情况并调整策略。"
          }
        ],
        "dos": [
          "记录首次相识的背景与对方兴趣，便于后续交流。",
          "设置数据备份或导出计划，防止丢失。"
        ],
        "donts": [
          "不要记录敏感数据（如身份证号、薪资），以免违反法规。",
          "不要完全依赖记忆，及时更新互动结果。"
        ],
        "pitfalls": [
          "工具设计过于复杂难以坚持，建议从核心字段开始迭代。",
          "缺少备份导致误删数据无法恢复。"
        ],
        "tips": [
          "结合邮件自动化或 Zapier，自动记录新增联系人。",
          "设定每周固定时间维护 CRM，形成习惯。"
        ],
        "resources": [
          {
            "label": "人脉管理表格模板",
            "note": "含标签、提醒与备注示例"
          },
          {
            "label": "自动化同步工具推荐",
            "note": "了解如何与日历、邮箱联动"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "人脉 CRM 实施步骤",
            "body": [
              "确定使用场景与关键字段",
              "选择工具并建立模板",
              "导入联系人与分配标签",
              "设置备份与跟进提醒"
            ]
          }
        ]
      }
    }
  ]
)

# --- 公益志愿与社会参与（social-volunteering） -------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-food-bank-volunteer-shift",
      "title": "第一次在食物银行做志愿者班次",
      "category": "社交与表达",
      "categoryId": "social-volunteering",
      "tags": ["食物银行", "志愿服务", "社区支持"],
      "keywords": ["食物银行", "班次安排", "卫生安全", "物资分类", "服务手册"],
      "intro": "提前培训、熟悉流程并做好防护，让第一次食物银行志愿体验顺利有序。",
      "stats": {
        "duration": "准备 3 天，单次班次 3–4 小时",
        "cost": "0 元（交通与餐饮自理）",
        "difficulty": "容易",
        "safety": "遵守食品安全与身体防护要求，必要时佩戴手套口罩"
      },
      "focus": {
        "prep": [
          "完成线上注册或培训，了解食物银行使命、服务对象与守则。",
          "准备身份证件、志愿者证以及舒适防滑鞋、手套和口罩。",
          "熟悉班次任务：物资分类、打包、登记或派发，确定集合时间。"
        ],
        "steps": [
          {
            "title": "签到简报",
            "detail": "提前 15 分钟到场，听取安全说明与任务分配，确认紧急联系人。"
          },
          {
            "title": "物资分类与检查",
            "detail": "按保质期、包装类别分类，检查破损或即将过期的物品。"
          },
          {
            "title": "打包与发放",
            "detail": "根据家庭人数或特殊需求打包分量，核对领取名单并保持尊重。"
          },
          {
            "title": "收尾与反馈",
            "detail": "清洁工作区，完成库存记录，向协调人反馈建议。"
          }
        ],
        "dos": [
          "主动与队友沟通协作，保持工作区域整洁。",
          "尊重服务对象隐私，不随意拍照或分享。"
        ],
        "donts": [
          "不要擅自调整发放标准，遵循组织规则。",
          "不要将个人食品混入库存，避免混淆。"
        ],
        "pitfalls": [
          "忽视食品过敏或饮食禁忌，需要核对说明。",
          "长时间站立可能疲劳，必要时轮休补水。"
        ],
        "tips": [
          "携带便携水杯与能量棒，保持体力。",
          "班后写下体会，便于复盘和分享经验。"
        ],
        "resources": [
          {
            "label": "食物银行志愿者手册",
            "note": "了解分工、流程与安全规范"
          },
          {
            "label": "食品安全常识",
            "note": "掌握保存与处理要点"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "食物银行志愿者随身包",
            "body": [
              "身份证件与志愿证",
              "手套、口罩、舒适鞋",
              "水杯与轻食",
              "紧急联系人与集合点信息"
            ]
          }
        ]
      }
    },
    {
      "id": "first-digital-volunteer-training",
      "title": "第一次完成线上数字志愿者培训",
      "category": "社交与表达",
      "categoryId": "social-volunteering",
      "tags": ["线上志愿", "培训认证", "数字技能"],
      "keywords": ["线上志愿服务", "培训认证", "平台规则", "信息安全", "服务记录"],
      "intro": "完成课程、熟悉平台与安全规范，让第一次线上志愿服务顺利起步。",
      "stats": {
        "duration": "准备 2 天，培训 2–4 小时",
        "cost": "0–99 元（部分平台收取认证费）",
        "difficulty": "容易",
        "safety": "注意数据隐私与信息安全，遵守平台禁令"
      },
      "focus": {
        "prep": [
          "选择可信的线上志愿平台或项目，确认服务内容与时长要求。",
          "测试网络环境、耳机和摄像头，准备记笔记的工具。",
          "了解义工协议、信息安全与行为准则。"
        ],
        "steps": [
          {
            "title": "完成课程",
            "detail": "观看培训视频或直播课程，完成测验与笔记。"
          },
          {
            "title": "通过考核",
            "detail": "按要求提交测试或作业，领取电子证书或服务账号。"
          },
          {
            "title": "配置服务工具",
            "detail": "安装指定软件、客服系统或协作平台，检查权限。"
          },
          {
            "title": "安排首个班次",
            "detail": "预约服务时间，与项目负责人沟通流程。"
          }
        ],
        "dos": [
          "记录培训重点与常见问题，便于上岗时查阅。",
          "整理客服话术或应答模板，提升效率。"
        ],
        "donts": [
          "不要在公共场合处理敏感数据，注意屏幕保密。",
          "不要使用私人账号处理志愿任务，防止混淆。"
        ],
        "pitfalls": [
          "忽视工时要求导致培训过期，需要重新认证。",
          "未提前测试软件，临时出现无法登录情况。"
        ],
        "tips": [
          "加入培训微信群或论坛，与老志愿者交流经验。",
          "制作“上线前检查表”，确保设备和环境达标。"
        ],
        "resources": [
          {
            "label": "知名线上志愿平台指南",
            "note": "比较服务类型与认证要求"
          },
          {
            "label": "信息安全小贴士",
            "note": "保护个人与受助人隐私"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "线上志愿上线检查",
            "body": [
              "设备与网络测试通过",
              "培训考核完成与账号开通",
              "话术模板与常见问题",
              "应急联系人与反馈渠道"
            ]
          }
        ]
      }
    },
    {
      "id": "first-fundraising-drive-plan",
      "title": "第一次策划公益募捐小行动",
      "category": "社交与表达",
      "categoryId": "social-volunteering",
      "tags": ["募捐行动", "公益策划", "社交传播"],
      "keywords": ["公益募捐", "项目调研", "传播计划", "善款管理", "反馈报告"],
      "intro": "选择项目、设计传播与记录善款，让第一次公益募捐小行动透明可信。",
      "stats": {
        "duration": "准备 2 周，执行 1–2 周",
        "cost": "0–200 元（海报或小礼品）",
        "difficulty": "中等",
        "safety": "选择合法公募平台，善款流向需透明，避免私募风险"
      },
      "focus": {
        "prep": [
          "调研公益项目背景、资金用途与公募资质，确认可信度。",
          "设定筹款目标与时间，准备宣传素材（海报、故事、短视频）。",
          "选择筹款渠道：公益平台、小程序、公司内部等，并了解规则。"
        ],
        "steps": [
          {
            "title": "发布倡议",
            "detail": "编写简洁有力的行动说明，标注目标金额、截止时间与官方链接。"
          },
          {
            "title": "扩大传播",
            "detail": "利用朋友圈、社群、邮件或线下活动扩大影响，回答疑问。"
          },
          {
            "title": "实时汇报",
            "detail": "定期更新筹款进度与受益故事，保持透明。"
          },
          {
            "title": "致谢与复盘",
            "detail": "完成后发布感谢名单与善款用途，整理经验教训。"
          }
        ],
        "dos": [
          "记录捐赠凭证与金额，确保账目清晰。",
          "提前与公益机构沟通，获得官方素材与授权。"
        ],
        "donts": [
          "不要向陌生人强行推销，尊重他人意愿。",
          "不要使用未在监管机构备案的募捐渠道。"
        ],
        "pitfalls": [
          "传播内容缺乏可信证据，导致筹款困难。",
          "未及时反馈使用情况，影响信任。"
        ],
        "tips": [
          "设计小型激励，如捐赠满额送明信片或举办分享会。",
          "结合节日或公司活动，提高参与度。"
        ],
        "resources": [
          {
            "label": "民政部公募机构查询",
            "note": "确认公益项目合法性"
          },
          {
            "label": "公益传播案例库",
            "note": "获取文案与视觉灵感"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "募捐行动策划表",
            "body": [
              "项目背景与资质核验",
              "募捐目标与时间线",
              "传播渠道与内容计划",
              "收尾反馈与善款明细"
            ]
          }
        ]
      }
    },
    {
      "id": "first-emergency-volunteer-registration",
      "title": "第一次登记应急志愿者储备库",
      "category": "社交与表达",
      "categoryId": "social-volunteering",
      "tags": ["应急志愿", "安全培训", "信息登记"],
      "keywords": ["应急志愿者", "登记信息", "安全培训", "装备准备", "出勤机制"],
      "intro": "完善个人信息、完成安全培训与装备准备，让第一次应急志愿登记更专业。",
      "stats": {
        "duration": "准备 2 周，年度维护",
        "cost": "0–300 元（体检或装备费用）",
        "difficulty": "中等",
        "safety": "遵循应急管理部门规范，确保自身安全与保险覆盖"
      },
      "focus": {
        "prep": [
          "了解当地应急志愿队伍类型（医疗、心理、后勤、宣传等），选择适合岗位。",
          "准备材料：身份证、健康证明、技能证书、紧急联系人。",
          "参与基础安全培训（消防、急救、心理干预），记录考试结果。"
        ],
        "steps": [
          {
            "title": "在线登记",
            "detail": "在平台填写个人信息、技能、可出勤时间，上传证书。"
          },
          {
            "title": "参加面谈或培训",
            "detail": "根据要求参加线下面试、体能测试或演练。"
          },
          {
            "title": "准备装备",
            "detail": "配置基本装备包（反光背心、手电、手套、急救包）。"
          },
          {
            "title": "保持更新",
            "detail": "定期核对信息变动，参加年度演练与再培训。"
          }
        ],
        "dos": [
          "清楚自身能力边界，选择合适任务类型。",
          "把紧急联络方式分享给家人，确保动员时可联系。"
        ],
        "donts": [
          "不要夸大技能或隐瞒病史，避免现场风险。",
          "不要私自行动，必须听从指挥系统安排。"
        ],
        "pitfalls": [
          "忽视保险或免责协议，建议确认保障范围。",
          "信息长期不更新，可能错失动员通知。"
        ],
        "tips": [
          "参加红十字急救证课程，提高专业能力。",
          "准备电子版装备清单，行动时快速打包。"
        ],
        "resources": [
          {
            "label": "应急管理部志愿者招募平台",
            "note": "官方登记渠道与培训通知"
          },
          {
            "label": "红十字急救培训报名",
            "note": "获取专业认证"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "应急志愿者装备包",
            "body": [
              "反光马甲与工作证",
              "头灯/手电与备用电池",
              "医用手套、口罩、急救包",
              "可折叠水杯、能量棒、哨子"
            ]
          }
        ]
      }
    },
    {
      "id": "first-skill-based-volunteer-project",
      "title": "第一次参与技能捐赠志愿项目",
      "category": "社交与表达",
      "categoryId": "social-volunteering",
      "tags": ["技能志愿", "项目管理", "社会创新"],
      "keywords": ["技能志愿服务", "需求对接", "项目计划", "交付成果", "影响评估"],
      "intro": "对齐需求、制定计划与交付成果，让第一次技能捐赠项目体现专业价值。",
      "stats": {
        "duration": "准备 2 周，执行 4–8 周",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "与合作方签订保密协议，保护商业或个人数据"
      },
      "focus": {
        "prep": [
          "明确自身技能（设计、数据分析、编程、法务等）与时间投入。",
          "与公益组织或社会企业对接，了解需求、目标与交付物。",
          "制定项目计划：里程碑、沟通节奏、工具和风险。"
        ],
        "steps": [
          {
            "title": "签订合作协议",
            "detail": "明确职责、时间、版权归属与保密条款。"
          },
          {
            "title": "调研与方案设计",
            "detail": "获取背景资料，完成问卷、访谈或数据分析，形成解决方案。"
          },
          {
            "title": "实施与回顾",
            "detail": "按计划交付成果，组织培训或文档分享。"
          },
          {
            "title": "影响评估",
            "detail": "与合作方评估成效，收集反馈，整理案例。"
          }
        ],
        "dos": [
          "设定合理范围，避免需求不断扩张。",
          "使用协作工具（Trello/飞书）保持透明。"
        ],
        "donts": [
          "不要忽视版权和数据安全问题，提前约定。",
          "不要单独决策重大事项，与组织保持沟通。"
        ],
        "pitfalls": [
          "没有项目负责人导致沟通混乱，需确认联络人。",
          "交付物缺乏落地指导，建议附带说明书或培训。"
        ],
        "tips": [
          "记录工时与成果，为后续申请志愿时数或奖项提供依据。",
          "邀请同事或朋友组队，共同提升效率。"
        ],
        "resources": [
          {
            "label": "技能志愿项目案例库",
            "note": "学习优秀实践"
          },
          {
            "label": "志愿服务协议模板",
            "note": "规范合作条款"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "技能志愿项目计划",
            "body": [
              "项目目标与成功指标",
              "里程碑与交付物",
              "沟通节奏与责任人",
              "风险与应对措施"
            ]
          }
        ]
      }
    },
    {
      "id": "first-volunteer-team-briefing",
      "title": "第一次主持志愿者团队出勤前说明会",
      "category": "社交与表达",
      "categoryId": "social-volunteering",
      "tags": ["团队协作", "主持", "志愿者管理"],
      "keywords": ["志愿者说明会", "安全培训", "任务分工", "签到机制", "沟通渠道"],
      "intro": "设计议程、强化安全与分工，让第一次志愿者说明会清晰有效。",
      "stats": {
        "duration": "准备 5 天，会议 45–60 分钟",
        "cost": "0–200 元（物料与茶点）",
        "difficulty": "中等",
        "safety": "突出安全规范与紧急应对，确保志愿者知晓风险"
      },
      "focus": {
        "prep": [
          "收集志愿者名单与角色，准备签到表、物资清单与任务流程。",
          "制作幻灯片或手册，重点介绍项目背景、目标与价值。",
          "与项目方确认安全、媒体、隐私等注意事项。"
        ],
        "steps": [
          {
            "title": "开场与破冰",
            "detail": "介绍项目、团队与时间节点，增强认同感。"
          },
          {
            "title": "任务与流程",
            "detail": "逐项讲解工作站、轮班、物资领取与反馈机制。"
          },
          {
            "title": "安全与应急说明",
            "detail": "强调医疗点、紧急联系人、天气预案、法律合规。"
          },
          {
            "title": "问答与确认",
            "detail": "收集疑问，核对志愿者联系方式，确认签到与后续沟通渠道。"
          }
        ],
        "dos": [
          "准备纸质和电子版本资料，便于志愿者随时查看。",
          "安排志愿者之间互换联系方式，形成互助小组。"
        ],
        "donts": [
          "不要跳过安全演示，必须说明应对流程。",
          "不要忽视新人的疑问，耐心解答。"
        ],
        "pitfalls": [
          "信息过载，建议分阶段发放提醒。",
          "缺乏签到记录，导致志愿者到场情况不明。"
        ],
        "tips": [
          "使用二维码签到，自动同步到表格。",
          "会议结束后发送总结邮件，附上资料链接。"
        ],
        "resources": [
          {
            "label": "志愿者活动主持手册",
            "note": "获取议程与话术示例"
          },
          {
            "label": "安全培训视频库",
            "note": "加强现场安全意识"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "志愿者说明会议程",
            "body": [
              "项目背景与目标",
              "任务、时间与分工",
              "安全须知与联络人",
              "问题收集与后续沟通"
            ]
          }
        ]
      }
    },
    {
      "id": "first-community-cleanup-lead",
      "title": "第一次带领志愿者执行社区清洁行动",
      "category": "社交与表达",
      "categoryId": "social-volunteering",
      "tags": ["社区清洁", "团队领导", "环保行动"],
      "keywords": ["社区清洁", "路线规划", "垃圾分类", "工具管理", "志愿者安全"],
      "intro": "规划路线、准备工具与安全机制，让第一次带队清洁行动高效安全。",
      "stats": {
        "duration": "准备 1 周，行动 2–3 小时",
        "cost": "100–300 元（手套、夹子、垃圾袋）",
        "difficulty": "容易",
        "safety": "注意交通与危险区域，做好防护装备"
      },
      "focus": {
        "prep": [
          "勘察场地，标注垃圾集中区、危险区和集合点。",
          "准备物资：垃圾夹、手套、反光背心、垃圾袋、急救包。",
          "设计分组方案与任务分配，安排拍照记录和数据统计。"
        ],
        "steps": [
          {
            "title": "集合动员",
            "detail": "讲解行动目的、路线与注意事项，发放装备。"
          },
          {
            "title": "分组清洁",
            "detail": "按区域推进，记录垃圾类型与重量。"
          },
          {
            "title": "分类投放",
            "detail": "将垃圾集中到回收点，正确分类并联系环卫部门处理。"
          },
          {
            "title": "总结反馈",
            "detail": "回收工具，统计成果，收集志愿者意见并发布成果。"
          }
        ],
        "dos": [
          "确保每组携带急救包和紧急联系人信息。",
          "提醒志愿者佩戴手套，避免直接接触尖锐物。"
        ],
        "donts": [
          "不要进入危险区域（施工地、暴露电线）。",
          "不要在行动中随意丢弃垃圾袋，确保最终回收。"
        ],
        "pitfalls": [
          "缺少补水安排导致中暑，需设置休息点。",
          "垃圾分类混乱，提前培训标准。"
        ],
        "tips": [
          "邀请居民参与，提升社区认同感。",
          "记录前后对比照片，传播环保理念。"
        ],
        "resources": [
          {
            "label": "社区清洁行动指南",
            "note": "了解环保标准与合作流程"
          },
          {
            "label": "垃圾分类标准参考",
            "note": "确保正确投放"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "清洁行动物资与流程",
            "body": [
              "工具：垃圾夹、手套、反光背心",
              "补给：饮水、急救包、雨具",
              "路线图与分组表",
              "分类投放与成果记录"
            ]
          }
        ]
      }
    },
    {
      "id": "first-volunteer-impact-report",
      "title": "第一次撰写志愿项目影响力报告",
      "category": "社交与表达",
      "categoryId": "social-volunteering",
      "tags": ["影响力评估", "项目复盘", "数据分析"],
      "keywords": ["志愿项目复盘", "影响报告", "数据统计", "案例故事", "呈现模板"],
      "intro": "收集数据、整理故事与制作呈现，让第一次影响力报告清晰有力。",
      "stats": {
        "duration": "准备 1 周，撰写 2–3 天",
        "cost": "0–200 元（设计工具订阅）",
        "difficulty": "中等",
        "safety": "注意受助人隐私，必要时匿名处理"
      },
      "focus": {
        "prep": [
          "整理项目目标、参与人数、服务时长、资金使用等核心数据。",
          "收集志愿者与受益人故事、照片与反馈。",
          "选择报告模板（PPT、电子刊、网页），确定受众。"
        ],
        "steps": [
          {
            "title": "梳理框架",
            "detail": "包含项目背景、目标达成度、量化数据与故事案例。"
          },
          {
            "title": "分析数据",
            "detail": "计算服务时数、覆盖人数、满意度等指标，制作图表。"
          },
          {
            "title": "撰写故事",
            "detail": "挑选代表性案例，突出志愿者成长与受益成果。"
          },
          {
            "title": "发布与反馈",
            "detail": "向合作伙伴、捐赠人、志愿者分享报告，收集改进意见。"
          }
        ],
        "dos": [
          "确保数据来源准确，注明统计方法。",
          "引用志愿者与受益者的授权语录，增强感染力。"
        ],
        "donts": [
          "不要夸大成果或隐瞒问题，保持客观透明。",
          "不要公开受助人的身份信息，保护隐私。"
        ],
        "pitfalls": [
          "缺乏图表或可视化，报告难以阅读。",
          "未设置后续行动建议，无法指导改进。"
        ],
        "tips": [
          "结合数据仪表板或信息图提升呈现效果。",
          "附上下一步计划或邀约，激励持续参与。"
        ],
        "resources": [
          {
            "label": "公益项目影响力评估指南",
            "note": "了解常用指标与方法"
          },
          {
            "label": "非营利报告设计模板",
            "note": "快速制作视觉化报告"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "影响力报告结构",
            "body": [
              "项目背景与目标",
              "核心数据与成果图表",
              "志愿者/受益者故事",
              "财务与资源使用摘要",
              "下一步计划与需求"
            ]
          }
        ]
      }
    }
  ]
)

# (Data to be populated below)

# --- 出境旅行准备（travel-abroad） -------------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-visa-interview-prep",
      "title": "第一次准备海外签证面试材料",
      "category": "出行与交通",
      "categoryId": "travel-abroad",
      "tags": ["签证面试", "材料准备", "出境旅行"],
      "keywords": ["签证材料", "预约面试", "财力证明", "DS-160", "领事馆"],
      "intro": "梳理资料、排练问答并安排备份，让第一次签证面试不慌乱。",
      "stats": {
        "duration": "准备 2–3 周，面试当天 2–3 小时",
        "cost": "签证费 + 往返交通 1000–2000 元",
        "difficulty": "中等",
        "safety": "保管好护照与个人财务信息，避免泄露"
      },
      "focus": {
        "prep": [
          "确认签证类别与领区要求，在线填写申请表并缴费预约面试。",
          "整理材料：护照、预约单、照片、财力证明、行程计划、工作/在读证明等。",
          "准备问答脚本，围绕出行目的、资金来源、在国内的约束力等。"
        ],
        "steps": [
          {
            "title": "核对清单",
            "detail": "按使馆官网清单逐项检查，放入透明文件袋，准备备份复印件。"
          },
          {
            "title": "模拟问答",
            "detail": "练习英文或目标语言回答，重点说明旅行计划与回国理由。"
          },
          {
            "title": "面试当天",
            "detail": "提前抵达使馆，遵守安检流程，面试时简洁诚实回答。"
          },
          {
            "title": "结果跟进",
            "detail": "留意签证状态，护照寄回后核对信息，安排出行。"
          }
        ],
        "dos": [
          "将重要资料扫描备份，存放云端与 U 盘。",
          "准备多种财力证明（银行流水、房产、社保记录）提升可信度。"
        ],
        "donts": [
          "不要谎报信息或使用伪造材料，严重影响签证历史。",
          "不要携带电子设备进入使馆，遵守存包规定。"
        ],
        "pitfalls": [
          "忘记带旧护照或身份证，可能无法进馆。",
          "对签证类别理解错误，预约错领区。"
        ],
        "tips": [
          "查看他人经验贴了解面试流程，保持平常心。",
          "若需加急，可提前了解加急条件或选择开放名额。"
        ],
        "resources": [
          {
            "label": "对应使领馆签证指南",
            "note": "获取最新材料要求与预约流程"
          },
          {
            "label": "签证面试常见问题集合",
            "note": "提前练习关键问题回答"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "签证面试资料包",
            "body": [
              "护照、旧护照、预约确认页",
              "护照照片与申请表打印件",
              "财力证明与工作/在读证明",
              "行程计划与住宿预订单"
            ]
          }
        ]
      }
    },
    {
      "id": "first-international-driving-permit",
      "title": "第一次办理国际驾照认证（IDP）",
      "category": "出行与交通",
      "categoryId": "travel-abroad",
      "tags": ["国际驾照", "自驾旅行", "交通法规"],
      "keywords": ["国际驾照认证", "公证认证", "海外自驾", "租车", "交通条例"],
      "intro": "准备证件、完成公证认证并了解当地法规，让第一次海外自驾合法合规。",
      "stats": {
        "duration": "准备 1 周，办理 3–5 个工作日",
        "cost": "300–800 元（公证、翻译、认证费用）",
        "difficulty": "中等",
        "safety": "确认目的国是否承认中国驾照认证文件"
      },
      "focus": {
        "prep": [
          "确认目的地国家对中国驾照的要求：是否认可公证件或需国际驾照（IDP）。",
          "准备材料：身份证、护照、驾照原件及复印件、照片、翻译件。",
          "选定公证处或具有资质的代办机构，预约办理时间。"
        ],
        "steps": [
          {
            "title": "办理公证",
            "detail": "提交驾照公证申请，确认是否需要外交部或使馆认证。"
          },
          {
            "title": "领取认证文件",
            "detail": "核对公证文本信息与有效期，准备多份复印件随身携带。"
          },
          {
            "title": "研究当地法规",
            "detail": "了解限速、酒驾、车道规则及必备安全装备。"
          },
          {
            "title": "租车与保险准备",
            "detail": "提前预订租车、购买境外车辆保险，确认取车所需文件。"
          }
        ],
        "dos": [
          "办理前查阅中国领事服务网确认最新要求。",
          "准备事故应急卡，记录当地报警与保险电话。"
        ],
        "donts": [
          "不要携带伪造国际驾照（非法），应使用合法公证件。",
          "不要忽视驾驶年龄限制或经验要求，部分国家有规定。"
        ],
        "pitfalls": [
          "忽略认证有效期，导致行程中失效。",
          "未购买足额保险，发生事故风险大。"
        ],
        "tips": [
          "随身携带原始驾照+翻译件，部分国家随机抽检。",
          "安装本地离线地图或导航，提前熟悉路况。"
        ],
        "resources": [
          {
            "label": "中国领事服务网-驾照认证",
            "note": "官方办理指引"
          },
          {
            "label": "目的地交通法规手册",
            "note": "了解当地驾驶要求"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "海外自驾文件清单",
            "body": [
              "中国驾照原件与翻译件/公证书",
              "护照与签证",
              "租车预订单与保险证明",
              "紧急联系人与道路救援电话"
            ]
          }
        ]
      }
    },
    {
      "id": "first-overseas-esim-plan",
      "title": "第一次规划海外 eSIM 与通信方案",
      "category": "出行与交通",
      "categoryId": "travel-abroad",
      "tags": ["通信", "eSIM", "出国准备"],
      "keywords": ["eSIM", "漫游计划", "流量卡", "Wi-Fi 租赁", "紧急通讯"],
      "intro": "比较 eSIM、实体卡与漫游，确保第一次出国通信稳定又经济。",
      "stats": {
        "duration": "准备 3 天，执行覆盖整个行程",
        "cost": "50–300 元（视国家与套餐）",
        "difficulty": "容易",
        "safety": "注意公共 Wi-Fi 风险，重要操作使用 VPN 或安全网络"
      },
      "focus": {
        "prep": [
          "核对手机是否支持 eSIM/解锁，了解目的地运营商网络制式。",
          "对比选项：国内漫游、当地实体卡、eSIM、Wi-Fi Eggs，计算成本。",
          "准备激活指南、客服联系方式与备用通信方案。"
        ],
        "steps": [
          {
            "title": "购买与激活",
            "detail": "提前购买 eSIM 套餐并按指南扫描二维码，确认可用日期。"
          },
          {
            "title": "配置设备",
            "detail": "设定蜂窝数据优先级、关闭国内卡数据漫游，保存客服信息。"
          },
          {
            "title": "备份方案",
            "detail": "携带备用实体卡或离线地图，避免网络波动带来困扰。"
          },
          {
            "title": "回国处理",
            "detail": "旅行结束后移除 eSIM 或关闭套餐自动续费。"
          }
        ],
        "dos": [
          "下载离线地图与翻译 App，防止突发断网。",
          "保留国内 SIM 以接收验证码，避免更换主卡。"
        ],
        "donts": [
          "不要在公共 Wi-Fi 上登录银行或重要账户。",
          "不要忽视 eSIM 激活时间，部分套餐需在出发前 30 天内激活。"
        ],
        "pitfalls": [
          "未检查手机是否被运营商锁定，导致 eSIM 无法使用。",
          "忽略共享热点限制，导致设备无法同时上网。"
        ],
        "tips": [
          "选择支持多国的区域套餐，减少换卡频率。",
          "使用数据监控 App 控制流量使用，避免超额。"
        ],
        "resources": [
          {
            "label": "热门 eSIM 平台对比",
            "note": "挑选覆盖目的地的套餐"
          },
          {
            "label": "手机 eSIM 激活教程",
            "note": "按品牌型号查看步骤"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "海外通信方案清单",
            "body": [
              "主卡漫游开关与短信接收",
              "eSIM/实体卡信息与激活日期",
              "运营商客服联系方式",
              "离线地图、翻译与备机准备"
            ]
          }
        ]
      }
    },
    {
      "id": "first-travel-insurance-claim-kit",
      "title": "第一次整理海外旅行保险理赔资料包",
      "category": "出行与交通",
      "categoryId": "travel-abroad",
      "tags": ["旅行保险", "理赔", "风险管理"],
      "keywords": ["旅行保险理赔", "医疗证明", "行李延误", "紧急联系方式", "报案流程"],
      "intro": "收集保单信息、理赔材料与紧急联系，让第一次旅行保险理赔有备无患。",
      "stats": {
        "duration": "准备 2 天，旅行期间随时补充",
        "cost": "0–100 元（打印、翻译费用）",
        "difficulty": "容易",
        "safety": "旅行前确认保险紧急救援电话可用"
      },
      "focus": {
        "prep": [
          "下载保单、理赔卡、紧急救援电话，记录保额与除外责任。",
          "准备资料包：护照复印件、机票、酒店订单、行程单、医疗记录模板。",
          "了解常见理赔场景所需材料（医疗、航班延误、行李损失）。"
        ],
        "steps": [
          {
            "title": "建立电子与纸质档案",
            "detail": "将保单存入云端与本地，打印随身携带，设置家人可访问。"
          },
          {
            "title": "旅行中记录",
            "detail": "出现事故及时报案并索取官方证明，保留发票原件。"
          },
          {
            "title": "回国后申报",
            "detail": "整理资料填表，按保司要求寄送或上传理赔文件。"
          },
          {
            "title": "复盘与更新",
            "detail": "结案后记录赔付金额与流程时间，为下次投保选择提供参考。"
          }
        ],
        "dos": [
          "第一时间联系保险公司备案，并记录受理编号。",
          "保持医疗报告、票据原件完整，无需折叠裁剪。"
        ],
        "donts": [
          "不要擅自垫付大额医疗费用，确认保险公司报销范围。",
          "不要错过报案时限，多数保险要求 24 小时内通知。"
        ],
        "pitfalls": [
          "票据不全导致理赔失败，需在现场索取详细账单。",
          "保单除外条款未读，导致误判可赔范围。"
        ],
        "tips": [
          "用手机拍摄每份票据，防止遗失。",
          "将旅行保险资料共享给同行者，互相提醒。"
        ],
        "resources": [
          {
            "label": "旅行保险理赔指南",
            "note": "了解理赔流程与注意事项"
          },
          {
            "label": "全球紧急救援热线汇总",
            "note": "快速找到保险公司救援电话"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "旅行保险随身包",
            "body": [
              "保单与保险公司联系信息",
              "护照与机票复印件",
              "医院/警局报案证明模板",
              "费用票据与理赔表格"
            ]
          }
        ]
      }
    },
    {
      "id": "first-foreign-currency-budget",
      "title": "第一次制定多币种旅行预算",
      "category": "出行与交通",
      "categoryId": "travel-abroad",
      "tags": ["旅行预算", "外币管理", "消费控制"],
      "keywords": ["外币预算", "汇率", "支付方式", "旅行支出", "备用金"],
      "intro": "分解费用、选择支付工具并监控汇率，让第一次多币种预算清晰安心。",
      "stats": {
        "duration": "准备 1 周，旅行期间每日更新",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "注意现金与银行卡安全，避免一次携带大量现金"
      },
      "focus": {
        "prep": [
          "按照机票、住宿、交通、餐饮、购物、备用金等分类估算费用。",
          "选择支付方式：现金、国际信用卡、旅行卡、移动支付，了解手续费。",
          "建立 Excel 或预算 App，按不同币种记录并设置汇率更新。"
        ],
        "steps": [
          {
            "title": "兑换与分配",
            "detail": "在出发前兑换部分现金，剩余使用信用卡或旅行卡，区分每日限额。"
          },
          {
            "title": "旅行中记录",
            "detail": "每天更新支出，转换成主账户货币，保持预算透明。"
          },
          {
            "title": "风险控制",
            "detail": "预设紧急备用金与信用卡，监控异常交易并准备客服联系方式。"
          },
          {
            "title": "回国结算",
            "detail": "归还余币、整理账单，分析预算执行情况。"
          }
        ],
        "dos": [
          "关注信用卡免手续费国家，优先使用带芯片的卡片。",
          "设置每日或每周消费提醒，及时调整计划。"
        ],
        "donts": [
          "不要大量兑换冷门货币，可选择美元或当地 ATM 提现。",
          "不要在非正规兑换点换钱，注意安全。"
        ],
        "pitfalls": [
          "未预留小费、城市税等隐性支出，导致预算不足。",
          "忽视汇率波动，导致刷卡金额与预估差距大。"
        ],
        "tips": [
          "使用多币种账户或信用卡（如银联+Visa/Master 双通）。",
          "创建消费类别图表，旅途中快速掌握成本结构。"
        ],
        "resources": [
          {
            "label": "多币种旅行预算模板",
            "note": "按类别管理支出与汇率"
          },
          {
            "label": "信用卡境外支付指南",
            "note": "了解手续费、免税和安全提示"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "多币种预算要点",
            "body": [
              "核心费用估算与敞口汇率",
              "现金/信用卡/旅行卡比例",
              "每日记账提醒与限额",
              "紧急备用金与客服信息"
            ]
          }
        ]
      }
    },
    {
      "id": "first-airport-transit-stay",
      "title": "第一次规划跨夜中转停留",
      "category": "出行与交通",
      "categoryId": "travel-abroad",
      "tags": ["转机", "机场过夜", "旅行安排"],
      "keywords": ["机场中转", "过夜停留", "签证要求", "行李处理", "休息选择"],
      "intro": "了解签证、行李与休息选项，让第一次跨夜转机不手忙脚乱。",
      "stats": {
        "duration": "准备 3 天，执行根据航班",
        "cost": "0–600 元（休息室或酒店）",
        "difficulty": "容易",
        "safety": "注意机场治安，保管重要证件"
      },
      "focus": {
        "prep": [
          "确认中转国是否需要过境签，了解入境或免签条件。",
          "查询航空公司行李政策，确认是否需要取行李再办理托运。",
          "列出休息选择：机场休息室、胶囊酒店、附近酒店、免费休息区。"
        ],
        "steps": [
          {
            "title": "安排休息与餐饮",
            "detail": "预约休息室或机场酒店，准备夜间餐食和洗漱用品。"
          },
          {
            "title": "制定时间表",
            "detail": "记录下一程登机口开放时间、安检排队时间与注意事项。"
          },
          {
            "title": "安保措施",
            "detail": "使用密码锁、行李带，重要证件随身携带。",
          },
          {
            "title": "补充任务",
            "detail": "利用中转时间办理电话卡、兑换货币或购买当地交通卡。"
          }
        ],
        "dos": [
          "提前打印下一程登机牌或准备电子版本，便于转机。",
          "在机场地图上标记洗手间、充电区、饮水点等设施。"
        ],
        "donts": [
          "不要忽视时差，设置多重闹钟防止误机。",
          "不要离开机场保安区太久，以免再次入境安检耗时。"
        ],
        "pitfalls": [
          "忽略机场宵禁或关闭时间，一些区域夜间不可用。",
          "未考虑当地货币支付，导致无法购买餐饮。"
        ],
        "tips": [
          "下载机场官方 App，实时查看航班与安检情况。",
          "准备轻薄毛毯或外套，以防机场空调温度低。"
        ],
        "resources": [
          {
            "label": "各大机场中转指南",
            "note": "了解设施、休息区域与签证政策"
          },
          {
            "label": "航空公司中转服务政策",
            "note": "查看是否提供酒店或餐券"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "跨夜转机计划表",
            "body": [
              "签证/免签确认与航班信息",
              "行李托运与保管安排",
              "休息、餐饮与洗漱计划",
              "醒来闹钟与登机提醒"
            ]
          }
        ]
      }
    },
    {
      "id": "first-work-from-abroad-checklist",
      "title": "第一次准备海外远程办公",
      "category": "出行与交通",
      "categoryId": "travel-abroad",
      "tags": ["远程办公", "签证合规", "网络保障"],
      "keywords": ["海外远程工作", "签证限制", "网络稳定", "时差", "数据安全"],
      "intro": "确认签证、网络与工具，让第一次海外远程办公顺利执行。",
      "stats": {
        "duration": "准备 3–4 周，执行覆盖整个旅程",
        "cost": "300–1500 元（网络、设备、保险）",
        "difficulty": "中等",
        "safety": "注意数据安全与劳动合同约束，遵守当地法律"
      },
      "focus": {
        "prep": [
          "确认目的地签证是否允许远程工作，必要时申请数字游民或商务签证。",
          "与雇主沟通时区、工作计划、 VPN 和数据安全要求。",
          "准备网络备份方案：光纤、移动热点、共享办公空间。"
        ],
        "steps": [
          {
            "title": "设备与软件",
            "detail": "携带工作电脑、加密硬盘、移动电源，预装 VPN 与远程桌面软件。"
          },
          {
            "title": "时区与排班",
            "detail": "制定跨时区日程，设置双时区日历与提醒。"
          },
          {
            "title": "合规与税务",
            "detail": "了解当地税务或劳动法规，必要时咨询 HR 或律师。"
          },
          {
            "title": "健康与保险",
            "detail": "购买涵盖工作场景的旅行保险，保持工作生活平衡。"
          }
        ],
        "dos": [
          "使用密码管理器与双重认证，保障账号安全。",
          "选择安静的住宿或共享办公空间，确保会议质量。"
        ],
        "donts": [
          "不要在公共 Wi-Fi 上处理敏感文件，需使用加密网络。",
          "不要违反签证规定从事当地就业活动。"
        ],
        "pitfalls": [
          "忽视时差导致会议迟到，需提前模拟安排。",
          "当地电压标准不同，未携带转换器导致设备损坏。"
        ],
        "tips": [
          "使用噪音消除耳机，提高会议体验。",
          "建立工作仪式感，避免因旅行心态影响效率。"
        ],
        "resources": [
          {
            "label": "数字游民签证政策汇总",
            "note": "了解各国远程工作许可"
          },
          {
            "label": "远程办公安全指南",
            "note": "提升数据与设备安全意识"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "海外远程办公准备",
            "body": [
              "签证与合规确认",
              "设备、软件与网络备份",
              "工作日程与时区沟通",
              "保险、健康与紧急联系人"
            ]
          }
        ]
      }
    },
    {
      "id": "first-family-travel-document-pack",
      "title": "第一次为全家整理出境证件包",
      "category": "出行与交通",
      "categoryId": "travel-abroad",
      "tags": ["家庭旅行", "证件管理", "出入境"],
      "keywords": ["出境证件", "家庭旅行", "授权书", "电子备份", "通关材料"],
      "intro": "核对护照、签证与授权文件，让第一次家庭证件打包万无一失。",
      "stats": {
        "duration": "准备 2 周，旅行期间随身携带",
        "cost": "0–200 元（证件夹、防水袋）",
        "difficulty": "容易",
        "safety": "备份电子文件并妥善保管，避免遗失或泄露"
      },
      "focus": {
        "prep": [
          "检查全家护照有效期（至少 6 个月），确认签证或入境许可。",
          "准备儿童出境所需授权书、出生证明、监护证明等。",
          "制作证件包：护照夹、行程单、机票、保险、酒店确认、疫苗证明。"
        ],
        "steps": [
          {
            "title": "电子备份",
            "detail": "扫描证件存入加密云盘与手机，设置家人共享。"
          },
          {
            "title": "实体打包",
            "detail": "按成员分区放置，搭配颜色标签，方便海关快速拿取。"
          },
          {
            "title": "通关准备",
            "detail": "打印海关申报、健康码、入境卡样本，熟悉填写要求。"
          },
          {
            "title": "随身携带",
            "detail": "旅行途中将证件放在腰包或防盗包，夜间放在安全位置。"
          }
        ],
        "dos": [
          "准备紧急联络卡，包含国内外联系人和领事馆信息。",
          "为儿童准备护照夹或绳子，教育其保管意识。"
        ],
        "donts": [
          "不要将所有证件放在托运行李，必须随身携带。",
          "不要拍摄带有护照号的照片分享到社交媒体。"
        ],
        "pitfalls": [
          "忽视入境要求，如疫苗证明或健康申报，导致被拒入。",
          "证件混乱导致排队延误，缺乏分区管理。"
        ],
        "tips": [
          "制作“证件交接表”，列出谁持有哪份文件。",
          "使用 RFID 防盗护照夹，提高安全性。"
        ],
        "resources": [
          {
            "label": "中国领事服务网出境指南",
            "note": "了解所需文件与注意事项"
          },
          {
            "label": "主要国家入境文件要求",
            "note": "提前核查疫苗、健康申报等要求"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "家庭出境证件清单",
            "body": [
              "护照、签证与复印件",
              "儿童授权书与出生证明",
              "机票、酒店、旅行保险",
              "紧急联系卡与领事馆信息"
            ]
          }
        ]
      }
    }
  ]
)

# (Data to be populated below)

# --- 税务筹划与合规（finance-tax） --------------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-tax-residency-evaluation",
      "title": "第一次评估个人税收居民身份",
      "category": "财务与公共服务",
      "categoryId": "finance-tax",
      "tags": ["税收居民", "跨城市工作", "纳税筹划"],
      "keywords": ["税收居民身份", "居住天数", "所得来源", "申报义务", "风险评估"],
      "intro": "核算居住天数、收入来源与证件信息，让第一次税收居民身份评估准确合规。",
      "stats": {
        "duration": "准备 3 天，评估 1 天",
        "cost": "0–300 元（咨询费）",
        "difficulty": "中等",
        "safety": "如涉境外收入建议咨询专业税务师，避免误报漏报"
      },
      "focus": {
        "prep": [
          "整理近两年在中国境内居住天数、出入境记录与工作合同。",
          "统计境内外收入来源：工资、股息、房租、咨询费等。",
          "准备身份证明、护照、签证、居住证等证件复印件。"
        ],
        "steps": [
          {
            "title": "核对居住天数",
            "detail": "使用出入境记录或旅行行程，判断是否满足 183 天标准。"
          },
          {
            "title": "梳理收入结构",
            "detail": "按来源划分境内境外收入，标注是否已纳税。"
          },
          {
            "title": "评估义务",
            "detail": "对照《个人所得税法实施条例》，确认是否需要全球征税申报。"
          },
          {
            "title": "记录与咨询",
            "detail": "将判断结果和待确认问题整理，必要时咨询税务师或当地税务局。"
          }
        ],
        "dos": [
          "定期更新居住天数表，与 HR 或出入境记录核对。",
          "保留境外收入的纳税凭证，避免重复征税。"
        ],
        "donts": [
          "不要忽视临时派驻、短期差旅产生的天数，合并计算。",
          "不要自行解读复杂条款，涉及双边协议请向专业人士确认。"
        ],
        "pitfalls": [
          "忽略配偶或子女在境外的资产信息，可能影响家庭纳税义务。",
          "未留存凭证导致日后审计困难，建议电子化存档。"
        ],
        "tips": [
          "制作电子表格记录每次出入境，设置提醒接近 183 天时检查。",
          "关注国家税务总局发布的居民身份认定指南。"
        ],
        "resources": [
          {
            "label": "国家税务总局个人所得税政策问答",
            "note": "了解居民身份认定条件"
          },
          {
            "label": "中国税收居民判定指引",
            "note": "分场景提供判断流程"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "税收居民评估清单",
            "body": [
              "出入境记录与居住天数",
              "境内外收入与纳税凭证",
              "居留证件与工作合同",
              "待咨询问题与联系人"
            ]
          }
        ]
      }
    },
    {
      "id": "first-special-deduction-archive",
      "title": "第一次搭建专项附加扣除资料档案",
      "category": "财务与公共服务",
      "categoryId": "finance-tax",
      "tags": ["专项附加扣除", "资料管理", "个税"],
      "keywords": ["专项扣除", "资料归档", "个税 APP", "家庭信息", "年度申报"],
      "intro": "整理扣除项目、核对凭证与建立档案，让第一次专项附加扣除申报更轻松。",
      "stats": {
        "duration": "准备 1 周，维护按月更新",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "注意隐私信息，存放在加密盘或安全文件夹"
      },
      "focus": {
        "prep": [
          "列出可申报项目：子女教育、继续教育、住房贷款、住房租金、赡养老人、托育等。",
          "收集证明材料：学费发票、合同、贷款利息清单、赡养协议、出生证明等。",
          "在个税 App 中核对家庭成员信息与扣除比例，设定提醒。"
        ],
        "steps": [
          {
            "title": "建立资料夹",
            "detail": "将纸质材料分类装订，电子扫描存入命名规范的文件夹。"
          },
          {
            "title": "录入税务系统",
            "detail": "登录个税 App，逐项填写扣除信息并保存。"
          },
          {
            "title": "设置更新节奏",
            "detail": "新学期开学、租约更新等节点及时补充资料。"
          },
          {
            "title": "年度复核",
            "detail": "汇算前核对全年扣除金额，准备可能需要补交的资料。"
          }
        ],
        "dos": [
          "与配偶协调扣除比例，避免重复申报或遗漏。",
          "保留所有原件至少 5 年，以备稽查。"
        ],
        "donts": [
          "不要在未确认符合条件时提前录入，避免影响汇算。",
          "不要将敏感信息存放于公开云盘，注意加密。"
        ],
        "pitfalls": [
          "未注意租赁合同或学籍变更，导致扣除无效。",
          "手工记录容易遗漏，建议使用表格或提醒工具。"
        ],
        "tips": [
          "使用二维码或链接在 App 中快速上传附件。",
          "与 HR 或财务确认公司是否协助申报，避免重复操作。"
        ],
        "resources": [
          {
            "label": "国家税务总局专项附加扣除操作指南",
            "note": "了解填报要求与常见问题"
          },
          {
            "label": "个税 App 使用手册",
            "note": "熟悉录入与修改流程"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "专项附加扣除资料表",
            "body": [
              "子女教育：学籍证明+费用凭证",
              "住房支出：合同、还款计划或租赁合同",
              "赡养老人：协议、身份证明",
              "继续教育/托育：发票与证书"
            ]
          }
        ]
      }
    },
    {
      "id": "first-freelancer-tax-estimate",
      "title": "第一次为自由职业收入测算个税",
      "category": "财务与公共服务",
      "categoryId": "finance-tax",
      "tags": ["自由职业", "预缴税", "筹划"],
      "keywords": ["自由职业", "个税测算", "成本抵扣", "预缴", "记账工具"],
      "intro": "弄清收入分类、成本票据与预缴流程，让第一次自由职业税务测算更靠谱。",
      "stats": {
        "duration": "准备 1 周，按月/季度复盘",
        "cost": "0–500 元（财税工具或咨询）",
        "difficulty": "较高",
        "safety": "如金额较大建议办理个体户或聘请代账，确保合规"
      },
      "focus": {
        "prep": [
          "汇总收入类型：劳务报酬、稿酬、特许权使用费、经营所得等。",
          "收集成本票据（软件订阅、差旅、场地）并与收入项目匹配。",
          "了解是否需要到税务局实名登记或托管代征。"
        ],
        "steps": [
          {
            "title": "分类收入",
            "detail": "按税法将收入归类，分别计算应纳税额和适用税率。"
          },
          {
            "title": "测算税款",
            "detail": "使用电子表格或财税软件计算应纳税额与可扣除项目。"
          },
          {
            "title": "预缴申报",
            "detail": "按月或按次通过电子税务局申报并缴税，保留回执。"
          },
          {
            "title": "建立账本",
            "detail": "记录收入、成本、税款与客户信息，为年度汇算准备。"
          }
        ],
        "dos": [
          "及时索取发票或签署合同，确保收入合法。",
          "为税款预留账户余额，避免拖欠。"
        ],
        "donts": [
          "不要混用个人与业务账户，建议区分收支。",
          "不要忽视地方政策，部分地区需线下办理。"
        ],
        "pitfalls": [
          "没有保存成本凭证，导致税负过高。",
          "忘记预缴导致滞纳金，需设置提醒。"
        ],
        "tips": [
          "使用记账应用自动分类收入与支出。",
          "考虑成立个体工商户，享受核定征收政策。"
        ],
        "resources": [
          {
            "label": "个人所得税分类征收指南",
            "note": "了解不同收入类型适用税率"
          },
          {
            "label": "电子税务局申报教程",
            "note": "掌握线上预缴流程"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "自由职业税务档案",
            "body": [
              "客户合同与发票",
              "收入、成本、税款记录",
              "预缴申报回执",
              "年度汇算准备清单"
            ]
          }
        ]
      }
    },
    {
      "id": "first-rental-income-tax-filing",
      "title": "第一次申报房屋租金收入个税",
      "category": "财务与公共服务",
      "categoryId": "finance-tax",
      "tags": ["房屋租赁", "税务申报", "租金收入"],
      "keywords": ["租金个税", "租赁合同", "完税证明", "代扣代缴", "地方附加税"],
      "intro": "明确税率、准备合同与完税凭证，让第一次房屋租金申报合规省心。",
      "stats": {
        "duration": "准备 3 天，办理 1 天",
        "cost": "0–100 元（交通费等）",
        "difficulty": "中等",
        "safety": "谨防中介或租客逃漏税风险，依法开具发票或完税凭证"
      },
      "focus": {
        "prep": [
          "准备房屋产权证、租赁合同、租客身份证明和租金收款凭证。",
          "了解当地税率（按月 80%×税率或核定征收），确认是否需缴纳附加税。",
          "查询线上办理渠道（电子税务局、微信小程序）或预约线下窗口。"
        ],
        "steps": [
          {
            "title": "确定纳税方式",
            "detail": "判断是否由中介代扣或房东自行申报，核对扣缴金额。"
          },
          {
            "title": "录入申报信息",
            "detail": "线上填报房产地址、租期、租金、减免政策并上传合同。"
          },
          {
            "title": "缴税与开票",
            "detail": "完成缴税后下载完税证明，必要时开具租金发票给租客。"
          },
          {
            "title": "档案管理",
            "detail": "建立电子归档，包括合同、完税凭证与发票，方便年终汇算。"
          }
        ],
        "dos": [
          "核实租客是否需要抵扣租金，配合上传房东信息。",
          "关注税务局优惠政策，如租赁公租房减免等。"
        ],
        "donts": [
          "不要以现金收租不留凭证，难以证明收入。",
          "不要忽视出租平台代扣情况，需核对合同。"
        ],
        "pitfalls": [
          "忘记变更租期或租金，导致税额不准。",
          "未按月申报被罚滞纳金，设置提醒。"
        ],
        "tips": [
          "可选用银行自动扣税或日历提醒，避免遗忘。",
          "关注当地电子发票政策，方便租客申请补贴。"
        ],
        "resources": [
          {
            "label": "地方税务局租赁所得申报指南",
            "note": "了解具体税率与流程"
          },
          {
            "label": "电子税务局房产租赁操作视频",
            "note": "一步步完成线上申报"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "租金申报材料",
            "body": [
              "房产证与房屋信息",
              "租赁合同与租客信息",
              "收款记录与银行流水",
              "完税证明与发票存档"
            ]
          }
        ]
      }
    },
    {
      "id": "first-overseas-income-reporting",
      "title": "第一次申报境外所得",
      "category": "财务与公共服务",
      "categoryId": "finance-tax",
      "tags": ["境外收入", "税务申报", "双重征税"],
      "keywords": ["境外所得", "税收协定", "抵免", "申报表", "资料翻译"],
      "intro": "收集境外纳税凭证、了解抵免政策，让第一次境外所得申报准确无误。",
      "stats": {
        "duration": "准备 2–3 周，申报 1–2 天",
        "cost": "200–1000 元（翻译、认证或咨询费）",
        "difficulty": "较高",
        "safety": "涉及双重征税协定，建议专业税务师协助"
      },
      "focus": {
        "prep": [
          "列出境外收入类型（工资、股息、股票期权、租金等）与对应国家。",
          "准备境外纳税凭证、工资单、银行流水，必要时翻译并公证。",
          "阅读相关税收协定，确认可抵免税额计算方式。"
        ],
        "steps": [
          {
            "title": "核对汇率与时间",
            "detail": "按照国家税务总局公布的汇率转换境外收入。"
          },
          {
            "title": "填写申报表",
            "detail": "在个人所得税 APP 中选择境外所得模块，逐项录入。"
          },
          {
            "title": "申请抵免",
            "detail": "填写抵免税额，上传境外完税证明，确保数据一致。"
          },
          {
            "title": "归档与跟踪",
            "detail": "保存申报回执与资料，关注是否需要补充说明或稽查。"
          }
        ],
        "dos": [
          "关注不同国家的申报截止日期，避免重复或遗漏。",
          "记录汇率来源和日期，保持一致性。"
        ],
        "donts": [
          "不要忽视小额境外收入，同样需要申报。",
          "不要缺少证明文件地申请抵免，可能被退回。"
        ],
        "pitfalls": [
          "复杂的股票与期权收入容易错误，建议寻求专业帮助。",
          "资料翻译不规范导致不被认可，需使用专业翻译。"
        ],
        "tips": [
          "建立境外收入台账，逐月更新。",
          "提前预约税务局窗口，现场咨询更明确。"
        ],
        "resources": [
          {
            "label": "境外所得申报操作指南",
            "note": "详细步骤与常见问题"
          },
          {
            "label": "中国与主要国家税收协定",
            "note": "查询抵免条款与证明要求"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "境外所得申报资料",
            "body": [
              "境外收入明细与纳税凭证",
              "相应公证/翻译件",
              "汇率换算表",
              "抵免计算表与申报回执"
            ]
          }
        ]
      }
    },
    {
      "id": "first-tax-refund-tracking",
      "title": "第一次建立退税进度跟踪表",
      "category": "财务与公共服务",
      "categoryId": "finance-tax",
      "tags": ["退税", "流程跟踪", "资金管理"],
      "keywords": ["退税进度", "银行账户", "提醒", "异常处理", "汇算清缴"],
      "intro": "记录申报时间、审核阶段与到账状态，让第一次退税跟踪心中有数。",
      "stats": {
        "duration": "准备 1 天，跟踪 2–8 周",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "核对银行卡信息与身份验证，谨防钓鱼短信"
      },
      "focus": {
        "prep": [
          "确认退税申报日期、申报途径（个税 APP、电子税务局）。",
          "核对绑定银行卡、开户行、手机号等信息。",
          "创建电子表格或提醒工具记录状态与客服电话。"
        ],
        "steps": [
          {
            "title": "收集状态信息",
            "detail": "从申报平台查询审核进度，记录关键节点（受理、审核、退库）。"
          },
          {
            "title": "设置提醒",
            "detail": "每周检查一次，超过 30 天未到账时联系税务局或银行。"
          },
          {
            "title": "处理异常",
            "detail": "若提示失败，确认银行卡状态、姓名拼写或账目差异。"
          },
          {
            "title": "到账确认",
            "detail": "到账后记录日期与金额，更新财务计划。"
          }
        ],
        "dos": [
          "使用官方渠道查询进度，不点击陌生短信链接。",
          "保留沟通记录与受理编号，便于追踪。"
        ],
        "donts": [
          "不要频繁修改银行卡或手机号，容易触发风控。",
          "不要忽视税务局反馈，需及时补充资料。"
        ],
        "pitfalls": [
          "未及时关注进度，错过补充材料期限。",
          "忘记记录到账信息，无法复核财务计划。"
        ],
        "tips": [
          "用日历提醒将重要节点写入，如预计到账日期。",
          "将退款金额纳入现金流规划，提前安排用途。"
        ],
        "resources": [
          {
            "label": "个人所得税 APP 退税查询指南",
            "note": "逐步查看进度与回执"
          },
          {
            "label": "银行退税到账常见问题",
            "note": "了解到账失败原因与处理方式"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "退税跟踪表字段",
            "body": [
              "申报日期与渠道",
              "审核状态与更新时间",
              "客服沟通记录",
              "到账日期与金额"
            ]
          }
        ]
      }
    },
    {
      "id": "first-education-deduction-plan",
      "title": "第一次规划全年教育类税收扣除",
      "category": "财务与公共服务",
      "categoryId": "finance-tax",
      "tags": ["教育支出", "税收扣除", "家庭财务"],
      "keywords": ["教育扣除", "培训费用", "票据管理", "家庭预算", "政策对照"],
      "intro": "提前收集教育支出凭证并建立预算，让第一次教育扣除规划更有序。",
      "stats": {
        "duration": "准备 2 周，滚动更新全年",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "保留正规发票，注意机构资质与票据真实性"
      },
      "focus": {
        "prep": [
          "整理孩子学费、校外培训、托育、资格考试等教育支出项目。",
          "确认可纳入扣除的范围与限额，区分增值税普通发票与收据。",
          "建立电子表格，记录支付日期、金额、机构信息与课程周期。"
        ],
        "steps": [
          {
            "title": "确认政策",
            "detail": "查阅当地教育扣除政策，与专项附加扣除政策对照。"
          },
          {
            "title": "收集票据",
            "detail": "与培训机构确认发票开具周期，及时索取并验证真伪。"
          },
          {
            "title": "预算分配",
            "detail": "将可扣除金额纳入家庭预算，结合储蓄与教育基金。"
          },
          {
            "title": "归档与提醒",
            "detail": "建立文件夹或云端档案，每季度核对进度，准备年度汇算。"
          }
        ],
        "dos": [
          "关注政策调整，及时更新可扣除范围。",
          "与配偶协调申报主体，确保扣除权益最大化。"
        ],
        "donts": [
          "不要使用学费截图替代正规发票，无法作为扣除依据。",
          "不要忽视课程中途退费的处理，需调整记录。"
        ],
        "pitfalls": [
          "票据散乱、丢失导致无法扣除，建议扫描备份。",
          "未核实培训机构资质，发票无效。"
        ],
        "tips": [
          "使用标记工具区分不同孩子的支出，避免混淆。",
          "设定季度提醒，检查发票与课程进度。"
        ],
        "resources": [
          {
            "label": "教育费用税收优惠政策汇编",
            "note": "了解国家及地方支持措施"
          },
          {
            "label": "发票真伪查验平台",
            "note": "在线核验票据有效性"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "教育扣除资料包",
            "body": [
              "学费/培训发票与合同",
              "课程时间表与机构资格",
              "家庭预算与支付记录",
              "年度汇算所需证明"
            ]
          }
        ]
      }
    },
    {
      "id": "first-tax-audit-readiness-check",
      "title": "第一次进行涉税风险自查",
      "category": "财务与公共服务",
      "categoryId": "finance-tax",
      "tags": ["税务风险", "自查清单", "资料合规"],
      "keywords": ["税务自查", "凭证整理", "稽查应对", "流程梳理", "风险评估"],
      "intro": "梳理票据、对照政策并模拟问答，让第一次涉税风险自查心中有数。",
      "stats": {
        "duration": "准备 1 周，自查 1–2 天",
        "cost": "0–500 元（代账或咨询）",
        "difficulty": "较高",
        "safety": "如涉及大额交易建议聘请专业税务师"
      },
      "focus": {
        "prep": [
          "列出近三年主要收入与扣除事项，归类保存凭证。",
          "对照税务局发布的风险提示，筛查高风险项目（股票、房产、境外收入等）。",
          "准备自查表，包含问题描述、现有凭证与补齐计划。"
        ],
        "steps": [
          {
            "title": "核对申报记录",
            "detail": "下载历年个税、增值税或经营所得申报记录，与实际收入对比。"
          },
          {
            "title": "检查凭证完整性",
            "detail": "确认每项扣除和抵免有对应票据或合同支持。"
          },
          {
            "title": "模拟问答",
            "detail": "准备可能被问到的细节（资金来源、合同背景），形成答复模板。"
          },
          {
            "title": "制定整改计划",
            "detail": "如发现问题（漏报、迟报），及时补申报或缴纳税款。"
          }
        ],
        "dos": [
          "保持心态平和，自查目的是提前发现问题。",
          "将电子凭证备份到加密硬盘，防止丢失。"
        ],
        "donts": [
          "不要伪造或篡改凭证，违法风险极高。",
          "不要忽视小额差异，积累下来也会触发稽查。"
        ],
        "pitfalls": [
          "只关注某一年申报，忽视早期记录。",
          "缺乏整改计划导致自查无效，必须落实到行动。"
        ],
        "tips": [
          "使用自查工具或清单，逐项勾选确保覆盖面。",
          "关注税务局短信或官方渠道，及时响应通知。"
        ],
        "resources": [
          {
            "label": "个人涉税风险提示清单",
            "note": "国家税务总局发布的常见风险"
          },
          {
            "label": "补申报与更正指南",
            "note": "了解如何补缴与更正申报"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "税务自查清单",
            "body": [
              "收入与申报一致性核对",
              "扣除凭证与票据完整度",
              "境外/经营所得等特殊项目",
              "整改措施与时间表"
            ]
          }
        ]
      }
    }
  ]
)

# (Data to be populated below)

# --- 家务与清洁管理（home-cleaning） -----------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-kitchen-deep-clean-loop",
      "title": "第一次完成厨房深度清洁循环",
      "category": "居家与生活",
      "categoryId": "home-cleaning",
      "tags": ["厨房清洁", "家务计划", "卫生安全"],
      "keywords": ["厨房深清", "油污处理", "消毒", "清洁计划", "工具清单"],
      "intro": "拆解流程、准备工具并记录周期，让第一次厨房深清高效彻底。",
      "stats": {
        "duration": "准备 1 天，执行 4–5 小时",
        "cost": "100–300 元（清洁剂、工具）",
        "difficulty": "中等",
        "safety": "佩戴手套与口罩，注意清洁剂通风与儿童安全"
      },
      "focus": {
        "prep": [
          "列出需处理区域：油烟机、灶台、台面、橱柜、冰箱、地面排水口。",
          "准备工具：去油剂、小苏打、橡胶手套、刮刀、刷子、密封袋。",
          "打印深清流程与时间表，安排分工或音乐播单提升效率。"
        ],
        "steps": [
          {
            "title": "断电与清空",
            "detail": "关闭电源、拆卸油烟机滤网与灶具零件，收起台面物品。"
          },
          {
            "title": "分区去污",
            "detail": "先处理油污重灾区（油烟机、灶台），再清洁橱柜门板、抽屉与台面。"
          },
          {
            "title": "冰箱消毒与归位",
            "detail": "清点食材、擦拭隔层，使用小苏打除味并按食材分类摆放。"
          },
          {
            "title": "地面排水与复位",
            "detail": "清洁地面排水口、拖地并检查电器复位，记录需要补货的用品。"
          }
        ],
        "dos": [
          "使用温水加洗洁精浸泡滤网与零件，提升去油效率。",
          "拍摄清洁前后对比，监督质量并激励坚持。"
        ],
        "donts": [
          "不要混用漂白剂与酸性清洁剂，避免有毒气体。",
          "不要忘记抽油烟机内部、插座等隐蔽角落。"
        ],
        "pitfalls": [
          "流程没有拆分导致疲劳，可分两天完成或与家人合作。",
          "忽略定期维护，建议建立季度深清提醒。"
        ],
        "tips": [
          "在油污重的地方铺上保鲜膜或报纸，日常更易打理。",
          "深清完成后记录下次计划，形成循环。"
        ],
        "resources": [
          {
            "label": "厨房深度清洁流程图",
            "note": "按区域列出操作步骤"
          },
          {
            "label": "环保除油剂配方",
            "note": "自制安全清洁剂"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "厨房深清清单",
            "body": [
              "油烟机滤网与风轮",
              "灶台、台面与水槽",
              "橱柜内外、调味品整理",
              "冰箱除霜与排水口清洁"
            ]
          }
        ]
      }
    },
    {
      "id": "first-allergy-safe-cleaning-plan",
      "title": "第一次制定防过敏清洁计划",
      "category": "居家与生活",
      "categoryId": "home-cleaning",
      "tags": ["过敏防护", "清洁计划", "健康生活"],
      "keywords": ["尘螨控制", "除潮", "空气净化", "过敏原清单", "清洁周期"],
      "intro": "识别过敏源、调整清洁频率和工具，让第一次防过敏计划覆盖全屋。",
      "stats": {
        "duration": "准备 3 天，执行周期 4 周复盘",
        "cost": "200–800 元（防螨品、净化器耗材）",
        "difficulty": "中等",
        "safety": "过敏症状严重者需遵医嘱，使用低过敏性清洁品"
      },
      "focus": {
        "prep": [
          "根据医生建议列出主要过敏原（尘螨、花粉、霉菌、宠物毛）。",
          "采购 HEPA 吸尘器、防螨床品、高温蒸汽机等工具。",
          "制作清洁日历，标注每日、每周、每月任务。"
        ],
        "steps": [
          {
            "title": "卧室控螨",
            "detail": "每周热水洗床品，使用防螨罩，床垫与枕头定期晒或蒸汽处理。"
          },
          {
            "title": "客厅除尘",
            "detail": "使用 HEPA 吸尘器或湿布清洁布艺家具，减少扬尘。"
          },
          {
            "title": "湿区防霉",
            "detail": "浴室保持通风，使用除湿机或干燥剂，并定期使用除霉剂。"
          },
          {
            "title": "空气循环与复盘",
            "detail": "维护空气净化器滤网，记录症状变化并调整计划。"
          }
        ],
        "dos": [
          "选用无香低敏清洁剂，避免刺激性气味。",
          "定期给玩具、窗帘、地毯高温清洗或日晒。"
        ],
        "donts": [
          "不要频繁使用含氨水或漂白水而无通风，可能触发症状。",
          "不要忽视空调滤网，积灰容易滋生霉菌。"
        ],
        "pitfalls": [
          "只清洁卧室忽略客厅和车内，导致效果有限。",
          "缺乏记录无法判断改善程度，建议用症状日记。"
        ],
        "tips": [
          "在家中设置脱鞋区与外套存放点，减少户外过敏原。",
          "利用手机提醒管理滤网更换与清洁周期。"
        ],
        "resources": [
          {
            "label": "中国过敏性鼻炎防控指南",
            "note": "了解家庭环境改善建议"
          },
          {
            "label": "尘螨清除操作手册",
            "note": "详细说明高温、湿洗等方法"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "防过敏清洁日历",
            "body": [
              "每日：通风、湿擦高频区域",
              "每周：热水洗床品、吸尘布艺",
              "每月：空调/净化器滤网维护",
              "季节：除湿与霉菌排查"
            ]
          }
        ]
      }
    },
    {
      "id": "first-green-cleaning-kit",
      "title": "第一次配置环保清洁工具包",
      "category": "居家与生活",
      "categoryId": "home-cleaning",
      "tags": ["环保清洁", "自制清洁剂", "家庭健康"],
      "keywords": ["环保清洁剂", "小苏打", "白醋", "工具整理", "安全储存"],
      "intro": "准备材料、调配比例与标签标识，让第一次环保清洁套件安全好用。",
      "stats": {
        "duration": "准备 2 天，调配与标记 2 小时",
        "cost": "100–200 元（容器与原料）",
        "difficulty": "容易",
        "safety": "避免混用酸碱，储存时远离儿童并标注内容"
      },
      "focus": {
        "prep": [
          "收集环保原料：小苏打、白醋、柠檬酸、酒精、卡斯蒂利亚皂等。",
          "准备喷雾瓶、量杯、标签纸与防水笔，便于调配与记录比例。",
          "根据不同场景（厨房、浴室、玻璃）设计配方清单。"
        ],
        "steps": [
          {
            "title": "调配基础清洁剂",
            "detail": "按配方混合多功能清洁剂、除垢剂、玻璃清洁剂，标注用途与稀释比例。"
          },
          {
            "title": "配置工具收纳",
            "detail": "使用工具箱或收纳盒分类存放喷瓶、刷子与擦布。"
          },
          {
            "title": "建立使用指南",
            "detail": "制作一张“使用注意事项”贴在收纳盒，提醒通风与安全操作。"
          },
          {
            "title": "测试与优化",
            "detail": "先在小面积试用，根据效果调整比例或添加精油除味。"
          }
        ],
        "dos": [
          "明确每种清洁剂的用途，避免交叉污染。",
          "使用玻璃或食品级塑料容器，减少化学反应。"
        ],
        "donts": [
          "不要将漂白剂与酸性物质混合，避免有毒气体。",
          "不要在大理石、木质表面使用高酸度清洁剂。"
        ],
        "pitfalls": [
          "标签不清导致误用，建议写上配方与制作日期。",
          "忽略补充计划，导致用完后回到传统清洁剂。"
        ],
        "tips": [
          "使用彩色喷瓶区分用途，提升效率。",
          "记录每次调整后的比例，建立专属配方库。"
        ],
        "resources": [
          {
            "label": "环保清洁配方手册",
            "note": "提供常见场景的安全比例"
          },
          {
            "label": "家庭化学安全指南",
            "note": "了解混合禁忌与储存建议"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "环保清洁工具包内容",
            "body": [
              "多功能清洁剂（小苏打+白醋+水）",
              "玻璃清洁剂（酒精+蒸馏水）",
              "除垢剂（柠檬酸+温水）",
              "工具：竹纤维布、刷子、喷瓶与标签"
            ]
          }
        ]
      }
    },
    {
      "id": "first-family-laundry-calendar",
      "title": "第一次建立家庭洗衣与晾晒排班表",
      "category": "居家与生活",
      "categoryId": "home-cleaning",
      "tags": ["洗衣计划", "家庭分工", "家务管理"],
      "keywords": ["洗衣排班", "衣物分类", "烘干计划", "家务协作", "提醒系统"],
      "intro": "分类衣物、规划周期和分工，让第一次家庭洗衣计划井然有序。",
      "stats": {
        "duration": "准备 2 天，执行与优化 2 周",
        "cost": "0–100 元（收纳篮、标签）",
        "difficulty": "容易",
        "safety": "使用洗涤剂时注意儿童安全，避免混入危险化学品"
      },
      "focus": {
        "prep": [
          "统计家庭衣物类型（白色、深色、运动、宝宝、床品），确定周洗次数。",
          "准备分类洗衣篮、标签和晾晒空间，评估洗衣机与烘干机容量。",
          "制作排班表，安排家庭成员承担投洗、晾晒、折叠等不同角色。"
        ],
        "steps": [
          {
            "title": "建立分类与预处理",
            "detail": "设立专用篮或袋，提示需预处理的污渍，提前浸泡或喷洗。"
          },
          {
            "title": "制定排班",
            "detail": "每周固定洗衣日，标注负责人的名字与时间段。"
          },
          {
            "title": "晾晒与烘干",
            "detail": "制定晾晒顺序、阳台使用规则或烘干机过滤网清洁提醒。"
          },
          {
            "title": "折叠与收纳",
            "detail": "完成后放入各自收纳区，记录遗失或损坏的衣物。"
          }
        ],
        "dos": [
          "让孩子参与分类或折叠，培养家务参与感。",
          "利用日历或智能插座设置洗衣提醒与完成通知。"
        ],
        "donts": [
          "不要混洗特殊材质（羊毛、丝绸），避免损坏。",
          "不要忘记定期清洁洗衣机滤网和槽。"
        ],
        "pitfalls": [
          "排班过于密集造成晾晒空间不足，可错峰洗衣。",
          "缺乏备选时间导致下雨日难以执行，设置备用计划。"
        ],
        "tips": [
          "使用洗衣日志记录平均耗时和耗材，优化采购计划。",
          "设置“紧急洗衣篮”，处理临时需要的衣物。"
        ],
        "resources": [
          {
            "label": "家庭洗衣排班模板",
            "note": "打印或导入日历即可使用"
          },
          {
            "label": "衣物材质洗涤指南",
            "note": "避免因方式不当损坏衣物"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "家庭洗衣日程",
            "body": [
              "周一：床品/毛巾",
              "周三：深色衣物",
              "周五：浅色与校服",
              "周末：运动装备与专项清洗"
            ]
          }
        ]
      }
    },
    {
      "id": "first-closet-declutter-weekend",
      "title": "第一次完成衣橱断舍离周末行动",
      "category": "居家与生活",
      "categoryId": "home-cleaning",
      "tags": ["整理收纳", "断舍离", "季节更替"],
      "keywords": ["衣橱整理", "断舍离流程", "捐赠物品", "收纳标签", "空间规划"],
      "intro": "规划区域、使用三分类法并安排捐赠，让第一次衣橱断舍离周末行动高效完成。",
      "stats": {
        "duration": "准备 1 天，执行 1–2 天",
        "cost": "0–200 元（收纳袋、标签）",
        "difficulty": "容易",
        "safety": "注意搬运重物安全，使用稳固梯子取高处物品"
      },
      "focus": {
        "prep": [
          "准备工具：收纳袋、标签、衣架、镜子、拍照设备。",
          "设置三个区域：保留、捐赠/出售、回收。",
          "提前联系二手平台或公益机构，确定物品捐赠去向。"
        ],
        "steps": [
          {
            "title": "清空与分类",
            "detail": "按类别（上装、下装、配饰）逐件评估，试穿并做决定。"
          },
          {
            "title": "整理收纳",
            "detail": "保留衣物按季节与使用频率排序，使用真空袋或收纳盒。"
          },
          {
            "title": "处理待出物品",
            "detail": "拍照、登记尺寸与状况，安排捐赠或二手出售时间。"
          },
          {
            "title": "制定维护计划",
            "detail": "设定每季度微调、换季提醒，保持衣橱整洁。"
          }
        ],
        "dos": [
          "参考“是否在一年内穿过”规则，并考虑搭配可能性。",
          "拍摄完成后的衣橱照片，帮助维持状态。"
        ],
        "donts": [
          "不要因为感情因素保留明显不合身衣物，可用拍照留念替代。",
          "不要把待捐物品长期堆放，尽快送出。"
        ],
        "pitfalls": [
          "没有时间限制容易拖延，建议分两天完成不同区域。",
          "缺乏后续维护计划导致迅速反弹。"
        ],
        "tips": [
          "使用颜色或材质统一的衣架，提升视觉整齐感。",
          "设置“一进一出”规则，避免物品过量。"
        ],
        "resources": [
          {
            "label": "衣橱断舍离流程图",
            "note": "按步骤操作不迷茫"
          },
          {
            "label": "公益捐衣渠道汇总",
            "note": "寻找可信的捐赠机构"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "断舍离行动表",
            "body": [
              "准备工具与空箱",
              "按类别清空评估",
              "保留/捐赠/回收打包",
              "拍照复盘与维护计划"
            ]
          }
        ]
      }
    },
    {
      "id": "first-pet-hair-cleaning-routine",
      "title": "第一次建立宠物毛发清洁日程",
      "category": "居家与生活",
      "categoryId": "home-cleaning",
      "tags": ["宠物家庭", "清洁日程", "过敏防护"],
      "keywords": ["宠物毛发", "清洁工具", "吸尘", "梳理计划", "空气净化"],
      "intro": "结合梳理、吸尘与过滤设备，让第一次宠物毛发清洁计划覆盖重点区域。",
      "stats": {
        "duration": "准备 2 天，执行周期 4 周复盘",
        "cost": "200–600 元（吸尘器、梳理工具）",
        "difficulty": "容易",
        "safety": "注意宠物耐受度，避免过度梳理或使用刺激性清洁剂"
      },
      "focus": {
        "prep": [
          "评估宠物换毛周期，记录毛发聚集区域（沙发、床、地毯、车内）。",
          "准备工具：宠物梳、手套、HEPA 吸尘器、粘毛滚、空气净化器。",
          "制定每周梳理与清洁时间，安排主人轮值。"
        ],
        "steps": [
          {
            "title": "每日维护",
            "detail": "短毛宠 1 次，长毛宠 2 次梳理，减少散落毛发，顺便检查皮肤健康。"
          },
          {
            "title": "高频区域清洁",
            "detail": "沙发、地垫、床铺使用吸尘器或粘毛滚处理，保持空气流通。"
          },
          {
            "title": "深度除毛",
            "detail": "每周使用蒸汽或洗涤方式处理猫窝、毯子，清洁洗衣机过滤器。"
          },
          {
            "title": "空气净化与复盘",
            "detail": "更换净化器滤网，记录过敏症状与清洁效果，调整频率。"
          }
        ],
        "dos": [
          "在梳理前给宠物奖励，建立正向体验。",
          "用湿手套轻拍布艺表面，提取残留毛发。"
        ],
        "donts": [
          "不要直接使用吹风机吹散毛发，容易扩散。",
          "不要忽视车内毛发，定期吸尘避免携带外出。"
        ],
        "pitfalls": [
          "只关注可见表面，忽视床下、角落等隐藏区域。",
          "没有固定时间表，容易因忙碌而忽略。"
        ],
        "tips": [
          "使用可重复水洗的粘毛工具，减少耗材。",
          "给宠物补充 Omega-3，有助毛发健康与减少掉毛。"
        ],
        "resources": [
          {
            "label": "宠物换毛季护理指南",
            "note": "了解不同品种的护理重点"
          },
          {
            "label": "宠物家庭 HEPA 吸尘器选购",
            "note": "选择适合的吸力与滤网"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "宠物毛发清洁计划",
            "body": [
              "每日梳理与奖励",
              "每周地毯/沙发吸尘",
              "每周洗涤宠物用品",
              "空气净化器滤网检查"
            ]
          }
        ]
      }
    },
    {
      "id": "first-bathroom-mold-prevention",
      "title": "第一次完成浴室防霉改造计划",
      "category": "居家与生活",
      "categoryId": "home-cleaning",
      "tags": ["浴室清洁", "防霉", "家庭维护"],
      "keywords": ["浴室防霉", "密封胶更换", "通风管理", "除霉剂", "维护周期"],
      "intro": "清理霉斑、改善通风并记录维护节奏，让第一次浴室防霉改造持久有效。",
      "stats": {
        "duration": "准备 2 天，执行 1–2 天",
        "cost": "150–400 元（除霉剂、密封胶、通风设备）",
        "difficulty": "中等",
        "safety": "使用除霉剂时佩戴手套口罩并保持通风"
      },
      "focus": {
        "prep": [
          "盘点霉斑区域：瓷砖缝、密封胶、吊顶、排风扇滤网。",
          "准备工具：除霉剂、密封胶、刮刀、刷子、防霉喷雾、排湿剂。",
          "检查通风系统是否正常，必要时准备更换排风扇或安装除湿机。"
        ],
        "steps": [
          {
            "title": "清除霉斑",
            "detail": "佩戴防护装备，使用除霉剂或漂白水处理霉斑，清洗后擦干。"
          },
          {
            "title": "更换密封胶",
            "detail": "切除发黑密封胶，重新打胶并等待 24 小时固化。"
          },
          {
            "title": "改善通风与排水",
            "detail": "清洁排风扇滤网，检查门缝与排水坡度，确保水汽及时排出。"
          },
          {
            "title": "建立维护日程",
            "detail": "每周喷洒防霉剂、保持地面干燥，并记录湿度值。"
          }
        ],
        "dos": [
          "使用刮水板及时清理水滴，缩短潮湿时间。",
          "保持浴室门或窗开启，增加空气流通。"
        ],
        "donts": [
          "不要同时使用多种化学除霉剂，避免有毒反应。",
          "不要忽视吊顶隐藏霉菌，必要时请专业人员处理。"
        ],
        "pitfalls": [
          "只处理表面霉斑不改善通风，霉菌易复发。",
          "未等待密封胶干燥就淋浴，导致密封失败。"
        ],
        "tips": [
          "使用湿度计监测浴室湿度，超过 60% 需加强排湿。",
          "选择防霉浴帘并定期清洗，减少霉点。"
        ],
        "resources": [
          {
            "label": "浴室防霉施工指南",
            "note": "学习正确打胶与除霉流程"
          },
          {
            "label": "家用除湿设备对比",
            "note": "选择合适的除湿方案"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "浴室防霉维护表",
            "body": [
              "每日：刮水排湿保持通风",
              "每周：除霉喷雾与排风扇清洁",
              "每月：检查密封胶与地漏",
              "每季：深度清洁吊顶与墙角"
            ]
          }
        ]
      }
    },
    {
      "id": "first-professional-cleaning-supervision",
      "title": "第一次验收专业保洁服务",
      "category": "居家与生活",
      "categoryId": "home-cleaning",
      "tags": ["保洁验收", "服务监督", "家务外包"],
      "keywords": ["保洁服务", "验收清单", "合同要点", "卫生监管", "反馈流程"],
      "intro": "事前约定标准、现场监督与事后复盘，让第一次专业保洁验收有据可依。",
      "stats": {
        "duration": "准备 1 天，执行 3–4 小时",
        "cost": "300–800 元（根据房型）",
        "difficulty": "容易",
        "safety": "贵重物品提前收好，保洁药剂注意通风"
      },
      "focus": {
        "prep": [
          "在下单前明确服务范围（厨房、卫生间、窗户等）与收费标准。",
          "自制验收表，包含各房间重点、污渍类型与评分标准。",
          "提前收纳贵重物品、整理台面，提供必要工具（梯子、电源）。"
        ],
        "steps": [
          {
            "title": "现场确认",
            "detail": "与保洁人员再次核对范围、耗时与注意事项，强调敏感材料。"
          },
          {
            "title": "中途抽查",
            "detail": "在关键节点（厨房、卫生间）检查进度并适时提醒重点。"
          },
          {
            "title": "逐项验收",
            "detail": "按清单检查：角落灰尘、玻璃水痕、抽屉内外、地脚线等。"
          },
          {
            "title": "反馈与结算",
            "detail": "对未达标处提出修改，满意后付款并留下评价与下次注意事项。"
          }
        ],
        "dos": [
          "拍摄清洁前后对比照片，作为评估依据。",
          "准备一次性鞋套或地布，保护地板。"
        ],
        "donts": [
          "不要在服务结束后才提出大面积加项，提前沟通。",
          "不要忽视安全，清洁高处应提供稳固工具或拒绝危险动作。"
        ],
        "pitfalls": [
          "缺乏验收标准导致难以反馈，需提前制定清单。",
          "付款后忘记复盘，无法改进下次合作。"
        ],
        "tips": [
          "建立服务档案，记录保洁公司、人员与满意度。",
          "可与邻居拼单或定期预约，获取优惠价格。"
        ],
        "resources": [
          {
            "label": "家政保洁合同范本",
            "note": "明确权责与赔付条款"
          },
          {
            "label": "保洁验收清单模板",
            "note": "逐项检查，减少遗漏"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "保洁验收要点",
            "body": [
              "厨房：油烟机、橱柜、地面",
              "卫生间：瓷砖、玻璃、排水",
              "卧室客厅：踢脚线、灯具、窗台",
              "阳台窗户：玻璃水痕、轨道灰尘"
            ]
          }
        ]
      }
    }
  ]
)

# (Data to be populated below)

# --- 家庭教养协作（home-parenting） ------------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-screen-time-family-agreement",
      "title": "第一次和孩子制定家庭屏幕时间公约",
      "category": "居家与生活",
      "categoryId": "home-parenting",
      "tags": ["家庭规则", "数字素养", "亲子沟通"],
      "keywords": ["屏幕时间", "家庭公约", "数字规则", "奖励机制", "亲子沟通"],
      "intro": "收集数据、讨论需求并写下规则，让第一次家庭屏幕公约既公平又可执行。",
      "stats": {
        "duration": "准备 3 天，执行与复盘 4 周",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "关注视力与内容安全，合理使用家长控制工具"
      },
      "focus": {
        "prep": [
          "记录一家人一周的屏幕使用时长，区分学习、娱乐与社交。",
          "准备讨论素材：健康使用建议、孩子喜欢的数字活动清单。",
          "列出公约需要包含的内容：允许时间段、设备位置、奖励与违约后果。"
        ],
        "steps": [
          {
            "title": "亲子对话",
            "detail": "开场表达制定公约的目的，让孩子分享感受与需求，达成开放氛围。"
          },
          {
            "title": "共同起草",
            "detail": "一起写下允许/禁止的场景、每段时长与可选择的替代活动。"
          },
          {
            "title": "设定监督方式",
            "detail": "决定使用闹钟、家长控制 App 或纸质打卡表，并设定每周复盘时间。"
          },
          {
            "title": "张贴与复盘",
            "detail": "打印或手写公约放在公共区域，四周后一起复盘是否需要调整。"
          }
        ],
        "dos": [
          "让孩子参与制定奖励与休息活动，增加认同感。",
          "预留“例外日”处理旅行、生日等特殊情况。"
        ],
        "donts": [
          "不要仅以惩罚为主，应包含正向激励与讨论。",
          "不要忽视成年人自我示范，家长也需遵守相关约定。"
        ],
        "pitfalls": [
          "规则过于繁琐难以执行，建议控制在 5–7 条核心条款。",
          "缺乏监督工具导致执行松散，可使用打卡表或共享日历。"
        ],
        "tips": [
          "定期更新公约内容，例如寒暑假或学习任务变化时。",
          "引入“屏幕换时间”机制，鼓励阅读、运动等替代活动。"
        ],
        "resources": [
          {
            "label": "国家新闻出版署未成年人防沉迷建议",
            "note": "了解官方推荐的使用时长"
          },
          {
            "label": "家庭数字公约模板",
            "note": "直接打印填写，方便执行"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "家庭屏幕公约要点",
            "body": [
              "每日/每周允许时长与时段",
              "可使用的设备与地点",
              "替代活动清单与奖励方式",
              "违约的提醒与恢复机制"
            ]
          }
        ]
      }
    },
    {
      "id": "first-child-allowance-budget",
      "title": "第一次为孩子制定零花钱与预算计划",
      "category": "居家与生活",
      "categoryId": "home-parenting",
      "tags": ["家庭理财", "零花钱", "财商教育"],
      "keywords": ["零花钱", "家务奖励", "预算表", "储蓄目标", "财商教育"],
      "intro": "定义发放频率、使用规则与记录方式，让孩子第一次管理零花钱有章可循。",
      "stats": {
        "duration": "准备 1 周，执行与复盘 1 个月",
        "cost": "0–200 元（账户或工具）",
        "difficulty": "容易",
        "safety": "说明现金与线上支付的安全注意事项"
      },
      "focus": {
        "prep": [
          "参考孩子年龄与家庭财务情况，决定发放周期与金额。",
          "列出使用规则：必须支出、可自由支配、储蓄与捐赠比例。",
          "准备记录工具：储蓄罐、家庭财商 App 或纸质账本。"
        ],
        "steps": [
          {
            "title": "设定目标",
            "detail": "询问孩子想实现的小目标（书籍、玩具、活动），帮助拆分预算。"
          },
          {
            "title": "发放与记录",
            "detail": "按周期给零花钱，指导孩子分配到储蓄、消费与分享三类“账户”。"
          },
          {
            "title": "家务与奖励",
            "detail": "讨论是否与家务或额外任务绑定奖励，强调家庭责任与价值观。"
          },
          {
            "title": "月度复盘",
            "detail": "月底和孩子一起查看记账记录，讨论花费感受与下月计划。"
          }
        ],
        "dos": [
          "鼓励孩子亲自记录每笔开销，培养预算意识。",
          "示范如何比较价格、评估必要性，教会延迟满足。"
        ],
        "donts": [
          "不要在孩子提出合理需求时无条件补贴，以免破坏预算意识。",
          "不要忽视储蓄与公益项目，可引导拿出一小部分做善款。"
        ],
        "pitfalls": [
          "金额设置过高或过低，难以培养真实观念，可定期评估调整。",
          "缺乏记录导致遗忘，建议每周固定时间整理账目。"
        ],
        "tips": [
          "可开立亲子银行账户或数字钱包，模拟真实金融场景。",
          "设计“预算挑战”，鼓励孩子找优惠、比较选择。"
        ],
        "resources": [
          {
            "label": "家庭财商教育指南",
            "note": "了解不同年龄段的教学重点"
          },
          {
            "label": "儿童记账模板",
            "note": "帮助孩子记录收支与目标"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "零花钱计划表",
            "body": [
              "发放时间与金额",
              "储蓄/消费/分享比例",
              "加分任务与奖励",
              "月度复盘问题"
            ]
          }
        ]
      }
    },
    {
      "id": "first-parent-coaching-session",
      "title": "第一次参加正向教养教练课程",
      "category": "居家与生活",
      "categoryId": "home-parenting",
      "tags": ["正向教养", "亲子沟通", "父母成长"],
      "keywords": ["正向教养", "家长课堂", "沟通技巧", "行为管理", "支持伙伴"],
      "intro": "带着真实困惑、开放心态与记录工具，让第一次正向教养课程收获可落地的策略。",
      "stats": {
        "duration": "准备 2 天，课程 2–3 小时",
        "cost": "200–800 元",
        "difficulty": "容易",
        "safety": "注意课程的专业资质与隐私保护条款"
      },
      "focus": {
        "prep": [
          "列出近期最困扰的亲子情境（情绪爆发、作业拖延等），准备分享。",
          "了解课程大纲与讲师背景，确认支持方式（作业、群辅导）。",
          "准备纸本笔记或录音设备（经许可），方便课后复盘。"
        ],
        "steps": [
          {
            "title": "带着问题参与",
            "detail": "在课堂提问或小组讨论时描述具体场景，寻求针对性建议。"
          },
          {
            "title": "记录工具与话术",
            "detail": "重点记下“同理倾听”“界限设置”等操作步骤与示例话术。"
          },
          {
            "title": "制定练习计划",
            "detail": "选择 1–2 个策略（情绪共调、自然结果），制定一周练习清单。"
          },
          {
            "title": "课后复盘",
            "detail": "与伴侣或同学回顾实践效果，反馈给教练寻求调整。"
          }
        ],
        "dos": [
          "主动与其他家长交流，建立支持网络。",
          "课后与伴侣同步学习内容，保持一致策略。"
        ],
        "donts": [
          "不要指望一次课程解决所有问题，应持续练习。",
          "不要在孩子面前贬低或比较，回家落地前先准备。"
        ],
        "pitfalls": [
          "只听不练，知识难以转化行动，建议收到作业及时完成。",
          "忽略家庭实际情况，照搬策略导致挫败，需灵活调整。"
        ],
        "tips": [
          "建立“教养日志”，记录每日练习感受与孩子反馈。",
          "关注教练推荐的书单或播客，延伸学习。"
        ],
        "resources": [
          {
            "label": "正面管教中国官网",
            "note": "查询授权讲师与课程"
          },
          {
            "label": "育儿共学社群",
            "note": "加入线上社群交流实践经验"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "教练课程行动表",
            "body": [
              "带去课堂的三个问题",
              "计划练习的策略",
              "支持伙伴或伴侣沟通时间",
              "复盘记录与反馈渠道"
            ]
          }
        ]
      }
    },
    {
      "id": "first-home-safety-audit-with-kids",
      "title": "第一次和孩子一起做家庭安全巡检",
      "category": "居家与生活",
      "categoryId": "home-parenting",
      "tags": ["家庭安全", "亲子合作", "应急教育"],
      "keywords": ["家庭安全巡检", "应急演练", "安全清单", "隐患排查", "亲子教育"],
      "intro": "用孩子能理解的方式排查隐患，让第一次家庭安全巡检既教育又实用。",
      "stats": {
        "duration": "准备 2 天，巡检 2 小时",
        "cost": "0–200 元（安全用品）",
        "difficulty": "容易",
        "safety": "必要时穿戴防护手套，避免让孩子接触危险工具"
      },
      "focus": {
        "prep": [
          "列出检查清单：厨房、浴室、电器、阳台、药品等高风险区域。",
          "准备标记贴纸、笔记板和简化版安全知识卡片。",
          "提前告诉孩子活动目的，约定安全规则与奖励方式。"
        ],
        "steps": [
          {
            "title": "分区检查",
            "detail": "与孩子逐个房间排查，指出插座、尖锐物、药品等风险并贴标记。"
          },
          {
            "title": "制定改进计划",
            "detail": "把需要整改的项目写入表格，安排责任人和完成时间。"
          },
          {
            "title": "演练应急流程",
            "detail": "练习火警逃生路线、紧急联系人与报警方式。",
          },
          {
            "title": "总结反馈",
            "detail": "鼓励孩子分享心得，约定下次巡检时间并给出小奖励。"
          }
        ],
        "dos": [
          "用故事或游戏形式解释风险，提高孩子合作度。",
          "拍照记录整改前后变化，建立可视化档案。"
        ],
        "donts": [
          "不要让孩子独自搬动重物或接触危险电器。",
          "不要忽视老化电线等隐蔽问题，可请专业人士处理。"
        ],
        "pitfalls": [
          "一次性整改过多可能难以完成，优先处理高风险项目。",
          "巡检后不复盘，导致措施难以坚持。"
        ],
        "tips": [
          "把安全巡检与儿童节、开学季结合，形成仪式感。",
          "制作简易安全手册，贴在冰箱或玄关提醒家人。"
        ],
        "resources": [
          {
            "label": "国家应急管理部安全提示",
            "note": "了解家庭常见事故预防要点"
          },
          {
            "label": "家庭安全清单模板",
            "note": "打印即可使用，便于记录"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "家庭安全巡检表",
            "body": [
              "插座与电线安全",
              "厨房刀具与清洁剂收纳",
              "阳台/窗户护栏与防坠措施",
              "应急联系卡与逃生路线"
            ]
          }
        ]
      }
    },
    {
      "id": "first-family-calendar-setup",
      "title": "第一次搭建家庭共享日程系统",
      "category": "居家与生活",
      "categoryId": "home-parenting",
      "tags": ["家庭管理", "共享日历", "时间协调"],
      "keywords": ["家庭日历", "排班", "接送安排", "提醒服务", "亲子计划"],
      "intro": "统一平台、同步提醒并分配责任，让第一次家庭共享日程真正减压。",
      "stats": {
        "duration": "准备 3 天，试运行 2 周",
        "cost": "0–100 元（应用订阅）",
        "difficulty": "容易",
        "safety": "注意分享权限，避免将敏感信息公开"
      },
      "focus": {
        "prep": [
          "选择合适平台（Google 日历、飞书、滴答清单等）并创建家庭账户。",
          "整理固定项目：学校行事、兴趣班、家长会、就医、旅游计划。",
          "确定颜色编码与提醒方式，例如按家庭成员或活动类型分类。"
        ],
        "steps": [
          {
            "title": "输入基础信息",
            "detail": "把近期 3 个月日程同步到系统，设置重复与提醒。"
          },
          {
            "title": "分配责任",
            "detail": "为每个活动标注负责人与补充信息（地点、费用、清单链接）。"
          },
          {
            "title": "培训与共识",
            "detail": "向家庭成员演示添加、修改、请假流程，约定更新频率。"
          },
          {
            "title": "每周排期会",
            "detail": "每周固定时间一起查看下周日程，调整冲突并记录待办。"
          }
        ],
        "dos": [
          "将学校放假、考试、家长值班等重要日期提前一年录入。",
          "结合任务清单与提醒（如带备用衣物、准备学具）。"
        ],
        "donts": [
          "不要让日历无人维护，指定轮值或主要管理员。",
          "不要忽略权限设置，限制公开链接。"
        ],
        "pitfalls": [
          "过度依赖一个人维护，导致信息不更新，需分担责任。",
          "提醒太多造成疲劳，可调整优先级与通知频率。"
        ],
        "tips": [
          "设置“家庭时间”块，确保共同活动不被忽略。",
          "将日历与智能音箱或墙面月历同步，形成提醒闭环。"
        ],
        "resources": [
          {
            "label": "家庭日历工具对比",
            "note": "挑选适合手机与电脑同步的平台"
          },
          {
            "label": "共享日历使用指南",
            "note": "学习权限、提醒与自动化设置"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "家庭日历录入清单",
            "body": [
              "学校行事与考试日期",
              "兴趣班与课程安排",
              "家庭行程与探亲计划",
              "体检、缴费、保险等重要提醒"
            ]
          }
        ]
      }
    },
    {
      "id": "first-healthy-lunchbox-week",
      "title": "第一次为孩子规划一周健康便当",
      "category": "居家与生活",
      "categoryId": "home-parenting",
      "tags": ["营养饮食", "备餐计划", "校园生活"],
      "keywords": ["儿童便当", "营养搭配", "备餐计划", "食材采购", "食品安全"],
      "intro": "提前规划菜单、采购与备餐流程，让第一次一周健康便当轻松上手。",
      "stats": {
        "duration": "准备 3 天，执行 1 周",
        "cost": "200–400 元（视食材而定）",
        "difficulty": "中等",
        "safety": "注意食品保温与过敏原，确保学校允许携带"
      },
      "focus": {
        "prep": [
          "与孩子讨论喜欢和不喜欢的食物，确认学校限制（花生、海鲜等）。",
          "设计 5 天菜单，做到主食、蛋白、蔬果与健康脂肪的均衡搭配。",
          "准备便当盒、保温袋、冰袋与调味分装瓶，确保食安。"
        ],
        "steps": [
          {
            "title": "周末集中备料",
            "detail": "清洗、切分和预处理食材，针对易氧化食物做防护。"
          },
          {
            "title": "每日早晨制作",
            "detail": "控制烹饪时间 30 分钟内，保证食材熟透且色彩丰富。"
          },
          {
            "title": "设置反馈机制",
            "detail": "每天回家后请孩子分享口感与食量，记录改进点。"
          },
          {
            "title": "周末复盘",
            "detail": "统计成本、喜欢度与耗时，决定下周菜单调整。"
          }
        ],
        "dos": [
          "预留 1–2 款替换菜式，避免临时缺货或孩子临时不想吃。",
          "利用保冷袋、冰块或保温罐控制温度。"
        ],
        "donts": [
          "不要使用易变质或过多酱汁的食材，降低食物中毒风险。",
          "不要忽略孩子的反馈，需要及时调整口味。"
        ],
        "pitfalls": [
          "备餐时间过长难以坚持，可使用半成品或提前烹饪。",
          "忽视营养比例，容易出现“主食不足”或“蔬菜太少”。"
        ],
        "tips": [
          "制作颜色鲜艳的蔬菜果切，增加食欲。",
          "准备可重复利用的菜单模板和采购清单。"
        ],
        "resources": [
          {
            "label": "中国居民膳食指南儿童版",
            "note": "参考不同年龄段营养需求"
          },
          {
            "label": "健康便当菜谱合集",
            "note": "获取 5 天菜单灵感"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "健康便当周计划",
            "body": [
              "主食（米饭/意面/杂粮）轮换",
              "蛋白质（鸡蛋、豆制品、鱼肉）",
              "蔬果与坚果小零食",
              "食材储存与保温方案"
            ]
          }
        ]
      }
    },
    {
      "id": "first-sibling-conflict-playbook",
      "title": "第一次制定手足冲突处理手册",
      "category": "居家与生活",
      "categoryId": "home-parenting",
      "tags": ["手足关系", "冲突调解", "家庭规则"],
      "keywords": ["手足冲突", "调解流程", "情绪管理", "轮流机制", "家庭会议"],
      "intro": "明确规则、准备话术与复盘流程，让第一次手足冲突手册帮助孩子学会合作。",
      "stats": {
        "duration": "准备 4 天，执行与复盘 3 周",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "若出现肢体冲突需及时制止，确保安全"
      },
      "focus": {
        "prep": [
          "记录最近的冲突案例，分析触发点（玩具、空间、家务）。",
          "建立“冲突信号”与“冷静角”机制，准备情绪卡片与计时器。",
          "设计家庭会议脚本，教孩子用“我信息”表达需求。"
        ],
        "steps": [
          {
            "title": "制定安全规则",
            "detail": "明确禁止攻击行为，约定一旦发生立即暂停并进入冷静流程。"
          },
          {
            "title": "冲突处理四步",
            "detail": "冷静—倾听—表达需求—共同找方案，并记录在可视化海报。"
          },
          {
            "title": "练习角色扮演",
            "detail": "用玩偶或情境演练如何轮流表达、使用计时器进行轮换。"
          },
          {
            "title": "家庭复盘会",
            "detail": "每周讨论手册执行情况，肯定进步并调整规则。"
          }
        ],
        "dos": [
          "面对冲突时保持中立，引导孩子自己解决问题。",
          "设置共同任务，让孩子在合作中建立正向体验。"
        ],
        "donts": [
          "不要急于裁决“谁对谁错”，避免强化竞争。",
          "不要忽视较安静孩子的需求，确保人人发声。"
        ],
        "pitfalls": [
          "只在冲突发生时使用手册，平时不复盘难以形成习惯。",
          "规则过多导致孩子记不住，可用图像化流程简化。"
        ],
        "tips": [
          "建立奖励机制，例如合作完成任务可获得家庭积分。",
          "利用共读绘本或动画引导讨论手足情谊。"
        ],
        "resources": [
          {
            "label": "正向教养冲突调解流程",
            "note": "学习四步调解方法与话术"
          },
          {
            "label": "手足冲突绘本推荐",
            "note": "通过故事引导孩子理解感受"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "手足冲突调解手册",
            "body": [
              "情绪冷静方法（深呼吸、冷静角）",
              "轮流表达模板（我感到…因为…我希望…）",
              "共拟解决方案表",
              "每周家庭会议问题列表"
            ]
          }
        ]
      }
    },
    {
      "id": "first-parent-support-network",
      "title": "第一次建立父母互助支持网络",
      "category": "居家与生活",
      "categoryId": "home-parenting",
      "tags": ["家长互助", "社区资源", "情绪支持"],
      "keywords": ["家长群", "互助网络", "资源共享", "情绪支持", "共学活动"],
      "intro": "筛选伙伴、设定规则与分享机制，让第一次父母支持圈可靠且持续。",
      "stats": {
        "duration": "准备 2 周，试运行 6 周",
        "cost": "0–200 元（场地或线上工具）",
        "difficulty": "中等",
        "safety": "明确隐私边界与信息分享原则，避免家长群失控"
      },
      "focus": {
        "prep": [
          "列出希望解决的问题（课后托管、情绪支持、资料共享），寻找有类似需求的家长。",
          "选择沟通渠道（微信群、飞书、邮件列表）并设定成员准入标准。",
          "起草互助守则：隐私、尊重、禁止广告、紧急联络方式。"
        ],
        "steps": [
          {
            "title": "发起说明会",
            "detail": "介绍互助圈目的、可提供的资源、期望的投入与频率。"
          },
          {
            "title": "组建核心团队",
            "detail": "确定轮值联系人、活动组织者与资料管理员。"
          },
          {
            "title": "安排首轮活动",
            "detail": "设计线上分享或线下聚会，邀请专家或经验家长分享。"
          },
          {
            "title": "建立资源库",
            "detail": "整理学习资料、优惠信息、专业机构名单，定期更新并记录需求。"
          }
        ],
        "dos": [
          "在群规中明确禁止销售或推销行为，保持安全感。",
          "通过匿名问卷收集需求，及时调整活动方向。"
        ],
        "donts": [
          "不要分享子女隐私照或敏感信息，保护家庭安全。",
          "不要忽视线下见面或真实互动，避免群聊冷场。"
        ],
        "pitfalls": [
          "没有人负责管理，群易变成闲聊或广告场，需轮值管理。",
          "互助范围过大难以持续，建议先聚焦一个主题。"
        ],
        "tips": [
          "合作学校心理老师或社会组织，获得专业支持。",
          "设立“资源储备表”，记录谁擅长哪些领域，便于互助。"
        ],
        "resources": [
          {
            "label": "社区家庭支持项目指南",
            "note": "了解可对接的公共资源"
          },
          {
            "label": "家长互助群规模板",
            "note": "快速建立行为准则与角色分工"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "父母互助网络启动",
            "body": [
              "核心目标与主题",
              "成员邀请名单与准入规则",
              "沟通渠道与群规",
              "活动计划与资源库维护"
            ]
          }
        ]
      }
    }
  ]
)

# (Data to be populated below)

# --- 健身与体能管理（health-fitness） ----------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-strength-training-coach-intake",
      "title": "第一次与私教制定力量训练计划",
      "category": "健康与安全",
      "categoryId": "health-fitness",
      "tags": ["力量训练", "体测评估", "私教"],
      "keywords": ["力量训练", "私教评估", "体测记录", "训练计划", "伤病史"],
      "intro": "带齐体测数据、明确目标并记录建议，让第一次私教评估高效又安全。",
      "stats": {
        "duration": "准备 3 天，评估 60–90 分钟",
        "cost": "300–600 元（视场馆而定）",
        "difficulty": "中等",
        "safety": "如有慢性病或手术史务必提前说明，必要时提供医生证明"
      },
      "focus": {
        "prep": [
          "整理健康史：既往伤病、手术、慢性病、药物，以及近期训练频率。",
          "测量体重、体脂、围度或带上最近体检报告，方便私教评估基线。",
          "准备训练目标（增肌、减脂、体态改善等）与可投入的时间、预算。"
        ],
        "steps": [
          {
            "title": "沟通目标与禁忌",
            "detail": "向私教说明健康状况、训练经验与期待成果，明确禁忌动作或疼痛区域。"
          },
          {
            "title": "完成基础评估",
            "detail": "进行姿态、柔韧、力量与核心稳定测试，记录数据与动作表现。"
          },
          {
            "title": "制定训练计划",
            "detail": "与私教共同确认周期、频率与进阶方式，包含热身、主训与放松。"
          },
          {
            "title": "记录与跟进",
            "detail": "拍照留存动作示范，设置训练日志与复测日期，必要时沟通调整。"
          }
        ],
        "dos": [
          "携带训练服、运动鞋与水壶，方便现场试做动作。",
          "主动提问关于动作要领、呼吸节奏与安全注意事项。"
        ],
        "donts": [
          "不要隐瞒伤病或疼痛，避免风险扩大。",
          "不要跳过热身或放松环节，降低拉伤风险。"
        ],
        "pitfalls": [
          "目标设定过于笼统，如“减肥”而非具体指标，导致计划难以评估。",
          "不记录训练数据，难以判断效果或沟通调整。"
        ],
        "tips": [
          "与私教约定反馈机制，如每周总结训练感受与疲劳度。",
          "确认教练资质（证书、从业经验），建立信任。"
        ],
        "resources": [
          {
            "label": "私教体验注意事项",
            "note": "了解评估流程与常见问题"
          },
          {
            "label": "体测数据记录模板",
            "note": "便于跟踪围度、体脂与进度"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "力量训练评估随身包",
            "body": [
              "健康史与体检资料",
              "训练目标与可排期时间",
              "动作记录工具（笔记或 App）",
              "备用毛巾、水壶与止汗用品"
            ]
          }
        ]
      }
    },
    {
      "id": "first-5k-training-plan",
      "title": "第一次制定 5 公里跑训练计划",
      "category": "健康与安全",
      "categoryId": "health-fitness",
      "tags": ["跑步计划", "耐力提升", "体能训练"],
      "keywords": ["5K", "跑步训练", "配速", "热身放松", "交叉训练"],
      "intro": "评估体力、安排周期与复盘数据，让第一次 5 公里训练循序渐进。",
      "stats": {
        "duration": "准备 1 周，训练 8–10 周",
        "cost": "0–800 元（装备与赛事报名）",
        "difficulty": "中等",
        "safety": "有心血管疾病或肥胖建议先咨询医生，循序增加里程"
      },
      "focus": {
        "prep": [
          "安排体能测试：以舒适速度跑 1–2 公里，记录平均配速与心率。",
          "检查跑鞋缓震、袜子、防磨贴等装备，准备夜跑灯或反光元素。",
          "选择训练周期与比赛日期，规划每周 3–4 次训练时间。"
        ],
        "steps": [
          {
            "title": "设定阶段目标",
            "detail": "将 8–10 周分成基础、强化、冲刺三阶段，设定里程与配速指标。"
          },
          {
            "title": "加入交叉训练",
            "detail": "安排力量、核心与低冲击运动（骑行、游泳）提升整体表现。"
          },
          {
            "title": "记录与调整",
            "detail": "用跑步 App 或手表追踪配速、心率，依据恢复状态调整强度。"
          },
          {
            "title": "模拟比赛日",
            "detail": "赛前两周完成一次 4–5 公里模拟，测试补给与配速策略。"
          }
        ],
        "dos": [
          "每次跑前热身动态拉伸，跑后做静态拉伸与泡沫轴放松。",
          "保持训练日志，记录天气、配速与身体感受。"
        ],
        "donts": [
          "不要突然增加里程或强度，遵循 10% 原则。",
          "出现剧烈疼痛时不要硬撑，及时休息或就医。"
        ],
        "pitfalls": [
          "忽视力量训练导致膝盖、脚踝受伤，建议每周安排两次力量练习。",
          "缺乏睡眠与饮食支持，影响恢复与表现。"
        ],
        "tips": [
          "寻找跑步伙伴或加入跑团，提升坚持度。",
          "提前了解赛事路线与补给点，调整策略。"
        ],
        "resources": [
          {
            "label": "5K 入门训练计划模板",
            "note": "按周安排跑步、力量与休息"
          },
          {
            "label": "跑步姿势与热身视频",
            "note": "学习正确动作避免受伤"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "5K 训练周计划",
            "body": [
              "三次跑步训练（间歇/节奏/长距离）",
              "两次力量或核心训练",
              "每周一次拉伸与泡沫轴",
              "睡眠与营养补给记录"
            ]
          }
        ]
      }
    },
    {
      "id": "first-home-hiit-week",
      "title": "第一次完成一周居家 HIIT 计划",
      "category": "健康与安全",
      "categoryId": "health-fitness",
      "tags": ["HIIT", "居家健身", "心肺训练"],
      "keywords": ["HIIT 计划", "居家训练", "间歇训练", "心率监测", "恢复"],
      "intro": "选择合适课程、规划强度与恢复，让第一次居家 HIIT 安全达标。",
      "stats": {
        "duration": "准备 2 天，训练 1 周（含 4 次主训）",
        "cost": "0–200 元（课程或小器材）",
        "difficulty": "中等",
        "safety": "心血管疾病、骨关节问题需先咨询医生，训练时关注心率"
      },
      "focus": {
        "prep": [
          "选择适合初级的 HIIT 课程或 App，了解动作难度与替代动作。",
          "布置安全空间，铺设防滑垫，准备跳绳、弹力带或轻哑铃。",
          "准备心率监测设备或自测手段，设定目标心率区间。"
        ],
        "steps": [
          {
            "title": "制定训练日程",
            "detail": "安排 4 次 HIIT、2 次主动恢复（散步、瑜伽）与 1 次完全休息。"
          },
          {
            "title": "完成热身",
            "detail": "每次训练前 8–10 分钟动态热身，激活关节与核心。"
          },
          {
            "title": "监控强度",
            "detail": "根据心率或自觉强度调整动作速度，保持“喘但还能说短句”。"
          },
          {
            "title": "恢复与记录",
            "detail": "训练后做拉伸和深呼吸，记录疲劳感与动作难点，为第二周调整。"
          }
        ],
        "dos": [
          "备好补水和毛巾，间歇期补水避免眩晕。",
          "初次训练时选择低冲击替代动作，逐步提高。"
        ],
        "donts": [
          "不要空腹大强度训练，提前补充轻食。",
          "不要连续多日高强度 HIT，避免过度训练。"
        ],
        "pitfalls": [
          "忽略动作标准，速度快但姿势错误易伤。",
          "训练后立即坐下或躺平，缺乏缓和导致心率骤降。"
        ],
        "tips": [
          "使用计时器（Tabata Timer）保持节奏。",
          "邀请伙伴线上一起打卡，提高动力。"
        ],
        "resources": [
          {
            "label": "初级 HIIT 视频课程",
            "note": "提供动作分解与替代选项"
          },
          {
            "label": "心率区间自测方法",
            "note": "了解最大心率与训练区间"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "居家 HIIT 准备",
            "body": [
              "安全空间与防滑垫",
              "训练日程与提醒",
              "心率或 RPE 记录表",
              "拉伸与恢复计划"
            ]
          }
        ]
      }
    },
    {
      "id": "first-office-stretch-program",
      "title": "第一次制定办公室拉伸微休息计划",
      "category": "健康与安全",
      "categoryId": "health-fitness",
      "tags": ["办公室健康", "拉伸", "久坐"],
      "keywords": ["办公室拉伸", "微休息", "肌肉放松", "工位健康", "颈椎保养"],
      "intro": "识别久坐风险、设定提醒与动作组合，让第一次办公室拉伸计划执行无压力。",
      "stats": {
        "duration": "准备 2 天，执行 2 周并复盘",
        "cost": "0–100 元（弹力带、按摩球）",
        "difficulty": "容易",
        "safety": "若有颈腰椎病史，请先咨询医生或康复师"
      },
      "focus": {
        "prep": [
          "评估工作节奏与久坐时长，记录常见不适部位（颈、肩、腰、手腕）。",
          "挑选 6–8 个 3 分钟以内动作，涵盖肩颈伸展、胸椎旋转、腘绳肌拉伸等。",
          "设置日历或 App 提醒，每 45–60 分钟起身活动一次。"
        ],
        "steps": [
          {
            "title": "设计微休息模板",
            "detail": "为每次微休息安排“站立+拉伸+深呼吸”三步，总耗时 3–5 分钟。"
          },
          {
            "title": "准备工具",
            "detail": "在工位放置弹力带、按摩球或坐垫，方便随时使用。"
          },
          {
            "title": "执行与记录",
            "detail": "按提醒起身拉伸，记录当天完成次数与身体感受。"
          },
          {
            "title": "每周复盘",
            "detail": "总结有效动作与障碍，必要时调整提醒频率或邀请同事共练。"
          }
        ],
        "dos": [
          "结合呼吸，动作缓慢舒展开，不追求疼痛感。",
          "使用可视化贴纸或屏保提醒自己起身活动。"
        ],
        "donts": [
          "不要在饭后立刻做压腹动作，避免不适。",
          "不要一次拉伸过久影响工作节奏，可拆分成多次。"
        ],
        "pitfalls": [
          "仅靠意志提醒容易忘记，建议设置闹钟或使用番茄钟。",
          "动作太复杂难以坚持，选择简单易执行的组合。"
        ],
        "tips": [
          "邀请团队一起做 3 分钟拉伸，提升参与感。",
          "结合站立办公桌或平衡垫，改善久坐姿势。"
        ],
        "resources": [
          {
            "label": "久坐人群拉伸指南",
            "note": "针对颈肩腰设计动作组合"
          },
          {
            "label": "番茄钟与提醒工具",
            "note": "自动提示起身活动"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "办公室拉伸模板",
            "body": [
              "肩颈：耸肩+胸扩展",
              "脊柱：站立猫牛或躯干扭转",
              "下肢：股四头肌与腘绳肌拉伸",
              "手腕：屈伸与握力练习"
            ]
          }
        ]
      }
    },
    {
      "id": "first-injury-prehab-routine",
      "title": "第一次建立训练前预防性练习（Prehab）",
      "category": "健康与安全",
      "categoryId": "health-fitness",
      "tags": ["预防训练", "关节稳定", "康复"],
      "keywords": ["预防性训练", "Prehab", "激活练习", "关节稳定", "功能评估"],
      "intro": "结合评估、激活与强化，让第一次 Prehab 练习有效预防运动伤害。",
      "stats": {
        "duration": "准备 1 周，执行 6–8 周",
        "cost": "200–600 元（评估或器材）",
        "difficulty": "中等",
        "safety": "如疼痛持续或出现麻木，应暂停并就医"
      },
      "focus": {
        "prep": [
          "进行 FMS 或基础动作筛查，找出薄弱关节和肌群。",
          "准备工具：弹力带、泡沫轴、小阻力哑铃、平衡垫。",
          "制定每次训练前的 15 分钟 Prehab 流程。"
        ],
        "steps": [
          {
            "title": "释放与激活",
            "detail": "使用泡沫轴松解紧张肌群，再用弹力带激活臀、肩、核心。"
          },
          {
            "title": "动态稳定",
            "detail": "加入平衡、单腿稳定或肩胛控制练习，提高关节稳定性。"
          },
          {
            "title": "专项强化",
            "detail": "针对弱项（如膝内扣、圆肩）安排矫正动作，并逐步加重。"
          },
          {
            "title": "记录反馈",
            "detail": "跟踪疼痛、活动度与训练表现，必要时调整动作。"
          }
        ],
        "dos": [
          "在正式训练前完成 Prehab，再进行主训练内容。",
          "保持呼吸顺畅，动作缓慢控制。"
        ],
        "donts": [
          "不要忽视疼痛信号，避免硬压疼痛动作。",
          "不要一次加入过多新动作，逐步递进。"
        ],
        "pitfalls": [
          "忽视记录导致难以判断成效，建议拍视频对比动作质量。",
          "只做激活不做强化，缺乏持续效果。"
        ],
        "tips": [
          "每 6–8 周复测，评估改进并更新动作库。",
          "搭配营养与睡眠管理，提高恢复质量。"
        ],
        "resources": [
          {
            "label": "功能动作筛查 (FMS) 介绍",
            "note": "了解常见动作失衡与风险"
          },
          {
            "label": "Prehab 动作示范库",
            "note": "获取臀部、肩部、膝盖保护练习"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "Prehab 练习流程",
            "body": [
              "泡沫轴释放 5 分钟",
              "弹力带激活臀中肌 / 肩袖",
              "动态稳定动作 3 组",
              "矫正动作与记录反馈"
            ]
          }
        ]
      }
    },
    {
      "id": "first-sports-nutrition-consult",
      "title": "第一次进行运动营养师咨询",
      "category": "健康与安全",
      "categoryId": "health-fitness",
      "tags": ["运动营养", "饮食计划", "体能提升"],
      "keywords": ["运动营养师", "饮食记录", "宏量营养", "补剂计划", "身体组成"],
      "intro": "带好饮食记录、训练计划与体检数据，让第一次运动营养咨询更精准。",
      "stats": {
        "duration": "准备 5 天，咨询 60–90 分钟",
        "cost": "300–800 元（单次）",
        "difficulty": "中等",
        "safety": "如有慢性病或特殊饮食限制，需提前说明并按医嘱执行"
      },
      "focus": {
        "prep": [
          "连续 3–5 天记录三餐、加餐、饮水与训练安排，附上时间与分量。",
          "整理体检报告、体脂数据、过敏史与常用补剂。",
          "列出咨询目标：增肌、减脂、比赛补给、恢复策略等。"
        ],
        "steps": [
          {
            "title": "预约并提交资料",
            "detail": "向营养师提前发送饮食记录与训练计划，便于评估。"
          },
          {
            "title": "现场评估",
            "detail": "了解生活作息、工作节奏与消化状况，明确现实约束。"
          },
          {
            "title": "制定方案",
            "detail": "获得按训练周期划分的饮食计划、补剂建议与补水策略。"
          },
          {
            "title": "执行与复盘",
            "detail": "按计划执行 2–4 周，记录体能变化并与营养师复盘调整。"
          }
        ],
        "dos": [
          "如有餐饮限制（素食、乳糖不耐）务必提前说明。",
          "咨询时主动记录建议或请求电子版。"
        ],
        "donts": [
          "不要隐瞒去夜宵或零食情况，以免计划失真。",
          "不要擅自叠加补剂，遵循专业建议。"
        ],
        "pitfalls": [
          "执行几天就放弃，缺乏复盘机制；可设置每周反馈。",
          "忽视训练强度变化导致能量摄入不足，及时沟通调整。"
        ],
        "tips": [
          "准备可替换的菜谱和外卖选择，提高可操作性。",
          "与教练共享营养方案，保持训练与饮食一致。"
        ],
        "resources": [
          {
            "label": "运动营养记录表",
            "note": "记录摄入与能量消耗"
          },
          {
            "label": "国家体育总局运动营养指南",
            "note": "参考宏量与微量营养建议"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "营养咨询携带资料",
            "body": [
              "3–5 天饮食与训练记录",
              "体检报告与体成分数据",
              "目标与困惑清单",
              "常用补剂或药物清单"
            ]
          }
        ]
      }
    },
    {
      "id": "first-fitness-wearable-dashboard",
      "title": "第一次建立可穿戴设备训练仪表板",
      "category": "健康与安全",
      "categoryId": "health-fitness",
      "tags": ["可穿戴设备", "数据分析", "训练复盘"],
      "keywords": ["智能手表", "训练数据", "心率变异性", "睡眠分析", "目标设定"],
      "intro": "同步多平台数据、识别关键指标并设定提醒，让第一次可穿戴数据分析更有洞见。",
      "stats": {
        "duration": "准备 2 天，持续跟踪 4 周",
        "cost": "0–200 元（付费数据服务）",
        "difficulty": "中等",
        "safety": "关注数据隐私设置，避免泄露位置信息"
      },
      "focus": {
        "prep": [
          "整合手表、跑步 App、睡眠 App 数据，确保时间线对齐。",
          "选择关注指标：静息心率、HRV、训练负荷、睡眠质量、步数。",
          "搭建仪表板（Notion、Google Data Studio 或专用 App），设置更新频率。"
        ],
        "steps": [
          {
            "title": "数据清洗",
            "detail": "排查异常数据（未佩戴、设备错误），手动修正或剔除。"
          },
          {
            "title": "分析趋势",
            "detail": "观察一周与一月趋势，识别训练过载或恢复不足的信号。"
          },
          {
            "title": "设定行动",
            "detail": "按指标设置提醒：如 HRV 连续下降则安排恢复日。"
          },
          {
            "title": "复盘优化",
            "detail": "每周记录训练感受与睡眠状况，对照数据调整训练和生活节奏。"
          }
        ],
        "dos": [
          "定期校准设备，如更新固件、重新配对传感器。",
          "在仪表板中加入主观感受评分，结合数据判断。"
        ],
        "donts": [
          "不要过度依赖单一指标，需综合评估。",
          "不要共享完整位置信息或健康数据到不可信平台。"
        ],
        "pitfalls": [
          "数据源过多导致混乱，先聚焦 3–4 个关键指标。",
          "未区分训练日与休息日，难以解读趋势。"
        ],
        "tips": [
          "利用自动化（IFTTT、Zapier）同步数据，提高效率。",
          "设置每月报告，汇总亮点与改进点。"
        ],
        "resources": [
          {
            "label": "可穿戴数据隐私设置指南",
            "note": "检查分享权限与账号安全"
          },
          {
            "label": "训练数据仪表板模板",
            "note": "快速配置图表与指标"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "可穿戴数据收集表",
            "body": [
              "设备列表与同步频率",
              "重点指标与目标区间",
              "异常数据记录与说明",
              "每周复盘议题与结果"
            ]
          }
        ]
      }
    },
    {
      "id": "first-team-fitness-challenge",
      "title": "第一次策划团队健身挑战",
      "category": "健康与安全",
      "categoryId": "health-fitness",
      "tags": ["团队活动", "健身挑战", "激励机制"],
      "keywords": ["团队健身", "挑战赛", "规则设计", "数据统计", "奖励机制"],
      "intro": "确定主题、制定规则与激励机制，让第一次团队健身挑战既有趣又可执行。",
      "stats": {
        "duration": "准备 2 周，挑战 4 周",
        "cost": "200–1000 元（奖品与工具）",
        "difficulty": "中等",
        "safety": "提前提示运动风险，鼓励参与者量力而行并做好热身"
      },
      "focus": {
        "prep": [
          "确定挑战类型（步数、体能训练、饮食打卡），评估团队兴趣。",
          "选择记录工具（App、表格、打卡小程序），确保数据可验证。",
          "设计规则：参与门槛、计分方式、奖励机制与安全提示。"
        ],
        "steps": [
          {
            "title": "发布挑战说明",
            "detail": "制作挑战指南与日程，明确报名方式和常见问题。"
          },
          {
            "title": "启动动员会",
            "detail": "线上/线下介绍玩法，邀请榜样分享经验，发放打卡模板。"
          },
          {
            "title": "过程激励",
            "detail": "每周公布排行榜、设置小目标与团队协作任务。"
          },
          {
            "title": "总结庆祝",
            "detail": "统计完成情况，发放奖品或证书，回顾心得并收集建议。"
          }
        ],
        "dos": [
          "设置不同强度的参与选项，确保包容度。",
          "及时回应问题，保持挑战透明公平。"
        ],
        "donts": [
          "不要强制参与或公开羞辱未完成的人。",
          "不要忽略安全提醒，需提示热身与适量原则。"
        ],
        "pitfalls": [
          "规则复杂或统计繁琐，影响参与度，尽量简化。",
          "缺乏中途激励，参与热度下降，需设置阶段奖励。"
        ],
        "tips": [
          "结合公益元素（步数换捐款），提升团队动力。",
          "使用自动化统计工具减少人工工作量。"
        ],
        "resources": [
          {
            "label": "企业健康挑战案例",
            "note": "参考成功玩法与激励机制"
          },
          {
            "label": "活动风险提示模板",
            "note": "明确参与声明与免责条款"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "团队健身挑战筹备",
            "body": [
              "挑战主题与目标",
              "报名渠道与沟通平台",
              "积分规则与统计方式",
              "奖励预算与颁发安排"
            ]
          }
        ]
      }
    }
  ]
)

# (Data to be populated below)

# --- 心理健康自护类（health-mental） -----------------------------------------

BASE_TOPICS.extend(
  [
    {
      "id": "first-anxiety-self-check-plan",
      "title": "第一次制定焦虑自检与应对计划",
      "category": "健康与安全",
      "categoryId": "health-mental",
      "tags": ["心理健康", "焦虑管理", "自助工具"],
      "keywords": ["焦虑评估", "自我监测", "触发因素", "缓解练习", "求助渠道"],
      "intro": "识别触发、记录情绪并准备应对工具，让第一次焦虑自检计划可执行且安全。",
      "stats": {
        "duration": "准备 3 天，实践 2–4 周",
        "cost": "0–200 元（书籍或 App）",
        "difficulty": "中等",
        "safety": "如出现持续失眠、自伤念头等请立即联系专业医生"
      },
      "focus": {
        "prep": [
          "了解 GAD-7 等常用焦虑量表与身体信号，记录近两周的作息与情绪波动。",
          "选择记事工具（纸质日记、Notion、专用 App），准备晨晚两次记录模板。",
          "列出可即时缓解的工具包：呼吸练习、正念音频、紧急联系人与就医路线。"
        ],
        "steps": [
          {
            "title": "建立基线",
            "detail": "连续三天按时填写情绪、睡眠、饮食与压力事件，了解日常波动。"
          },
          {
            "title": "识别触发",
            "detail": "使用 ABC 模型记录事件、想法与感受，标注触发等级并观察重复模式。"
          },
          {
            "title": "应用缓解策略",
            "detail": "针对不同级别的焦虑匹配呼吸、肌肉放松、散步或写作等具体动作。"
          },
          {
            "title": "评估与升级",
            "detail": "每周回顾量表变化，如分数持续较高或影响功能，准备寻求专业帮助。"
          }
        ],
        "dos": [
          "设定固定记录时间（如起床后、睡前），形成稳定习惯。",
          "将计划分享给信任的人，必要时请对方提醒或陪伴。"
        ],
        "donts": [
          "不要自行停用医生处方的药物或突然改变剂量。",
          "不要只关注心理层面，忽视睡眠、饮食与运动。"
        ],
        "pitfalls": [
          "记录过于零散导致难以分析，建议使用统一模板。",
          "使用未经验证的网络测试，结果可能误导判断。"
        ],
        "tips": [
          "用颜色、表情或 1–5 分制快速标记情绪强度，减少记录压力。",
          "每周安排一次自我奖励，强化坚持动力。"
        ],
        "resources": [
          {
            "label": "GAD-7 焦虑自评量表",
            "note": "了解焦虑程度并与专业人士沟通"
          },
          {
            "label": "腹式呼吸与正念音频",
            "note": "日常练习放松技巧"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "焦虑自检工具包",
            "body": [
              "情绪记录模板与提醒时间",
              "触发因素与缓解策略对照表",
              "紧急联系人与心理援助热线",
              "身心放松工具（音频、香薰、拉伸动作）"
            ]
          }
        ]
      }
    },
    {
      "id": "first-eap-counseling-session",
      "title": "第一次预约企业 EAP 心理咨询",
      "category": "健康与安全",
      "categoryId": "health-mental",
      "tags": ["EAP", "职场心理", "保密"],
      "keywords": ["员工帮助计划", "心理咨询", "预约流程", "保密协议", "复盘"],
      "intro": "了解权益、准备诉求并安排时间，让第一次使用 EAP 心理咨询安心顺畅。",
      "stats": {
        "duration": "准备 2 天，咨询 45–60 分钟",
        "cost": "0 元（由企业承担）",
        "difficulty": "容易",
        "safety": "确认保密范围与例外条款，必要时使用匿名模式"
      },
      "focus": {
        "prep": [
          "阅读公司 EAP 手册，了解咨询类型、次数限制与预约渠道（电话、App、邮箱）。",
          "列出想探讨的问题与期待的支持，例如压力管理、情绪调节或关系沟通。",
          "安排安静的会谈环境，提前规划时间避免被打断。"
        ],
        "steps": [
          {
            "title": "提交预约",
            "detail": "通过官方渠道填写申请，选择咨询方式（电话、视频、面谈）与时间段。"
          },
          {
            "title": "完成 intake",
            "detail": "与客服确认背景、紧急程度与保密声明，必要时提供匿名信息。"
          },
          {
            "title": "参与会谈",
            "detail": "按时上线/到场，坦诚分享状况并与咨询师共同设定目标。"
          },
          {
            "title": "记录与跟进",
            "detail": "会后整理要点、练习建议，与 HR 或咨询师确认是否需要后续安排。"
          }
        ],
        "dos": [
          "提前说明偏好的语言、咨询方式与咨询师性别等需求。",
          "会前写下想讨论的 3 个关键词，避免临场忘记重点。"
        ],
        "donts": [
          "不要把 EAP 视为唯一资源，症状严重需寻求医疗机构。",
          "不要向同事透露他人使用 EAP 的情况，尊重隐私。"
        ],
        "pitfalls": [
          "忽视保密例外，如自伤或伤人风险会被依法报告。",
          "预约后临时取消，影响名额，需提前通知系统。"
        ],
        "tips": [
          "可请求固定咨询师，建立稳定的信任关系。",
          "会后安排 15 分钟自处时间，消化情绪。"
        ],
        "resources": [
          {
            "label": "公司 EAP 指南",
            "note": "明确权益、流程与保密条款"
          },
          {
            "label": "国家心理援助热线 12320",
            "note": "紧急情况下的公共支持渠道"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "EAP 会谈前准备",
            "body": [
              "问题列表与预期目标",
              "可用时间段与替代联系人",
              "咨询方式与环境准备（耳机、安静空间）",
              "会谈后自我照顾安排"
            ]
          }
        ]
      }
    },
    {
      "id": "first-mindfulness-day-retreat",
      "title": "第一次规划正念休整日",
      "category": "健康与安全",
      "categoryId": "health-mental",
      "tags": ["正念", "压力管理", "身心修复"],
      "keywords": ["正念练习", "身心休整", "呼吸冥想", "数字戒断", "自我关怀"],
      "intro": "腾出一天、设计练习与复盘感受，让第一次正念休整日真正恢复能量。",
      "stats": {
        "duration": "准备 3 天，执行 1 天",
        "cost": "0–300 元（场地或课程）",
        "difficulty": "容易",
        "safety": "若有身体限制请选择适合的运动与饮食"
      },
      "focus": {
        "prep": [
          "选择日期并告知家人或同事，设置邮件自动回复，减少外界干扰。",
          "制定日程：静心、身体活动、写作、自然散步与自我感恩。",
          "准备物品：瑜伽垫、舒适衣物、健康餐食与正念引导音频。"
        ],
        "steps": [
          {
            "title": "启动仪式",
            "detail": "写下休整日的意图，关闭不必要的电子设备，进行 5 分钟呼吸练习。"
          },
          {
            "title": "身心练习",
            "detail": "交替安排冥想、瑜伽、伸展或缓步走，关注身体感受与呼吸节奏。"
          },
          {
            "title": "觉察记录",
            "detail": "在午休或下午写下情绪变化、触发想法与自我对话。"
          },
          {
            "title": "结束复盘",
            "detail": "总结收获、困难与可延续的习惯，计划下一次休整日。"
          }
        ],
        "dos": [
          "把手机设为飞行模式，只保留紧急联系人。",
          "为情绪波动留出空间，可通过绘画或写作表达。"
        ],
        "donts": [
          "不要安排密集待办，目标是放慢节奏。",
          "不要强迫自己保持积极，可温和接纳所有情绪。"
        ],
        "pitfalls": [
          "日程过度理想化导致挫败，建议留下缓冲空间。",
          "忽视饮食与水分补给，影响身体状态。"
        ],
        "tips": [
          "在自然环境（公园、海边）进行散步，提升感官体验。",
          "结束前写一封感恩信给自己，强化自我关怀。"
        ],
        "resources": [
          {
            "label": "正念冥想 App 推荐",
            "note": "挑选中文引导课程"
          },
          {
            "label": "身体扫描练习音频",
            "note": "帮助逐步放松全身肌肉"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "正念休整日安排表",
            "body": [
              "开始意图与核心期待",
              "冥想/伸展/散步时间安排",
              "写作与感恩练习提示",
              "结束复盘问题与下次时间"
            ]
          }
        ]
      }
    },
    {
      "id": "first-mental-health-day-request",
      "title": "第一次向主管申请心理健康假",
      "category": "健康与安全",
      "categoryId": "health-mental",
      "tags": ["心理健康假", "职场沟通", "自我关怀"],
      "keywords": ["心理健康假", "与主管沟通", "请假话术", "工作交接", "自我照顾"],
      "intro": "评估状态、准备交接与沟通话术，让第一次心理健康假申请顺利获批。",
      "stats": {
        "duration": "准备 1 天，请假 1–3 天",
        "cost": "0 元",
        "difficulty": "容易",
        "safety": "确保紧急联系人可用，必要时寻求专业支持"
      },
      "focus": {
        "prep": [
          "确认公司制度与可用假期类型，了解是否需要医疗证明。",
          "梳理当前工作：列出正在进行的任务、优先级与代办人选。",
          "准备沟通话术，突出需要休整的原因与已安排的交接计划。"
        ],
        "steps": [
          {
            "title": "自我评估",
            "detail": "记录近期压力、睡眠与情绪状况，判断是否需要立即休整。"
          },
          {
            "title": "沟通主管",
            "detail": "选择合适时机面谈或发邮件，说明需要短暂恢复并保证工作衔接。"
          },
          {
            "title": "交接安排",
            "detail": "提供任务状态、文档链接与紧急联系人，确保团队明确责任。"
          },
          {
            "title": "休假复原",
            "detail": "期间专注身心照顾，避免处理工作；返回后复盘调整工作节奏。"
          }
        ],
        "dos": [
          "提前告知可能受影响的同事，并留下必要的协作信息。",
          "根据实际情况选择透明或简略的表述，保护隐私。"
        ],
        "donts": [
          "不要在严重失眠或崩溃边缘才提出，提前预防更好。",
          "不要在休假期间持续查看工作群，造成无法休息。"
        ],
        "pitfalls": [
          "忽略工作交接细节，返回后面对堆积事项压力更大。",
          "休假期间安排过多社交活动，无法真正恢复。"
        ],
        "tips": [
          "设置邮件自动回复，提供团队联系方式。",
          "休整中安排心理咨询、运动或睡眠调整，帮助恢复。"
        ],
        "resources": [
          {
            "label": "心理健康假沟通模版",
            "note": "提供邮件与当面话术示例"
          },
          {
            "label": "国家心理援助热线 12320",
            "note": "需要额外支持时的官方渠道"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "心理健康假申请步骤",
            "body": [
              "确认公司制度与可用假期",
              "整理任务清单与交接人",
              "准备沟通话术与邮件模版",
              "休假计划与复原活动安排"
            ]
          }
        ]
      }
    },
    {
      "id": "first-family-mental-health-conversation",
      "title": "第一次与家人正面讨论心理健康",
      "category": "健康与安全",
      "categoryId": "health-mental",
      "tags": ["家庭沟通", "心理支持", "情绪表达"],
      "keywords": ["家庭沟通", "心理科普", "支持网络", "情绪表达", "界限设置"],
      "intro": "准备资料、选择合适时机与倾听技巧，让第一次与家人讨论心理健康更顺畅。",
      "stats": {
        "duration": "准备 3 天，沟通 60–90 分钟",
        "cost": "0–100 元（科普资料）",
        "difficulty": "中等",
        "safety": "保持情绪安全边界，必要时请第三方陪同"
      },
      "focus": {
        "prep": [
          "整理想沟通的重点：症状表现、需要的支持和可能误解。",
          "收集科普资料或医生建议，帮助家人理解心理健康常识。",
          "选择家人情绪稳定的时段，并预设可能的反应与回应方式。"
        ],
        "steps": [
          {
            "title": "设定边界",
            "detail": "说明对话目的与期待，例如倾听与理解而非立刻解决问题。"
          },
          {
            "title": "分享经验",
            "detail": "描述近期状态与触发因素，强调你已尝试过的应对方式。"
          },
          {
            "title": "提出需求",
            "detail": "具体说明希望获得的支持，如陪同就医、尊重作息或减轻家务。"
          },
          {
            "title": "共同规划",
            "detail": "讨论后续安排：是否需要家庭会议、专业帮助或定期沟通。"
          }
        ],
        "dos": [
          "使用“我感受到…”的表达方式，避免指责。",
          "肯定家人现有的支持行为，降低防御。"
        ],
        "donts": [
          "不要试图一次解决所有问题，可分阶段沟通。",
          "遇到否认或偏见时不要激化冲突，可暂停并提供资料。"
        ],
        "pitfalls": [
          "忽略自身情绪容量，谈话中容易被触发，需提前准备安全词或退出机制。",
          "缺少后续行动导致对话效果折扣，建议设定下一次沟通时间。"
        ],
        "tips": [
          "可邀请家人观看心理健康纪录片或讲座，建立共同语言。",
          "沟通后安排放松活动，缓冲情绪波动。"
        ],
        "resources": [
          {
            "label": "国家卫生健康委心理健康科普",
            "note": "提供专业知识与求助渠道"
          },
          {
            "label": "家属支持手册",
            "note": "指导家人如何陪伴与识别预警信号"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "家庭心理沟通准备",
            "body": [
              "想表达的三个核心信息",
              "科普资料与专业建议链接",
              "可执行的支持清单",
              "情绪失衡时的退出与自我照顾方案"
            ]
          }
        ]
      }
    },
    {
      "id": "first-therapy-insurance-claim",
      "title": "第一次为心理治疗申请保险报销",
      "category": "健康与安全",
      "categoryId": "health-mental",
      "tags": ["医疗保险", "报销流程", "心理治疗"],
      "keywords": ["心理治疗", "保险报销", "材料准备", "诊断证明", "费用明细"],
      "intro": "熟悉条款、准备票据与申报表，让第一次心理治疗报销顺利通过。",
      "stats": {
        "duration": "准备 5 天，审批 2–4 周",
        "cost": "0 元",
        "difficulty": "中等",
        "safety": "注意隐私信息，必要时使用密封信封或加密传输"
      },
      "focus": {
        "prep": [
          "查看保险条款，确认覆盖的诊疗项目、次数与是否需要转诊。",
          "向机构索取合法发票、诊断证明、病历摘要等材料。",
          "填写报销申请表，准备个人银行卡、身份证复印件及授权书。"
        ],
        "steps": [
          {
            "title": "核对材料",
            "detail": "确认发票抬头、项目代码与金额无误，分类整理正本与复印件。"
          },
          {
            "title": "提交申请",
            "detail": "根据保险公司要求邮寄或线上提交材料，保留快递底单或截图。"
          },
          {
            "title": "跟进审核",
            "detail": "关注短信或 App 通知，如需补充资料及时联系医生开具。"
          },
          {
            "title": "记录结果",
            "detail": "确认到账金额与说明，整理报销周期，方便下次申请。"
          }
        ],
        "dos": [
          "申报前再次确认有效期，避免逾期作废。",
          "获取专科医生的正规诊断证明，提高审核通过率。"
        ],
        "donts": [
          "不要修改票据或提供虚假材料，以免触犯法律。",
          "不要忽视隐私保护，可将敏感信息单独封装。"
        ],
        "pitfalls": [
          "忘记索要病历摘要或医嘱单，导致补件拖延。",
          "未按顺序粘贴票据，审核人员难以查验。"
        ],
        "tips": [
          "建立电子档案夹，保存每次治疗的日期、费用与症状记录。",
          "咨询保险客服获取示例表格，避免重复填写。"
        ],
        "resources": [
          {
            "label": "保险公司心理健康报销指南",
            "note": "了解覆盖范围与提交方式"
          },
          {
            "label": "医保/商保报销材料清单",
            "note": "核对票据、诊断证明与银行信息"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "心理治疗报销资料",
            "body": [
              "发票、费用清单与诊断证明",
              "病历摘要或医嘱单复印件",
              "报销单、银行卡与身份证复印件",
              "快递单号或提交凭证"
            ]
          }
        ]
      }
    },
    {
      "id": "first-peer-support-circle",
      "title": "第一次加入心理同伴支持小组",
      "category": "健康与安全",
      "categoryId": "health-mental",
      "tags": ["同伴支持", "团体分享", "互助"],
      "keywords": ["心理互助", "团体规则", "保密约定", "倾听技巧", "资源链接"],
      "intro": "了解规则、做好自我保护并积极参与，让第一次同伴支持小组获得真实帮助。",
      "stats": {
        "duration": "准备 1 周，活动 90 分钟",
        "cost": "0–200 元（场地或平台）",
        "difficulty": "中等",
        "safety": "遵守保密原则，如触及危险信号应通知主持人"
      },
      "focus": {
        "prep": [
          "了解小组背景（组织者、专业支持）、面向对象与议题范围。",
          "阅读保密协议与安全守则，确认是否适合自己的状态。",
          "准备自我介绍与当下困扰，设定愿意分享的边界。"
        ],
        "steps": [
          {
            "title": "参与破冰",
            "detail": "按照主持人引导介绍自己，表达参加动机并确认安全词。"
          },
          {
            "title": "倾听分享",
            "detail": "遵循不打断、不评判原则，采用积极倾听与共情回应。"
          },
          {
            "title": "表达需求",
            "detail": "在合适时机分享个人经历或提问资源建议，标注希望得到的帮助类型。"
          },
          {
            "title": "总结与照顾",
            "detail": "活动后记录感受，若情绪被触发可联系主持人或专业资源。"
          }
        ],
        "dos": [
          "尊重他人节奏，不强迫回答或提供建议。",
          "结束后进行自我照顾，如散步、写日记或喝温水。"
        ],
        "donts": [
          "不要私下传播他人故事，需征得同意再联络。",
          "不要把自己置于情绪超出承受范围的情境，可随时休息。"
        ],
        "pitfalls": [
          "缺乏退出机制，建议了解主持人的应急预案。",
          "未评估自身状态，容易在会后感到透支。"
        ],
        "tips": [
          "携带纸巾、水与缓压物（如捏捏乐），帮助舒缓。",
          "记录支持资源，如推荐书单、热线或专业机构。"
        ],
        "resources": [
          {
            "label": "心理互助小组守则范本",
            "note": "了解常见规则与主持流程"
          },
          {
            "label": "心理危机干预热线目录",
            "note": "必要时可寻求专业援助"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "同伴支持参与提醒",
            "body": [
              "确认小组背景与主持人资质",
              "阅读保密协议并设定分享边界",
              "准备自我照顾物品与退出方式",
              "记录推荐资源与后续跟进计划"
            ]
          }
        ]
      }
    },
    {
      "id": "first-burnout-recovery-schedule",
      "title": "第一次制定倦怠恢复计划",
      "category": "健康与安全",
      "categoryId": "health-mental",
      "tags": ["职业倦怠", "恢复计划", "节奏管理"],
      "keywords": ["职业倦怠", "恢复计划", "能量管理", "边界设置", "复盘"],
      "intro": "评估能量、调整节奏与建立支持网络，让第一次倦怠恢复计划切实可行。",
      "stats": {
        "duration": "准备 1 周，执行 4–8 周",
        "cost": "0–500 元（咨询或课程）",
        "difficulty": "中等",
        "safety": "如出现严重症状请及时就医或求助专业人士"
      },
      "focus": {
        "prep": [
          "使用倦怠评估量表（如 MBI）或自测清单，识别精力、效率与情绪耗竭程度。",
          "列出日常任务与时间占比，标记高耗能/高价值项目。",
          "寻找支持资源：主管、同事、家人、治疗师或社群。"
        ],
        "steps": [
          {
            "title": "重新分配能量",
            "detail": "在日程中加入恢复活动（睡眠、运动、兴趣），减少非必要任务。"
          },
          {
            "title": "设定边界",
            "detail": "与团队沟通可承受的工作量与响应时间，学会说“不”。"
          },
          {
            "title": "建立复原例行",
            "detail": "执行每周复盘，记录能量变化与成功案例，逐步调整。"
          },
          {
            "title": "评估与升级",
            "detail": "若 4 周后仍感严重倦怠，考虑休假、转岗或专业治疗方案。"
          }
        ],
        "dos": [
          "为自己设立 30 分钟“无任务”时间块，恢复注意力。",
          "记录情绪与触发事件，识别需要调整的模式。"
        ],
        "donts": [
          "不要硬撑或用加班掩盖低效，适得其反。",
          "不要独自承担，及时告知可信赖的人。"
        ],
        "pitfalls": [
          "恢复计划过度理想化，难以坚持，建议从小目标开始。",
          "忽视身体信号，如长期胃痛或头痛，需要就医检查。"
        ],
        "tips": [
          "结合番茄钟或能量日志追踪每日状态。",
          "为自己设定奖励，例如完成一周练习后安排喜欢的活动。"
        ],
        "resources": [
          {
            "label": "倦怠评估量表 MBI",
            "note": "了解倦怠指标并追踪变化"
          },
          {
            "label": "国家心理援助热线 12320",
            "note": "出现危机时及时求助"
          }
        ],
        "extras": [
          {
            "type": "checklist",
            "title": "倦怠恢复跟踪表",
            "body": [
              "每日能量与情绪评分",
              "恢复活动与练习记录",
              "工作边界调整事项",
              "每周复盘问题与行动计划"
            ]
          }
        ]
      }
    }
  ]
)

# (Data to be populated below)


def generate_topics() -> List[Dict]:
  topics: List[Dict] = []
  for base in BASE_TOPICS:
    builder = BUILDERS.get(base["categoryId"])
    if not builder:
      raise ValueError(f"No builder found for categoryId={base['categoryId']}")
    topics.append(builder(base))
  return topics


def main() -> None:
  topics = generate_topics()
  append_topics(topics)
  sync_backlog(topics)
  sync_queue(topics)


if __name__ == "__main__":
  main()
