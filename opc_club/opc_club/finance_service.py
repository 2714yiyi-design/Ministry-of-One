# 用途：采购业务服务层。把扣费、最低价计算等规则从路由里抽出来，方便未来接入 ML 预算预测。
"""采购业务服务层：所有金额用 Decimal，写操作用事务保证一致性。"""
from decimal import Decimal, InvalidOperation

from db import get_db

# 业务常量：初始资金与订单状态
INITIAL_BALANCE = Decimal('1000.00')
PENDING = '待审批'
APPROVED = '已通过'


class BusinessError(Exception):
    """业务规则校验失败；路由层捕获后转成 flash 提示。"""


def _fetch_one(sql, params=()):
    """服务层内部使用的单行查询。"""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def _fetch_all(sql, params=()):
    """服务层内部使用的多行查询。"""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def to_money(value):
    """把表单字符串转成两位小数金额；非法值或负数抛 BusinessError。"""
    try:
        amount = Decimal(str(value)).quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError, TypeError):
        raise BusinessError('金额格式不正确')
    if amount <= 0:
        raise BusinessError('金额必须大于 0')
    return amount


def ensure_account(user_id):
    """确保用户有资金账户；没有就按初始余额创建，返回账户字典。"""
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            'SELECT user_id, balance FROM finance_accounts WHERE user_id = %s',
            (user_id,),
        )
        account = cur.fetchone()
        if account is None:
            cur.execute(
                'INSERT INTO finance_accounts (user_id, balance) VALUES (%s, %s)',
                (user_id, INITIAL_BALANCE),
            )
            db.commit()
            account = {'user_id': user_id, 'balance': INITIAL_BALANCE}
    return account


def compute_lowest_price(quotes):
    """核心业务规则：最低报价即本次采购金额。
    quotes 形如 [{'supplier_name': 'A', 'price': Decimal('10.00')}, ...]
    未来接 ML 模型时，可在此函数旁边加预测逻辑，路由层无需改动。
    """
    if not quotes:
        raise BusinessError('请至少填写一条供应商报价')
    return min(q['price'] for q in quotes)


def get_lowest_quote(order_id):
    """返回某采购单的最低报价行（供应商 + 价格），供展示复用。"""
    return _fetch_one(
        '''SELECT supplier_name, price FROM purchase_quotes
           WHERE order_id = %s ORDER BY price ASC, id ASC LIMIT 1''',
        (order_id,),
    )


def parse_quotes(rows):
    """把表单的 (供应商, 报价) 二元组列表规范化；空行跳过，残缺行报错。"""
    result = []
    for supplier, price in rows:
        supplier = (supplier or '').strip()
        raw_price = (price or '').strip()
        if not supplier and not raw_price:
            continue
        if not supplier or not raw_price:
            raise BusinessError('供应商名称和报价要成对填写')
        result.append({'supplier_name': supplier, 'price': to_money(raw_price)})
    if not result:
        raise BusinessError('请至少填写一条供应商报价')
    return result


def create_purchase_order(user_id, item_name, quote_rows):
    """创建采购单 + 报价，按最低报价写入 total_amount，返回订单 id。"""
    item_name = (item_name or '').strip()
    if not item_name:
        raise BusinessError('请填写采购物品名称')

    quotes = parse_quotes(quote_rows)
    lowest = compute_lowest_price(quotes)

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute(
                '''INSERT INTO purchase_orders (user_id, item_name, status, total_amount)
                   VALUES (%s, %s, %s, %s)''',
                (user_id, item_name, PENDING, lowest),
            )
            order_id = cur.lastrowid
            for quote in quotes:
                cur.execute(
                    '''INSERT INTO purchase_quotes (order_id, supplier_name, price)
                       VALUES (%s, %s, %s)''',
                    (order_id, quote['supplier_name'], quote['price']),
                )
        db.commit()
    except Exception:
        db.rollback()  # 订单和报价要么全成功，要么全回滚
        raise
    return order_id


def list_orders(user_id):
    """列出当前用户的采购单，并用子查询带出最低报价供应商。"""
    return _fetch_all(
        '''SELECT o.id, o.item_name, o.status, o.total_amount, o.created_at,
                  (SELECT q.supplier_name FROM purchase_quotes q
                   WHERE q.order_id = o.id ORDER BY q.price ASC, q.id ASC LIMIT 1) AS lowest_supplier
           FROM purchase_orders o
           WHERE o.user_id = %s
           ORDER BY o.id DESC''',
        (user_id,),
    )


def get_dashboard(user_id):
    """看板汇总：余额、订单总数、待审批数、已通过数、累计支出。"""
    account = ensure_account(user_id)
    stats = _fetch_one(
        '''SELECT COUNT(*) AS total,
                  COALESCE(SUM(status = %s), 0) AS pending,
                  COALESCE(SUM(status = %s), 0) AS approved,
                  COALESCE(SUM(CASE WHEN status = %s THEN total_amount ELSE 0 END), 0) AS spent
           FROM purchase_orders WHERE user_id = %s''',
        (PENDING, APPROVED, APPROVED, user_id),
    )
    return {
        'balance': account['balance'],
        'total': stats['total'],
        'pending': stats['pending'],
        'approved': stats['approved'],
        'spent': stats['spent'],
    }


def approve_purchase_order(user_id, order_id):
    """审批通过并扣费：事务内校验归属、状态、余额，成功后返回新余额。"""
    db = get_db()
    try:
        with db.cursor() as cur:
            # FOR UPDATE 锁住订单与账户行，防止并重复扣费
            cur.execute(
                '''SELECT id, status, total_amount FROM purchase_orders
                   WHERE id = %s AND user_id = %s FOR UPDATE''',
                (order_id, user_id),
            )
            order = cur.fetchone()
            if order is None:
                raise BusinessError('采购单不存在或不属于你')
            if order['status'] != PENDING:
                raise BusinessError('该采购单已处理，不能重复审批')

            cur.execute(
                'SELECT balance FROM finance_accounts WHERE user_id = %s FOR UPDATE',
                (user_id,),
            )
            account = cur.fetchone()
            if account is None:
                raise BusinessError('资金账户不存在，请联系管理员')

            balance = Decimal(str(account['balance']))
            amount = Decimal(str(order['total_amount']))
            if balance < amount:
                raise BusinessError('余额不足，无法审批该采购单')
            new_balance = balance - amount

            cur.execute(
                'UPDATE finance_accounts SET balance = %s WHERE user_id = %s',
                (new_balance, user_id),
            )
            cur.execute(
                'UPDATE purchase_orders SET status = %s WHERE id = %s',
                (APPROVED, order_id),
            )
        db.commit()
        return new_balance
    except Exception:
        db.rollback()  # 任一环节失败，扣费与状态变更一起回滚
        raise
