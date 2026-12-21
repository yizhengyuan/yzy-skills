# Audit Data Source Adapters（背调数据源适配器）

`care-audit` 将「核查与仲裁流水线」与「各地区公开数据源入口」分离，支持按目标地域单独启用或双轨并用：

| 适配器文件 | 状态 | 适用范围 |
| :--- | :--- | :--- |
| [`overseas_open_web.md`](./overseas_open_web.md) | **Phase 1（已内置）** | 海外官方商事/慈善注册库、国际制裁库、司法裁判、学术诚信库与主流媒体公开检索 |
| [`domestic_platforms.md`](./domestic_platforms.md) | **Phase 2（已内置）** | 中国大陆官方信用/司法/监管库 + 授权浏览器社媒精扫 + 微信封闭墙「采审分离」证据卡回收，并附国内工商与社媒反误杀校准规则 |

---

## 如何在配置中启用

在 `workspace/audit_config.yaml` 中声明 `adapter`：
- `adapter: "overseas_open_web"`：纯海外背景核查；
- `adapter: "domestic_platforms"`：纯国内背景核查（推荐同步勾选风险包 `pack_domestic_compliance`）；
- `adapter: "dual"`：跨国或既有海外实体又有国内业务/社媒触点的主体，双轨并用，统一合流。

## 采审分离接入路径（国内封闭平台专用）

当核查涉及微信公众号、视频号、小红书、企查查等登录态或封闭生态时：
1. 按 [`domestic_platforms.md`](./domestic_platforms.md) 采集客观事实并生成标准化证据卡（参考 [`../../templates/domestic_evidence_card.example.json`](../../templates/domestic_evidence_card.example.json)）；
2. 运行 `ingest_evidence_cards.py` 校验格式、剥离主观字段并生成 `evidence_bundle.json`；
3. 在 `merge_audit_verdicts.py` 中传入 `--evidence-bundle`，使其与海外公开 URL 共同受**一手证据硬门槛**校验。
