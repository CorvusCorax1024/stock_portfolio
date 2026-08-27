# model/transaction_model.py
from datetime import datetime
from .database import Database


class TransactionModel:
    """交易记录模型"""
    
    def __init__(self, db: Database):
        self.db = db
        self._init_table()
    
    def _init_table(self):
        """初始化交易记录表"""
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL,
                name VARCHAR(100),
                trade_type ENUM('BUY', 'SELL') NOT NULL,
                quantity INT NOT NULL,
                price DECIMAL(10, 4) NOT NULL,
                commission DECIMAL(10, 4) DEFAULT 0,
                trade_date DATE NOT NULL,
                is_closed TINYINT DEFAULT 0,
                profit_loss_id INT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
        """)
    
    def add(self, symbol, name, trade_type, quantity, price, commission=0, trade_date=None):
        """添加交易"""
        if trade_date is None:
            trade_date = datetime.now().strftime('%Y-%m-%d')
        
        sql = """
            INSERT INTO transactions 
            (symbol, name, trade_type, quantity, price, commission, trade_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        return self.db.execute_update(sql, (symbol.upper(), name, trade_type.upper(), 
                                            quantity, price, commission, trade_date))
    
    def get(self, transaction_id):
        """获取单条交易"""
        sql = "SELECT * FROM transactions WHERE id = %s"
        result = self.db.execute(sql, (transaction_id,))
        if result:
            columns = ['id', 'symbol', 'name', 'trade_type', 'quantity', 'price', 
                      'commission', 'trade_date', 'is_closed', 'profit_loss_id', 'created_at', 'updated_at']
            return dict(zip(columns, result[0]))
        return None
    
    def get_all(self, symbol=None, start_date=None, end_date=None, limit=100):
        """获取交易列表"""
        sql = """
            SELECT id, symbol, name, trade_type, quantity, price, 
                   commission, trade_date, is_closed, profit_loss_id, created_at
            FROM transactions
            WHERE 1=1
        """
        params = []
        
        if symbol:
            sql += " AND symbol = %s"
            params.append(symbol.upper())
        if start_date:
            sql += " AND trade_date >= %s"
            params.append(start_date)
        if end_date:
            sql += " AND trade_date <= %s"
            params.append(end_date)
        
        sql += " ORDER BY trade_date DESC, id DESC LIMIT %s"
        params.append(limit)
        
        results = self.db.execute(sql, params)
        if results:
            columns = ['id', 'symbol', 'name', 'trade_type', 'quantity', 'price', 
                      'commission', 'trade_date', 'is_closed', 'profit_loss_id', 'created_at']
            return [dict(zip(columns, row)) for row in results]
        return []
    
    def update(self, transaction_id, symbol, name, trade_type, quantity, price, commission, trade_date):
        """更新交易"""
        sql = """
            UPDATE transactions 
            SET symbol = %s, name = %s, trade_type = %s, quantity = %s, 
                price = %s, commission = %s, trade_date = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
        """
        return self.db.execute_update(sql, (symbol.upper(), name, trade_type.upper(), 
                                            quantity, price, commission, trade_date, transaction_id))
    
    def delete(self, transaction_id):
        """删除交易"""
        sql = "DELETE FROM transactions WHERE id = %s"
        self.db.execute_update(sql, (transaction_id,))
    
    def get_closed_status(self, transaction_id):
        """获取平仓状态"""
        sql = "SELECT is_closed, profit_loss_id FROM transactions WHERE id = %s"
        result = self.db.execute(sql, (transaction_id,))
        return result[0] if result else None
    
    def mark_closed(self, transaction_id, profit_loss_id):
        """标记为已平仓"""
        sql = "UPDATE transactions SET is_closed = 1, profit_loss_id = %s WHERE id = %s"
        self.db.execute_update(sql, (profit_loss_id, transaction_id))
    
    def get_buy_records(self, symbol):
        """获取未平仓的买入记录"""
        sql = """
            SELECT id, quantity, price, trade_date
            FROM transactions
            WHERE symbol = %s AND trade_type = 'BUY'
            AND (is_closed = 0 OR is_closed IS NULL)
            ORDER BY trade_date ASC, id ASC
        """
        return self.db.execute(sql, (symbol.upper(),))
    
    def update_quantity(self, transaction_id, quantity):
        """更新交易数量"""
        sql = "UPDATE transactions SET quantity = %s WHERE id = %s"
        self.db.execute_update(sql, (quantity, transaction_id))