# database.py
import pymysql
from datetime import datetime, timedelta
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

from config import DB_CONFIG


class Database:
    """数据库操作类 - 完整版"""
    
    def __init__(self):
        self.connection = None
        self.connect()
        self.init_database()
    
    def connect(self):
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
        if not self.connection:
            return
        
        cursor = self.connection.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
        cursor.execute(f"USE {DB_CONFIG['database']}")
        
        # 交易记录表
        cursor.execute("""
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
        
        # 盈亏记录表
        cursor.execute("""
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
        
        # 资金记录表
        cursor.execute("""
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
        
        # 价格表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stock_prices (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL,
                name VARCHAR(100),
                current_price DECIMAL(10, 4) NOT NULL,
                update_date DATE NOT NULL,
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
            
            if trade_type.upper() == 'SELL':
                transaction_id = cursor.lastrowid
                self.calculate_profit_loss(symbol, transaction_id, quantity, price, trade_date)
                self.update_capital_record(trade_date)
            
            cursor.close()
            return True, "添加成功"
        except Exception as e:
            return False, f"添加失败: {e}"
    
    def update_transaction(self, transaction_id, symbol, name, trade_type, 
                           quantity, price, commission, trade_date):
        """修改交易记录"""
        if not self.connection:
            return False, "数据库未连接"
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            cursor.execute("SELECT * FROM transactions WHERE id = %s", (transaction_id,))
            old_trans = cursor.fetchone()
            if not old_trans:
                return False, "交易记录不存在"
            
            if trade_type.upper() == 'SELL':
                holdings = self.get_current_holdings_excluding(symbol, transaction_id)
                if holdings and holdings[0]['total_quantity'] < quantity:
                    return False, f"持仓不足！当前持有 {holdings[0]['total_quantity']} 股"
            
            cursor.execute("""
                UPDATE transactions 
                SET symbol = %s, name = %s, trade_type = %s, quantity = %s, 
                    price = %s, commission = %s, trade_date = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            """, (symbol.upper(), name, trade_type.upper(), quantity, price, commission, trade_date, transaction_id))
            
            if old_trans[3] == 'SELL':
                cursor.execute("DELETE FROM profit_loss_records WHERE sell_transaction_id = %s", (transaction_id,))
                cursor.execute("UPDATE transactions SET is_closed = 0, profit_loss_id = NULL WHERE id = %s", (transaction_id,))
            
            if trade_type.upper() == 'SELL':
                self.calculate_profit_loss(symbol, transaction_id, quantity, price, trade_date)
                self.update_capital_record(trade_date)
            
            cursor.close()
            return True, "修改成功"
        except Exception as e:
            return False, f"修改失败: {e}"
    
    def delete_transaction(self, transaction_id):
        """删除交易记录"""
        if not self.connection:
            return False, "数据库未连接"
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            cursor.execute("SELECT trade_type, profit_loss_id, trade_date FROM transactions WHERE id = %s", (transaction_id,))
            trans = cursor.fetchone()
            
            if trans and trans[0] == 'SELL' and trans[1]:
                cursor.execute("DELETE FROM profit_loss_records WHERE id = %s", (trans[1],))
            
            cursor.execute("DELETE FROM transactions WHERE id = %s", (transaction_id,))
            
            if trans:
                self.update_capital_record(trans[2] if trans[2] else datetime.now().strftime('%Y-%m-%d'))
            
            cursor.close()
            return True, "删除成功"
        except Exception as e:
            return False, f"删除失败: {e}"
    
    def get_transactions(self, symbol=None, start_date=None, end_date=None, limit=100):
        """获取交易记录"""
        if not self.connection:
            return []
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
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
            
            cursor.execute(sql, params)
            results = cursor.fetchall()
            cursor.close()
            
            columns = ['id', 'symbol', 'name', 'trade_type', 'quantity', 
                      'price', 'commission', 'trade_date', 'is_closed', 'profit_loss_id', 'created_at']
            return [dict(zip(columns, row)) for row in results]
        except Exception as e:
            print(f"❌ 获取交易记录失败: {e}")
            return []
    
    # ========== 盈亏计算 ==========
    
    def calculate_profit_loss(self, symbol, sell_transaction_id, sell_quantity, sell_price, sell_date):
        """计算并记录盈亏 (FIFO)"""
        if not self.connection:
            return False, "数据库未连接"
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            cursor.execute("""
                SELECT id, quantity, price, trade_date
                FROM transactions
                WHERE symbol = %s AND trade_type = 'BUY'
                AND (is_closed = 0 OR is_closed IS NULL)
                ORDER BY trade_date ASC, id ASC
            """, (symbol.upper(),))
            
            buy_records = cursor.fetchall()
            
            if not buy_records:
                return False, "没有可用的买入记录"
            
            remaining_sell = sell_quantity
            total_buy_cost = 0
            buy_ids = []
            total_hold_days = 0
            buy_count = 0
            
            for buy_id, buy_qty, buy_price, buy_date in buy_records:
                if remaining_sell <= 0:
                    break
                
                used_qty = min(buy_qty, remaining_sell)
                cost = used_qty * buy_price
                total_buy_cost += cost
                buy_ids.append(str(buy_id))
                
                if isinstance(sell_date, str):
                    sell_date_obj = datetime.strptime(sell_date, '%Y-%m-%d').date()
                else:
                    sell_date_obj = sell_date
                
                hold_days = (sell_date_obj - buy_date).days
                total_hold_days += hold_days * used_qty
                buy_count += used_qty
                
                remaining_sell -= used_qty
                
                if used_qty >= buy_qty:
                    cursor.execute("UPDATE transactions SET is_closed = 1 WHERE id = %s", (buy_id,))
                else:
                    new_quantity = buy_qty - used_qty
                    cursor.execute("UPDATE transactions SET quantity = %s WHERE id = %s", (new_quantity, buy_id))
            
            sell_amount = sell_quantity * sell_price
            profit_loss = sell_amount - total_buy_cost
            profit_loss_pct = (profit_loss / total_buy_cost) * 100 if total_buy_cost > 0 else 0
            avg_hold_days = total_hold_days // buy_count if buy_count > 0 else 0
            
            cursor.execute("SELECT name FROM transactions WHERE symbol = %s LIMIT 1", (symbol.upper(),))
            name_result = cursor.fetchone()
            stock_name = name_result[0] if name_result else ''
            
            total_capital_after = self.calculate_total_capital()
            
            cursor.execute("""
                INSERT INTO profit_loss_records 
                (symbol, name, sell_transaction_id, buy_transaction_ids, 
                 sell_quantity, sell_price, buy_cost, sell_amount,
                 profit_loss, profit_loss_pct, hold_days, sell_date,
                 realized_profit_loss, total_capital_after)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (symbol.upper(), stock_name, sell_transaction_id, ','.join(buy_ids),
                  sell_quantity, sell_price, total_buy_cost, sell_amount,
                  profit_loss, profit_loss_pct, avg_hold_days, sell_date,
                  profit_loss, total_capital_after))
            
            profit_loss_id = cursor.lastrowid
            
            cursor.execute("""
                UPDATE transactions SET is_closed = 1, profit_loss_id = %s 
                WHERE id = %s
            """, (profit_loss_id, sell_transaction_id))
            
            cursor.close()
            return True, f"盈亏计算完成: {profit_loss:+.2f}"
            
        except Exception as e:
            return False, f"盈亏计算失败: {e}"
    
    def get_profit_loss_records(self, symbol=None, start_date=None, end_date=None):
        """获取盈亏记录"""
        if not self.connection:
            return []
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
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
            
            cursor.execute(sql, params)
            results = cursor.fetchall()
            cursor.close()
            
            columns = ['id', 'symbol', 'name', 'sell_transaction_id', 'buy_transaction_ids',
                      'sell_quantity', 'sell_price', 'buy_cost', 'sell_amount',
                      'profit_loss', 'profit_loss_pct', 'hold_days', 'sell_date', 'created_at']
            return [dict(zip(columns, row)) for row in results]
        except Exception as e:
            print(f"❌ 获取盈亏记录失败: {e}")
            return []
    
    def get_profit_loss_summary(self):
        """获取盈亏汇总"""
        if not self.connection:
            return {}
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_trades,
                    SUM(profit_loss) as total_profit_loss,
                    SUM(CASE WHEN profit_loss > 0 THEN 1 ELSE 0 END) as win_count,
                    SUM(CASE WHEN profit_loss < 0 THEN 1 ELSE 0 END) as loss_count,
                    AVG(hold_days) as avg_hold_days,
                    MAX(profit_loss) as max_profit,
                    MIN(profit_loss) as max_loss
                FROM profit_loss_records
            """)
            result = cursor.fetchone()
            cursor.close()
            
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
        except Exception as e:
            print(f"❌ 获取盈亏汇总失败: {e}")
            return {}
    
    # ========== 资金管理 ==========
    
    def calculate_total_capital(self):
        """计算当前总资产"""
        if not self.connection:
            return 0
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            cursor.execute("SELECT COALESCE(SUM(profit_loss), 0) FROM profit_loss_records")
            cash_balance = cursor.fetchone()[0] or 0
            
            holdings = self.get_current_holdings()
            stock_value = sum(h['total_value'] for h in holdings)
            
            cursor.close()
            return cash_balance + stock_value
            
        except Exception as e:
            print(f"❌ 计算总资产失败: {e}")
            return 0
    
    def update_capital_record(self, record_date=None):
        """更新资金记录"""
        if not self.connection:
            return False, "数据库未连接"
        
        if record_date is None:
            record_date = datetime.now().strftime('%Y-%m-%d')
        elif isinstance(record_date, datetime):
            record_date = record_date.strftime('%Y-%m-%d')
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            holdings = self.get_current_holdings()
            stock_value = sum(h['total_value'] for h in holdings)
            
            cursor.execute("""
                SELECT COALESCE(SUM(profit_loss), 0) 
                FROM profit_loss_records
                WHERE sell_date <= %s
            """, (record_date,))
            cash_balance = cursor.fetchone()[0] or 0
            
            total_capital = cash_balance + stock_value
            total_profit_loss = cash_balance
            
            prev_date = (datetime.strptime(record_date, '%Y-%m-%d') - timedelta(days=1)).strftime('%Y-%m-%d')
            cursor.execute("""
                SELECT total_capital FROM capital_records 
                WHERE record_date <= %s 
                ORDER BY record_date DESC LIMIT 1
            """, (prev_date,))
            prev_record = cursor.fetchone()
            
            daily_profit_loss = 0
            daily_return_pct = 0
            if prev_record and prev_record[0] > 0:
                daily_profit_loss = total_capital - prev_record[0]
                daily_return_pct = (daily_profit_loss / prev_record[0]) * 100
            
            cursor.execute("""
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
            """, (record_date, total_capital, cash_balance, stock_value,
                  total_profit_loss, daily_profit_loss, daily_return_pct, total_profit_loss))
            
            cursor.close()
            return True, f"资金记录更新成功: {record_date}"
            
        except Exception as e:
            print(f"❌ 更新资金记录失败: {e}")
            return False, f"更新失败: {e}"
    
    def get_capital_records(self, start_date=None, end_date=None, limit=365):
        """获取资金记录"""
        if not self.connection:
            return []
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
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
            
            cursor.execute(sql, params)
            results = cursor.fetchall()
            cursor.close()
            
            columns = ['record_date', 'total_capital', 'cash_balance', 'stock_value',
                      'total_profit_loss', 'daily_profit_loss', 'daily_return_pct', 'total_return_pct']
            records = [dict(zip(columns, row)) for row in results]
            
            for record in records:
                if isinstance(record['record_date'], datetime):
                    record['record_date'] = record['record_date'].strftime('%Y-%m-%d')
            
            return records
            
        except Exception as e:
            print(f"❌ 获取资金记录失败: {e}")
            return []
    
    def get_capital_summary(self):
        """获取资金汇总"""
        if not self.connection:
            return {}
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            cursor.execute("""
                SELECT total_capital, cash_balance, stock_value, total_profit_loss
                FROM capital_records
                ORDER BY record_date DESC LIMIT 1
            """)
            latest = cursor.fetchone()
            
            cursor.execute("""
                SELECT 
                    COALESCE(SUM(profit_loss), 0) as total_pl,
                    COALESCE(SUM(CASE WHEN profit_loss > 0 THEN profit_loss ELSE 0 END), 0) as total_win,
                    COALESCE(SUM(CASE WHEN profit_loss < 0 THEN profit_loss ELSE 0 END), 0) as total_loss,
                    COUNT(*) as total_trades
                FROM profit_loss_records
            """)
            pl_summary = cursor.fetchone()
            
            cursor.close()
            
            return {
                'total_capital': float(latest[0]) if latest else 0,
                'cash_balance': float(latest[1]) if latest else 0,
                'stock_value': float(latest[2]) if latest else 0,
                'total_profit_loss': float(latest[3]) if latest else 0,
                'total_pl': float(pl_summary[0]) if pl_summary else 0,
                'total_win': float(pl_summary[1]) if pl_summary else 0,
                'total_loss': float(pl_summary[2]) if pl_summary else 0,
                'total_trades': pl_summary[3] if pl_summary else 0,
                'win_rate': (pl_summary[1] / (pl_summary[1] + abs(pl_summary[2] if pl_summary[2] else 0)) * 100) if pl_summary and (pl_summary[1] + abs(pl_summary[2] or 0)) > 0 else 0
            }
            
        except Exception as e:
            print(f"❌ 获取资金汇总失败: {e}")
            return {}
    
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
            
            price_dict = self.get_all_prices()
            name_dict = self.get_all_names()
            
            holdings = []
            for row in results:
                symbol_code = row[0]
                current_price = price_dict.get(symbol_code, 0)
                stock_name = name_dict.get(symbol_code, row[1] or '')
                
                holding = {
                    'symbol': symbol_code,
                    'name': stock_name,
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
    
    def get_current_holdings_excluding(self, symbol, exclude_transaction_id):
        """获取持仓（排除某个交易记录）"""
        if not self.connection:
            return []
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            holdings = self.get_current_holdings(symbol)
            
            if not holdings:
                return []
            
            cursor.execute("""
                SELECT trade_type, quantity, price
                FROM transactions
                WHERE id = %s
            """, (exclude_transaction_id,))
            excluded = cursor.fetchone()
            
            if excluded:
                if excluded[0] == 'BUY':
                    holdings[0]['total_quantity'] -= excluded[1]
                elif excluded[0] == 'SELL':
                    holdings[0]['total_quantity'] += excluded[1]
            
            cursor.close()
            return holdings if holdings[0]['total_quantity'] > 0 else []
        except Exception as e:
            print(f"❌ 获取持仓失败: {e}")
            return []
    
    # ========== 价格管理 ==========
    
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
    
    def get_all_names(self):
        """获取所有股票名称"""
        if not self.connection:
            return {}
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            cursor.execute("SELECT symbol, name FROM stock_prices WHERE name IS NOT NULL")
            results = cursor.fetchall()
            cursor.close()
            return {row[0]: row[1] for row in results}
        except Exception as e:
            print(f"❌ 获取名称失败: {e}")
            return {}
    
    def update_price(self, symbol, current_price, name=None):
        """更新股票价格"""
        if not self.connection:
            return False, "数据库未连接"
        
        try:
            cursor = self.connection.cursor()
            cursor.execute(f"USE {DB_CONFIG['database']}")
            
            if name:
                cursor.execute("""
                    INSERT INTO stock_prices (symbol, name, current_price, update_date)
                    VALUES (%s, %s, %s, CURDATE())
                    ON DUPLICATE KEY UPDATE 
                        name = VALUES(name),
                        current_price = VALUES(current_price),
                        update_date = CURDATE(),
                        update_time = CURRENT_TIMESTAMP
                """, (symbol.upper(), name, current_price))
            else:
                cursor.execute("""
                    INSERT INTO stock_prices (symbol, current_price, update_date)
                    VALUES (%s, %s, CURDATE())
                    ON DUPLICATE KEY UPDATE 
                        current_price = VALUES(current_price),
                        update_date = CURDATE(),
                        update_time = CURRENT_TIMESTAMP
                """, (symbol.upper(), current_price))
            
            cursor.close()
            return True, "更新成功"
        except Exception as e:
            return False, f"更新失败: {e}"
    
    # ========== 统计和导出 ==========
    
    def get_summary(self):
        """获取总览统计"""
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
    
    def export_to_csv(self, filepath):
        """导出交易记录到 CSV"""
        import csv
        
        transactions = self.get_transactions(limit=10000)
        if not transactions:
            return False, "没有数据可导出"
        
        try:
            with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=transactions[0].keys())
                writer.writeheader()
                writer.writerows(transactions)
           