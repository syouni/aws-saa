# 学习实验室（Study Lab）

同一学习站下按主题、路线组织内容，AWS 认证是第一个专区。为兼容旧链接，GitHub 仓库路径和 Pages 网址保留 `aws-saa`。

- SAA-C03：`saa.html` 独立教程（旧首页章节锚点自动跳转），`practice.html` 题库；旧链接和旧进度继续使用。
- DVA-C03 / SAP-C03 / DOP-C02：`track.html?course=dva`（替换 `dva` 为 `sap` 或 `dop`），刷题使用独立地址 `track-practice.html?course=dva`（支持 `set` 指定考试领域、`from` 返回来源章节）。旧版 `track.html?course=dva&view=practice` 会保留参数并跳转至题库。各路线由 `track-*.json` 定义模块、文章和原创备用题库。教程用 Vue 3 和 Arco Design Vue。
- 新路线题库从 Supabase 公开只读表 `study_cert_questions` 读取，连接失败时回退同一版本的本地题。登录沿用本项目原来的 Supabase Auth；`study_cert_attempts` 只允许各账号读写自己的练习记录，SAA 继续单独使用 `saa_attempts`。
- 自行部署可先应用原有 SAA SQL，再应用 `supabase-study-tracks.sql` 和 `supabase-study-tracks-seed.sql`。内容新增时只追加稳定题目 ID，勿重排已有选项。不在仓库或静态前端写入数据库密码、管理令牌和服务端密钥。

所有题目仅供学习练习，非正式考试原题。

## 题目校订与逐项解析

- 在刷题页点「只练校订场景题」，或在「题型组」选择「校订场景题」。原创改写参考官方样题的取舍方式，并非真实考试题，本站正确率不能换算为实考成绩。
- 提交后，不论对错先展示解析，再继续下一题。已校订题每项有独立理由；尚未校订的旧题保留总体讲解及选项对错。题干、选项和解析中的已收录缩写在同处展开中英文。
- `supabase-study-question-quality.sql` 是建立在四门均已完整入库（各 500 题）的题库上的批量校订。新题有新 ID，被替换的原题只下架、不改文本或答案，`qa-archive-*.json` 供旧轮次续答和复盘。另补了 SAA 基础题的逐项解析，基础题不算作校订场景题。
- 本批仅更新 SAA：等量改写 100 道场景题、保留另 60 道旧题的选项和答案并补逐项理由；现在有 140 道校订场景题、220 道完整逐项解析。依序应用 `supabase-saa-editorial-wave3.sql`；仍为 500 道活动题。
- SAA 全库校订：`supabase-saa-editorial-complete.sql` 等量改写最后 280 道旧扩展题，遵循既有序号和历史归档规则。现在 SAA 500 道题均有逐项理由，其中 420 道为校订场景题。其他三门题库不变。
- SAA 基础及章节练习的 27 道也改成短场景，500 道现在都是场景练习，仍可用难度分组。应用 `supabase-saa-short-scenarios.sql` 更新短场景和已复核的判分/措辞，原作答与限时卷资格不变。
- `supabase-saa-blueprint-extra.sql` 为公开考纲较薄的细目新增 13 道进阶练习，SAA 现有 513 道，均有逐项解析。10 套固定卷沿用原 473 道建卷池，新增练习不会改变已经固定的试卷。
- `saa-coverage.html` 按官方考纲的 14 项任务列出代表题，可跳到对应的小范围练习。它不承诺覆盖真实考试的所有出题变体。
- `mock.html` 提供 10 套可重做的固定卷，每套 65 题、130 分钟，保留旧随机模考记录。基于 473 道进阶场景；前六套互不重复，任意两套最多重复 8 道。交卷后才显示解析，成绩在当前浏览器。

## Tailwind 样式学习

`tailwind.html` 提供本站类名的对照练习。`tailwind-source.css` 通过 Tailwind CSS 4.1.18 编译为已提交的 `tailwind.compiled.css`；仅生成带 `tw:` 前缀的工具类，不引入 Preflight，不替换 Arco 的组件样式。

## 独立教程与离线练习

首页是一份课程目录。SAA-C03、DVA-C03、SAP-C03、DOP-C02 各自使用独立课程入口。游客的已读标记保存在当前设备；登录后按账号保存，可以手动导入本机已读记录。`supabase-study-tracks-plus.sql` 只追加新题，必须在首次题库 seed 后运行。实验默认可在本机或纸上完成；不需要在生产 AWS 账户执行。

### 日常练习

四门考试均默认每轮抽 20 道不重复的题，题型或错题范围不足 20 道时按实际题数计分。抽题参考各题的作答次数、历史错题比例和最近连错，同时保留抽到其他题的机会。答完即可回看每轮的正确率与错题；未完成的轮次留在当前浏览器，已完成成绩登录后随账号同步。老版逐题作答没有轮次，不会被拼成虚假的历史轮次；原记录继续用于总进度和抽题。

自行部署时，先执行 `supabase-study-practice-rounds.sql`。数据库仅保存各账号自己的已完成轮次；游客只在本机保存。

`mock.html` 是 SAA 专用 65 题、130 分钟限时练习，从已发布的场景题抽题。模拟记录单独存在本机，不改变日常刷题进度；已开始的模拟仍按本机保存的原卷续答。分数只表示这套题的原始正确率。

SAA 公开题库为 500 题。精简时只把重复题 `saa-v1-053`、`saa-v1-054`、`saa-v1-055` 标记为未发布，不删除题目、选项或用户作答。下架题不计入现有范围的完成率，但已同步或在本机保存的记录继续保留。

### Shared accounts and email registration

The four practice pages share Supabase Auth and keep each user's attempts separate.
The homepage links to `practice.html?account=register#account-panel`; signing up
does not merge anonymous local practice into the new account.

To enable self-serve email registration on the hosted project:

1. In **Authentication → URL Configuration**, set **Site URL** to
   `https://syouni.github.io/aws-saa/` and add the exact allowed redirect
   `https://syouni.github.io/aws-saa/practice.html`. Don't remove other legitimate redirects.
2. Set up [custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp) with a
   dedicated sender. The default mail service only sends to project team members.
   Keep SMTP credentials in Supabase, never in this repository.
3. In **Authentication → Sign In / Providers**, enable new signups and the Email
   provider; **keep Confirm email enabled**.
4. Test with a non-team mailbox you control: register, receive and open the link,
   see the signed-in practice page, then sign out and sign in again. Check that
   the new account does not see the previous user's attempts.

Existing accounts use the same session storage key and database policies as before.

### Tutorial reading progress

Apply `supabase-study-reading-progress.sql` to add account-private reading
state for the 34 individually markable tutorial chapters. Guests still use
local storage. After signing in, learners can choose to import this browser's
existing marks without overriding cloud records. Keep the database chapter
allowlist in sync when adding future chapters.

Apply `supabase-saa-archive-duplicates.sql` after the SAA catalog seed files to
publish exactly 500 questions without deleting or renumbering any old item.
