# OPC 企业级实战沙盘（多用户版）

从“一个人的社团”升级为多用户沙盘系统：每位用户拥有独立的数据空间，第一个业务流是采购部（资金看板 → 三家比价 → 审批扣费）。架构上特意把业务规则抽离成独立服务层，方便后续接入机器学习模型做预算预测。

## 技术栈

- Python 3 + Flask + Jinja2
- MySQL + PyMySQL，**全部原生 SQL**、参数化查询，不用 ORM
- Bootstrap 5 CDN，无前端框架
- `werkzeug.security` 负责密码哈希
- 部署：Render（gunicorn）或 PythonAnywhere（WSGI）

## 核心设计

### 1. 多用户数据隔离

- 登录 / 注册基于 `users` 表，Flask session 保存 `user_id` 与 `username`。
- `skills`、`weekly_logs`、`outreach_logs`、`site_configs` 都带 `user_id` 外键；`site_configs` 主键是 `(user_id, config_key)`，一人一套配置。
- 所有列表、详情、增删改查、统计 SQL 都带 `WHERE user_id = %s`，并用 `login_required` 保护路由。

### 2. 采购业务流（首个业务模块）

- `finance_accounts`：一个用户一个账户，初始余额 **1000 元**。
- `purchase_orders`：采购单，状态 `待审批 / 已通过 / 已驳回`。
- `purchase_quotes`：每个采购单挂多条供应商报价。
- 业务规则：**采购金额 = 最低供应商报价**；审批通过时从余额扣除对应金额。
- 注册时自动开通资金账户；老用户登录时若缺账户会自动补建。

### 3. 业务服务层（为 AI 预留）

`finance_service.py` 集中了规则函数，路由只负责取参数和渲染：

| 函数 | 职责 |
| --- | --- |
| `to_money(value)` | 表单金额 → `Decimal`，校验格式与正数 |
| `ensure_account(user_id)` | 确保资金账户存在（默认 1000） |
| `compute_lowest_price(quotes)` | **计算最低价**，未来可在这里接 ML 预测模型 |
| `parse_quotes(rows)` | 规范化三家报价输入 |
| `create_purchase_order(...)` | 事务内创建订单与报价 |
| `get_dashboard(user_id)` | 汇总余额、订单数、累计支出 |
| `approve_purchase_order(user_id, order_id)` | **事务内校验归属/状态/余额并扣费** |

审批用 `SELECT ... FOR UPDATE` 锁行，余额不足或重复审批都会回滚并提示。未来接入模型时，只需替换 `compute_lowest_price` 的实现或在其旁边加预测逻辑，路由层不用改。

## 路由一览

| 路由 | 说明 |
| --- | --- |
| `/` | 重定向：已登录 → `/finance`，未登录 → `/login` |
| `/finance` | 资金看板（余额、统计、采购单列表） |
| `/finance/new` | 新建采购申请（三个供应商比价） |
| `/finance/approve/<id>` | POST 审批并按最低价扣费 |
| `/club` | 原社长办公室（部门卡片 + 经历时间线），按用户隔离 |
| `/about` `/practice` | 正文读当前用户配置，未登录显示占位提示 |
| `/skills` `/weekly` `/outreach` | 旧社团数据列表，按用户隔离 |
| `/register` `/login` `/logout` | 注册 / 登录 / 登出 |
| `/admin` | 后台统计（`GROUP BY + COUNT`）与管理入口 |
| `/admin/config` | 配置管理（周数、关于页、实践页） |
| `/admin/skills/*` 等 | 各表 add / edit / delete |

## 本地跑通

### 全新安装

```bash
cd opc_club
pip install -r requirements.txt
mysql -u root -p -e "CREATE DATABASE opc_club DEFAULT CHARSET utf8mb4;"
mysql -u root -p opc_club < schema.sql
mysql -u root -p opc_club < seed.sql
python app.py
```

打开 <http://127.0.0.1:5000>，用 `admin / admin123` 登录，会直接进资金看板。

### 老库升级（不丢数据）

```bash
mysqldump -u root -p opc_club > opc_club_backup.sql
mysql -u root -p opc_club < migration.sql
```

`migration.sql` 会：建 `users` 表并把老 `admin_users` 迁成用户（保留 id=1）；给四张表加 `user_id` 并把老数据归到该用户；把 `site_configs` 主键改为复合主键；建采购三表；给所有用户初始化 1000 元账户。**只执行一次**。

### 环境变量

不设置时走 `config.py` 默认：`localhost / root / 空密码 / opc_club`。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `MYSQL_HOST` | `localhost` | 数据库主机 |
| `MYSQL_USER` | `root` | 数据库用户 |
| `MYSQL_PASSWORD` | 空 | 数据库密码 |
| `MYSQL_DB` | `opc_club` | 数据库名 |
| `SECRET_KEY` | 开发用字符串 | 上线必须改成随机长串 |

## 通过 GitHub 部署到 Render

1. 把代码推送到你的 GitHub 仓库（重构前备份在 `backup/pre-multiusers` 分支）。
2. Render 控制台 **New → MySQL** 创建数据库，记下连接信息。
3. **New → Web Service**，连接 GitHub 仓库：
   - Build Command：`pip install -r requirements.txt`
   - Start Command：`gunicorn app:app --bind 0.0.0.0:$PORT`
4. 在 Environment 配好上面 5 个变量。
5. 用 MySQL 客户端导入 `schema.sql` 和 `seed.sql`（老库则导入 `migration.sql`）。
6. 部署完成后访问 `onrender.com` 地址，用 `admin / admin123` 验证。

## 安全提示

- `seed.sql` 的 `admin / admin123` 只适合本地开发，上线前务必改密码：
  ```bash
  python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('你的新密码'))"
  ```
  把哈希替换 `seed.sql` 中 `users` 那一行的字符串。
- 关于页 / 实践页用 `{{ content | safe }}` 渲染，不要粘贴不可信 HTML。
- 注册用户默认拥有 1000 元资金，生产环境请根据业务规则调整 `INITIAL_BALANCE`。

## 目录结构

```
opc_club/
├── app.py              # 主应用，所有路由
├── finance_service.py  # 采购业务服务层（扣费 / 最低价 / 事务）
├── db.py               # PyMySQL 连接封装
├── config.py           # 环境变量配置
├── schema.sql          # 全新安装建表
├── migration.sql       # 老库升级脚本
├── seed.sql            # 初始数据
├── requirements.txt
├── README.md
├── templates/
│   ├── base.html
│   ├── index.html          # /club 社长办公室
│   ├── about.html
│   ├── practice.html
│   ├── skills.html
│   ├── weekly.html
│   ├── outreach.html
│   ├── login.html
│   ├── register.html
│   ├── finance/
│   │   ├── dashboard.html
│   │   └── new.html
│   └── admin/
│       ├── index.html
│       ├── config.html
│       ├── skill_form.html
│       ├── weekly_form.html
│       └── outreach_form.html
└── static/style.css
```
