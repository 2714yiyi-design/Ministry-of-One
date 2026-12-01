-- 用途：多用户版全新安装的初始数据（用户 + 各部门示例 + 采购示例）。
-- 执行方式：mysql -u root -p opc_club < seed.sql
-- 老数据库不要执行本文件，请用 migration.sql 升级。

-- 用户 admin / 密码 admin123（下方哈希由 werkzeug 生成）
-- 生成命令：python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('admin123'))"
INSERT INTO users (id, username, password_hash) VALUES
(1, 'admin', 'scrypt:32768:8:1$OW8QDApMTuhNp5AW$bc0f872e4a9a13fb2a461b787f2b869ac3d33f4ae3f4fb80a9a3a16a4f74a47d5ec47dab8fbe20deeda1ca438fb882cff4eed9b3c4077a100d57d5336e569a25');

-- 技术部 / skills 示例（user_id = 1）
INSERT INTO skills (user_id, skill_name, category, note, learned_at) VALUES
(1, 'Flask 路由与模板', '后端', '用 @app.route 写页面，Jinja2 负责渲染', '2026-11-10'),
(1, 'Bootstrap 5 栅格系统', '前端', '用 container / row / col 做移动端自适应', '2026-11-15'),
(1, 'PyMySQL 参数化查询', '数据库', '所有 SQL 用 %s 占位，防止注入', '2026-11-20');

-- 秘书部 / weekly_logs 示例（user_id = 1）
INSERT INTO weekly_logs (user_id, week_number, goal, practice_record, well_done, fuck_up, next_time) VALUES
(1, 1, '把 Flask 基础语法过一遍', '完成了 app.py 的前几个路由', '路由写法掌握了', '在模板里塞了太多逻辑', '把逻辑尽量放回视图函数'),
(1, 2, '建好 MySQL 表结构', '写了 schema.sql 和 migration.sql', '字段设计比上次清晰', 'ENUM 中文值一开始报错', '建表前先确认字符集 utf8mb4'),
(1, 3, '实现后台增删改查', '完成了三张表的 CRUD', '参数化查询已经熟练', '忘记 commit 导致数据没保存', '写操作后立刻 commit');

-- 外交部 / outreach_logs 示例（user_id = 1）
INSERT INTO outreach_logs (user_id, target_person, purpose, result, review, contacted_at) VALUES
(1, '学长 A', '请教 Flask 部署经验', '成功', '对方给了 PythonAnywhere 的配置建议，很有用', '2026-11-18'),
(1, '同班同学 B', '邀请一起做项目', '无回复', '可能太唐突，下次先聊熟一点再提', '2026-11-21'),
(1, '社团学长 C', '询问社团运营方式', '被拒', '对方最近忙，但给了几份资料链接', '2026-11-25');

-- 站点配置（user_id = 1），后台「配置管理」可改
INSERT INTO site_configs (user_id, config_key, config_value) VALUES
(1, 'training_week', '1'),
(1, 'about_content', '<h4 class="amber h5">自我介绍</h4><p>人工智能专业大二大专学生，正在学习 Python 全栈。这个网站本身就是我的练习项目。</p><h4 class="amber h5 mt-4">羡慕清单</h4><ul><li>能持续输出的人</li><li>把想法快速做成产品的人</li></ul><h4 class="amber h5 mt-4">底线声明</h4><p>不抄袭，不消耗自己，不轻易承诺。</p>'),
(1, 'practice_content', '<h5 class="amber">项目一：OPC 社团官网（本站）</h5><p class="mb-1">状态：进行中 · 已升级为多用户沙盘系统</p><h5 class="amber mt-4">项目二：采购业务流</h5><p class="text-muted">状态：进行中 · 三家比价 + 最低价审批扣费</p>');

-- 资金账户：初始 1000 元
INSERT INTO finance_accounts (user_id, balance) VALUES (1, 1000.00);

-- 一条待审批采购单：三家报价，最低价 3299.00 将作为审批扣费金额
INSERT INTO purchase_orders (id, user_id, item_name, status, total_amount) VALUES
(1, 1, '办公笔记本', '待审批', 3299.00);
INSERT INTO purchase_quotes (order_id, supplier_name, price) VALUES
(1, '供应商 A', 3599.00),
(1, '供应商 B', 3299.00),
(1, '供应商 C', 3399.00);
