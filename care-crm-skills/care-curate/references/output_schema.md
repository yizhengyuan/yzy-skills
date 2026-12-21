# Standard Output Schema & QA Rules（寻源标准字段与质检规范）

`care-curate` 导出的标准 CSV / Excel 采用扁平、跨工具兼容的字段结构，既便于团队直接用 Excel / Google Sheets / Notion / Airtable 管理，也能无缝对接 `handoff_to_audit.py`。

---

## 标准字段表

| 字段名 | 必填 | 类型/枚举 | 说明 | 送入 `care-audit`？ |
| :--- | :--- | :--- | :--- | :--- |
| `entity_id` | 是 | 字符串 | 唯一编号（如 `ORG-0001`、`PER-0001`，或 Mode B 原始 ID） | 保留（映射为 `source_entity_id`） |
| `entity_type` | 是 | `org` \| `person` | 主体类型：机构或个人 | 保留 |
| `name` | 是 | 字符串 | 规范全名（英文/当地常用公开拼写） | 保留 |
| `aliases` | 否 | 逗号分隔文本 | 别名、缩写、旧称或第二语种名称（利于背调排重名） | 保留 |
| `country_or_region` | 是 | 字符串 | 所在国家或主要活动地区（如 `United Kingdom`, `Germany`, `United States`） | 保留 |
| `city` | 否 | 字符串 | 所在城市（用于区分同名人与线下活动筛选） | 保留 |
| `organization` | 个人建议填 | 字符串 | 个人当前所属主要机构；机构类记录可留空或填母机构 | 保留 |
| `role_or_title` | 个人建议填 | 字符串 | 个人当前公开职务/头衔；机构类填一句话机构类型定位 | 保留 |
| `track` | 否 | 字符串 | 所属寻源赛道（来自 `project_profile.yaml`） | **剥离** |
| `official_url` | 建议填 | URL (`http/https`) | 机构官网或个人官方主页 | 保留 |
| `source_url` | 是 | URL (`http/https`) | 核验该条目真实性与当前职务的一手页面链接 | 保留 |
| `contact_email` | 否 | Email | **仅限公开页面明文列出的邮箱**，严禁猜测拼接 | **剥离** |
| `contact_url` | 否 | URL (`http/https`) | 官方联系表单、媒体垂询页或公开社媒主页 | 保留（归入 `public_links`） |
| `contact_channel_type` | 否 | 字符串 | 如 `direct_public_email` / `official_press_email` / `contact_form` / `public_social` | **剥离** |
| `bio_or_summary` | 否 | 文本 | 客观背景简介（2–3 句事实描述） | **剥离**（防推荐语气渗入背调） |
| `relevance_reason` | 否 | 文本 | 为何契合本项目画像 | **剥离** |
| `priority` | 否 | `Tier-1` \| `Tier-2` \| `Tier-3` | 业务拓展优先级 | **剥离** |
| `verification_status` | 否 | `verified` \| `role_changed` \| `inactive_or_closed` \| `unverified` | 核验状态（默认 `verified`） | **剥离** |
| `notes` | 否 | 文本 | 内部备注、跟进建议或待补项 | **剥离** |

---

## 7 项自动化质检规则（`export_sourcing_table.py` 强制执行）

1. **必填项检查（Error）**：`entity_id`、`entity_type`、`name`、`country_or_region`、`source_url` 均不可为空。
2. **类型枚举检查（Error）**：`entity_type` 必须为 `org` 或 `person`。
3. **唯一性检查（Error）**：`entity_id` 不可重复；同 `entity_type` 下规范化后的 `(name, organization)` 组合不可完全重复。
4. **URL 格式检查（Error）**：非空的 `official_url`、`source_url`、`contact_url` 必须包含合法 `http://` 或 `https://` 协议与有效域名。
5. **反猜测邮箱与占位检查（Error / Warning）**：
   - `contact_email` 必须符合合法邮箱格式；
   - 禁止写入 `example.com`、`test.com`、`placeholder` 等占位邮箱（除非显式传入 `--allow-example-domains` 用于测试）；
   - 填写了 `contact_email` 时，`source_url` 或 `contact_url` 至少有一项非空以证明公开来源。
6. **个人锚点完整度检查（Warning）**：`entity_type == "person"` 且同时缺失 `organization` 与 `role_or_title` 时给出告警，提示补充身份锚点以免下游背调发生重名混淆。
7. **文本清洁度检查（Auto-clean + Warning）**：自动清理换行控制符、BOM 与首尾空白，确保 CSV/Excel 渲染整洁。
