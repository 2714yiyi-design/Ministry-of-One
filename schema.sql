-- 用途：OPC 个人社团网站的全部 MySQL 表结构。
-- 执行方式：mysql -u root -p < schema.sql  （或在 phpMyAdmin 中粘贴执行）
-- 所有表统一使用 utf8mb4，确保中文与 emoji 都能正确存储。

-- 1. 管理员表：登录后台使用
CREATE TABLE IF NOT EXISTS admin_users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE COMMENT '登录用户名',
    password_hash VARCHAR(255) NOT NULL COMMENT 'werkzeug 生成的密码哈希',
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='管理员账号';

-- 2. 技能表（技术部）：记录站长学到的技能
CREATE TABLE IF NOT EXISTS skills (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    skill_name VARCHAR(100) NOT NULL COMMENT '技能名称',
    category   ENUM('前端', '后端', '数据库', 'AI', '其他') NOT NULL DEFAULT '其他' COMMENT '技能分类',
    note       TEXT COMMENT '备注 / 心得',
    learned_at DATE COMMENT '学习日期',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='技能清单（技术部）';

-- 3. 每周复盘表（秘书部）：每周目标、实践、做得好、踩坑、下次改进
CREATE TABLE IF NOT EXISTS weekly_logs (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    week_number    INT NOT NULL COMMENT '第几周',
    goal           TEXT COMMENT '本周目标',
    practice_record TEXT COMMENT '实践记录',
    well_done      TEXT COMMENT '做得好的地方',
    fuck_up        TEXT COMMENT '搞砸 / 踩坑的地方',
    next_time      TEXT COMMENT '下次改进',
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='每周复盘（秘书部）';

-- 4. 主动联系记录表（外交部）：联系对象、目的、结果、复盘
CREATE TABLE IF NOT EXISTS outreach_logs (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    target_person VARCHAR(100) NOT NULL COMMENT '联系对象',
    purpose       VARCHAR(255) COMMENT '联系目的',
    result        ENUM('成功', '被拒', '无回复') NOT NULL DEFAULT '无回复' COMMENT '联系结果',
    review        TEXT COMMENT '复盘总结',
    contacted_at  DATE COMMENT '联系日期',
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='主动联系记录（外交部）';

-- 5. 站点配置表：存放训练营周数、关于页与实践页的正文内容
--    config_value 用 TEXT，支持后台编辑的长文本 / HTML
CREATE TABLE IF NOT EXISTS site_configs (
    config_key   VARCHAR(50) PRIMARY KEY COMMENT '配置键，如 training_week',
    config_value TEXT COMMENT '配置值，可存放长文本 HTML'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='站点配置';
