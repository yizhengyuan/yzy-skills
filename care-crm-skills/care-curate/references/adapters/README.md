# Data Source Adapters（数据源适配器扩展槽位）

`care-curate` 将「寻源方法论与脚本」和「不同地区/平台的数据检索入口」解耦，通过 `adapters/` 目录插拔扩展：

| 适配器文件 | 状态 | 适用范围 |
| :--- | :--- | :--- |
| [`overseas_open_web.md`](./overseas_open_web.md) | **Phase 1（已内置）** | 海外公开网站、官方机构名录、学术与媒体公共索引、公开社媒主页 |
| *(Reserved for Phase 2)* | **规划中** | 区域性生态与登录态平台适配器（如需要账号登录的本地社媒平台、本地企业信息平台等） |

---

## 如何扩展新的平台适配器（Phase 2 指南）

新增一个地区或平台适配器时，只需在本目录下添加一个 Markdown 文件（例如 `regional_social.md`），并约定以下 4 节内容：

1. **适用边界与合规声明**：明确仅读取公开展示或用户自有授权会话内的内容，禁止绕过反爬或访问控制；
2. **检索入口与关键词构造**：该平台特有的检索语法、账号主体核验方式与官方联系入口位置；
3. **字段映射表**：将该平台原始字段映射到 [`../output_schema.md`](../output_schema.md) 的标准列；
4. **交接约定**：产出结果仍走 `dedup_list.py` → `export_sourcing_table.py` → `handoff_to_audit.py`，下游流程零改动。
