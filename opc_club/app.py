# 用途：OPC 个人社团网站主应用，所有路由集中在此文件。
# -*- coding: utf-8 -*-
"""
============================================================
 OPC 个人社团网站 · 主应用（Flask + MySQL + 原生 SQL）
============================================================
本地启动步骤：
  1. pip install -r requirements.txt
  2. 在 MySQL 中创建数据库 opc_club，然后依次执行 schema.sql、seed.sql
       mysql -u root -p -e "CREATE DATABASE opc_club DEFAULT CHARSET utf8mb4;"
       mysql -u root -p opc_club < schema.sql
       mysql -u root -p opc_club < seed.sql
  3. （可选）设置环境变量 MYSQL_HOST / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DB / SECRET_KEY
     不设置则使用 config.py 中的默认值
  4. python app.py
  5. 浏览器打开 http://127.0.0.1:5000 ，用 admin / admin123 登录后台
  6. 云端（Render）启动命令：gunicorn app:app --bind 0.0.0.0:$PORT
============================================================
"""
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, abort
)
from werkzeug.security import check_password_hash

from config import Config
from db import get_db, init_app

app = Flask(__name__)
app.config.from_object(Config)
init_app(app)  # 注册请求结束时自动关闭数据库连接


# ============================================================
# 一、通用工具
# ============================================================

def login_required(view):
    """登录保护装饰器：未登录跳转到登录页，并记录来源地址。"""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            flash('请先登录后再操作。', 'warning')
            return redirect(url_for('login', next=request.path))
        return view(*args, **kwargs)
    return wrapped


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
    """执行 INSERT / UPDATE / DELETE 并提交事务。"""
    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
    db.commit()  # 写操作必须显式提交，否则刷新后看不到数据


def get_config(key, default=None):
    """从 site_configs 读取配置值；读不到（表空 / 键不存在）时返回 default。"""
    row = fetch_one(
        'SELECT config_value FROM site_configs WHERE config_key = %s', (key,)
    )
    return row['config_value'] if row else default


