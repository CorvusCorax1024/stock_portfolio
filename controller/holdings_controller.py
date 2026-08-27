# controller/holdings_controller.py
from model import Database, TransactionModel, CapitalModel


class HoldingsController:
    """持仓控制器"""
    
    def __init__(self):
        self.db = Database()
        self.transaction_model = TransactionModel(self.db)
        self.capital_model = CapitalModel(self.db)
    
    def get_holdings(self, symbol=None):
        """获取当前持仓"""
        # 获取所有交易的汇总
        sql = """
            SELECT 
                symbol,
                MAX(name) as name,
                SUM(CASE WHEN trade_type = 'BUY' THEN quantity ELSE -quantity END) as total_quantity,
                SUM(CASE WHEN trade_type = 'BUY' THEN quantity * price ELSE -quantity * price END) / 
                NULLIF(SUM(CASE WHEN trade_type = 'BUY' THEN quantity ELSE -quantity END), 0) as avg_cost
            FROM transactions
            GROUP BY symbol
            HAVING total_quantity > 0
        """
        if symbol:
            sql = f"SELECT * FROM ({sql}) t WHERE symbol = '{symbol.upper()}'"
        
        results = self.db.execute(sql)
        
        if not results:
            return []
        
        # 获取价格
        price_sql = "SELECT symbol, current_price FROM stock_prices"
        price_results = self.db.execute(price_sql)
        prices = {row[0]: float(row[1]) for row in (price_results or [])}
        
        name_sql = "SELECT symbol, name FROM stock_prices WHERE name IS NOT NULL"
        name_results = self.db.execute(name_sql)
        names = {row[0]: row[1] for row in (name_results or [])}
        
        holdings = []
        for row in results:
            symbol_code = row[0]
            current_price = prices.get(symbol_code, 0)
            stock_name = names.get(symbol_code, row[1] or '')
            
            total_qty = float(row[2])
            avg_cost = float(row[3])
            
            holdings.append({
                'symbol': symbol_code,
                'name': stock_name,
                'total_quantity': total_qty,
                'avg_cost': avg_cost,
                'current_price': current_price,
                'total_cost': total_qty * avg_cost,
                'total_value': total_qty * current_price if current_price else 0,
                'profit_loss': (total_qty * current_price) - (total_qty * avg_cost) if current_price else 0,
                'profit_loss_pct': ((current_price / avg_cost) - 1) * 100 if current_price and avg_cost > 0 else 0
            })
        
        return holdings
    
    def get_summary(self):
        """获取总览"""
        holdings = self.get_holdings()
        
        summary = {
            'total_stocks': len(holdings),
            'total_quantity': sum(h['total_quantity'] for h in holdings),
            'total_cost': sum(h['total_cost'] for h in holdings),
            'total_value': sum(h['total_value'] for h in holdings),
            'total_profit_loss': sum(h['profit_loss'] for h in holdings),
        }
        
        if summary['total_cost'] > 0:
            summary['total_profit_loss_pct'] = (summary['total_profit_loss'] / summary['total_cost']) * 100
        
        return summary