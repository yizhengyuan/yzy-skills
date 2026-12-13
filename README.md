# yzy-skills

由 `yizhengyuan` 维护的可复用 AI Agent Skills 集合（兼容 Codex、Claude Code、Antigravity、Cursor 等），主要面向中文工作场景。

## 可用技能一览

| Skill | 一句话说明 | 常用触发暗号 |
| :--- | :--- | :--- |
| [**`red-editorial-pdf`**](./red-editorial-pdf/) | 暖羊皮纸 · 朱红赤橙大字刊物风 A4 PDF 排版与质检（支持**严格单页一页纸总结 + 200 DPI PNG** 与 **多页正式刊物报告**）。 | `一页纸` / `一页纸总结` / `一页纸输出`<br>`按规格输出` / `刊物风 PDF` |
| [**`web-dev-spec`**](./web-dev-spec/) | 一套可预览、可验证、可回滚的网站开发与发布规范。 | `使用 $web-dev-spec ...` |

---

## 一、`red-editorial-pdf`（一页纸总结 & 刊物风 PDF）

### 它是干什么的？

`red-editorial-pdf` 专门解决日常工作里「聊完一堆事、写完长文档，但发给同事或领导看太乱、不聚焦」的问题。它能把你的会议记录、复盘结论、方案评审或工作指引，一键排版成**暖羊皮纸底色 + 朱红赤橙配色 + 全篇 ≥ 12pt 大字**的印刷级 A4 PDF，并且：

- **一页纸模式**：严格压缩并精排到 **1 页 A4 PDF**，同时导出 **200 DPI 高清 PNG**，在微信群、飞书群里点开就能清晰直读。
- **多页刊物模式**：自动生成「封面 + 无页码大字目录」合一首页、自动编号章节、2×2 等高共识卡、带列宽控制的 `P0`/`P1`/`P2` 优先级表、卡片式 FAQ 和真点比例矢量流程图（SVG）。
- **自带 6 项硬质检**：脚本自动检查未解析 `**`、全篇最小字号是否低于 `12pt`、一页纸是否溢出或页底截断、四边留白是否对称，并要求 AI 逐页看图复核后再交付。

#### 效果预览

| 一页纸总结（`--mode onepager` · 200 DPI PNG） | 多页报告首页（封面 + 无页码目录） | 多页报告正文（表格 + 矢量流程图） |
| :---: | :---: | :---: |
| ![One-Pager Preview](./red-editorial-pdf/docs/images/preview_onepager.png) | ![Report Cover Preview](./red-editorial-pdf/docs/images/preview_report_p1.png) | ![Report Body Preview](./red-editorial-pdf/docs/images/preview_report_p2.png) |

### 平时可以对它使用什么「暗号」？

装好之后，平时跟 AI 聊天**直接喊暗号**就能激活对应模式，不用反复解释排版要求：

