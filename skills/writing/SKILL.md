---
name: writing
description: Personal Chinese writing, rewriting, and anti-AI-flavor skill across three distinct channels — personal blog (storytelling & cool maker showcase), WeChat Official Account (audience-targeted public outreach), and GitHub public technical notes (plain, fact-checked personal memos shared openly with peers). Use whenever drafting, rewriting, polishing, or adapting articles, essays, product reviews, tool shares, project retrospectives, or technical learning notes. Do not use for short social posts (tweets, RedNote captions), legal/official documents, code comments, or pure translation.
---

# Writing

个人跨阵地中文写作与去 AI 味总控 skill。同一件事发在不同阵地，目的、读者和文体规矩完全不同：绝不能拿一篇通稿群发，也不能把博客的故事聊天腔串进 GitHub 技术备忘，更不能把教科书讲义或施工报告腔塞进博客和公众号。

不要把「活人感」理解成堆砌口头禅、粗口、错别字或网络梗。活人感首先来自核得准的一手材料，其次来自具体的说话位置，最后才是自然的口语节奏。

## 第一步：锁定阵地，按需读取（动笔前不读质检表）

只加载当前任务命中的路线文件。**初稿写完之前不要读取 `references/quality-check.md`**，第一稿专注把人和事情讲顺，写完初稿再开质检表和检测脚本拆掉模型姿势，避免第一稿收得太紧失去生命力。

| 目标阵地 | 核心定位 | 动笔必读 | 初稿完成后必跑 |
|---|---|---|---|
| **个人博客** | 炫耀的（审美门面与长期数字母本，秀很酷的折腾经历与判断力） | [references/voice.md](references/voice.md) + [references/story-article.md](references/story-article.md) | 读 [references/quality-check.md](references/quality-check.md) + 跑 `python3 scripts/check_prose.py --mode story <稿件>` |
| **微信公众号** | 推广的（公域破圈放大器，先锁当篇目标读者定深浅与竖屏排版） | [references/voice.md](references/voice.md) + [references/story-article.md](references/story-article.md)（重点过公众号五步适配） | 读 [references/quality-check.md](references/quality-check.md) + 跑 `python3 scripts/check_prose.py --mode story <稿件>` |
| **GitHub 公开笔记** | 给自己看的备忘，顺便给同行一起看（平实记账排障、记完即止、零软文） | [references/voice.md](references/voice.md) + [references/tech-note.md](references/tech-note.md) | 对照 `tech-note.md` 核对表 + 跑 `python3 scripts/check_prose.py --mode note <笔记>` |

> 若在个人博客仓库内发文，正文定稿后再配合该仓库自身的 `.agent/skills/blog/SKILL.md` 校验 Astro frontmatter、配图管线与构建。

---

## 第二步：材料门禁与严禁脑补红线（先于提纲和动笔）

无论写哪一端，**事实层绝对冻结，只允许调整讲法，绝不允许编造任何未发生过的事**。用户要求的字数不能跳过这道门禁。

1. **必须查一手记录核实时间线与数字**：
   - 动笔前亲自查阅对应工程仓库的 `git log`、具体 commit diff、离线评测产物（JSON、日志、同框对比图），以及实际执行研发任务的会话记录；本地仓库可能落后远端时先 `git fetch`。
   - **禁止拿以前写过的旧博客当事实源**，更禁止为了上下段过渡顺滑硬造一个没做过的中间实验步骤（例如实际上直接换了模型架构，绝不编造「先在旧小模型上改完 Loss 发现还是不行，于是换了新架构」）。
2. **长文材料计数，拒绝同义注水**：
   - 计划写 1200 字以上的非虚构长文前，先在内部列出至少 **5 件有来路的具体材料**（动作、硬数字、翻车现场、原话、关键转折 commit），且能串成一条真实推进的过程。
   - 把三条抽象观点翻来覆去换四套说法解释，手里仍然只有三条材料。材料不够时：能查代码和公开资料的先查证；缺个人体验与主观判断的一次最多问用户 **1–3 个**具体问题；用户明确要求不追问直接出稿且材料仍不足时，宁可坦诚缩短篇幅写实，也绝不用「比如有一次…」的假例子和空洞哲理填字数。
