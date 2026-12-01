-- 用途：多用户版 OPC 沙盘系统的全新表结构（ fresh install 用 ）。
-- 执行方式：mysql -u root -p opc_club < schema.sql
-- 老数据库请改用 migration.sql 升级，不要直接执行本文件。
-- 所有表统一 utf8mb4；每张业务表都带 user_id 外键，保证数据隔离。

-- 1. 用户表：登录 / 注册与数据归属
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE COMMENT '用户名，唯一',
    password_hash VARCHAR(255) NOT NULL COMMENT 'werkzeug 密码哈希',
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';

-- 2. 技能表（技术部）
CREATE TABLE IF NOT EXISTS skills (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT NOT NULL COMMENT '所属用户',
    skill_name VARCHAR(100) NOT NULL,
    category   ENUM('前端', '后端', '数据库', 'AI', '其他') NOT NULL DEFAULT '其他',
    note       TEXT,
    learned_at DATE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='技能清单（技术部）';

-- 3. 每周复盘表（秘书部）
CREATE TABLE IF NOT EXISTS weekly_logs (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT NOT NULL COMMENT '所属用户',
    week_number     INT NOT NULL,
    goal            TEXT,
    practice_record TEXT,
    well_done       TEXT,
    fuck_up         TEXT COMMENT '搞砸 / 踩坑的地方',
    next_time       TEXT,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='每周复盘（秘书部）';

-- 4. 主动联系记录表（外交部）
CREATE TABLE IF NOT EXISTS outreach_logs (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT NOT NULL COMMENT '所属用户',
    target_person VARCHAR(100) NOT NULL,
    purpose       VARCHAR(255),
    result        ENUM('成功', '被拒', '无回复') NOT NULL DEFAULT '无回复',
    review        TEXT,
    contacted_at  DATE,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='主动联系记录（外交部）';

-- 5. 站点配置表：复合主键 (user_id, config_key)，每个用户一套配置
CREATE TABLE IF NOT EXISTS site_configs (
    user_id      INT NOT NULL COMMENT '所属用户',
    config_key   VARCHAR(50) NOT NULL COMMENT '配置键，如 training_week',
    config_value TEXT COMMENT '配置值，可存放长文本 HTML',
    PRIMARY KEY (user_id, config_key),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='站点配置（按用户隔离）';

-- 6. 资金账户：一个用户一个账户，初始余额 1000
CREATE TABLE IF NOT EXISTS finance_accounts (
    user_id    INT NOT NULL PRIMARY KEY COMMENT '所属用户，一个用户一个账户',
    balance    DECIMAL(12, 2) NOT NULL DEFAULT 1000.00 COMMENT '可用余额',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资金账户';

-- 7. 采购单：status 草稿/待审批/已通过/已驳回，total_amount = 最低报价
CREATE TABLE IF NOT EXISTS purchase_orders (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT NOT NULL COMMENT '所属用户',
    item_name    VARCHAR(100) NOT NULL COMMENT '采购物品',
    status       ENUM('待审批', '已通过', '已驳回') NOT NULL DEFAULT '待审批',
    total_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00 COMMENT '按最低报价计算的金额',
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购单';

-- 8. 供应商报价：一个采购单可挂多条报价
CREATE TABLE IF NOT EXISTS purchase_quotes (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    order_id      INT NOT NULL COMMENT '所属采购单',
    supplier_name VARCHAR(100) NOT NULL COMMENT '供应商名称',
    price         DECIMAL(12, 2) NOT NULL COMMENT '报价',
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='供应商报价';
