-- 用途：初始化管理员账号与各部门示例数据，让首页一打开就有内容。
-- 执行方式：mysql -u root -p opc_club < seed.sql

-- 管理员 admin / 密码 admin123
-- 下方哈希由 werkzeug 生成：
--   python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('admin123'))"
-- 若想换密码，运行上面命令生成新哈希后替换下面这一长串字符串即可。
INSERT INTO admin_users (username, password_hash) VALUES
('admin', 'scrypt:32768:8:1$OW8QDApMTuhNp5AW$bc0f872e4a9a13fb2a461b787f2b869ac3d33f4ae3f4fb80a9a3a16a4f74a47d5ec47dab8fbe20deeda1ca438fb882cff4eed9b3c4077a100d57d5336e569a25');

-- 技术部 / skills 示例数据（3 条）
INSERT INTO skills (skill_name, category, note, learned_at) VALUES
('Flask 路由与模板', '后端', '用 @app.route 写页面，Jinja2 负责渲染', '2026-11-10'),
('Bootstrap 5 栅格系统', '前端', '用 container / row / col 做移动端自适应', '2026-11-15'),
('PyMySQL 参数化查询', '数据库', '所有 SQL 用 %s 占位，防止注入', '2026-11-20');

-- 秘书部 / weekly_logs 示例数据（3 条）
INSERT INTO weekly_logs (week_number, goal, practice_record, well_done, fuck_up, next_time) VALUES
(1, '把 Flask 基础语法过一遍', '完成了 app.py 的前几个路由', '路由写法掌握了', '在模板里塞了太多逻辑', '把逻辑尽量放回视图函数'),
(2, '建好 MySQL 表结构', '写了 schema.sql 和 seed.sql', '字段设计比上次清晰', 'ENUM 中文值一开始报错', '建表前先确认字符集 utf8mb4'),
(3, '实现后台增删改查', '完成了三张表的 CRUD', '参数化查询已经熟练', '忘记 commit 导致数据没保存', '写操作后立刻 commit');

-- 外交部 / outreach_logs 示例数据（3 条）
INSERT INTO outreach_logs (target_person, purpose, result, review, contacted_at) VALUES
('学长 A', '请教 Flask 部署经验', '成功', '对方给了 PythonAnywhere 的配置建议，很有用', '2026-11-18'),
('同班同学 B', '邀请一起做项目', '无回复', '可能太唐突，下次先聊熟一点再提', '2026-11-21'),
('社团学长 C', '询问社团运营方式', '被拒', '对方最近忙，但给了几份资料链接', '2026-11-25');

-- 站点配置：训练营周数 + 关于页 / 实践页正文（后台「配置管理」可修改）
-- 正文允许 HTML，前台用 | safe 渲染，请勿粘贴不可信来源的内容。
INSERT INTO site_configs (config_key, config_value) VALUES
('training_week', '1'),
('about_content', '<h4 class="amber h5">自我介绍</h4><p>人工智能专业大二大专学生，正在学习 Python 全栈。这个网站本身就是我的练习项目。</p><h4 class="amber h5 mt-4">羡慕清单</h4><ul><li>能持续输出的人</li><li>把想法快速做成产品的人</li><li>一直认真生活的人</li></ul><h4 class="amber h5 mt-4">底线声明</h4><p>不抄袭，不消耗自己，不轻易承诺。</p>'),
('practice_content', '<h5 class="amber">项目一：OPC 社团官网（本站）</h5><p class="mb-1">状态：进行中 · 阶段：初代版本已完成数据联调与后台配置</p><p class="text-muted small">技术栈：Flask + MySQL + Bootstrap 5，部署目标 Render / PythonAnywhere</p><h5 class="amber mt-4">项目二：待规划</h5><p class="text-muted">状态：构思中 · 下一步：确定方向后录入</p><h5 class="amber mt-4">项目三：待规划</h5><p class="text-muted">状态：构思中 · 下一步：确定方向后录入</p>');
