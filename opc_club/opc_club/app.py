# 用途：OPC 沙盘系统主应用，所有路由集中在此文件；业务规则放在 finance_service.py。
# -*- coding: utf-8 -*-
"""
============================================================
 OPC 多用户沙盘系统 · 主应用（Flask + MySQL + 原生 SQL）
============================================================
全新安装：
  1. pip install -r requirements.txt
  2. mysql -u root -p -e "CREATE DATABASE opc_club DEFAULT CHARSET utf8mb4;"
     mysql -u root -p opc_club < schema.sql
     mysql -u root -p opc_club < seed.sql
  3. python app.py  ->  http://127.0.0.1:5000  ->  /finance
老库升级（不要执行 schema.sql / seed.sql）：
  mysql -u root -p opc_club < migration.sql
环境变量：MYSQL_HOST / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DB / SECRET_KEY
云端启动：gunicorn app:app --bind 0.0.0.0:$PORT
默认账号：admin / admin123（仅本地开发，上线请修改）
============================================================
"""
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config
from db import get_db, init_app
# 业务服务层：扣费、最低价计算等规则不写在路由里，便于未来接入 ML 模型
from finance_service import (
    BusinessError, ensure_account, create_purchase_order,
    list_orders, get_dashboard, approve_purchase_order,
)

app = Flask(__name__)
app.config.from_object(Config)
init_app(app)  # 请求结束时自动关闭数据库连接


# ============================================================
# 一、通用工具
# ============================================================

def login_required(view):
    """登录保护：未登录跳转登录页，并记录来源地址。session 里存 user_id 与 username。"""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            flash('请先登录后再操作。', 'warning')
            return redirect(url_for('login', next=request.path))
        return view(*args, **kwargs)
    return wrapped


def current_user_id():
    """供 login_required 之后的路由使用；单独取出便于 SQL 参数化。"""
    return session['user_id']


def fetch_one(sql, params=()):
    """执行 SELECT 并返回第一行字典，无结果返回 None。"""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def fetch_all(sql, params=()):
    """执行 SELECT 并返回全部行（字典列表）。"""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def execute(sql, params=()):
    """执行 INSERT / UPDATE / DELETE 并提交事务，返回 lastrowid。"""
    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        last_id = cur.lastrowid
    db.commit()
    return last_id


def get_config(key, default=None):
    """按当前登录用户读取配置；未登录或读不到时返回 default。"""
    user_id = session.get('user_id')
    if user_id is None:
        return default
    row = fetch_one(
        '''SELECT config_value FROM site_configs
           WHERE user_id = %s AND config_key = %s''',
        (user_id, key),
    )
    return row['config_value'] if row else default


def set_config(key, value):
    """按当前登录用户写入配置（复合主键 user_id + config_key）。"""
    user_id = current_user_id()
    execute(
        '''INSERT INTO site_configs (user_id, config_key, config_value)
           VALUES (%s, %s, %s)
           ON DUPLICATE KEY UPDATE config_value = %s''',
        (user_id, key, value, value),
    )


def form_int(name, default=0):
    """从表单安全地读取整数，非法值回退默认值。"""
    try:
        return int(request.form.get(name) or default)
    except (TypeError, ValueError):
        return default


def form_date(name):
    """表单日期为空时写入 NULL。"""
    return request.form.get(name, '').strip() or None


# ============================================================
# 二、根路由与采购业务流
# ============================================================

@app.route('/')
def home():
    """根路由重定向：已登录进资金看板，未登录进登录页。"""
    if 'user_id' in session:
        return redirect(url_for('finance_dashboard'))
    return redirect(url_for('login'))


@app.route('/finance')
@login_required
def finance_dashboard():
    """资金看板：余额、订单统计与采购单列表（数据来自服务层）。"""
    user_id = current_user_id()
    dashboard = get_dashboard(user_id)
    orders = list_orders(user_id)
    return render_template('finance/dashboard.html', dashboard=dashboard, orders=orders)