def set_config(key, value):
    """写入配置；键已存在则更新，不存在则插入（ON DUPLICATE KEY UPDATE）。"""
    execute(
        '''INSERT INTO site_configs (config_key, config_value) VALUES (%s, %s)
           ON DUPLICATE KEY UPDATE config_value = %s''',
        (key, value, value),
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
# 二、公共页面（无需登录）
# ============================================================

@app.route('/')
def index():
    """首页 / 社长办公室：部门卡片 + 经历时间线 + 训练营周数。"""
    # 训练营周数从 site_configs 读取，数据库无记录时默认 1
    camp_week = get_config('training_week', '1')

    # 四个部门卡片：技术部/秘书部/外交部各取对应表的最新一条记录
    # 实践部卡片展示的旗舰项目摘要来自 site_configs.practice_content 之外的简短说明
    latest_skill = fetch_one(
        'SELECT * FROM skills ORDER BY created_at DESC, id DESC LIMIT 1'
    )
    latest_weekly = fetch_one(
        'SELECT * FROM weekly_logs ORDER BY created_at DESC, id DESC LIMIT 1'
    )
    latest_outreach = fetch_one(
        'SELECT * FROM outreach_logs ORDER BY created_at DESC, id DESC LIMIT 1'
    )

    # 经历时间线：用 UNION ALL 合并三张表的 id / 类型 / 标题 / 时间，按时间倒序取 5 条
    # 日期优先取业务日期（learned_at / contacted_at），缺失时回退到 created_at
    timeline_sql = '''
        SELECT id, '技能' AS type, skill_name AS title,
               COALESCE(learned_at, DATE(created_at)) AS event_time
        FROM skills
        UNION ALL
        SELECT id, '复盘' AS type, CONCAT('第 ', week_number, ' 周复盘') AS title,
               DATE(created_at) AS event_time
        FROM weekly_logs
        UNION ALL
        SELECT id, '联系' AS type, target_person AS title,
               COALESCE(contacted_at, DATE(created_at)) AS event_time
        FROM outreach_logs
        ORDER BY event_time DESC, id DESC
        LIMIT 5
    '''
    timeline = fetch_all(timeline_sql)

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
    """关于总社长：正文从 site_configs.about_content 读取，后台可编辑。"""
    about_content = get_config('about_content')
    return render_template('about.html', about_content=about_content)


@app.route('/practice')
def practice():
    """实践部：正文从 site_configs.practice_content 读取，后台可编辑。"""
    practice_content = get_config('practice_content')
    return render_template('practice.html', practice_content=practice_content)


@app.route('/skills')
def skills():
    """技术部：列出全部技能记录。"""
    rows = fetch_all('SELECT * FROM skills ORDER BY learned_at DESC, id DESC')
    return render_template('skills.html', skills=rows)


@app.route('/weekly')
def weekly():
    """秘书部：列出全部每周复盘。"""
    rows = fetch_all('SELECT * FROM weekly_logs ORDER BY week_number DESC, id DESC')
    return render_template('weekly.html', logs=rows)


@app.route('/outreach')
def outreach():
    """外交部：列出全部主动联系记录。"""
    rows = fetch_all('SELECT * FROM outreach_logs ORDER BY contacted_at DESC, id DESC')
    return render_template('outreach.html', logs=rows)


# ============================================================
# 三、登录与登出
# ============================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """登录：查询 admin_users 并用 werkzeug 校验哈希密码。"""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        # 参数化查询，防止 SQL 注入
        user = fetch_one('SELECT * FROM admin_users WHERE username = %s', (username,))

        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash('登录成功，欢迎回来。', 'success')

            # 登录后回到来源页；只允许站内路径，避免开放重定向
            next_url = request.args.get('next')
            if next_url and next_url.startswith('/') and not next_url.startswith('//'):
                return redirect(next_url)
            return redirect(url_for('admin_index'))

        flash('用户名或密码错误，请重试。', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    """登出：清空 session。"""
    session.clear()
    flash('已退出登录。', 'info')
    return redirect(url_for('index'))


# ============================================================
# 四、后台首页 + 数据统计
# ============================================================

@app.route('/admin')
@login_required
def admin_index():
    """后台首页：管理入口 + 用原生 SQL 统计技能分类分布与复盘总数。"""
    # GROUP BY + COUNT：统计每个技能分类的数量
    category_stats = fetch_all(
        '''SELECT category, COUNT(*) AS cnt
           FROM skills
           GROUP BY category
           ORDER BY cnt DESC, category ASC'''
    )
    # 计算百分比，供 Bootstrap 进度条使用
    skill_total = sum(row['cnt'] for row in category_stats)
    for row in category_stats:
        row['percent'] = round(row['cnt'] * 100 / skill_total) if skill_total else 0

    # COUNT：复盘总数与联系记录总数
    weekly_total = fetch_one('SELECT COUNT(*) AS cnt FROM weekly_logs')['cnt']
    outreach_total = fetch_one('SELECT COUNT(*) AS cnt FROM outreach_logs')['cnt']

    return render_template(
        'admin/index.html',
        category_stats=category_stats,
        skill_total=skill_total,
        weekly_total=weekly_total,
        outreach_total=outreach_total,
    )


# ============================================================
# 五、站点配置管理 / admin/config
# ============================================================

@app.route('/admin/config', methods=['GET', 'POST'])
@login_required
def admin_config():
    """配置管理：编辑训练营周数、关于页与实践页正文。"""
    if request.method == 'POST':
        # 三个键都走「有则更新、无则插入」，首次配置和后续修改逻辑一致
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
# 六、技能管理 / admin/skills
# ============================================================

@app.route('/admin/skills/add', methods=['GET', 'POST'])
@login_required
def admin_skill_add():
    """新增技能。"""
    if request.method == 'POST':
        execute(
            '''INSERT INTO skills (skill_name, category, note, learned_at)
               VALUES (%s, %s, %s, %s)''',
            (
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
    """编辑指定 id 的技能。"""
    skill = fetch_one('SELECT * FROM skills WHERE id = %s', (id,))
    if skill is None:
        abort(404)

    if request.method == 'POST':
        execute(
            '''UPDATE skills
               SET skill_name=%s, category=%s, note=%s, learned_at=%s
               WHERE id=%s''',
            (
                request.form.get('skill_name', '').strip(),
                request.form.get('category', '其他'),
                request.form.get('note', '').strip(),
                form_date('learned_at'),
                id,
            ),
        )
        flash('技能已更新。', 'success')
        return redirect(url_for('skills'))
    return render_template('admin/skill_form.html', skill=skill, action='edit')


@app.route('/admin/skills/delete/<int:id>', methods=['POST'])
@login_required
def admin_skill_delete(id):
    """删除技能（只允许 POST）。"""
    execute('DELETE FROM skills WHERE id = %s', (id,))
    flash('技能已删除。', 'success')
    return redirect(url_for('skills'))


# ============================================================
# 七、复盘管理 / admin/weekly
# ============================================================

@app.route('/admin/weekly/add', methods=['GET', 'POST'])
@login_required
def admin_weekly_add():
    """新增每周复盘。"""
    if request.method == 'POST':
        execute(
            '''INSERT INTO weekly_logs
               (week_number, goal, practice_record, well_done, fuck_up, next_time)
               VALUES (%s, %s, %s, %s, %s, %s)''',
            (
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
    """编辑指定 id 的复盘。"""
    log = fetch_one('SELECT * FROM weekly_logs WHERE id = %s', (id,))
    if log is None:
        abort(404)

    if request.method == 'POST':
        execute(
            '''UPDATE weekly_logs
               SET week_number=%s, goal=%s, practice_record=%s,
                   well_done=%s, fuck_up=%s, next_time=%s
               WHERE id=%s''',
            (
                form_int('week_number'),
                request.form.get('goal', '').strip(),
                request.form.get('practice_record', '').strip(),
                request.form.get('well_done', '').strip(),
                request.form.get('fuck_up', '').strip(),
                request.form.get('next_time', '').strip(),
                id,
            ),
        )
        flash('复盘已更新。', 'success')
        return redirect(url_for('weekly'))
    return render_template('admin/weekly_form.html', log=log, action='edit')


@app.route('/admin/weekly/delete/<int:id>', methods=['POST'])
@login_required
def admin_weekly_delete(id):
    """删除复盘（只允许 POST）。"""
    execute('DELETE FROM weekly_logs WHERE id = %s', (id,))
    flash('复盘已删除。', 'success')
    return redirect(url_for('weekly'))


# ============================================================
# 八、联系记录管理 / admin/outreach
# ============================================================

@app.route('/admin/outreach/add', methods=['GET', 'POST'])
@login_required
def admin_outreach_add():
    """新增主动联系记录。"""
    if request.method == 'POST':
        execute(
            '''INSERT INTO outreach_logs
               (target_person, purpose, result, review, contacted_at)
               VALUES (%s, %s, %s, %s, %s)''',
            (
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
    """编辑指定 id 的联系记录。"""
    log = fetch_one('SELECT * FROM outreach_logs WHERE id = %s', (id,))
    if log is None:
        abort(404)

    if request.method == 'POST':
        execute(
            '''UPDATE outreach_logs
               SET target_person=%s, purpose=%s, result=%s, review=%s, contacted_at=%s
               WHERE id=%s''',
            (
                request.form.get('target_person', '').strip(),
                request.form.get('purpose', '').strip(),
                request.form.get('result', '无回复'),
                request.form.get('review', '').strip(),
                form_date('contacted_at'),
                id,
            ),
        )
        flash('联系记录已更新。', 'success')
        return redirect(url_for('outreach'))
    return render_template('admin/outreach_form.html', log=log, action='edit')


@app.route('/admin/outreach/delete/<int:id>', methods=['POST'])
@login_required
def admin_outreach_delete(id):
    """删除联系记录（只允许 POST）。"""
    execute('DELETE FROM outreach_logs WHERE id = %s', (id,))
    flash('联系记录已删除。', 'success')
    return redirect(url_for('outreach'))


# ============================================================
# 九、启动入口
# ============================================================

if __name__ == '__main__':
    # 本地开发开启 debug；云端由 gunicorn / WSGI 加载 app，不会走这里
    app.run(debug=True)
