# database.py
import pymysql
from datetime import datetime
import sys
import os

# 获取当前目录
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

from config import DB_CONFIG


class Database:
    """数据库操作类"""
    
    def __init__(self):
        self.connection = None
        self.connect()
        self.init_database()
    
    def connect(self):
        """连接数据库"""
        try:
            self.connection = pymysql.connect(
                host=DB_CONFIG['host'],
                user=DB_CONFIG['user'],
                password=DB_CONFIG['password'],
                charset=DB_CONFIG['charset'],
                autocommit=True
            )
            print("✅ 数据库连接成功")
        except Exception as e:
            print(f"❌ 数据库连接失败: {e}")
            self.connection = None
    
    def init_database(self):
        """初始化数据库和表"""
        if not self.connection:
            return
        
        cursor = self.connection.cursor()
        
        # 创建数据库
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
        cursor.execute(f"USE {DB_CONFIG['database']}")
        
        # 创建交易记录表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL COMMENT '股票/ETF代码',
                name VARCHAR(100) COMMENT '名称',
                trade_type ENUM('BUY', 'SELL') NOT NULL COMMENT '交易类型: BUY买入/SELL卖出',
                quantity INT NOT NULL COMMENT '数量',
                price DECIMAL(10, 4) NOT NULL COMMENT '成交单价',
                commission DECIMAL(10, 4) DEFAULT 0 COMMENT '佣金/手续费',
                trade_date DATE NOT NULL COMMENT '交易日期',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
        """)
        
        # 创建持仓快照表（用于记录每日持仓）
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS portfolio_snapshot (
                id INT AUTO_INCREMENT PRIMARY KEY,
                snapshot_date DATE NOT NULL COMMENT '快照日期',
                symbol VARCHAR(20) NOT NULL COMMENT '股票/ETF代码',
                quantity INT NOT NULL COMMENT '持仓数量',
                avg_cost DECIMAL(10, 4) NOT NULL COMMENT '平均成本',
                current_price DECIMAL(10, 4) DEFAULT 0 COMMENT '当前价格',
                total_value DECIMAL(15, 4) DEFAULT 0 COMMENT '总市值',
                profit_loss DECIMAL(15, 4) DEFAULT 0 COMMENT '盈亏',
                profit_loss_pct DECIMAL(10, 4) DEFAULT 0 COMMENT '盈亏百分比',
                UNIQUE KEY uk_date_symbol (snapshot_date, symbol)
            )
        """)
        
        # 创建当前价格表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stock_prices (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL COMMENT '股票/ETF代码',
                current_price DECIMAL(10, 4) NOT NULL COMMENT '当前价格',
                update_date DATE NOT NULL COMMENT '更新日期',
                update_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_symbol (symbol)
            )
        """)
        
        cursor.close()
        print("✅ 数据库初始化完成")
    
    # ========== 交易记录操作 ==========
    
    def add_transaction(self, symbol, name, trade_type, quantity, price, 
                        commission=0, trade_date=None):
        """添加交易记录"""
        if not self.connection:
            return False, "数据库未连接"
        
        if trade_date is None:
            trade_date = datetime.now().strftime('%Y-%m-%d')
        
        # 如果是卖出，检查持仓是否足够
        if trade_type.upper() == 'SELL':
            holdings = self.get_current_holdings(symbol)
            if holdings and holdings[0]['total_quantity'] < quantity:
                return False, f"持仓不足！当前持有 {holdings[0]['total_quantity']} 股"
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            cursor.execute("""
                INSERT INTO transactions 
                (symbol, name, trade_type, quantity, price, commission, trade_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (symbol.upper(), name, trade_type.upper(), quantity, price, commission, trade_date))
            cursor.close()
            return True, "添加成功"
        except Exception as e:
            return False, f"添加失败: {e}"
    
    def get_transactions(self, symbol=None, start_date=None, end_date=None, limit=100):
        """获取交易记录"""
        if not self.connection:
            return []
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            sql = """
                SELECT id, symbol, name, trade_type, quantity, price, 
                       commission, trade_date, created_at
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
            
            cursor.execute(sql, params)
            results = cursor.fetchall()
            cursor.close()
            
            # 转换为字典列表
            columns = ['id', 'symbol', 'name', 'trade_type', 'quantity', 
                      'price', 'commission', 'trade_date', 'created_at']
            return [dict(zip(columns, row)) for row in results]
        except Exception as e:
            print(f"❌ 获取交易记录失败: {e}")
            return []
    
    def delete_transaction(self, transaction_id):
        """删除交易记录"""
        if not self.connection:
            return False, "数据库未连接"
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            cursor.execute("DELETE FROM transactions WHERE id = %s", (transaction_id,))
            cursor.close()
            return True, "删除成功"
        except Exception as e:
            return False, f"删除失败: {e}"
    
    # ========== 持仓计算 ==========
    
    def get_current_holdings(self, symbol=None):
        """获取当前持仓"""
        if not self.connection:
            return []
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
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
            
            cursor.execute(sql)
            results = cursor.fetchall()
            cursor.close()
            
            # 获取当前价格
            price_dict = self.get_all_prices()
            
            holdings = []
            for row in results:
                symbol_code = row[0]
                current_price = price_dict.get(symbol_code, 0)
                
                holding = {
                    'symbol': symbol_code,
                    'name': row[1] or '',
                    'total_quantity': float(row[2]),
                    'avg_cost': float(row[3]),
                    'current_price': current_price,
                    'total_cost': float(row[2]) * float(row[3]),
                    'total_value': float(row[2]) * current_price if current_price else 0,
                    'profit_loss': (float(row[2]) * current_price) - (float(row[2]) * float(row[3])) if current_price else 0,
                    'profit_loss_pct': ((current_price / float(row[3])) - 1) * 100 if current_price and float(row[3]) > 0 else 0
                }
                holdings.append(holding)
            
            return holdings
        except Exception as e:
            print(f"❌ 获取持仓失败: {e}")
            return []
    
    # ========== 价格管理 ==========
    
    def update_price(self, symbol, current_price):
        """更新股票当前价格"""
        if not self.connection:
            return False, "数据库未连接"
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            cursor.execute("""
                INSERT INTO stock_prices (symbol, current_price, update_date)
                VALUES (%s, %s, CURDATE())
                ON DUPLICATE KEY UPDATE 
                    current_price = %s,
                    update_date = CURDATE(),
                    update_time = CURRENT_TIMESTAMP
            """, (symbol.upper(), current_price, current_price))
            cursor.close()
            return True, "更新成功"
        except Exception as e:
            return False, f"更新失败: {e}"
    
    def get_all_prices(self):
        """获取所有股票当前价格"""
        if not self.connection:
            return {}
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            cursor.execute("SELECT symbol, current_price FROM stock_prices")
            results = cursor.fetchall()
            cursor.close()
            return {row[0]: float(row[1]) for row in results}
        except Exception as e:
            print(f"❌ 获取价格失败: {e}")
            return {}
    
    def get_price(self, symbol):
        """获取单个股票价格"""
        prices = self.get_all_prices()
        return prices.get(symbol.upper(), 0)
    
    # ========== 数据统计 ==========
    
    def get_summary(self):
        """获取总览统计数据"""
        holdings = self.get_current_holdings()
        
        summary = {
            'total_stocks': len(holdings),
            'total_quantity': sum(h['total_quantity'] for h in holdings),
            'total_cost': sum(h['total_cost'] for h in holdings),
            'total_value': sum(h['total_value'] for h in holdings),
            'total_profit_loss': sum(h['profit_loss'] for h in holdings),
            'total_profit_loss_pct': 0
        }
        
        if summary['total_cost'] > 0:
            summary['total_profit_loss_pct'] = (summary['total_profit_loss'] / summary['total_cost']) * 100
        
        # 获取总交易次数
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            cursor.execute("SELECT COUNT(*) FROM transactions")
            summary['total_trades'] = cursor.fetchone()[0]
            cursor.close()
        except:
            summary['total_trades'] = 0
        
        return summary
    
    def get_monthly_stats(self):
        """获取月度统计"""
        if not self.connection:
            return []
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            cursor.execute("""
                SELECT 
                    DATE_FORMAT(trade_date, '%Y-%m') as month,
                    SUM(CASE WHEN trade_type = 'BUY' THEN quantity * price ELSE 0 END) as buy_amount,
                    SUM(CASE WHEN trade_type = 'SELL' THEN quantity * price ELSE 0 END) as sell_amount,
                    COUNT(*) as trade_count
                FROM transactions
                GROUP BY DATE_FORMAT(trade_date, '%Y-%m')
                ORDER BY month DESC
                LIMIT 12
            """)
            results = cursor.fetchall()
            cursor.close()
            
            columns = ['month', 'buy_amount', 'sell_amount', 'trade_count']
            return [dict(zip(columns, row)) for row in results]
        except Exception as e:
            print(f"❌ 获取月度统计失败: {e}")
            return []
    
    # ========== 导入导出 ==========
    
    def export_to_csv(self, filepath):
        """导出交易记录到 CSV"""
        import csv
        
        transactions = self.get_transactions(limit=10000)
        if not transactions:
            return False, "没有数据可导出"
        
        try:
            with open(filepath, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=transactions[0].keys())
                writer.writeheader()
                writer.writerows(transactions)
            return True, f"导出成功: {filepath}"
        except Exception as e:
            return False, f"导出失败: {e}"
    
    def close(self):
        """关闭数据库连接"""
        if self.connection:
            self.connection.close()
            print("✅ 数据库连接已关闭")