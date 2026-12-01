-- 用途：把单用户版（v1）数据库升级为多用户 + 采购模块。
-- 执行方式：mysql -u root -p opc_club < migration.sql
-- 重要：本脚本只执行一次；执行前请先备份：
--   mysqldump -u root -p opc_club > opc_club_backup.sql
-- 全新安装请直接用 schema.sql，不要执行本文件。

-- 1. 新建用户表，并把老 admin_users 迁移成用户（保留原 id，老数据 user_id=1 才能对上）
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';

INSERT INTO users (id, username, password_hash)
SELECT id, username, password_hash
FROM admin_users
WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.username = admin_users.username);

-- 2. 四张老业务表加 user_id，已有数据全部归到第一个用户（id=1）
--    若你的 MySQL 提示列已存在，说明迁移跑过，请跳过对应的 ALTER 语句。
ALTER TABLE skills        ADD COLUMN user_id INT NOT NULL DEFAULT 1 AFTER id;
ALTER TABLE weekly_logs   ADD COLUMN user_id INT NOT NULL DEFAULT 1 AFTER id;
ALTER TABLE outreach_logs ADD COLUMN user_id INT NOT NULL DEFAULT 1 AFTER id;
ALTER TABLE site_configs  ADD COLUMN user_id INT NOT NULL DEFAULT 1 AFTER config_key;

-- 3. site_configs 由单列主键改成 (user_id, config_key) 复合主键
ALTER TABLE site_configs DROP PRIMARY KEY, ADD PRIMARY KEY (user_id, config_key);

-- 4. 补外键约束，保证用户删除时其数据一并清理
ALTER TABLE skills        ADD CONSTRAINT fk_skills_user        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
ALTER TABLE weekly_logs   ADD CONSTRAINT fk_weekly_user        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
ALTER TABLE outreach_logs ADD CONSTRAINT fk_outreach_user      FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;
ALTER TABLE site_configs  ADD CONSTRAINT fk_site_configs_user  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- 5. 新建资金账户与采购模块三张表
CREATE TABLE IF NOT EXISTS finance_accounts (
    user_id    INT NOT NULL PRIMARY KEY,
    balance    DECIMAL(12, 2) NOT NULL DEFAULT 1000.00,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='资金账户';

CREATE TABLE IF NOT EXISTS purchase_orders (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT NOT NULL,
    item_name    VARCHAR(100) NOT NULL,
    status       ENUM('待审批', '已通过', '已驳回') NOT NULL DEFAULT '待审批',
    total_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购单';

CREATE TABLE IF NOT EXISTS purchase_quotes (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    order_id      INT NOT NULL,
    supplier_name VARCHAR(100) NOT NULL,
    price         DECIMAL(12, 2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='供应商报价';

-- 6. 给所有已有用户初始化 1000 元资金账户（重复执行不会重复插入）
INSERT INTO finance_accounts (user_id, balance)
SELECT id, 1000.00
FROM users
WHERE NOT EXISTS (SELECT 1 FROM finance_accounts f WHERE f.user_id = users.id);
