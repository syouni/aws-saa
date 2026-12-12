# 学习实验室（Study Lab）

面向中文学习者的 AWS 认证练习站，使用原创题目，不收录真实考试原题。[打开学习实验室](https://syouni.github.io/aws-saa/)；为兼容旧链接，仓库和站点路径继续使用 `aws-saa`。

| 入口 | 用途 |
| --- | --- |
| [SAA 教程](saa.html) / [日常刷题](practice.html) | 分章学习、选范围练习、复习错题和看逐项解析 |
| [SAA 考纲覆盖](saa-coverage.html) / [SAA 固定模考](mock.html) | 按官方任务查代表题；按卷限时练习 |
| [DVA 教程](track.html?course=dva) / [DVA 刷题](track-practice.html?course=dva) | 同一路由的 `course` 可换成 `sap` 或 `dop`；旧版 `view=practice` 链接继续可用 |
| [DVA 考纲](track-coverage.html?course=dva) / [SAP 考纲](track-coverage.html?course=sap) / [DOP 考纲](track-coverage.html?course=dop) | 分别按 12 / 21 / 19 项官方任务打开已复核的代表题，不表示旧题已全部校订 |
| [Tailwind 样式](tailwind.html) | 查看站点使用的工具类与示例 |

GitHub Pages 发布静态前端，不需要应用服务器。教程用 Vue 3 / Arco Design Vue；刷题主要由 `practice.js`、`practice-sampler.js` 和 `qa-explanation.js` 处理，`qa-glossary.js` 展开术语。Supabase 提供公开已发布题库、登录和仅账号本人可读写的进度。SAA 数据保存在 `saa_catalog_questions` / `saa_catalog_options`；其余考试在 `study_cert_questions`。各路线有少量本地备用题，不用它来代表完整线上题库。

[整站设计约定](DESIGN.md)说明导航、章节阅读、答题布局与深浅主题。新版跨页导航的离线回归入口为 tests/study-site-ui.py。

### 公开题库巡检

[Public catalog health](https://github.com/syouni/aws-saa/actions/workflows/catalog-health.yml) 每天约 06:23（日本时间）运行，也可手动运行。沿用前端的公开配置，四科各读一条已发布题目的编号；不读取题干、答案或个人记录，不写库。若数据为空、访问失败或项目暂停，任务会失败，可在 Actions 查看是哪一科未通过。本地验证：`node --test tests/catalog-health.test.cjs`；实际巡检：`node scripts/catalog-health.cjs`。

巡检产生少量数据库读取，可降低免费项目因低活跃被暂停的风险，不保证永不停机。公开仓库如果连续 60 天没有仓库活动，GitHub 可能停掉计划任务，可在 Actions 重新启用；遇到 Supabase 暂停仍需在其控制台恢复。

## 四门考试通用出题标准

1. **先定义要考的决策。** 从当前版本的 AWS 官方考纲选一项任务，再写用户、现状、限制和优先级。用权限边界、恢复时间目标、可接受数据丢失量、吞吐量或成本等约束解释为什么方案胜出。短题也要有具体选择，不靠背服务名字。涉及故障时，说清故障域、是否还能写、如何切换及怎样验证恢复；不要把健康检查、备份成功或切 DNS 当成业务已恢复。
2. **让错误项也像真实方案。** 单选四项、多选五项选两项；题干明确选几项。干扰项应是同类、可实施但违反某个已说明限制的做法。具体哪个条件排除了它？如果两个方案都可行，就补约束或改题。检查正确项是否反复最长、总在同一位置，避免无关服务、绝对化措辞和靠格式泄露答案。
3. **逐项解释并核实技术细节。** 不论答对答错，解释每项为何满足或不满足题设，并附相关 AWS 官方资料。逐项理由顺序必须与选项一致。核对易混淆的适用范围、区域、权限两端、服务限制与新旧名称。新缩写补英文全称和中文释义，例如 `RPO — Recovery Point Objective（恢复点目标）`；同名术语按上下文匹配，不凭词形猜释义。
4. **覆盖要有证据。** 对照[考纲修订记录](https://docs.aws.amazon.com/aws-certification/latest/solutions-architect-associate-03/saa-03-revisions.html)，核对四个领域（30% / 26% / 24% / 20%）下的 14 项任务及各自子技能。`saa-coverage.js` 的任务条目要指向仍已发布、确实在检验该技能的题；只在干扰项里出现服务名不算覆盖。优先补薄弱点，不通过重复类似问法堆题。公开考纲覆盖不等于覆盖实考的所有出题变体；本站正确率不能直接换算为实考成绩。

### 以各门考试自己的考纲为准

| 考试 | 官方考试指南 | 出题时优先区分 |
| --- | --- | --- |
| SAA-C03 | [架构师助理级](https://docs.aws.amazon.com/aws-certification/latest/solutions-architect-associate-03.html) | 在安全、韧性、性能和成本之间做清楚的服务选型 |
| DVA-C03 | [开发人员助理级](https://docs.aws.amazon.com/aws-certification/latest/developer-associate-03.html) | 开发、权限、集成测试、发布和排错；验证 AI 辅助开发产物，不考产品名背诵 |
| SAP-C03 | [架构师专业级](https://docs.aws.amazon.com/aws-certification/latest/solutions-architect-professional-03.html) | 多账户、多区域、混合环境、组织治理，以及迁移、成本、韧性之间的取舍 |
| DOP-C02 | [DevOps 工程师专业级](https://docs.aws.amazon.com/aws-certification/latest/devops-engineer-professional-02.html) | 在持续交付、基础设施即代码、监控、故障和安全处理中设计可验证的自动化 |

更新版本时先记录生效日期和领域比例，再逐项核对任务、标记不再适用的旧题。把真实验证过的代表题和待审旧题分开汇报；使用独立场景，不通过同一题干改问法或拼接无关选项凑数。每批检查题干重复、选项集合重复、答案位置分布和多选唯一组合。

### SAA 大白话解析

SAA 日常练习、历史复盘和固定模考交卷后，默认显示「零基础解析」：先认清题目要解决什么，再解释相关服务是干嘛的、实际怎么用，然后按该题限制推到答案、解释易错项。逐项专业理由、缩写和 AWS 官方文档保留在后面的折叠区。每句话只说一件事；多选要解释每个正确办法。不重复堆缩写，也不要为做比喻省略题设中的关键限制。

SAA 从零解析的资料在 `scripts/editorial/saa-beginner*.txt`。概念先写职责、动作顺序和边界，再按题号关联；对难题可在 walkthroughs 源稿补一段按先后顺序的推演。更新活动题后运行 `node scripts/prepare-saa-beginner.cjs 活动题库.json --write`，更新对应的入口脚本版本；去掉 `--write` 可验证成品。只有与正式问题指纹一致时才显示新版，旧快照仍用之前的解析。

文章只补讲解，不改题目、正确答案或作答数据。编辑稿每道包含 `id`、零基 `correct`、`scene`、`why`、`trap`。用当前公开 SAA 题库导出（字段中含 `id`、`prompt`、`choices`、`correct`）校验：

```sh
node scripts/prepare-saa-plain.cjs current-saa.json saa-plain-explanations.json new-plain.json > /tmp/saa-plain-next.json
```

核对内容和浏览器中的折叠，再用新文件替换 `saa-plain-explanations.json`。旧题快照与新题题干、选项、答案不同则不套用新白话；没有校订稿时仍显示专业解析。

#### 四科中文校订层

只修中文表达、不改变题意的改动可作为展示层维护。先导出公开活动题（保留原题干、选项顺序与答案），再用 `node scripts/prepare-saa-zh.cjs 活动题库.json 现有说明.json 校订稿.jsonl [...] > 下个版本.json` 生成新版。DVA、SAP、DOP 用同一脚本并在参数列表开头加 `--track=dva`、`--track=sap` 或 `--track=dop`，防止改稿串科。源稿每行包含 `id, scene, why, trap`，可加校订后的 `prompt` 或完整 `choices`；有不确定技术问题的行用 `issue` 标记，当批不发布。原题精确指纹匹配才会在日常刷题、历史和模考使用校订文案，其他版本保持原样。展示文案不写入题库、改判分或替换旧试卷快照。涉及题意、正确答案或判分的修改继续按新题 ID 流程处理。

## 日常练习与固定模考

- 四门日常练习每轮通常 20 题、不重复；范围不足按实际题数。按历史作答、错误比例及连错情况加权，但不排除已经掌握的题。未完成的一轮留在浏览器，完成的练习轮次登录后随账号同步；游客只本地保存，不自动把游客答题归到新账号。教材已读可以自行导入，不覆盖已有云端状态。
- SAA 的短场景用于入门；进阶场景与按任务练习可用于复盘。公开题库可以加题，不能因此改变固定模考：`mock-paper-plan.json` v1 记录 10 套卷的题目和顺序，每套 65 题、130 分钟，四域题数为 20 / 17 / 15 / 13。建卷时用原 473 道进阶题，前六套无重复，任意两套最多重复 8 题。计时中不显示解析；交卷后显示，成绩留在当前浏览器，仍可复盘旧随机模考。
- 不为了题数重建或重排现有卷。新练习不自动加入 v1。确需发布新版时，用新的卷版本及题池，保留旧卷、旧成绩和已开始的卷快照。

- 日常练习使用一个主按钮：先提交并看解析，再进入下一题或本轮结果。未提交的选项和未完成的轮次只保留在当前浏览器，不能当成绩同步。专题链接首次进来按该题组的全部范围练；改了题型或范围，刷新仍应保留修改。回归时检查从章节进入、切题组、续答、回顾并返回练习。模考独立计时，交卷前不显示解析；交卷后先看错题、未答或未选满题，也可切回全卷。

## 本地运行与验证

用 Node.js 20+ 和 Python 3，在仓库根目录运行：

```sh
node --test tests/*.test.cjs
python3 -m http.server 8080 --bind 127.0.0.1
```

打开 `http://127.0.0.1:8080/`。不要用 `file://` 打开动态刷题页。默认配置读取线上公开题库；本地开发不要用生产账号测试写操作，需测试登录、同步或迁移时换隔离 Supabase 项目和测试账号。

改共享练习脚本或页面的答题控件后，建议再跑一次四路线浏览器冒烟测试。它拦截外部请求并使用仓库自带的备用题，不访问线上账户或写入进度。需要 Node、Python 3.10+ 和 Playwright：

```bash
python -m pip install playwright
python -m playwright install chromium
python tests/practice-ui-smoke.py
```

已有 Chromium 可通过 `BROWSER_EXECUTABLE` 指定。四门都走完 20 题、交卷和历史回看，单元测试仍用上面的 Node 命令。

修改 Tailwind 源样式时才需要构建；保留 `tw:` 前缀和无 Preflight 的配置，不全局重置 Arco：

```sh
npm install --no-save --no-package-lock tailwindcss@4.1.18 @tailwindcss/cli@4.1.18
npx @tailwindcss/cli@4.1.18 -i ./tailwind-source.css -o ./tailwind.compiled.css --minify
```

固定卷验证可用目标环境导出的公开题库 JSON（每行包含 `id`、`domain`、`category`、`is_published`）：

```sh
node -e 'const p=require("./mock-paper-plan.json"); const c=require(process.argv[1]); console.log(require("./scripts/generate-mock-paper-plan.cjs").verify(p,c))' /tmp/saa-catalog.json
```

`scripts/generate-mock-paper-plan.cjs` 校验 473 道原始建卷池及重叠约束；它不是每次改题都要运行的发布生成任务。若后来再新增练习，应先确认脚本的输入仍只认 v1 建卷池。

## 更新 DVA / SAP / DOP 题库

1. 从目标环境导出对应考试当前公开活动题，包含 `id,domain,prompt,choices,correct,explanation,exam_style_reviewed,option_reasons,review_source`。不导出用户数据。确认准备修改的是正确版本，保存留作比较。
2. 新批次以 JSON 列表准备，至少含 `id`、`domain`、`prompt`、`choices`、从 0 起算的 `correct`、`explanation`、`option_reasons`、`review_source`；换题时附 `replaces`。把每一项的考纲任务和专业复核证据留在校订记录中。改动后把实际复核过且发布中的代表题 ID 更新到 `qa-coverage-<course>.json`；不确定的考点留空，不猜。
3. 生成需要审核的增量 SQL、归档和预期活动目录：

   ```sh
   node scripts/prepare-track-editorial.cjs dva before.json edits.json qa-archive-dva.json /tmp/dva-wave
   node scripts/validate-track-coverage.cjs dva /tmp/dva-wave-active.json
   ```

   脚本会拒绝复用已出现的 ID、选项集合和题干，保留原题与历史引用。用预期活动目录逐行和发布结果比对，校验覆盖映射只指向已复核活动题。版本变更时同步更新 `track-coverage.js`（考纲）和 `practice.js`（归档）的资源版本，以及各 HTML/加载器的引用。三门联合批次按 `supabase-study-track-editorial-wave1.sql`、`supabase-study-track-editorial-wave2.sql`、`supabase-study-track-editorial-wave3.sql`、`supabase-study-track-editorial-wave4.sql` 的顺序执行；接下来三门分别使用 `supabase-dva-editorial-wave5-8.sql`、`supabase-sap-editorial-wave5-8.sql` 与 `supabase-dop-editorial-wave5-8.sql`。再按各考试发布记录接续 `supabase-dva-editorial-wave8-11.sql`、`supabase-sap-editorial-wave8-12.sql` 和 `supabase-dop-editorial-wave9-15.sql`。终批为 `supabase-dva-editorial-wave12-16.sql`、`supabase-sap-editorial-wave13-16.sql`、`supabase-dop-editorial-wave16-17.sql`。

### 大白话解释

保留专业总解、各选项原因和缩写。三门非 SAA 的通俗说明分别维护在 `dva-plain-explanations.json`、`sap-plain-explanations.json`、`dop-plain-explanations.json`。先对当前正式公开题库输出 JSON，再用 `node scripts/prepare-track-plain.cjs dva 活动题库.json 现有解释.json 审稿.json` 生成下一版；读取源稿 `id, correct, scene, why, trap`，校验零基答案索引和每段长度。新建时「现有解释」参数用 `-`。只有题干、选项顺序及答案与解释版本完全一致才显示；已有归档原题仍可读对应解释。检查手机、日常刷题与历史回顾，答前不要露答案。分别核对当前活动题的说明覆盖量，不把归档条数计作活动覆盖。当前 SAA 513 题和其余三门各 500 题均有通俗解释。

具体例子源稿在 `scripts/editorial/{dva,sap,dop}-examples.txt`：用题号指定要讲的题，只解释决定对错的服务，写清输入、每一步由谁负责、实际结果及容易混淆的边界。用当前公开的三份 `<track>-catalog.json` 运行 `node scripts/prepare-track-examples.cjs 导出目录 --write`；去掉写入参数可以复核生成结果。成品只在「用大白话解释」内补例子，不改原解析、选项或计分。正文不依赖例子，未补示例的题仍有原解析。

## 数据迁移、上线及回滚

- **同考点的展示修订不改原题记录。** 题干、选项顺序和正确索引完全匹配才套用文案。涉及逐项理由或来源的联动修订也验证原专业总解、逐项理由和来源的版本（`reviewRevision`）。任何一处不匹配即读原题，不用新文案套旧快照。
- **先校对再改库。** 已使用的题目 ID、选项顺序与已有作答记录属于历史契约。改题干、选项或题意时分配新 ID，旧题只下架不删除，按考试保留 `qa-archive-*.json`，供历史回看、续答及复核。纯补解析可保持 ID，但理由与答案顺序不得错位。若发现旧键错误，单独记录受影响题与修正方式，不迁移或重算用户旧成绩。变更前先检查题目是否进入固定卷，本地备用题是否仍能在活动题库找到。
- **按依赖增量执行 SQL。** 空库先建 `supabase-schema.sql` / `supabase-study-tracks.sql`，再依次应用 SAA 的 `supabase-catalog.sql`、`supabase-catalog-extra.sql`、`supabase-catalog-expansion.sql` 和 `supabase-saa-archive-duplicates.sql`；其余考试先应用 `supabase-study-tracks-seed.sql`、`supabase-study-tracks-plus.sql`。以生产发布记录和获批准的完整题库导出补齐基线：这两份种子不是其余三门完整 500 题的离线快照。确认四门初始各 500 题，才依历史顺序应用 `supabase-study-question-quality.sql`、`supabase-saa-editorial-wave3.sql`、`supabase-saa-editorial-complete.sql`、`supabase-saa-short-scenarios.sql`、`supabase-saa-blueprint-extra.sql`。同步功能还依赖 `supabase-study-practice-rounds.sql` 和 `supabase-study-reading-progress.sql`；章号变更同时检查已读表允许名单。生产只跑尚未应用且基线匹配的迁移，不整套重跑。每批在事务中断言活动题数、唯一 ID、选项序号、正确键、逐项理由和覆盖映射；异常即停止。
- **安全边界。** `practice-config.js` 只能有 Supabase URL 和公开客户端 key，不可放数据库密码、`service_role`、管理令牌或 SMTP 密钥。不用浏览器过滤代替数据库 RLS。未登录只能读发布题；练习历史和已读仅本人有对应权限，交叉验证两个测试用户和游客。开启邮件注册时在 Supabase 配验证邮件、自有 SMTP 与精确回跳 URL，并保留邮件确认；线上回跳至 `https://syouni.github.io/aws-saa/practice.html`。公开题库数据包含答案，本站不是防作弊的考试平台。
- **发布时检查缓存和真机路径。** Pages 从 `main` 部署静态仓库；本地验证后，确保 SQL 与前端可兼容过渡。改共享 JS/CSS/JSON 时同步更新所有引用它的版本参数，包括 `track-practice.js` 动态加载和模考、覆盖页入口。等 Pages 显示成功后检查普通 URL 的 HTML 和实际资产版本，确认手机/桌面能登录、切题、选完看解析、查看术语和复盘；核对线上题数、全卷 65 题成功加载且只在提交后呈现答案。
- **回滚不要清用户数据。** 静态问题用反向提交恢复已验证资产并复查线上缓存。数据库问题用审查后的补偿迁移恢复发布状态或修正文案，不删除题目、作答、已读或账号。回滚前核对固定卷、覆盖映射和归档快照都与将要发布的目录兼容；发布后重跑关键路径验证。
