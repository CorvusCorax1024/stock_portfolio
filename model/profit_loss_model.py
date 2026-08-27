# model/profit_loss_model.py
from .database import Database


class ProfitLossModel:
    """盈亏记录模型"""
    
    def __init__(self, db: Database):
        self.db = db
        self._init_table()
    
    def _init_table(self):
        """初始化盈亏记录表"""
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS profit_loss_records (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL,
                name VARCHAR(100),
                sell_transaction_id INT,
                buy_transaction_ids VARCHAR(500),
                sell_quantity INT NOT NULL,
                sell_price DECIMAL(10, 4) NOT NULL,
                buy_cost DECIMAL(15, 4) NOT NULL,
                sell_amount DECIMAL(15, 4) NOT NULL,
                profit_loss DECIMAL(15, 4) NOT NULL,
                profit_loss_pct DECIMAL(10, 4) NOT NULL,
                hold_days INT,
                sell_date DATE NOT NULL,
                realized_profit_loss DECIMAL(15, 4) DEFAULT 0,
                total_capital_after DECIMAL(15, 4) DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_symbol (symbol),
                INDEX idx_sell_date (sell_date)
            )
        """)
    
    def add(self, data):
        """添加盈亏记录"""
        sql = """
            INSERT INTO profit_loss_records 
            (symbol, name, sell_transaction_id, buy_transaction_ids, 
             sell_quantity, sell_price, buy_cost, sell_amount,
             profit_loss, profit_loss_pct, hold_days, sell_date,
             realized_profit_loss, total_capital_after)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        return self.db.execute_update(sql, (
            data['symbol'], data['name'], data['sell_transaction_id'], data['buy_transaction_ids'],
            data['sell_quantity'], data['sell_price'], data['buy_cost'], data['sell_amount'],
            data['profit_loss'], data['profit_loss_pct'], data['hold_days'], data['sell_date'],
            data['profit_loss'], data['total_capital_after']
        ))
    
    def get_all(self, symbol=None, start_date=None, end_date=None):
        """获取盈亏记录"""
        sql = """
            SELECT id, symbol, name, sell_transaction_id, buy_transaction_ids,
                   sell_quantity, sell_price, buy_cost, sell_amount,
                   profit_loss, profit_loss_pct, hold_days, sell_date, created_at
            FROM profit_loss_records
            WHERE 1=1
        """
        params = []
        
        if symbol:
            sql += " AND symbol = %s"
            params.append(symbol.upper())
        if start_date:
            sql += " AND sell_date >= %s"
            params.append(start_date)
        if end_date:
            sql += " AND sell_date <= %s"
            params.append(end_date)
        
        sql += " ORDER BY sell_date DESC, id DESC"
        
        results = self.db.execute(sql, params)
        if results:
            columns = ['id', 'symbol', 'name', 'sell_transaction_id', 'buy_transaction_ids',
                      'sell_quantity', 'sell_price', 'buy_cost', 'sell_amount',
                      'profit_loss', 'profit_loss_pct', 'hold_days', 'sell_date', 'created_at']
            return [dict(zip(columns, row)) for row in results]
        return []
    
    def get_summary(self):
        """获取盈亏汇总"""
        sql = """
            SELECT 
                COUNT(*) as total_trades,
                SUM(profit_loss) as total_profit_loss,
                SUM(CASE WHEN profit_loss > 0 THEN 1 ELSE 0 END) as win_count,
                SUM(CASE WHEN profit_loss < 0 THEN 1 ELSE 0 END) as loss_count,
                AVG(hold_days) as avg_hold_days,
                MAX(profit_loss) as max_profit,
                MIN(profit_loss) as max_loss
            FROM profit_loss_records
        """
        result = self.db.execute_one(sql)
        if result:
            return {
                'total_trades': result[0],
                'total_profit_loss': float(result[1]) if result[1] else 0,
                'win_count': result[2],
                'loss_count': result[3],
                'avg_hold_days': int(result[4]) if result[4] else 0,
                'max_profit': float(result[5]) if result[5] else 0,
                'max_loss': float(result[6]) if result[6] else 0,
                'win_rate': (result[2] / result[0] * 100) if result[0] > 0 else 0
            }
        return {}
    
    def delete_by_sell_transaction(self, sell_transaction_id):
        """根据卖出交易删除盈亏记录"""
        sql = "DELETE FROM profit_loss_records WHERE sell_transaction_id = %s"
        self.db.execute_update(sql, (sell_transaction_id,))
    
    def get_total_profit_loss_by_date(self, date):
        """获取截止日期的累计盈亏"""
        sql = "SELECT COALESCE(SUM(profit_loss), 0) FROM profit_loss_records WHERE sell_date <= %s"
        result = self.db.execute_one(sql, (date,))
        return result[0] if result else 0