@app.route('/finance/new', methods=['GET', 'POST'])
@login_required
def finance_new():
    """新建采购单：填写物品与三个供应商比价，提交后按最低报价入账。"""
    if request.method == 'POST':
        # 三行报价从表单收集成二元组列表，具体校验与计算全在业务服务层
        quote_rows = [
            (request.form.get('supplier_1', ''), request.form.get('price_1', '')),
            (request.form.get('supplier_2', ''), request.form.get('price_2', '')),
            (request.form.get('supplier_3', ''), request.form.get('price_3', '')),
        ]
        try:
            order_id = create_purchase_order(
                current_user_id(), request.form.get('item_name', ''), quote_rows
            )
            flash(f'采购单 #{order_id} 已创建，按最低报价入账，等待审批。', 'success')
            return redirect(url_for('finance_dashboard'))
        except BusinessError as exc:
            # 业务校验失败时保留用户填写内容，避免重填
            flash(str(exc), 'danger')
            return render_template('finance/new.html', form=request.form)

    return render_template('finance/new.html', form=None)


@app.route('/finance/approve/<int:id>', methods=['POST'])
@login_required
def finance_approve(id):
    """审批采购单并扣费；扣费规则封装在 finance_service.approve_purchase_order。"""
    try:
        new_balance = approve_purchase_order(current_user_id(), id)
        flash(f'审批通过，已按最低价扣费，当前余额 ¥{new_balance}。', 'success')
    except BusinessError as exc:
        flash(str(exc), 'danger')
    return redirect(url_for('finance_dashboard'))


# ============================================================
# 三、旧社团页面（数据按 user_id 隔离，入口移到 /club）
# ============================================================

@app.route('/club')
@login_required
def index():
    """原首页 / 社长办公室，现在挂在 /club，只展示当前用户数据。"""
    user_id = current_user_id()
    camp_week = get_config('training_week', '1')

    latest_skill = fetch_one(
        '''SELECT * FROM skills WHERE user_id = %s
           ORDER BY created_at DESC, id DESC LIMIT 1''', (user_id,)
    )
    latest_weekly = fetch_one(
        '''SELECT * FROM weekly_logs WHERE user_id = %s
           ORDER BY created_at DESC, id DESC LIMIT 1''', (user_id,)
    )
    latest_outreach = fetch_one(
        '''SELECT * FROM outreach_logs WHERE user_id = %s
           ORDER BY created_at DESC, id DESC LIMIT 1''', (user_id,)
    )

    # 三个 UNION ALL 分支都要带 user_id，避免跨用户串数据
    timeline_sql = '''
        SELECT id, '技能' AS type, skill_name AS title,
               COALESCE(learned_at, DATE(created_at)) AS event_time
        FROM skills WHERE user_id = %s
        UNION ALL
        SELECT id, '复盘' AS type, CONCAT('第 ', week_number, ' 周复盘') AS title,
               DATE(created_at) AS event_time
        FROM weekly_logs WHERE user_id = %s
        UNION ALL
        SELECT id, '联系' AS type, target_person AS title,
               COALESCE(contacted_at, DATE(created_at)) AS event_time
        FROM outreach_logs WHERE user_id = %s
        ORDER BY event_time DESC, id DESC
        LIMIT 5
    '''
    timeline = fetch_all(timeline_sql, (user_id, user_id, user_id))

    return render_template(
        'index.html',
        camp_week=camp_week,
        latest_skill=latest_skill,
        latest_weekly=latest_weekly,
        latest_outreach=latest_outreach,
        timeline=timeline,
    )


@app.route('/about')
def about():
    """关于页：读当前用户配置；未登录显示占位提示。"""
    return render_template('about.html', about_content=get_config('about_content'))


