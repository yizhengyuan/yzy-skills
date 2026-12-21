# Data Source Adapters（数据源适配器）

`care-curate` 将「寻源方法论与脚本」和「不同地区/平台的数据检索入口」解耦，通过 `adapters/` 目录按需切换或双轨并用：

| 适配器文件 | 状态 | 适用范围 |
| :--- | :--- | :--- |
| [`overseas_open_web.md`](./overseas_open_web.md) | **Phase 1（已内置）** | 海外公开网站、官方机构名录、学术与媒体公共索引、公开社媒主页 |
| [`domestic_platforms.md`](./domestic_platforms.md) | **Phase 2（已内置）** | 中国大陆公开与区域平台（小红书、抖音、B 站、微博、知乎、微信公众号/视频号、国家企业信用信息公示系统、企查查/天眼查等），支持三层合规采集 |

---

## 如何在项目画像中选择适配器

在 `project_profile.yaml` 的 `adapter` 字段按业务范围声明即可：

- `adapter: "overseas_open_web"`：纯海外公开网寻源；
- `adapter: "domestic_platforms"`：纯国内平台与本土企业/创作者寻源；
- `adapter: "dual"`：跨境双轨寻源（同时遵循海外与国内两套核验规则，输出统一标准表后合并去重）。

## 如何扩展其他区域适配器

新增其他语种或区域平台适配器时，只需在本目录下新增一份 Markdown 文件，约定 4 节内容：
1. 适用边界与合规声明（严禁绕过反爬或抓取非公开隐私）；
2. 检索入口与一手核验点；
3. 到 [`../output_schema.md`](../output_schema.md) 的字段映射；
4. 沿用 `dedup_list.py` → `export_sourcing_table.py` → `handoff_to_audit.py` 统一交接流水线。
