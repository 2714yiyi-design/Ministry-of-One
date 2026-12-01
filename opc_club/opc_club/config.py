# 用途：集中管理配置，数据库参数与密钥全部从环境变量读取，默认值仅适配本地开发。
"""配置模块：优先读取环境变量，未设置时回退到默认值。"""
import os


class Config:
    # Flask session 签名密钥：部署到 Render / PythonAnywhere 时务必改成随机长字符串
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-only-secret-key-change-me')

    # MySQL 连接参数：Host / User / Password / DB Name 均从环境变量读取
    # 本地默认值：localhost / root / 空密码 / opc_club
    # 云端在 Render 的 Environment 或 PythonAnywhere 的环境变量中覆盖即可
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '450620aA@')
    MYSQL_DB = os.environ.get('MYSQL_DB', 'opc_club')
