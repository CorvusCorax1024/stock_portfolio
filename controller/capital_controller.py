# controller/capital_controller.py
from datetime import datetime, timedelta
from decimal import Decimal
from model import Database, CapitalModel


class CapitalController:
    """资金控制器"""
    
    def __init__(self):
        self.db = Database()
        self.capital_model = CapitalModel(self.db)
    
    def update(self, record_date=None):
        """更新资金记录"""
        if record_date is None:
            record_date = datetime.now().strftime('%Y-%m-%d')
        elif isinstance(record_date, datetime):
            record_date = record_date.strftime('%Y-%m-%d')
        
        # 计算当前资产
        holdings = self._get_holdings()
        stock_value = sum(h['total_value'] for h in holdings)
        
        # 计算现金余额（转换为 float）
        cash_sql = "SELECT COALESCE(SUM(profit_loss), 0) FROM profit_loss_records WHERE sell_date <= %s"
        cash_result = self.db.execute_one(cash_sql, (record_date,))
        cash_balance = float(cash_result[0]) if cash_result else 0.0
        
        total_capital = cash_balance + float(stock_value)
        total_profit_loss = cash_balance
        
        # 获取前一天数据
        prev_capital = self.capital_model.get_previous(record_date)
        
        daily_profit_loss = 0
        daily_return_pct = 0
        if prev_capital and float(prev_capital) > 0:
            daily_profit_loss = total_capital - float(prev_capital)
            daily_return_pct = (daily_profit_loss / float(prev_capital)) * 100
        
        # 保存
        data = {
            'record_date': record_date,
            'total_capital': total_capital,
            'cash_balance': cash_balance,
            'stock_value': float(stock_value),
            'total_profit_loss': total_profit_loss,
            'daily_profit_loss': daily_profit_loss,
            'daily_return_pct': daily_return_pct,
            'total_return_pct': total_profit_loss
        }
        
        self.capital_model.save(data)
        return True, f"资金记录更新成功: {record_date}"
    
    def get_records(self, start_date=None, end_date=None, limit=365):
        """获取资金记录"""
        return self.capital_model.get_records(start_date, end_date, limit)
    
    def get_summary(self):
        """获取资金汇总"""
        return self.capital_model.get_summary()
    
    def _get_holdings(self):
        """获取持仓计算市值"""
        sql = """
            SELECT 
                symbol,
                SUM(CASE WHEN trade_type = 'BUY' THEN quantity ELSE -quantity END) as total_quantity
            FROM transactions
            GROUP BY symbol
            HAVING total_quantity > 0
        """
        results = self.db.execute(sql) or []
        
        # 获取价格
        price_sql = "SELECT symbol, current_price FROM stock_prices"
        price_results = self.db.execute(price_sql) or []
        prices = {row[0]: float(row[1]) for row in price_results}
        
        holdings = []
        for row in results:
            qty = float(row[1])
            current_price = prices.get(row[0], 0)
            holdings.append({
                'symbol': row[0],
                'total_quantity': qty,
                'total_value': qty * current_price if current_price else 0
            })
        
        return holdings