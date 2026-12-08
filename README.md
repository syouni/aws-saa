# AWS SAA 中文学习与练习

GitHub Pages 首页是教程和缩写表，`practice.html` 是独立题库。题目与选项从 Supabase 只读加载；连接失败时回退至原有 20 道基础题。游客进度只存本机，登录记录按账号同步。

## 启用同步（项目管理员）

1. 在自己的 Supabase Free 项目中，通过 SQL Editor 运行 `supabase-schema.sql`。该表允许登录账号读取和追加自己的答题记录；未登录请求被拒绝。
2. 在 Authentication → Users 为个人使用建立账号，并确认该账号已启用。此页面不提供公开注册。使用单独的密码，不要复用原站密码。
3. 在 `practice-config.js` 填进 Project URL 和 `sb_publishable_…` 公钥。不要把数据库密码、访问令牌、服务端密钥或 `service_role` 放入仓库。
4. GitHub Pages 发布完成后，在两台个人设备用同一账号登录 `practice.html`，验证同步。游客和原刷题站的记录不会自动迁入。

## 维护题库

`supabase-catalog.sql` 建立 `saa_catalog_questions`（题干、分类、解析）和 `saa_catalog_options`（选项、顺序、正误）。它们是公开教材，只开放读取；`saa_attempts` 是独立的私人答题记录，原有权限不变。增加题目时追加新的稳定 ID；不要重排或重用已有 ID 及选项位置。题库的答案随内容下发，仅用于练习，不是防作弊考试系统。