| 暗号（直接发给 AI） | 对应模式 | 会给你输出什么 | 适合什么场景 |
| :--- | :--- | :--- | :--- |
| **`一页纸`**<br>**`一页纸总结`**<br>**`一页纸输出`**<br>**`整理成一页纸`** | 一页纸模式<br>（`--mode onepager`） | **严格 1 页 A4 PDF + 200 DPI 高清 PNG 双件套**<br>（无封面、无页脚；顶部核心结论 + 指标卡 + 2×2 要点卡 / 行动表 + 底部收尾节奏，自动校验四边留白对称） | 会议结束立刻发一页纸同步；方案评审结论一图看懂；发微信/飞书群直接看大图。 |
| **`按规格输出`**<br>**`刊物风 PDF`**<br>**`多页刊物输出`** | 多页刊物模式<br>（`--mode report`） | **多页正式 A4 PDF**<br>（封面目录合为第 1 页；第 2 页起自动编号章并与目录逐字一致，支持矢量图、FAQ 卡片与收尾口诀） | 正式汇报材料、完整行动方案、多章节会议纪要、需要打印或归档的正式文档。 |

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
   使用 $red-editorial-pdf 把上面的季度复盘整理成一页纸总结。
   ```

### `red-editorial-pdf` 环境准备（仅首次需要）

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
   本仓库不包含专有字体二进制文件。进入 `red-editorial-pdf` 目录运行一次以下脚本，即可下载 **SIL OFL 1.1** 开源免费商用字体 **霞鹜文楷（LXGW WenKai）** 与 **JetBrains Mono**：
   ```bash
   python3 red-editorial-pdf/scripts/setup_fonts.py
   ```
   如果不执行此步，脚本也会自动使用系统已安装的思源宋体 / 宋体正常渲染。

3. **更多命令行参数与模板细节**：见 [`red-editorial-pdf/README.md`](./red-editorial-pdf/README.md) 与 [`red-editorial-pdf/SKILL.md`](./red-editorial-pdf/SKILL.md)。

---

## 二、`web-dev-spec`（网站开发与安全发布规范）

`web-dev-spec` 是一套“从修改代码，到你能在最终网页看到结果”的网站开发与发布规范。

它不负责规定网站必须长什么样，而是确保网站改动能够被完整地开发、验证、发布，并且出现问题时可以回滚。

### 核心目标

它要求一次网站开发交付形成完整闭环：

```text
检查现状
→ 修改源码
→ 测试与构建
→ 桌面/移动端检查
→ 发布预览或正式环境
→ 验证最终网址
→ 记录版本与回滚位置
```

重点不是“代码写完了”，而是“用户打开网址后，确实能看到并正常使用”。

### 它会做什么

1. **开始前检查**：检查项目文档、当前分支与 Git 状态、页面真实源码映射、线上版本与部署服务，防止覆盖线上已有改动。
2. **小批量开发**：每次聚焦一个清晰、可验证的目标（如替换 Logo、恢复按钮、修复移动端布局），避免夹带无关重构。
3. **本地质量检查**：运行针对性测试、Lint、类型检查、生产构建与 Git 差异检查，区分历史问题与本次引入问题。
4. **视觉检查**：核查桌面端与移动端页面、图片字体、按钮跳转、溢出裁切及加载/错误/空状态，不虚假宣称通过。
5. **安全发布**：从明确版本构建、先备份线上版本、不覆盖数据库/密钥/用户上传文件、不随意重启无关服务。
6. **线上验收**：校验 HTTP 200、JS/CSS/静态资源、主要跳转、API 健康检查与回滚版本就位后才报告已上线。

### 如何使用 `web-dev-spec`

```text
使用 $web-dev-spec 修复移动端导航，完成后发布预览，
检查桌面端和移动端，并提供最终网址和回滚信息。
```

详细发布清单见 [`web-dev-spec/SKILL.md`](./web-dev-spec/SKILL.md) 与 [`web-dev-spec/references/release-checklist.md`](./web-dev-spec/references/release-checklist.md)。

---

## 安装与更新方法

### 方式一：通过 Skills CLI 一键安装（推荐，支持多种 AI Agent）

```bash
# 安装整个仓库（可交互勾选要装的 skill）
npx skills add yizhengyuan/yzy-skills

# 或仅安装「一页纸总结 / 刊物风 PDF」skill
npx skills add yizhengyuan/yzy-skills --skill red-editorial-pdf
```

### 方式二：按客户端目录手动 `git clone`

- **通用 Agent 目录（Antigravity / Claude Code / OpenCode 等，macOS & Linux）**：
  ```bash
  git clone https://github.com/yizhengyuan/yzy-skills.git /tmp/yzy-skills
  cp -R /tmp/yzy-skills/red-editorial-pdf ~/.agents/skills/red-editorial-pdf
  ```
- **Codex（macOS 或 Linux）**：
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
- `red-editorial-pdf` 的暖羊皮纸刊物排版理念受到开源项目 [Kami](https://github.com/tw93/kami) 启发，推荐搭配 SIL OFL 1.1 开源字体 [LXGW WenKai（霞鹜文楷）](https://github.com/lxgw/LxgwWenKai) 与 [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono)。
