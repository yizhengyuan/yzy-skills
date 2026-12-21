(function () {
  "use strict";

  const toastEl = document.getElementById("toast");
  let toastTimer = null;

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2200);
  }

  async function copyText(text, triggerBtn, doneLabel) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    showToast("已复制到剪贴板");
    if (triggerBtn) {
      const prevHtml = triggerBtn.innerHTML;
      triggerBtn.classList.add("copied");
      if (doneLabel) triggerBtn.textContent = doneLabel;
      setTimeout(() => {
        triggerBtn.classList.remove("copied");
        if (doneLabel) triggerBtn.innerHTML = prevHtml;
      }, 1500);
    }
  }

  /* =========================================================
     1. Hero Quick Install Tabs
     ========================================================= */
  const heroTabsData = {
    ai: {
      prompt: true,
      text: "请帮我安装开源仓库 https://github.com/yizhengyuan/yzy-skills 里的 CARE 四件套（care-curate、care-audit、care-reach、care-engage），安装后告诉我如何用。",
    },
    cli: {
      prompt: false,
      text: "npx skills add yizhengyuan/yzy-skills --skill care-curate && \\\nnpx skills add yizhengyuan/yzy-skills --skill care-audit && \\\nnpx skills add yizhengyuan/yzy-skills --skill care-reach && \\\nnpx skills add yizhengyuan/yzy-skills --skill care-engage",
    },
    codex: {
      prompt: false,
      text: "git clone https://github.com/yizhengyuan/yzy-skills.git /tmp/yzy-skills && mkdir -p ~/.codex/skills && cp -R /tmp/yzy-skills/care-crm-skills/care-{curate,audit,reach,engage} ~/.codex/skills/",
    },
  };
  let heroKey = "ai";
  const heroCmdEl = document.getElementById("hero-cmd");
  const heroCopyBtn = document.getElementById("hero-copy");

  document.querySelectorAll("[data-hero-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      heroKey = btn.dataset.heroTab;
      document.querySelectorAll("[data-hero-tab]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const item = heroTabsData[heroKey];
      heroCmdEl.textContent = item.text;
      heroCmdEl.classList.toggle("is-prompt", item.prompt);
    });
  });

  heroCopyBtn.addEventListener("click", () => {
    copyText(heroTabsData[heroKey].text, heroCopyBtn, "已复制 ✓");
  });

  /* =========================================================
     2. Interactive 4-Stage Architecture Explorer
     ========================================================= */
  document.querySelectorAll("[data-stage-tab]").forEach((tab) => {
    tab.addEventListener("click", () => {
      const target = tab.dataset.stageTab;
      document.querySelectorAll("[data-stage-tab]").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll("[data-stage-panel]").forEach((p) => p.classList.remove("active"));
      tab.classList.add("active");
      const panel = document.querySelector(`[data-stage-panel="${target}"]`);
      if (panel) panel.classList.add("active");
    });
  });

  document.querySelectorAll("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", () => {
      copyText(btn.dataset.copy, btn, "已复制 ✓");
    });
  });

  /* =========================================================
     3. Multi-Environment Agent Skill Installer
     ========================================================= */
  const skillCheckboxes = Array.from(document.querySelectorAll(".skill-chip input"));
  const hostTabs = Array.from(document.querySelectorAll("[data-host]"));
  const installerNote = document.getElementById("installer-note");
  const installerSub = document.getElementById("installer-sub");
  const installerCode = document.getElementById("installer-code");
  const installerTermTitle = document.getElementById("installer-term-title");
  const installerCopy = document.getElementById("installer-copy");

  let activeHost = "ai";
  let activeSubOs = "mac";
  let activeManualScope = "global";

  function getSelectedSkills() {
    const picked = skillCheckboxes.filter((c) => c.checked).map((c) => c.value);
    return picked.length ? picked : ["care-curate"];
  }

  function renderInstaller() {
    const skills = getSelectedSkills();
    const skillNamesCn = {
      "care-curate": "care-curate（寻源）",
      "care-audit": "care-audit（背调）",
      "care-reach": "care-reach（破冰）",
      "care-engage": "care-engage（跟进与关系维系）",
    };

    installerSub.style.display = "none";
    installerSub.innerHTML = "";
    installerCode.classList.remove("is-prompt");

    if (activeHost === "ai") {
      installerTermTitle.textContent = "PROMPT // AUTO-INSTALL";
      installerNote.textContent = "把下面这段话直接发给 Claude Code、ChatGPT Desktop（Codex）、Antigravity 或 Cursor，让 Agent 自动完成克隆与目录安装。";
      installerCode.classList.add("is-prompt");
      installerCode.textContent = `请帮我从 GitHub 仓库 https://github.com/yizhengyuan/yzy-skills 的 care-crm-skills/ 目录下，安装以下开源 Agent Skills：${skills.map((s) => skillNamesCn[s]).join("、")}。安装完成后请检查目录结构并告诉我如何启动。`;
    } else if (activeHost === "cli") {
      installerTermTitle.textContent = "BASH // SKILLS CLI";
      installerNote.textContent = "推荐方式：通过通用 Skills CLI 一行命令按需安装，自动适配多种本地 Agent 目录。";
      installerCode.textContent = skills
        .map((s) => `npx skills add yizhengyuan/yzy-skills --skill ${s}`)
        .join("\n");
    } else if (activeHost === "codex") {
      installerTermTitle.textContent = activeSubOs === "mac" ? "BASH // CHATGPT DESKTOP CODEX" : "POWERSHELL // CODEX WINDOWS";
      installerNote.textContent = "复制到 ~/.codex/skills/ 后重启或新建会话，即可用 $care-curate / $care-audit / $care-reach / $care-engage 调用。";
      installerSub.style.display = "inline-flex";
      installerSub.innerHTML = `
        <button class="sub-btn ${activeSubOs === "mac" ? "active" : ""}" type="button" data-sub-os="mac">macOS / Linux</button>
        <button class="sub-btn ${activeSubOs === "win" ? "active" : ""}" type="button" data-sub-os="win">Windows PowerShell</button>
      `;
      installerSub.querySelectorAll("[data-sub-os]").forEach((b) => {
        b.addEventListener("click", () => {
          activeSubOs = b.dataset.subOs;
          renderInstaller();
        });
      });

      if (activeSubOs === "mac") {
        const copies = skills
          .map((s) => `cp -R /tmp/yzy-skills/care-crm-skills/${s} ~/.codex/skills/`)
          .join("\n");
        installerCode.textContent = `git clone https://github.com/yizhengyuan/yzy-skills.git /tmp/yzy-skills\nmkdir -p ~/.codex/skills\n${copies}`;
      } else {
        const copies = skills
          .map((s) => `Copy-Item -Recurse -Force "$env:TEMP\\yzy-skills\\care-crm-skills\\${s}" "$HOME\\.codex\\skills\\"`)
          .join("\n");
        installerCode.textContent = `git clone https://github.com/yizhengyuan/yzy-skills.git "$env:TEMP\\yzy-skills"\nNew-Item -ItemType Directory -Force -Path "$HOME\\.codex\\skills" | Out-Null\n${copies}`;
      }
    } else if (activeHost === "manual") {
      installerTermTitle.textContent = activeManualScope === "global" ? "BASH // GLOBAL SKILLS" : "BASH // PROJECT WORKSPACE";
      installerNote.textContent = "适用于 Claude Code / Antigravity / Cursor / OpenCode，支持全局安装或仅在当前项目启用。";
      installerSub.style.display = "inline-flex";
      installerSub.innerHTML = `
        <button class="sub-btn ${activeManualScope === "global" ? "active" : ""}" type="button" data-sub-scope="global">全局 (~/.agents/skills)</button>
        <button class="sub-btn ${activeManualScope === "project" ? "active" : ""}" type="button" data-sub-scope="project">仅本项目 (.agents/skills)</button>
      `;
      installerSub.querySelectorAll("[data-sub-scope]").forEach((b) => {
        b.addEventListener("click", () => {
          activeManualScope = b.dataset.subScope;
          renderInstaller();
        });
      });
      const dest = activeManualScope === "global" ? "~/.agents/skills" : ".agents/skills";
      const copies = skills
        .map((s) => `cp -R /tmp/yzy-skills/care-crm-skills/${s} ${dest}/`)
        .join("\n");
      installerCode.textContent = `git clone https://github.com/yizhengyuan/yzy-skills.git /tmp/yzy-skills\nmkdir -p ${dest}\n${copies}`;
    } else if (activeHost === "web") {
      installerTermTitle.textContent = "PROMPT // WEB-ONLY PROTOCOL CAPSULE";
      installerNote.textContent = "没有本地终端、只有网页版 ChatGPT / Claude / Gemini 时，把下面协议胶囊粘贴进首轮对话即可按 CARE 纪律运行。";
      installerCode.classList.add("is-prompt");
      const parts = [
        "【CARE 轻量工作协议（网页端无终端模式）】",
        "请严格按照 CARE（Curate → Audit → Reach → Engage）纪律协助我，坚持「Use Agents to scale care, not spam」：",
      ];
      if (skills.includes("care-curate")) {
        parts.push("1. Curate（寻源红线）：先机构后个人；每条记录附真实可打开的一手官网/主页 URL；严禁猜测拼接未公开邮箱；如我提供存量名单，保留原顺序不删行。");
      }
      if (skills.includes("care-audit")) {
        parts.push("2. Audit（单模型双轮隔离防偏误）：忽略所有推荐理由与优先级；Pass 1 仅客观列出一手公开事实与原始 URL（禁止下 High Risk 结论）；Pass 2 切换怀疑论视角核验链接真伪、排重名（≥ 2 独立锚点）、遵守低曝光公平原则，无一手依据严禁判 High Risk，最终输出 A（默许放行）/ B（二选一拍板）极简复核卡。");
      }
      if (skills.includes("care-reach")) {
        parts.push("3. Reach（高信任破冰草稿）：仅对背调 Pass 且不在退出名单中的对象起草；严格仅出草稿绝不自动发送；每条草稿若引用对方作品必须附来源 URL 与原句；附 1 个低摩擦兴趣型问题 + 半句体面退路；首触不塞日历链接与附件，禁用 AI 套话。");
      }
      if (skills.includes("care-engage")) {
        parts.push("4. Engage（克制跟进与草稿教练）：状态只按对方行为定义；模糊回复先盲态判读原话再起草；对方承诺无原话不记已答应；邮件最多跟进 2–3 轮、社媒/微信最多 1 轮，达上限自动体面收尾停手；任何明确退出永久锁入 Do-Not-Contact；婉拒归因与转介人选回流给 Stage 1。");
      }
      parts.push("确认收到后，请先向我核对本次项目的目标画像与标杆种子。");
      installerCode.textContent = parts.join("\n\n");
    }
  }

  skillCheckboxes.forEach((cb) => {
    cb.addEventListener("change", () => {
      if (!skillCheckboxes.some((c) => c.checked)) {
        cb.checked = true;
        showToast("至少保留 1 个 Skill");
      }
      cb.closest(".skill-chip").classList.toggle("checked", cb.checked);
      renderInstaller();
    });
  });

  hostTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      activeHost = tab.dataset.host;
      hostTabs.forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      renderInstaller();
    });
  });

  installerCopy.addEventListener("click", () => {
    copyText(installerCode.textContent, installerCopy, "已复制 ✓");
  });

  renderInstaller();

  /* =========================================================
     4. Interactive CARE Customization Workbench
     ========================================================= */
  const PRESETS = {
    overseas_forum: {
      projectName: "欧洲低碳木构与城市建筑实践圆桌（示例）",
      goal: "拓展海外高校木构实验室、前沿建筑事务所与气候设计垂类媒体/编辑，完成一手核验、背景尽调后发出平等克制的嘉宾与媒体观摩邀请。",
      adapter: "overseas_open_web",
      regions: "United Kingdom, Nordics (Sweden / Denmark / Norway), DACH",
      languages: "English, German",
      entityTypes: "both",
      tracks: [
        "可持续建筑与低碳木构实验室 | 15 | 聚焦高校材料实验室、行业协会与木构标准研究机构",
        "气候与城市设计垂类媒体 | 15 | 独立建筑杂志、都市主义 Newsletter、播客与专题编辑",
        "市政与公共展陈网络 | 10 | 城市设计委员会、绿色建筑协会与非商业展陈空间",
      ].join("\n"),
      exclusions: [
        "无研究或编辑产出的纯商业地产中介",
        "近 18 个月已停更的休眠媒体或机构",
        "已在 workspace/existing_exclusions.csv 中登记的重复对象",
      ].join("\n"),
      seeds: [
        "Acme Urban Timber Lab (示例) | https://example.org/timber-lab | 长期开源全生命周期碳数据并举办年度欧洲研讨会",
        "Northwind Architecture Review (示例) | https://example.com/northwind | 专注低碳城市的独立季刊",
      ].join("\n"),
      tier: "tier1_single_model",
      packs: ["pack_brand_safety", "pack_academic_integrity"],
      redLines: [
        "命中 OFAC / UK / EU / UN 活跃制裁清单",
        "经官方或权威媒体坐实的重大财务欺诈、学术造假或监管禁入记录",
      ].join("\n"),
      scenario: "high_trust_invitation",
      channel: "email_formal",
      reachLang: "en",
      senderName: "Jordan Taylor · Program Lead, Civic Timber Initiative",
      credibility: "正在策展一场连接北欧木构研究员与市政建筑师的非商业实践圆桌（约 30 人闭门交流）。",
      microValue: "可无条件先分享《12 座欧洲城市木构建筑规范对比一页纸摘要》。",
      ask: "确认对方是否对议题感兴趣，或值得先发一页简明议程参考（若日程满也欢迎推荐同事）。",
      forbidden: "I hope this email finds you well, pick your brain, synergy, game-changer, thoughts?, 赋能, 深度共创",
    },
    domestic_brand: {
      projectName: "可持续家居与环保材料内容生态合作（示例）",
      goal: "在国内小红书、B 站与公众号生态中筛选专注环保材料与空间改造的优质工作室与垂类创作者，完成工商信用与账号主体核验后，以社区自然口吻发起首触合作破冰。",
      adapter: "domestic_platforms",
      regions: "中国大陆（上海、杭州、深圳、北京、成都）",
      languages: "简体中文",
      entityTypes: "both",
      tracks: [
        "环保材料与可持续设计工作室 | 15 | 有自主工艺或真实落地案例的独立工作室与材料品牌",
        "小红书 / B 站 / 公众号垂类创作者 | 15 | 近 6 个月稳定更新空间改造、旧物再造或环保测评",
        "高校设计院与线下展陈空间 | 10 | 主办过可持续设计展、绿色建材主题沙龙的公共空间",
      ].join("\n"),
      exclusions: [
        "纯低价带货、无原创内容沉淀的纯营销号",
        "近 12 个月已停更或工商状态异常注销的主体",
        "已在 workspace/existing_master.csv 中建档的合作方",
      ].join("\n"),
      seeds: [
        "星云木作设计实验室 (示例) | https://example.org/nebula-wood-lab | 持续公开再生木材工艺案例，内容专业度高",
        "青禾可持续生活志 (示例) | https://example.org/qinghe-journal | 专注国内低碳家居与材料的独立内容媒体",
      ].join("\n"),
      tier: "tier1_single_model",
      packs: ["pack_brand_safety", "pack_domestic_compliance"],
      redLines: [
        "当前生效的失信被执行人、限制高消费或严重违法失信企业名单",
        "近 24 个月因虚假宣传、严重品控翻车受到市场监管行政处罚且未妥善整改",
      ].join("\n"),
      scenario: "partnership_bd",
      channel: "xiaohongshu_dm",
      reachLang: "zh",
      senderName: "陈明 · 环保材料专题项目负责人",
      credibility: "正在制作一期聚焦国内独立环保材料工作室的开源工艺专题，已收录 12 家一线实验室案例。",
      microValue: "可先分享同赛道 10 个高质感材料工作室的工艺对照笔记，互相交流灵感。",
      ask: "问下近期是否方便看 1 页简短专题说明（先评论区真互动 1–2 天再私信，首条不发微信号与外链）。",
      forbidden: "赋能, 抓手, 矩阵, 深度共创, 打扰了冒昧联系, 诚邀合作, 全网爆款",
    },
    cross_border_bd: {
      projectName: "出海开发者工具与生态渠道合作拓展（示例）",
      goal: "同步覆盖海外欧美与国内出海圈层的技术社区、垂直开发者媒体与生态集成伙伴，通过双模型交叉背调后以极简冷邮件与 LinkedIn 私信开启平等对话。",
      adapter: "dual",
      regions: "North America, Europe, Singapore, 中国大陆出海生态",
      languages: "English, 简体中文",
      entityTypes: "both",
      tracks: [
        "垂直开发者社区与开源生态组织 | 15 | 活跃的 AI / DevTools 开源社区维护者与沙龙主办方",
        "技术播客、Newsletter 与评测作者 | 15 | 长期做工程实践拆解的独立技术作者与专栏主理人",
        "互补型 SaaS 与系统集成伙伴 | 10 | 服务同一客群但非直接竞争的云服务/工具团队",
      ].join("\n"),
      exclusions: [
        "直接核心竞品团队",
        "仅靠付费软文发稿、无真实技术读者的流量农场",
      ].join("\n"),
      seeds: [
        "OpenStacker Weekly (示例) | https://example.dev/openstacker | 高质量开发者工程周刊，读者多为一线架构师",
        "CloudMesh Ecosystem (示例) | https://example.dev/cloudmesh | 注重开源兼容的云工具生态伙伴",
      ].join("\n"),
      tier: "tier2_dual_model",
      packs: ["pack_brand_safety", "pack_cross_border", "pack_domestic_compliance"],
      redLines: [
        "涉及活跃出口管制/实体清单或重大数据安全违规处罚",
        "存在公开坐实的恶意开源协议违约或大规模客户资金欺诈",
      ].join("\n"),
      scenario: "partnership_bd",
      channel: "email_direct",
      reachLang: "bilingual",
      senderName: "Alex Lin · Ecosystem Partnerships",
      credibility: "负责开源工作流工具的开发者生态集成，目前已稳定对接 8 个主流开发工具插件。",
      microValue: "结合对方近期发布的技术文章，附一条具体互操作场景观察 + 1 页基准实测摘要。",
      ask: "这个方向是否在你们本季度生态合作范围内？值得发一页简要集成说明看看吗？",
      forbidden: "I hope this email finds you well, quick 15-min call, pick your brain, synergy, circle back, 赋能抓手",
    },
    academic_research: {
      projectName: "跨学科人工智能与社会治理访谈研究（示例）",
      goal: "联系全球高校相关系所学者、智库研究员与非营利基金项目官，核验学术声誉与机构治理透明度后，发出低压力的 1 对 1 专业请教或圆桌访谈邀约。",
      adapter: "overseas_open_web",
      regions: "UK, EU, US, Singapore, Japan",
      languages: "English",
      entityTypes: "both",
      tracks: [
        "高校研究实验室与系所学者 | 15 | 关注 AI 治理、人机协作与数字公共基础设施的一线研究者",
        "独立政策智库与公益基金会 | 15 | 长期资助开放研究或发布年度治理报告的非营利机构",
      ].join("\n"),
      exclusions: [
        "存在严重学术不端记录或掠夺性出版商背景的机构",
        "纯商业公关游说团体",
      ].join("\n"),
      seeds: [
        "Centre for Civic AI Studies (示例) | https://example.edu/civic-ai | 发表多篇开源治理评估论文的高校研究中心",
      ].join("\n"),
      tier: "tier2_dual_model",
      packs: ["pack_academic_integrity", "pack_nonprofit_governance"],
      redLines: [
        "Retraction Watch 或高校官方确认的学术造假、剽窃或伦理违规结论",
        "慈善监管机构吊销登记资格或存在重大资金挪用处罚",
      ].join("\n"),
      scenario: "peer_insight",
      channel: "email_direct",
      reachLang: "en",
      senderName: "Lin Wei · Independent Researcher",
      credibility: "正在撰写开源人机协作流程的实证案例比较，已完成 15 个公开团队案例梳理。",
      microValue: "访谈整理完成后第一时间回赠完整脱敏研究综述，并按对方意愿匿名或致谢。",
      ask: "围绕对方论文中的一个具体实操细节，抛出 1 个手机上 2 句话即可回答的真问题。",
      forbidden: "I hope this email finds you well, pick your brain, humble student, thoughts?, 久仰大名",
    },
    blank: {
      projectName: "",
      goal: "",
      adapter: "overseas_open_web",
      regions: "",
      languages: "",
      entityTypes: "both",
      tracks: "",
      exclusions: "",
      seeds: "",
      tier: "tier1_single_model",
      packs: ["pack_brand_safety"],
      redLines: "",
      scenario: "partnership_bd",
      channel: "email_direct",
      reachLang: "zh",
      senderName: "",
      credibility: "",
      microValue: "",
      ask: "",
      forbidden: "I hope this email finds you well, pick your brain, thoughts?, 赋能, 深度共创",
    },
  };

  let currentAdapter = "overseas_open_web";
  let currentTier = "tier1_single_model";
  let activeOutTab = "prompt";

  const adapterBtns = Array.from(document.querySelectorAll("#seg-adapter [data-adapter]"));
  const tierBtns = Array.from(document.querySelectorAll("#seg-tier [data-tier]"));

  const els = {
    projectName: document.getElementById("f-project-name"),
    goal: document.getElementById("f-goal"),
    regions: document.getElementById("f-regions"),
    languages: document.getElementById("f-languages"),
    entityTypes: document.getElementById("f-entity-types"),
    tracks: document.getElementById("f-tracks"),
    exclusions: document.getElementById("f-exclusions"),
    seeds: document.getElementById("f-seeds"),
    riskPacks: Array.from(document.querySelectorAll("#f-risk-packs input[type='checkbox']")),
    redLines: document.getElementById("f-red-lines"),
    scenario: document.getElementById("f-scenario"),
    channel: document.getElementById("f-channel"),
    reachLang: document.getElementById("f-reach-lang"),
    senderName: document.getElementById("f-sender-name"),
    credibility: document.getElementById("f-credibility"),
    microValue: document.getElementById("f-micro-value"),
    ask: document.getElementById("f-ask"),
    forbidden: document.getElementById("f-forbidden"),
  };

  const outputDesc = document.getElementById("output-desc");
  const outputCode = document.getElementById("output-code");
  const outTabs = Array.from(document.querySelectorAll("[data-out-tab]"));

  function setAdapter(val) {
    currentAdapter = val;
    adapterBtns.forEach((b) => b.classList.toggle("active", b.dataset.adapter === val));
  }
  function setTier(val) {
    currentTier = val;
    tierBtns.forEach((b) => b.classList.toggle("active", b.dataset.tier === val));
  }

  adapterBtns.forEach((b) => {
    b.addEventListener("click", () => {
      setAdapter(b.dataset.adapter);
      renderWorkbenchOutput();
    });
  });
  tierBtns.forEach((b) => {
    b.addEventListener("click", () => {
      setTier(b.dataset.tier);
      renderWorkbenchOutput();
    });
  });

  function yamlQuote(str) {
    const s = String(str || "").trim().replace(/\\/g, "\\\\").replace(/"/g, '\\"');
    return `"${s}"`;
  }
  function splitCSV(str) {
    return String(str || "").split(/[,，\n]/).map((s) => s.trim()).filter(Boolean);
  }
  function splitLines(str) {
    return String(str || "").split("\n").map((s) => s.trim()).filter(Boolean);
  }

  function readState() {
    return {
      projectName: els.projectName.value.trim() || "我的 CARE 定制项目",
      goal: els.goal.value.trim() || "围绕目标赛道完成高质量寻源、独立背调与高信任破冰起草。",
      adapter: currentAdapter,
      regions: splitCSV(els.regions.value),
      languages: splitCSV(els.languages.value),
      entityTypes: els.entityTypes.value,
      tracks: splitLines(els.tracks.value),
      exclusions: splitLines(els.exclusions.value),
      seeds: splitLines(els.seeds.value),
      tier: currentTier,
      packs: els.riskPacks.filter((c) => c.checked).map((c) => c.value),
      redLines: splitLines(els.redLines.value),
      scenario: els.scenario.value,
      channel: els.channel.value,
      reachLang: els.reachLang.value,
      senderName: els.senderName.value.trim() || "你的姓名 · 职务与机构",
      credibility: els.credibility.value.trim() || "请补充 1 句基于事实的客观经历或项目介绍。",
      microValue: els.microValue.value.trim() || "请补充首触可提供的微价值（洞察、一页摘要或真问题）。",
      ask: els.ask.value.trim() || "低摩擦确认对方是否对议题感兴趣，值得先发一页简要说明。",
      forbidden: splitCSV(els.forbidden.value),
    };
  }

  function buildProjectProfileYaml(st) {
    const entityList = st.entityTypes === "both" ? ["org", "person"] : [st.entityTypes];
    const regions = st.regions.length ? st.regions : ["Global / 待补充"];
    const langs = st.languages.length ? st.languages : ["简体中文", "English"];
    const tracksBlock = (st.tracks.length ? st.tracks : ["赛道 1 — 核心目标机构 | 15 | 请补充细分领域聚焦描述"])
      .map((line, i) => {
        const parts = line.split("|").map((p) => p.trim());
        const name = parts[0] || `赛道 ${i + 1}`;
        const quota = parseInt(parts[1], 10) || 15;
        const focus = parts[2] || "结合标杆种子与公开主页核验高契合对象";
        return `    - name: ${yamlQuote(name)}\n      quota: ${quota}\n      focus: ${yamlQuote(focus)}`;
      })
      .join("\n");
    const exclBlock = (st.exclusions.length ? st.exclusions : ["已建档或已接触名单（workspace/existing_master.csv）"])
      .map((e) => `  - ${yamlQuote(e)}`)
      .join("\n");
    const seedsBlock = (st.seeds.length ? st.seeds : ["标杆机构示例 | https://example.org | 请替换为理想目标标杆"])
      .map((line) => {
        const parts = line.split("|").map((p) => p.trim());
        return `  - name: ${yamlQuote(parts[0] || "标杆种子")}\n    entity_type: "org"\n    url: ${yamlQuote(parts[1] || "https://example.org")}\n    why_good_fit: ${yamlQuote(parts[2] || "高契合标杆参考")}`;
      })
      .join("\n");
    const channels = st.adapter === "domestic_platforms"
      ? ["official_business_email", "platform_creator_portal", "contact_form", "public_wechat_biz"]
      : ["direct_public_email", "official_press_email", "contact_form", "public_social"];

    return [
      "# CARE Curate — Project Profile (Generated by CARE Workbench)",
      "# 保存路径：workspace/project_profile.yaml",
      "",
      `project_name: ${yamlQuote(st.projectName)}`,
      `goal: ${yamlQuote(st.goal)}`,
      `adapter: ${yamlQuote(st.adapter)}`,
      "",
      "geography:",
      "  primary_regions:",
      ...regions.map((r) => `    - ${yamlQuote(r)}`),
      "  languages:",
      ...langs.map((l) => `    - ${yamlQuote(l)}`),
      "",
      "target_scope:",
      "  entity_types:",
      ...entityList.map((e) => `    - ${yamlQuote(e)}`),
      "  tracks:",
      tracksBlock,
      "",
      "exclusions:",
      exclBlock,
      "",
      "golden_seeds:",
      seedsBlock,
      "",
      "contact_policy:",
      "  allow_guessed_emails: false",
      ...(st.adapter !== "overseas_open_web" ? ["  collect_private_phone_numbers: false"] : []),
      "  preferred_channels:",
      ...channels.map((c) => `    - ${yamlQuote(c)}`),
    ].join("\n");
  }

  function buildAuditConfigYaml(st) {
    const packsBlock = st.packs.length
      ? st.packs.map((p) => `  - ${yamlQuote(p)}`).join("\n")
      : "  # 仅运行 3 项必选核心维度";
    const redLinesBlock = (st.redLines.length ? st.redLines : ["活跃监管制裁或经官方坐实的重大违法失信记录"])
      .map((r) => `  - ${yamlQuote(r)}`)
      .join("\n");

    return [
      "# CARE Audit — Configuration (Generated by CARE Workbench)",
      "# 保存路径：workspace/audit_config.yaml",
      "",
      `project_name: ${yamlQuote(st.projectName)}`,
      `adapter: ${yamlQuote(st.adapter)}`,
      `engine_tier: ${yamlQuote(st.tier)}`,
      "",
      "core_dimensions:",
      '  - "identity_verification"',
      '  - "commercial_legal_compliance"',
      '  - "public_reputation"',
      "",
      "enabled_risk_packs:",
      packsBlock,
      "",
      "custom_red_lines:",
      redLinesBlock,
      "",
      "org_propagation:",
      "  escalate_person_on_org_high_risk: true",
      "  attach_note_on_org_needs_review: true",
      "",
      "policies:",
      "  require_primary_evidence_for_high_risk: true",
      "  low_footprint_fairness: true",
      "  namesake_min_anchors: 2",
      "  ignore_website_country_dropdowns: true",
    ].join("\n");
  }

  function buildReachProfileYaml(st) {
    const senderParts = st.senderName.split(/[·|｜-]/).map((s) => s.trim());
    const name = senderParts[0] || st.senderName;
    const role = senderParts.slice(1).join(" · ") || "项目负责人";
    const forbidden = st.forbidden.length
      ? st.forbidden
      : ["I hope this email finds you well", "pick your brain", "thoughts?", "赋能", "深度共创"];
    const needsWarmup = ["linkedin", "x_dm", "instagram_dm", "xiaohongshu_dm", "douyin_dm"].includes(st.channel);

    return [
      "# CARE Reach — Outreach Profile (Generated by CARE Workbench)",
      "# 保存路径：workspace/reach_profile.yaml",
      "",
      `project_name: ${yamlQuote(st.projectName)}`,
      `default_scenario: ${yamlQuote(st.scenario)}`,
      `default_language: ${yamlQuote(st.reachLang)}`,
      "",
      "sender:",
      `  name: ${yamlQuote(name)}`,
      `  role: ${yamlQuote(role)}`,
      `  one_line_credibility: ${yamlQuote(st.credibility)}`,
      '  public_profile_url: "https://your-official-page.example.org"',
      "",
      "core_value_proposition:",
      `  shared_problem: ${yamlQuote(st.goal)}`,
      `  micro_value_offer: ${yamlQuote(st.microValue)}`,
      `  ask_goal: ${yamlQuote(st.ask)}`,
      "",
      "tone_and_constraints:",
      '  posture: "Peer-to-peer, understated, specific, zero sales hype"',
      "  include_easy_out: true",
      "  allow_first_touch_calendar_link: false",
      "  allow_first_touch_attachments: false",
      "  forbidden_phrases:",
      ...forbidden.map((f) => `    - ${yamlQuote(f)}`),
      "",
      "channel_preferences:",
      `  primary: ${yamlQuote(st.channel)}`,
      `  require_social_warmup_plan: ${needsWarmup ? "true" : "false"}`,
      '  draft_only_safety_rule: "Strictly generate review drafts only; never auto-send."',
    ].join("\n");
  }

  function buildEngageConfigYaml(st) {
    return [
      "# CARE Engage — Cadence & Anti-Nag Configuration (Generated by CARE Workbench)",
      "# 保存路径：workspace/engage_config.yaml",
      "",
      `project_name: ${yamlQuote(st.projectName)}`,
      'timezone: "Asia/Shanghai"',
      "",
      "channel_cadence:",
      "  email_direct:",
      "    max_followups: 3",
      "    intervals_days: [4, 6, 8]",
      "  email_formal:",
      "    max_followups: 2",
      "    intervals_days: [6, 10]",
      "  linkedin:",
      "    max_followups: 2",
      "    intervals_days: [5, 9]",
      "  x_dm:",
      "    max_followups: 1",
      "    intervals_days: [4]",
      "  instagram_dm:",
      "    max_followups: 1",
      "    intervals_days: [4]",
      "  xiaohongshu_dm:",
      "    max_followups: 1",
      "    intervals_days: [5]",
      "  douyin_dm:",
      "    max_followups: 1",
      "    intervals_days: [5]",
      "  wechat:",
      "    max_followups: 1",
      "    intervals_days: [4]",
      "",
      "relationship_care:",
      "  post_collab_gratitude_hours: 48",
      "  timing_not_now_recheck_days: 90",
      "  dormant_tie_ping_days: 120",
      "",
      "policies:",
      "  draft_only: true",
      "  blind_classification_before_drafting: true",
      "  require_source_quote_for_their_commitments: true",
      "  permanent_do_not_contact_on_opt_out: true",
      "  curate_feedback_loop: true",
      "  max_repeat_similarity_vs_last_touch: 0.70",
      "  max_questions_per_draft: 2",
      "  forbidden_nag_phrases:",
      '    - "just checking in"',
      '    - "bumping this"',
      '    - "did you see my last email"',
      '    - "i never heard back"',
      '    - "您看到了吗"',
      '    - "怎么还没回复"',
      '    - "在吗"',
    ].join("\n");
  }

  function buildAgentStartPrompt(st) {
    const adapterLabel = {
      overseas_open_web: "overseas_open_web（海外公开网）",
      domestic_platforms: "domestic_platforms（国内平台三层合规采集）",
      dual: "dual（海内外双适配器并用）",
    }[st.adapter];
    const tierLabel = {
      tier1_single_model: "Tier 1 单模型双轮隔离（Pass 1 客观取证 → Pass 2 怀疑论独立复核）",
      tier2_dual_model: "Tier 2 双模型交叉校验",
      tier3_multi_model: "Tier 3 多模型盲跑 + 去标识双盲仲裁",
    }[st.tier];
    const packsText = st.packs.length ? st.packs.join("、") : "仅基础 3 项核心维度";

    return [
      `请使用我已安装的 CARE 四件套（$care-curate、$care-audit、$care-reach、$care-engage），为项目「${st.projectName}」初始化工作区并按顺序推进：`,
      "",
      "### 一、先在当前目录写入 4 份配置文件（workspace/）",
      `1. 目标与适配器：${st.goal}｜适配器：${adapterLabel}｜地域：${(st.regions.length ? st.regions : ["待补充"]).join("、")}｜语言：${(st.languages.length ? st.languages : ["简体中文"]).join("、")}。`,
      `2. Stage 1（care-curate）：`,
      `   - 赛道拆解：${(st.tracks.length ? st.tracks : ["按标杆种子拆 3 条正交赛道"]).join("；")}`,
      `   - 硬排除项：${(st.exclusions.length ? st.exclusions : ["已接触名单、不活跃主体"]).join("；")}`,
      `   - 标杆种子：${(st.seeds.length ? st.seeds : ["请先向我确认 3–5 个标杆种子"]).join("；")}`,
      `   - 严守红线：先机构后个人、一手核验、严禁猜邮箱；跑完 dedup_list.py（自动过滤全局退出名单）与 export_sourcing_table.py（7 项质检）后运行 handoff_to_audit.py 生成盲测交接文件。`,
      `3. Stage 2（care-audit）：`,
      `   - 引擎档位：${tierLabel}`,
      `   - 风险包：3 核心维度 + ${packsText}`,
      `   - 自定义红线：${(st.redLines.length ? st.redLines : ["官方制裁与重大违法失信"]).join("；")}`,
      `   - 严守红线：双重一手依据硬门槛 + 反误杀校准，输出 Group A/B 极简拍板卡供我确认。`,
      `4. Stage 3（care-reach · Strictly Draft-Only，绝不自动发送）：`,
      `   - 场景与渠道：${st.scenario} / ${st.channel}（语言：${st.reachLang}）`,
      `   - 发件人：${st.senderName}｜客观背书：${st.credibility}`,
      `   - 微价值与低摩擦 CTA：${st.microValue} → ${st.ask}`,
      `   - 禁用套话：${(st.forbidden.length ? st.forbidden : ["套话/硬推词"]).join("、")}`,
      `   - 必须通过 prepare_reach_brief.py（拦截高风险与全局退出名单），每条引用对方作品的草稿须附 anchor_source_url 与 anchor_quote，并跑完 lint_outreach_drafts.py 质检。`,
      `5. Stage 4（care-engage · Strictly Draft-Only）：`,
      `   - 读取 workspace/engage_config.yaml 执行盲态回复判读、原文承诺预警与分渠道跟进上限，任何 hard_opt_out 同步至全局 ~/.care/do_not_contact.json，并输出 curate_feedback_summary.md 回流下一轮寻源。`,
      "",
      "### 二、立即开始第一步",
      "请先帮我在 workspace/ 下生成 project_profile.yaml、audit_config.yaml、reach_profile.yaml 与 engage_config.yaml，向我展示摘要确认无误后启动 $care-curate。",
    ].join("\n");
  }

  function getGeneratedOutputs() {
    const st = readState();
    return {
      prompt: {
        filename: "START_PROMPT.md",
        isPrompt: true,
        desc: "最省事用法：复制下面定制指令发给已装 CARE Skill 的 Agent，它会先自动为你创建 4 份 YAML 配置再启动流程。",
        content: buildAgentStartPrompt(st),
      },
      curate: {
        filename: "project_profile.yaml",
        isPrompt: false,
        desc: "Stage 1 配置文件：保存至 workspace/project_profile.yaml，供 $care-curate 读取赛道配额、排除项与标杆种子。",
        content: buildProjectProfileYaml(st),
      },
      audit: {
        filename: "audit_config.yaml",
        isPrompt: false,
        desc: "Stage 2 配置文件：保存至 workspace/audit_config.yaml，锁定引擎档位、风险包与防误杀硬红线。",
        content: buildAuditConfigYaml(st),
      },
      reach: {
        filename: "reach_profile.yaml",
        isPrompt: false,
        desc: "Stage 3 配置文件：保存至 workspace/reach_profile.yaml，定义发件人背书、微价值、首选渠道与反 AI 套话禁词。",
        content: buildReachProfileYaml(st),
      },
      engage: {
        filename: "engage_config.yaml",
        isPrompt: false,
        desc: "Stage 4 配置文件：保存至 workspace/engage_config.yaml，由 update_relationship_ledger.py 与 lint_followup_drafts.py 直接读取生效。",
        content: buildEngageConfigYaml(st),
      },
    };
  }

  function renderWorkbenchOutput() {
    const cur = getGeneratedOutputs()[activeOutTab];
    outputDesc.textContent = cur.desc;
    outputCode.textContent = cur.content;
    outputCode.classList.toggle("is-prompt", cur.isPrompt);
  }

  function applyPreset(key) {
    const p = PRESETS[key];
    if (!p) return;
    els.projectName.value = p.projectName;
    els.goal.value = p.goal;
    setAdapter(p.adapter);
    els.regions.value = p.regions;
    els.languages.value = p.languages;
    els.entityTypes.value = p.entityTypes;
    els.tracks.value = p.tracks;
    els.exclusions.value = p.exclusions;
    els.seeds.value = p.seeds;
    setTier(p.tier);
    els.riskPacks.forEach((cb) => {
      cb.checked = p.packs.includes(cb.value);
      cb.closest(".pack-chip").classList.toggle("checked", cb.checked);
    });
    els.redLines.value = p.redLines;
    els.scenario.value = p.scenario;
    els.channel.value = p.channel;
    els.reachLang.value = p.reachLang;
    els.senderName.value = p.senderName;
    els.credibility.value = p.credibility;
    els.microValue.value = p.microValue;
    els.ask.value = p.ask;
    els.forbidden.value = p.forbidden;
    renderWorkbenchOutput();
  }

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-preset]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      applyPreset(btn.dataset.preset);
      showToast("已载入预设：" + btn.textContent.trim());
    });
  });

  Object.values(els).forEach((item) => {
    if (Array.isArray(item)) {
      item.forEach((cb) => {
        cb.addEventListener("change", () => {
          cb.closest(".pack-chip").classList.toggle("checked", cb.checked);
          renderWorkbenchOutput();
        });
      });
    } else if (item) {
      item.addEventListener("input", renderWorkbenchOutput);
      item.addEventListener("change", renderWorkbenchOutput);
    }
  });

  outTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      activeOutTab = tab.dataset.outTab;
      outTabs.forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      renderWorkbenchOutput();
    });
  });

  const btnCopyOut = document.getElementById("btn-copy-out");
  btnCopyOut.addEventListener("click", () => {
    copyText(getGeneratedOutputs()[activeOutTab].content, btnCopyOut, "已复制 ✓");
  });

  function triggerDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  document.getElementById("btn-dl-current").addEventListener("click", () => {
    const cur = getGeneratedOutputs()[activeOutTab];
    triggerDownload(new Blob([cur.content], { type: "text/plain;charset=utf-8" }), cur.filename);
    showToast("已下载 " + cur.filename);
  });

  /* Pure-JS zero-dependency PKZIP (Store mode) builder */
  const CRC32_TABLE = (function () {
    const tbl = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
      tbl[i] = c >>> 0;
    }
    return tbl;
  })();

  function crc32(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i++) {
      c = CRC32_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    }
    return (c ^ 0xffffffff) >>> 0;
  }

  function createZipBlob(files) {
    const enc = new TextEncoder();
    const localParts = [];
    const centralParts = [];
    let offset = 0;

    files.forEach(({ path, content }) => {
      const nameBytes = enc.encode(path);
      const dataBytes = enc.encode(content);
      const crc = crc32(dataBytes);

      const lh = new ArrayBuffer(30);
      const lv = new DataView(lh);
      lv.setUint32(0, 0x04034b50, true);
      lv.setUint16(4, 20, true);
      lv.setUint16(6, 0x0800, true);
      lv.setUint16(8, 0, true);
      lv.setUint16(10, 0, true);
      lv.setUint16(12, 0, true);
      lv.setUint32(14, crc, true);
      lv.setUint32(18, dataBytes.length, true);
      lv.setUint32(22, dataBytes.length, true);
      lv.setUint16(26, nameBytes.length, true);
      lv.setUint16(28, 0, true);
      localParts.push(new Uint8Array(lh), nameBytes, dataBytes);

      const ch = new ArrayBuffer(46);
      const cv = new DataView(ch);
      cv.setUint32(0, 0x02014b50, true);
      cv.setUint16(4, 20, true);
      cv.setUint16(6, 20, true);
      cv.setUint16(8, 0x0800, true);
      cv.setUint16(10, 0, true);
      cv.setUint16(12, 0, true);
      cv.setUint16(14, 0, true);
      cv.setUint32(16, crc, true);
      cv.setUint32(20, dataBytes.length, true);
      cv.setUint32(24, dataBytes.length, true);
      cv.setUint16(28, nameBytes.length, true);
      cv.setUint16(30, 0, true);
      cv.setUint16(32, 0, true);
      cv.setUint16(34, 0, true);
      cv.setUint16(36, 0, true);
      cv.setUint32(38, 0, true);
      cv.setUint32(42, offset, true);
      centralParts.push(new Uint8Array(ch), nameBytes);

      offset += 30 + nameBytes.length + dataBytes.length;
    });

    const cdSize = centralParts.reduce((s, p) => s + p.length, 0);
    const eocd = new ArrayBuffer(22);
    const ev = new DataView(eocd);
    ev.setUint32(0, 0x06054b50, true);
    ev.setUint16(4, 0, true);
    ev.setUint16(6, 0, true);
    ev.setUint16(8, files.length, true);
    ev.setUint16(10, files.length, true);
    ev.setUint32(12, cdSize, true);
    ev.setUint32(16, offset, true);
    ev.setUint16(20, 0, true);

    return new Blob([...localParts, ...centralParts, new Uint8Array(eocd)], {
      type: "application/zip",
    });
  }

  document.getElementById("btn-dl-zip").addEventListener("click", () => {
    const out = getGeneratedOutputs();
    const blob = createZipBlob([
      { path: "workspace/START_PROMPT.md", content: out.prompt.content },
      { path: "workspace/project_profile.yaml", content: out.curate.content },
      { path: "workspace/audit_config.yaml", content: out.audit.content },
      { path: "workspace/reach_profile.yaml", content: out.reach.content },
      { path: "workspace/engage_config.yaml", content: out.engage.content },
    ]);
    triggerDownload(blob, "care-workspace-config.zip");
    showToast("已打包下载 care-workspace-config.zip（含 4 份 YAML + 启动词）");
  });

  applyPreset("overseas_forum");

  /* =========================================================
     5. Lightbox for CARE One-Pager
     ========================================================= */
  const lightbox = document.getElementById("lightbox");
  const openBtn = document.getElementById("open-lightbox");
  const closeBtn = document.getElementById("close-lightbox");

  function openLightbox() {
    lightbox.classList.add("open");
    document.body.style.overflow = "hidden";
  }
  function closeLightbox() {
    lightbox.classList.remove("open");
    document.body.style.overflow = "";
  }

  if (openBtn && lightbox) {
    openBtn.addEventListener("click", openLightbox);
    closeBtn.addEventListener("click", closeLightbox);
    lightbox.addEventListener("click", (e) => {
      if (e.target === lightbox) closeLightbox();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && lightbox.classList.contains("open")) closeLightbox();
    });
  }
})();
