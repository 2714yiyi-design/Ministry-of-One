# OPC 个人社团网站

一个人的“社团”：站长兼任总社长，下设实践部、秘书部、技术部、外交部。网站用来记录技能学习、每周复盘、主动联系经历，并展示旗舰项目进度。它本身也是站长的 Python 全栈练习项目。

## 技术栈

- Python 3 + Flask + Jinja2
- MySQL + PyMySQL，**全部使用原生 SQL**（不用 ORM），所有查询参数化
- Bootstrap 5（CDN 引入），无前端框架
- `werkzeug.security` 负责密码哈希与校验
- 部署：Render（gunicorn）或 PythonAnywhere（WSGI）

## 功能一览

| 页面 | 说明 |
| --- | --- |
| `/` | 社长办公室：训练营周数（数据库配置）、四大部门卡片、经历时间线（`UNION ALL` 取最新 5 条） |
| `/about` | 关于总社长：正文来自 `site_configs.about_content`，后台可编辑（支持 HTML） |
| `/practice` | 实践部：正文来自 `site_configs.practice_content`，后台可编辑（支持 HTML） |
| `/skills` | 技术部：技能清单 |
| `/weekly` | 秘书部：每周复盘卡片 |
| `/outreach` | 外交部：主动联系记录 |
| `/login` `/logout` | 登录 / 登出（Flask session + `login_required` 装饰器） |
| `/admin` | 后台首页：数据概览（`GROUP BY` + `COUNT`）与四个管理入口 |
| `/admin/config` | 配置管理：训练营周数、关于页、实践页正文 |
| `/admin/skills/*` `/admin/weekly/*` `/admin/outreach/*` | 各表的 add / edit / delete |

## 数据库表

`admin_users`、`skills`、`weekly_logs`、`outreach_logs`、`site_configs`（配置项：`training_week`、`about_content`、`practice_content`）。

## 本地跑通步骤

```bash
# 1. 进入项目目录
cd opc_club

# 2. 安装依赖
pip install -r requirements.txt

# 3. 建库（在 MySQL 中执行）
mysql -u root -p -e "CREATE DATABASE opc_club DEFAULT CHARSET utf8mb4;"
mysql -u root -p opc_club < schema.sql
mysql -u root -p opc_club < seed.sql

# 4. 启动
python app.py
```

浏览器打开 <http://127.0.0.1:5000>，用 `admin / admin123` 登录后台。

> Windows 下若 `mysql` 命令不在 PATH，可用 phpMyAdmin 导入两个 `.sql` 文件，效果相同。

### 环境变量（可选）

不设置时走 `config.py` 的本地默认值：`localhost / root / 空密码 / opc_club`。

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `MYSQL_HOST` | `localhost` | 数据库主机 |
| `MYSQL_USER` | `root` | 数据库用户 |
| `MYSQL_PASSWORD` | 空 | 数据库密码 |
| `MYSQL_DB` | `opc_club` | 数据库名 |
| `SECRET_KEY` | 开发用字符串 | Flask session 签名密钥，上线必须改 |

### 修改管理员密码

```bash
python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('你的新密码'))"
```

把输出的哈希替换 `seed.sql` 里 `admin_users` 那一行的字符串，重新导入即可。

## 通过 GitHub 部署到 Render

1. 把 `opc_club` 目录提交并推送到你的 GitHub 仓库。
2. 在 Render 控制台 **New → MySQL** 创建一个 MySQL 数据库，记下 Host、User、Password、Database（也可以用任意外部 MySQL 服务）。
3. **New → Web Service**，连接刚才的 GitHub 仓库。
4. 填写：
   - Runtime：`Python 3`
   - Build Command：`pip install -r requirements.txt`
   - Start Command：`gunicorn app:app --bind 0.0.0.0:$PORT`
5. 在 **Environment** 中添加 `MYSQL_HOST`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_DB`、`SECRET_KEY`（用随机长字符串）。
6. 用 MySQL 客户端连接第 2 步的数据库，依次导入 `schema.sql` 和 `seed.sql`。
7. Render 自动部署完成后，访问它分配的 `onrender.com` 地址，用 `admin / admin123` 验证登录。

> 提示：免费实例空闲会休眠，首次访问可能慢几秒；数据库内容不会随代码仓库同步，换机器部署时记得重新导入 SQL。

## 安全提示

- `seed.sql` 里的 `admin / admin123` 只适合本地开发，上线前务必修改。
- 关于页和实践页用 `{{ content | safe }}` 渲染 HTML，只有管理员能编辑；不要粘贴不可信来源的内容。
- 部署时一定要设置 `SECRET_KEY`。

## 目录结构

```
opc_club/
├── app.py              # 主应用，所有路由与原生 SQL
├── db.py               # PyMySQL 连接封装（flask.g + 自动关闭）
├── config.py           # 环境变量配置
├── schema.sql          # 建表语句
├── seed.sql            # 初始数据
├── requirements.txt    # 依赖（含 gunicorn）
├── README.md
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── about.html
│   ├── practice.html
│   ├── skills.html
│   ├── weekly.html
│   ├── outreach.html
│   ├── login.html
│   └── admin/
│       ├── index.html
│       ├── config.html
│       ├── skill_form.html
│       ├── weekly_form.html
│       └── outreach_form.html
└── static/
    └── style.css       # 深蓝 + 琥珀配色覆盖
```
