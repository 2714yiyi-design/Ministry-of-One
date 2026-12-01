# 用途：PyMySQL 连接封装，用 flask.g 复用连接并在请求结束时自动关闭。
"""数据库模块：参考 Flask 官方 PyMySQL 模式，基于 flask.g 管理连接。"""
import pymysql
import pymysql.cursors
from flask import g, current_app


def get_db():
    """获取当前请求复用的数据库连接；不存在时创建一条新连接。"""
    if 'db' not in g:
        g.db = pymysql.connect(
            host=current_app.config['MYSQL_HOST'],
            user=current_app.config['MYSQL_USER'],
            password=current_app.config['MYSQL_PASSWORD'],
            database=current_app.config['MYSQL_DB'],
            charset='utf8mb4',
            # 让查询结果以字典返回，模板中可以直接 row.field_name 取值
            cursorclass=pymysql.cursors.DictCursor,
            # 写操作由各路由显式调用 db.commit()，便于控制事务
            autocommit=False,
        )
    # PythonAnywhere 会回收空闲连接，ping(reconnect=True) 可在断线时自动重连
    g.db.ping(reconnect=True)
    return g.db


def close_db(error=None):
    """请求结束时关闭连接，由 Flask 的 teardown_appcontext 自动调用。"""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_app(app):
    """把 close_db 注册到 Flask 应用上下文。"""
    app.teardown_appcontext(close_db)