3. **分清哪些必须来自作者本人**：
   - 亲身经历、核心创意切入点、体感记忆（「我当时就愣住了」而非「我感到非常震撼」），一编就假。
   - 若上下文事实已齐全，唯独某处加上作者亲身反应会更好，不替作者硬编第一人称内心戏，可留极少量括号待补标记，例如 `（待补，第一次看到这个结果时的真实反应，不补可直接删掉这句）`——标记要少，且确保直接删掉后上下文照样顺畅。
   - **禁止编造学习经历或假细节**：仓库停更很久后因做产品某个功能回头补记备忘，就两句话实话直说，绝不编造「从第一阶段手敲代码一路走到第四阶段」；没有来源的「凌晨三点、冷咖啡、盯着屏幕看了三秒、拿计算器啪啪一按」全是假具体，越具体 AI 味越重。
4. **进行中 vs 已落地分清**：
   - 还在跑的训练或未上真机的实验按当前真实节点如实写，绝不用「跑下来发现……」伪装成已全部结项验收。

---

## 第三步：写作与质检交付

1. **带着具体说话位置写第一稿**：
   - 博客与公众号长文按 [references/story-article.md](references/story-article.md) 先选定 **5 种长文原型**之一（调查实验与亲自下场造物 / 产品体验 / 现象解读 / 工具分享 / 方法论分享），按自然聊天节奏一口气推进。
   - GitHub 技术笔记按 [references/tech-note.md](references/tech-note.md) 用完整真实踩坑疑问句做二级标题，平实记清「现象 → 底层账本 → 实测取舍」，静默脱敏，记完即止。
2. **跑脚本清零硬禁令 + 过质检表**：
   - 保存草稿后运行 `python3 scripts/check_prose.py --mode <story|note> <文件路径>`。
   - 脚本报出的「需要修改」项（翻案句、硬停词、职场黑话、套话开头收尾、模型路标，以及长文模式下的破折号/提示性冒号/双引号/小标题，或笔记模式下的脱敏自爆声明/前置问题目录）必须全部清零；「需要人工判断」项结合语境冷读处理。
   - 博客与公众号稿件随后按 [references/quality-check.md](references/quality-check.md) 逐层过完四层质检。
3. **干净交付，留本地等拍板**：
   - 默认只交改好的作品与必要的待确认点（如哪处留了待补标记、哪个推算数字需核实），不往正文里塞内部提纲或质检评分表。
   - **未经用户明确说「提交 / push / 发布」，一律留在本地工作区，绝不擅自推送上线。**

---

## Skill 维护约定（按新模型重写 + 同题盲评）

后续随前沿模型换代更新本 Skill 时，遵守两条工程纪律：
1. **大白话下指令，不设凑数指标**：直接对当前模型讲清要什么、禁什么修辞动作，不设「至少出现 N 个口语词」「至少断句 N 次」之类的机械数量下限，防止模型为了达标演成模仿秀。
2. **新旧同题匿名盲评**：大改规则后，取 2–3 道不同类型的真实素材，用旧版与新版各跑一篇产物，隐去版本标签做盲评对照，确认活人感与事实准确度胜出且无过拟合后再合入。

## 目录结构

- [references/voice.md](references/voice.md) — 共用语感内核、汉语自然词序、句长与连词量化修法、翻案腔 7 类外衣与黑话禁令表
- [references/story-article.md](references/story-article.md) — 博客 & 公众号长文指南（HKR 选题、5 种长文原型、版式标点铁律、升番与活人感技法箱、公众号五步竖屏适配）
- [references/quality-check.md](references/quality-check.md) — 博客 & 公众号初稿完成后的四层递进质检表（硬性规则 → 风格节奏 → 内容骨架 → 活人感冷读）
- [references/tech-note.md](references/tech-note.md) — GitHub 公开技术与学习笔记指南（自用备忘 + 同行共阅边界、完整疑问句标题、静默脱敏铁律）
- [scripts/check_prose.py](scripts/check_prose.py) — 零依赖中文 AI 腔与硬禁令扫描脚本（支持 `--mode story` 与 `--mode note`，兼容 `.md` / `.mdx`）
