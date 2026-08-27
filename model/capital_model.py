# model/capital_model.py
from datetime import datetime, timedelta
from decimal import Decimal
from .database import Database


class CapitalModel:
    """资金管理模型"""
    
    def __init__(self, db: Database):
        self.db = db
        self._init_table()
    
    def _init_table(self):
        """初始化资金记录表"""
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS capital_records (
                id INT AUTO_INCREMENT PRIMARY KEY,
                record_date DATE NOT NULL,
                total_capital DECIMAL(15, 4) NOT NULL,
                cash_balance DECIMAL(15, 4) NOT NULL,
                stock_value DECIMAL(15, 4) NOT NULL,
                total_profit_loss DECIMAL(15, 4) NOT NULL,
                daily_profit_loss DECIMAL(15, 4) DEFAULT 0,
                daily_return_pct DECIMAL(10, 4) DEFAULT 0,
                total_return_pct DECIMAL(10, 4) DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_date (record_date)
            )
        """)
    
    def save(self, data):
        """保存资金记录"""
        # 确保所有值都是 float 或 Decimal
        total_capital = float(data['total_capital'])
        cash_balance = float(data['cash_balance'])
        stock_value = float(data['stock_value'])
        total_profit_loss = float(data['total_profit_loss'])
        daily_profit_loss = float(data.get('daily_profit_loss', 0))
        daily_return_pct = float(data.get('daily_return_pct', 0))
        total_return_pct = float(data.get('total_return_pct', 0))
        
        sql = """
            INSERT INTO capital_records 
            (record_date, total_capital, cash_balance, stock_value,
             total_profit_loss, daily_profit_loss, daily_return_pct, total_return_pct)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                total_capital = VALUES(total_capital),
                cash_balance = VALUES(cash_balance),
                stock_value = VALUES(stock_value),
                total_profit_loss = VALUES(total_profit_loss),
                daily_profit_loss = VALUES(daily_profit_loss),
                daily_return_pct = VALUES(daily_return_pct),
                total_return_pct = VALUES(total_return_pct)
        """
        self.db.execute_update(sql, (
            data['record_date'], total_capital, cash_balance, stock_value,
            total_profit_loss, daily_profit_loss, daily_return_pct, total_return_pct
        ))
    
    def get_latest(self):
        """获取最新资金记录"""
        sql = """
            SELECT total_capital, cash_balance, stock_value, total_profit_loss
            FROM capital_records
            ORDER BY record_date DESC LIMIT 1
        """
        result = self.db.execute_one(sql)
        if result:
            return {
                'total_capital': float(result[0]),
                'cash_balance': float(result[1]),
                'stock_value': float(result[2]),
                'total_profit_loss': float(result[3])
            }
        return {}
    
    def get_previous(self, date):
        """获取前一天的记录"""
        prev_date = (datetime.strptime(date, '%Y-%m-%d') - timedelta(days=1)).strftime('%Y-%m-%d')
        sql = """
            SELECT total_capital FROM capital_records 
            WHERE record_date <= %s 
            ORDER BY record_date DESC LIMIT 1
        """
        result = self.db.execute_one(sql, (prev_date,))
        return float(result[0]) if result else None
    
    def get_records(self, start_date=None, end_date=None, limit=365):
        """获取资金记录列表"""
        sql = """
            SELECT record_date, total_capital, cash_balance, stock_value,
                   total_profit_loss, daily_profit_loss, daily_return_pct, total_return_pct
            FROM capital_records
            WHERE 1=1
        """
        params = []
        
        if start_date:
            sql += " AND record_date >= %s"
            params.append(start_date)
        if end_date:
            sql += " AND record_date <= %s"
            params.append(end_date)
        
        sql += " ORDER BY record_date DESC LIMIT %s"
        params.append(limit)
        
        results = self.db.execute(sql, params)
        if results:
            columns = ['record_date', 'total_capital', 'cash_balance', 'stock_value',
                      'total_profit_loss', 'daily_profit_loss', 'daily_return_pct', 'total_return_pct']
            records = []
            for row in results:
                record = dict(zip(columns, row))
                # 转换为 float
                for key in ['total_capital', 'cash_balance', 'stock_value', 
                           'total_profit_loss', 'daily_profit_loss', 'daily_return_pct', 'total_return_pct']:
                    record[key] = float(record[key]) if record[key] else 0
                if isinstance(record['record_date'], datetime):
                    record['record_date'] = record['record_date'].strftime('%Y-%m-%d')
                records.append(record)
            return records
        return []
    
    def get_summary(self):
        """获取资金汇总"""
        latest = self.get_latest()
        
        # 获取总盈亏
        sql = """
            SELECT 
                COALESCE(SUM(profit_loss), 0) as total_pl,
                COALESCE(SUM(CASE WHEN profit_loss > 0 THEN profit_loss ELSE 0 END), 0) as total_win,
                COALESCE(SUM(CASE WHEN profit_loss < 0 THEN profit_loss ELSE 0 END), 0) as total_loss,
                COUNT(*) as total_trades
            FROM profit_loss_records
        """
        result = self.db.execute_one(sql)
        
        summary = {
            'total_capital': 0,
            'cash_balance': 0,
            'stock_value': 0,
            'total_profit_loss': 0
        }
        
        if latest:
            summary.update(latest)
        
        if result:
            summary['total_pl'] = float(result[0]) if result[0] else 0
            summary['total_win'] = float(result[1]) if result[1] else 0
            summary['total_loss'] = float(result[2]) if result[2] else 0
            summary['total_trades'] = result[3]
            
            win = abs(summary['total_win'])
            loss = abs(summary['total_loss'])
            summary['win_rate'] = (win / (win + loss) * 100) if (win + loss) > 0 else 0
        
        return summary