# yzy-skills

由 `yizhengyuan` 维护的可复用 AI Agent Skills 集合（兼容 Codex、Claude Code、Antigravity、Cursor 等），主要面向中文工作场景。

> **在线介绍页（支持一键复制暗号、配置与安装命令）**：
> - **落纸（`luozhi`，原 `red-editorial-pdf`）官网**：https://www.yizhengyuan.space/luozhi （GitHub Pages 镜像：https://yizhengyuan.github.io/yzy-skills/）
> - **CARE 模型专属官网（含在线定制工作台与完整指导手册）**：https://www.yizhengyuan.space/care （GitHub Pages 镜像：https://yizhengyuan.github.io/yzy-skills/care/）

## 可用技能一览

| Skill | 一句话说明 | 常用触发暗号 / 调用方式 |
| :--- | :--- | :--- |
| [**落纸 · `luozhi`**](./luozhi/)<br>*(原 `red-editorial-pdf`)* | 暖羊皮纸大字刊物风 A4 PDF 排版与质检（支持**多页正式刊物 PDF** 与 **严格单页一页纸总结 + 200 DPI PNG**）。 | 1. `按规格输出`<br>2. 任意包含「一页纸」的短语或句子 |
| [**`care-crm-skills / care-curate`**](./care-crm-skills/care-curate/) | **CARE 框架阶段一（海外 + 国内双适配器）**：种子发散找人/找机构、存量名单零破坏补全、自动去重、7 项硬质检导出与盲测交接。 | `$care-curate` 或直接说明海内外寻源/名单整理需求 |
| [**`care-crm-skills / care-audit`**](./care-crm-skills/care-audit/) | **CARE 框架阶段二（引擎自适应海内外背调）**：支持单模型双轮隔离（适配 ChatGPT Desktop Codex）/ 双模型 / 多模型双盲仲裁，内置 3 核心维度 + 5 套可插拔风险包、国内采审分离证据卡与极简 A/B 复核。 | `$care-audit` 或直接说明海内外背景核查需求 |
| [**`care-crm-skills / care-reach`**](./care-crm-skills/care-reach/) | **CARE 框架阶段三（高信任多渠道破冰）**：背调门控准入，内置 4 套经典场景蓝图 × 6 大海内外渠道（邮件/LinkedIn/X/IG/小红书/抖音/微信）与反 AI 套话/反群发相似度质检，严格仅出草稿。 | `$care-reach` 或直接说明破冰邮件/社媒私信起草需求 |
| [**`care-crm-skills / care-engage`**](./care-crm-skills/care-engage/) | **CARE 框架阶段四（双向跟进、草稿教练与闭环回流）**：判读与起草分离的 8 类回复状态机、原文承诺台账预警、信任公式草稿教练点评、分渠道硬跟进上限与永久退出锁，并将婉拒归因与转介线索回流上游，严格仅出草稿。 | `$care-engage` 或直接说明回复盲判、草稿教练点评或关系台账维护需求 |

---

## 落纸 · `luozhi`（一页纸总结 & 刊物风 PDF，原 `red-editorial-pdf`）

### 它是干什么的？

**落纸（`luozhi`）**（原名 `red-editorial-pdf`）专门解决日常工作里「聊完一堆事、写完长文档，但发给同事或领导看太乱、不聚焦」的问题。它能把你的会议记录、复盘结论、方案评审或工作指引，一键排版成**暖羊皮纸底色 + 朱红赤橙配色 + 全篇 ≥ 12pt 大字**的印刷级 A4 PDF，并且：

- **一页纸模式**：严格压缩并精排到 **1 页 A4 PDF**，同时导出 **200 DPI 高清 PNG**，在微信群、飞书群里点开就能清晰直读。
- **多页刊物模式**：自动生成「封面 + 无页码大字目录」合一首页、自动编号章节、2×2 等高共识卡、带列宽控制的 `P0`/`P1`/`P2` 优先级表、卡片式 FAQ 和真点比例矢量流程图（SVG）。
- **自带 6 项硬质检与美观细节**：脚本自动检查未解析 `**`、全篇最小字号是否低于 `12pt`、一页纸是否溢出或页底截断、四边留白是否对称，**并自动确保全篇各类括号（`（）` `()` `【】` `[]` `「」` `『』` `《》` `{}`）前后均留空格**，且要求 AI 逐页看图复核后再交付。

#### 效果预览（一页纸总结 · `--mode onepager` · 200 DPI PNG）

<p align="center">
  <img src="./luozhi/docs/images/preview_onepager.png" alt="落纸（luozhi）一页纸总结效果预览" width="620" />
</p>

---

### 平时可以对它使用什么「暗号」？

装好之后，平时跟 AI 聊天**直接喊暗号**就能激活对应模式，不用反复解释排版要求：

