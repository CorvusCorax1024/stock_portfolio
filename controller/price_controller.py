# controller/price_controller.py
from model import Database


class PriceController:
    """价格管理控制器"""
    
    def __init__(self):
        self.db = Database()
    
    def get_all_prices(self):
        """获取所有股票价格"""
        sql = """
            SELECT symbol, name, current_price, update_date
            FROM stock_prices
            ORDER BY symbol
        """
        results = self.db.execute(sql) or []
        if results:
            return [{'symbol': row[0], 'name': row[1] or '', 
                    'current_price': float(row[2]), 'update_date': row[3]} for row in results]
        return []
    
    def get_stock_list(self):
        """获取所有交易过的股票列表"""
        sql = """
            SELECT DISTINCT symbol, MAX(name) as name
            FROM transactions
            GROUP BY symbol
            ORDER BY symbol
        """
        results = self.db.execute(sql) or []
        return [{'symbol': row[0], 'name': row[1] or ''} for row in results]
    
    def update_price(self, symbol, current_price, name=None):
        """更新股票价格"""
        if name:
            sql = """
                INSERT INTO stock_prices (symbol, name, current_price, update_date)
                VALUES (%s, %s, %s, CURDATE())
                ON DUPLICATE KEY UPDATE 
                    name = VALUES(name),
                    current_price = VALUES(current_price),
                    update_date = CURDATE(),
                    update_time = CURRENT_TIMESTAMP
            """
            self.db.execute_update(sql, (symbol.upper(), name, current_price))
        else:
            sql = """
                INSERT INTO stock_prices (symbol, current_price, update_date)
                VALUES (%s, %s, CURDATE())
                ON DUPLICATE KEY UPDATE 
                    current_price = VALUES(current_price),
                    update_date = CURDATE(),
                    update_time = CURRENT_TIMESTAMP
            """
            self.db.execute_update(sql, (symbol.upper(), current_price))
        
        return True, "更新成功"
    
    def delete_price(self, symbol):
        """删除股票价格"""
        sql = "DELETE FROM stock_prices WHERE symbol = %s"
        self.db.execute_update(sql, (symbol.upper(),))
        return True, "删除成功"
    
    def get_price(self, symbol):
        """获取单个股票价格"""
        sql = "SELECT current_price FROM stock_prices WHERE symbol = %s"
        result = self.db.execute_one(sql, (symbol.upper(),))
        return float(result[0]) if result else None