@app.route('/practice')
def practice():
    """实践页：读当前用户配置；未登录显示占位提示。"""
    return render_template('practice.html', practice_content=get_config('practice_content'))


@app.route('/skills')
@login_required
def skills():
    """技术部：只列出当前用户的技能记录。"""
    rows = fetch_all(
        '''SELECT * FROM skills WHERE user_id = %s
           ORDER BY learned_at DESC, id DESC''', (current_user_id(),)
    )
    return render_template('skills.html', skills=rows)


@app.route('/weekly')
@login_required
def weekly():
    """秘书部：只列出当前用户的复盘。"""
    rows = fetch_all(
        '''SELECT * FROM weekly_logs WHERE user_id = %s
           ORDER BY week_number DESC, id DESC''', (current_user_id(),)
    )
    return render_template('weekly.html', logs=rows)


@app.route('/outreach')
@login_required
def outreach():
    """外交部：只列出当前用户的联系记录。"""
    rows = fetch_all(
        '''SELECT * FROM outreach_logs WHERE user_id = %s
           ORDER BY contacted_at DESC, id DESC''', (current_user_id(),)
    )
    return render_template('outreach.html', logs=rows)


# ============================================================
# 四、注册 / 登录 / 登出（基于 users 表）
# ============================================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    """注册：写入 users 表，并自动创建 1000 元资金账户后直接登录。"""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm', '')

        if len(username) < 3:
            flash('用户名至少 3 个字符。', 'danger')
        elif len(password) < 6:
            flash('密码至少 6 个字符。', 'danger')
        elif password != confirm:
            flash('两次输入的密码不一致。', 'danger')
        elif fetch_one('SELECT id FROM users WHERE username = %s', (username,)):
            flash('用户名已被占用，换一个吧。', 'danger')
        else:
            new_id = execute(
                'INSERT INTO users (username, password_hash) VALUES (%s, %s)',
                (username, generate_password_hash(password)),
            )
            ensure_account(new_id)  # 新用户起始资金 1000
            session.clear()
            session['user_id'] = new_id
            session['username'] = username
            flash('注册成功，已为你开通 1000 元初始资金。', 'success')
            return redirect(url_for('finance_dashboard'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """登录：查询 users 表并用 werkzeug 校验哈希密码。"""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = fetch_one('SELECT * FROM users WHERE username = %s', (username,))
        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            ensure_account(user['id'])  # 老用户若无账户也补一个
            flash('登录成功，欢迎回来。', 'success')

            next_url = request.args.get('next')
            if next_url and next_url.startswith('/') and not next_url.startswith('//'):
                return redirect(next_url)
            return redirect(url_for('finance_dashboard'))

        flash('用户名或密码错误，请重试。', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    """登出：清空 session。"""
    session.clear()
    flash('已退出登录。', 'info')
    return redirect(url_for('home'))


# ============================================================
# 五、后台首页 + 统计（全部按 user_id 过滤）
# ============================================================

@app.route('/admin')
@login_required
def admin_index():
    """后台首页：只统计当前用户的技能分类分布与复盘总数。"""
    user_id = current_user_id()

    category_stats = fetch_all(
        '''SELECT category, COUNT(*) AS cnt FROM skills
           WHERE user_id = %s GROUP BY category
           ORDER BY cnt DESC, category ASC''', (user_id,)
    )
    skill_total = sum(row['cnt'] for row in category_stats)
    for row in category_stats:
        row['percent'] = round(row['cnt'] * 100 / skill_total) if skill_total else 0

    weekly_total = fetch_one(
        'SELECT COUNT(*) AS cnt FROM weekly_logs WHERE user_id = %s', (user_id,)
    )['cnt']
    outreach_total = fetch_one(
        'SELECT COUNT(*) AS cnt FROM outreach_logs WHERE user_id = %s', (user_id,)
    )['cnt']

    return render_template(
        'admin/index.html',
        category_stats=category_stats,
        skill_total=skill_total,
        weekly_total=weekly_total,
        outreach_total=outreach_total,
    )


# ============================================================
# 六、站点配置管理（按用户隔离）
# ============================================================

@app.route('/admin/config', methods=['GET', 'POST'])
@login_required
def admin_config():
    """配置管理：只读写当前用户的训练营周数、关于页与实践页正文。"""
    if request.method == 'POST':
        set_config('training_week', request.form.get('training_week', '1').strip() or '1')
        set_config('about_content', request.form.get('about_content', ''))
        set_config('practice_content', request.form.get('practice_content', ''))
        flash('页面内容已保存，前台刷新即可看到。', 'success')
        return redirect(url_for('admin_config'))

    return render_template(
        'admin/config.html',
        training_week=get_config('training_week', '1'),
        about_content=get_config('about_content', ''),
        practice_content=get_config('practice_content', ''),
    )


# ============================================================
# 七、技能 CRUD（全部带 user_id）
# ============================================================

@app.route('/admin/skills/add', methods=['GET', 'POST'])
@login_required
def admin_skill_add():
    """新增技能。"""
    if request.method == 'POST':
        execute(
            '''INSERT INTO skills (user_id, skill_name, category, note, learned_at)
               VALUES (%s, %s, %s, %s, %s)''',
            (
                current_user_id(),
                request.form.get('skill_name', '').strip(),
                request.form.get('category', '其他'),
                request.form.get('note', '').strip(),
                form_date('learned_at'),
            ),
        )
        flash('技能已添加。', 'success')
        return redirect(url_for('skills'))
    return render_template('admin/skill_form.html', skill=None, action='add')


@app.route('/admin/skills/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def admin_skill_edit(id):
    """编辑技能：查询与更新都带 user_id，改不到别人的记录。"""
    user_id = current_user_id()
    skill = fetch_one(
        'SELECT * FROM skills WHERE id = %s AND user_id = %s', (id, user_id)
    )
    if skill is None:
        abort(404)

    if request.method == 'POST':
        execute(
            '''UPDATE skills
               SET skill_name=%s, category=%s, note=%s, learned_at=%s
               WHERE id=%s AND user_id=%s''',
            (
                request.form.get('skill_name', '').strip(),
                request.form.get('category', '其他'),
                request.form.get('note', '').strip(),
                form_date('learned_at'),
                id, user_id,
            ),
        )
        flash('技能已更新。', 'success')
        return redirect(url_for('skills'))
    return render_template('admin/skill_form.html', skill=skill, action='edit')


@app.route('/admin/skills/delete/<int:id>', methods=['POST'])
@login_required
def admin_skill_delete(id):
    """删除技能（只允许 POST，且只能删自己的）。"""
    execute(
        'DELETE FROM skills WHERE id = %s AND user_id = %s',
        (id, current_user_id()),
    )
    flash('技能已删除。', 'success')
    return redirect(url_for('skills'))


# ============================================================
# 八、复盘 CRUD（全部带 user_id）
# ============================================================

@app.route('/admin/weekly/add', methods=['GET', 'POST'])
@login_required
def admin_weekly_add():
    """新增复盘。"""
    if request.method == 'POST':
        execute(
            '''INSERT INTO weekly_logs
               (user_id, week_number, goal, practice_record, well_done, fuck_up, next_time)
               VALUES (%s, %s, %s, %s, %s, %s, %s)''',
            (
                current_user_id(),
                form_int('week_number'),
                request.form.get('goal', '').strip(),
                request.form.get('practice_record', '').strip(),
                request.form.get('well_done', '').strip(),
                request.form.get('fuck_up', '').strip(),
                request.form.get('next_time', '').strip(),
            ),
        )
        flash('复盘已添加。', 'success')
        return redirect(url_for('weekly'))
    return render_template('admin/weekly_form.html', log=None, action='add')


@app.route('/admin/weekly/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def admin_weekly_edit(id):
    """编辑复盘：查询与更新都带 user_id。"""
    user_id = current_user_id()
    log = fetch_one(
        'SELECT * FROM weekly_logs WHERE id = %s AND user_id = %s', (id, user_id)
    )
    if log is None:
        abort(404)

    if request.method == 'POST':
        execute(
            '''UPDATE weekly_logs
               SET week_number=%s, goal=%s, practice_record=%s,
                   well_done=%s, fuck_up=%s, next_time=%s
               WHERE id=%s AND user_id=%s''',
            (
                form_int('week_number'),
                request.form.get('goal', '').strip(),
                request.form.get('practice_record', '').strip(),
                request.form.get('well_done', '').strip(),
                request.form.get('fuck_up', '').strip(),
                request.form.get('next_time', '').strip(),
                id, user_id,
            ),
        )
        flash('复盘已更新。', 'success')
        return redirect(url_for('weekly'))
    return render_template('admin/weekly_form.html', log=log, action='edit')


@app.route('/admin/weekly/delete/<int:id>', methods=['POST'])
@login_required
def admin_weekly_delete(id):
    """删除复盘（只允许 POST，且只能删自己的）。"""
    execute(
        'DELETE FROM weekly_logs WHERE id = %s AND user_id = %s',
        (id, current_user_id()),
    )
    flash('复盘已删除。', 'success')
    return redirect(url_for('weekly'))


# ============================================================
# 九、联系记录 CRUD（全部带 user_id）
# ============================================================

@app.route('/admin/outreach/add', methods=['GET', 'POST'])
@login_required
def admin_outreach_add():
    """新增联系记录。"""
    if request.method == 'POST':
        execute(
            '''INSERT INTO outreach_logs
               (user_id, target_person, purpose, result, review, contacted_at)
               VALUES (%s, %s, %s, %s, %s, %s)''',
            (
                current_user_id(),
                request.form.get('target_person', '').strip(),
                request.form.get('purpose', '').strip(),
                request.form.get('result', '无回复'),
                request.form.get('review', '').strip(),
                form_date('contacted_at'),
            ),
        )
        flash('联系记录已添加。', 'success')
        return redirect(url_for('outreach'))
    return render_template('admin/outreach_form.html', log=None, action='add')


@app.route('/admin/outreach/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def admin_outreach_edit(id):
    """编辑联系记录：查询与更新都带 user_id。"""
    user_id = current_user_id()
    log = fetch_one(
        'SELECT * FROM outreach_logs WHERE id = %s AND user_id = %s', (id, user_id)
    )
    if log is None:
        abort(404)

    if request.method == 'POST':
        execute(
            '''UPDATE outreach_logs
               SET target_person=%s, purpose=%s, result=%s, review=%s, contacted_at=%s
               WHERE id=%s AND user_id=%s''',
            (
                request.form.get('target_person', '').strip(),
                request.form.get('purpose', '').strip(),
                request.form.get('result', '无回复'),
                request.form.get('review', '').strip(),
                form_date('contacted_at'),
                id, user_id,
            ),
        )
        flash('联系记录已更新。', 'success')
        return redirect(url_for('outreach'))
    return render_template('admin/outreach_form.html', log=log, action='edit')


@app.route('/admin/outreach/delete/<int:id>', methods=['POST'])
@login_required
def admin_outreach_delete(id):
    """删除联系记录（只允许 POST，且只能删自己的）。"""
    execute(
        'DELETE FROM outreach_logs WHERE id = %s AND user_id = %s',
        (id, current_user_id()),
    )
    flash('联系记录已删除。', 'success')
    return redirect(url_for('outreach'))


# ============================================================
# 十、启动入口
# ============================================================

if __name__ == '__main__':
    # 本地开发开启 debug；云端由 gunicorn / WSGI 加载 app，不会走这里
    app.run(debug=True)