| 暗号（直接发给 AI） | 对应模式 | 会给你输出什么 | 适合什么场景 |
| :--- | :--- | :--- | :--- |
| **1. `按规格输出`**<br>（最常用；亦可说 `刊物风 PDF` / `多页刊物输出`） | 多页刊物模式<br>（`--mode report`） | **多页正式 PDF 文档**<br>（封面目录合为第 1 页；第 2 页起自动编号章并与目录逐字一致，支持矢量图、FAQ 卡片与收尾口诀） | 正式汇报材料、完整行动方案、多章节会议纪要、需要打印或归档的正式文档。 |
| **2. 包含「一页纸」的短语或句子**<br>（如 `一页纸` / `一页纸总结` / `整理成一页纸`） | 一页纸模式<br>（`--mode onepager`） | **严格 1 页 A4 PDF + 200 DPI 高清 PNG 双件套**<br>（无封面、无页脚；顶部核心结论 + 指标卡 + 2×2 要点卡 / 行动表 + 底部收尾节奏，自动校验四边留白对称） | 会议结束立刻发一页纸同步；方案评审结论一图看懂；发微信/飞书群直接看大图。 |

#### 平时高频用法示范（直接复制改几个字就能用）

1. **讨论完立刻收口成一页纸**：
   ```text
   把我们刚才讨论定下来的结论，整理成一页纸。
   ```
2. **丢长材料让它浓缩**：
   ```text
   把这份会议纪要 / 这篇文档一页纸输出，保留核心数据和下周 3 个行动项。
   ```
3. **要求忠实沿用你的原话（不让 AI 瞎改写）**：
   ```text
   直接沿用我上面这几段确认过的原话做一页纸，不要重新组织语言，也不要夹带无关事项。
   ```
4. **看图后微调版式**：
   ```text
   这一版底部还有点空，把上半区间距放舒展一点重出，确保上下留白对称。
   ```
5. **输出多页正式刊物文档**：
   ```text
   把这份方案按规格输出成多页刊物风 PDF，把里面的协作流程画成矢量图。
   ```
6. **在 Codex / Claude Code 中显式点名调用**：
   ```text
   使用 $luozhi 把上面的季度复盘整理成一页纸总结。
   ```

---

### 环境准备（仅首次需要）

