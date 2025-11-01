# 数据结构总览

本文记录「人生第一次」项目的核心数据模型及约定，便于后续扩展到更多分类和内容。文件默认位于 `data/` 目录，可由脚本或手动维护。

## 1. 主题（Topic）数据

| 字段 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| `id` | string | ✅ | 唯一标识，推荐使用 `kebab-case`。 |
| `title` | string | ✅ | 主题标题（展示用）。 |
| `categoryId` | string | ✅ | 对应分类库中的分类 ID。 |
| `categoryPath` | string[] | - | 可选的层级分类路径，例如 `['校园生活', '新生入学']`。 |
| `tags` | string[] | - | 自由标签，便于搜索和聚合。 |
| `featured` | boolean | - | 是否出现在首页推荐区。 |
| `keywords` | string[] | - | 搜索时优先匹配的关键词或同义词。 |
| `intro` | string | ✅ | 一句话总览。 |
| `stats` | object | - | 关键信息块，见下表。 |
| `stats.duration` | string | - | 预计耗时。 |
| `stats.cost` | string | - | 费用范围。 |
| `stats.difficulty` | string | - | 难度提示。 |
| `stats.safety` | string | - | 主要安全提示。 |
| `prep` | string[] | - | 准备清单，可空。 |
| `steps` | {`title`, `detail`}[] | - | 操作步骤，`title` 用于粗粒度概览。 |
| `dos` / `donts` | string[] | - | 建议与需要避免的事项。 |
| `pitfalls` | string[] | - | 常见坑/风险，可用于警示。 |
| `tips` | string[] | - | 额外技巧或鼓励语。 |
| `extras` | object[] | - | 结构化扩展块（如话术、检查表）。 |
| `extras[].type` | `"script" \| "checklist" \| "faq" \| string` | - | 用于前端选择不同组件。 |
| `extras[].title` | string | - | 模块标题。 |
| `extras[].body` | string[] \| string | - | 具体内容，可为数组或文本。 |
| `resources` | {`label`, `url`, `note`}[] | - | 官方链接、热线、文档等。 |
| `updatedAt` | string | - | ISO 日期，方便回溯。 |
| `version` | string | - | 可选版本号，例如 `v1.0.0`。 |

> 说明：当前 `data/topics.js` 采用浏览器可读取的 JS 数组。若后续迁移到静态生成框架，可将结构改为 JSON 或 Markdown frontmatter，字段保持一致即可。

## 2. 分类与标签（Taxonomy）

建议拆分到 `data/taxonomy.json` 管理，便于集中维护分类及子类。

| 字段 | 类型 | 说明 |
| ---- | ---- | ---- |
| `categories` | {`id`, `name`, `group`, `description`, `aliases`, `children`}[] | 分类主表。 |
| `categories[].id` | string | 分类 ID，供 `categoryId` 引用。 |
| `categories[].group` | string | 顶层分组（如“校园生活”）。 |
| `categories[].children` | string[] | 子分类 ID 列表，按需使用。 |
| `tags` | {`id`, `label`, `description`}[] | 统一标签库，可在 topic/backlog 中引用。 |

这样可支持：  
1. 多级分类导航（首页、筛选、生成 sitemap）。  
2. 定义别名（`aliases`）用于搜索或迁移。  
3. 脚本校验分类是否存在，避免拼写错误。

## 3. Backlog 条目

Backlog 主要用于跟踪写作状态，可保持轻量。

| 字段 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| `id` | string | ✅ | 对应未来 topic 的 `id`。 |
| `title` | string | ✅ | 计划中的主题名。 |
| `categoryId` | string | ✅ | 引用 `taxonomy.categories`。 |
| `tags` | string[] | - | 可选标签，支持“一次归多类”。 |
| `priority` | `"high" \| "medium" \| "low"` | ✅ | 优先级刻度，便于排期。 |
| `status` | `"idea" \| "drafting" \| "writing" \| "review" \| "ready"` | ✅ | 当前进度。 |
| `owner` | string | - | 负责撰写/审核的人。 |
| `notes` | string | - | 补充信息、拆分建议、风险提示。 |
| `linkedTopics` | string[] | - | 已发布或相关的 topic id。 |
| `createdAt` / `updatedAt` | string | - | 追踪修改历史。 |

Backlog 文件推荐命名为 `backlog.json`，Meta 区域可记录字段说明、状态提示、优先级刻度等常量。

## 4. 推荐维护流程

1. **收集灵感**：新增条目至 backlog，设置 `status: "idea"`，记录来源或拆分建议。  
2. **定期排期**：按 `priority` 和分类需求筛选，将要产出的条目状态改为 `drafting / writing`。  
3. **编写内容**：完成文案后，新增/更新 `data/topics.js`（或未来的 JSON/Markdown）并将 backlog 对应条目状态改为 `ready`。  
4. **审核与跟踪**：可在 `review` 状态下分配审校人，确认安全和事实准确。  
5. **自动化（可选）**：后续可编写脚本校验 topic 是否引用了有效的 `categoryId`、必填字段是否缺失、链接可用性等。

通过以上结构，随着主题数和分类数量增加，也能保持数据一致、易于扩展。若未来迁移到 Astro/Eleventy 等静态站点，可直接使用这些 schema 生成页面与导航。***
