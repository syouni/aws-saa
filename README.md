# AWS SAA 中文学习与练习

GitHub Pages 首页是课程、缩写表和自测；`practice.html` 有 20 道原创练习题。未配置 Supabase 时可以用游客模式，进度只存当前设备。

## 启用同步（项目管理员）

1. 在自己的 Supabase Free 项目中，通过 SQL Editor 运行 `supabase-schema.sql`。该表允许登录账号读取和追加自己的答题记录；未登录请求被拒绝。
2. 在 Authentication → Users 为个人使用建立账号，并确认该账号已启用。此页面不提供公开注册。使用单独的密码，不要复用原站密码。
3. 在 `practice-config.js` 填进 Project URL 和 `sb_publishable_…` 公钥。不要把数据库密码、访问令牌、服务端密钥或 `service_role` 放入仓库。
4. GitHub Pages 发布完成后，在两台个人设备用同一账号登录 `practice.html`，验证同步。游客和原刷题站的记录不会自动迁入。