1. **安装 WeasyPrint 系统依赖与 `uv`**：
   - **macOS (Homebrew)**：
     ```bash
     brew install pango cairo gdk-pixbuf libffi uv
     ```
   - **Ubuntu / Debian**：
     ```bash
     sudo apt-get update && sudo apt-get install -y libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 libffi-dev
     ```
   - **Windows**：参考 [WeasyPrint Windows 安装文档](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#windows) 安装 MSYS2 Pango 运行库。

2. **拉取免费商用开源字体（推荐，可选）**：
   本仓库不包含专有字体二进制文件。运行一次以下脚本即可下载 **SIL OFL 1.1** 开源免费商用字体 **霞鹜文楷（LXGW WenKai）** 与 **JetBrains Mono**：
   ```bash
   python3 luozhi/scripts/setup_fonts.py
   ```
   如果不执行此步，脚本也会自动使用系统已安装的思源宋体 / 宋体正常渲染。

3. **更多命令行参数与模板细节**：见 [`luozhi/README.md`](./luozhi/README.md) 与 [`luozhi/SKILL.md`](./luozhi/SKILL.md)。

---

## `care-crm-skills`（CARE 完整四阶段开源套件：寻源 · 背调 · 破冰 · 跟进）

[**完整说明与架构文档见 `care-crm-skills/README.md`**](./care-crm-skills/README.md)

`care-crm-skills` 将商务拓展、学术交流、媒体公关与生态合作中的「找人 → 背调 → 触达 → 跟进（**C**urate · **A**udit · **R**each · **E**ngage）」抽象为**基于本地文件、零业务硬编码、零外部重依赖**的开源 Agent 工作流技能四件套（**v1.5**，非托管数据库 CRM；支持海外公开网 + 国内平台双适配、跨项目全局退出锁与 `E → C` 复盘回流）：

- **[`care-curate`](./care-crm-skills/care-curate/SKILL.md)**：围绕用户自建的 `project_profile.yaml` 与标杆种子执行机构/个人双轨寻源或存量名单补全，支持海外公开网与国内主流社媒/工商平台双适配器，内置反猜测邮箱铁律、多维归一化去重、7 项硬质检与去偏置交接脚本。
- **[`care-audit`](./care-crm-skills/care-audit/SKILL.md)**：不绑定特定厂商或固定多模型——仅有 1 个模型（如 **ChatGPT Desktop Codex 模式**）时自动运行 **Tier 1 单模型双轮隔离**（Pass 1 中立采集禁定级 → Pass 2 怀疑论独立验真），具备 2 个或 3 个以上模型时自动升级为交叉校验或去标识双盲仲裁；内置 **3 项核心维度 + 5 套可插拔风险包（含国内商事与内容合规包）**、**国内「采审分离」结构化证据卡导入**、**一手 URL/证据卡双重硬门槛**与 **Group A / B 极简拍板卡**。
- **[`care-reach`](./care-crm-skills/care-reach/SKILL.md)**：承接背调放行名单（强制拦截高风险与跨项目全局退出名单），内置 **4 套可插拔场景蓝图 × 6 大海内外渠道**、**个性化锚点 URL+原句硬门槛**与「反 AI 套话 + 跨稿反群发相似度」自动质检，**严格仅输出待人工审核草稿、绝不自动发送**。
- **[`care-engage`](./care-crm-skills/care-engage/SKILL.md)**：管理首触之后的全生命周期互动，内置**判读与起草分离**的对方行为状态机、**非法输入即时报错退出**、**跨项目全局 `Do-Not-Contact` 双向同步**、**`engage_config.yaml` 配置直读**、**原文承诺台账与逾期预警**、**信任公式草稿教练点评**、上游 `care-curate` 回流以及 `purge_entity.py` 本地擦除工具。
- **开箱即用与端到端冒烟验证**：全部 **13 个自动化脚本**均基于裸 `python3`（3.9+）标准库运行，默认导出 UTF-8-SIG `.csv` 与结构化 Markdown（装有 `openpyxl` 时自动增出 `.xlsx`）；运行 `python3 care-crm-skills/examples/run_smoke_test.py` 可一键验证全部四阶段端到端契约。

#### CARE 模型理念一页纸（Use Agents to scale care, not spam.）

<p align="center">
  <img src="./care-crm-skills/docs/images/care_model_onepager.jpg" alt="CARE 模型英文含义解析一页纸" width="620" />
</p>

---

## 安装与更新方法

### 方式一：通过 Skills CLI 一键安装（推荐，支持多种 AI Agent）

```bash
# 安装整个仓库
npx skills add yizhengyuan/yzy-skills

# 或按需安装指定 skill
npx skills add yizhengyuan/yzy-skills --skill luozhi
npx skills add yizhengyuan/yzy-skills --skill care-curate
npx skills add yizhengyuan/yzy-skills --skill care-audit
npx skills add yizhengyuan/yzy-skills --skill care-reach
npx skills add yizhengyuan/yzy-skills --skill care-engage
```

### 方式二：按客户端目录手动 `git clone`

- **通用 Agent 目录（Antigravity / Claude Code / OpenCode 等，macOS & Linux）**：
  ```bash
  git clone https://github.com/yizhengyuan/yzy-skills.git /tmp/yzy-skills
  cp -R /tmp/yzy-skills/luozhi ~/.agents/skills/luozhi
  cp -R /tmp/yzy-skills/care-crm-skills/care-curate ~/.agents/skills/care-curate
  cp -R /tmp/yzy-skills/care-crm-skills/care-audit ~/.agents/skills/care-audit
  cp -R /tmp/yzy-skills/care-crm-skills/care-reach ~/.agents/skills/care-reach
  cp -R /tmp/yzy-skills/care-crm-skills/care-engage ~/.agents/skills/care-engage
  ```
- **Codex（ChatGPT Desktop Codex 模式 / Codex CLI，macOS 或 Linux）**：
  ```bash
  git clone https://github.com/yizhengyuan/yzy-skills.git ~/.codex/skills/yzy-skills
  ```
- **Codex（Windows PowerShell）**：
  ```powershell
  git clone https://github.com/yizhengyuan/yzy-skills.git "$HOME\.codex\skills\yzy-skills"
  ```

### 更新方法

```bash
# 若使用 git clone 安装：
git -C ~/.codex/skills/yzy-skills pull
```

---

## 安全与隐私说明

本仓库不包含任何个人隐私信息、真实业务敏感案例、账号凭证、服务器密码、API Token 或专有字体二进制文件。所有示例均为通用虚拟案例，使用者需通过自己的运行环境提供具体业务内容与操作授权。

## 开源许可证与致谢

- 本项目代码、模板与 Skill 规范采用 [MIT License](./LICENSE)。
- 落纸（`luozhi`，原 `red-editorial-pdf`）的暖羊皮纸刊物排版理念受到开源项目 [Kami](https://github.com/tw93/kami) 启发，推荐搭配 SIL OFL 1.1 开源字体 [LXGW WenKai（霞鹜文楷）](https://github.com/lxgw/LxgwWenKai) 与 [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono)。
