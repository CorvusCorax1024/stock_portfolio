# migrate_full.py
import pymysql
from config import DB_CONFIG

def migrate_database():
    """完整数据库迁移 - 创建所有表和字段"""
    try:
        conn = pymysql.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            charset=DB_CONFIG['charset'],
            autocommit=True
        )
        cursor = conn.cursor()
        
        # 创建数据库（如果不存在）
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
        cursor.execute(f"USE {DB_CONFIG['database']}")
        print(f"✅ 使用数据库: {DB_CONFIG['database']}")
        
        # ============================================================
        # 1. 创建交易记录表 transactions
        # ============================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL COMMENT '股票/ETF代码',
                name VARCHAR(100) COMMENT '股票名称',
                trade_type ENUM('BUY', 'SELL') NOT NULL COMMENT '交易类型: BUY买入/SELL卖出',
                quantity INT NOT NULL COMMENT '数量',
                price DECIMAL(10, 4) NOT NULL COMMENT '成交单价',
                commission DECIMAL(10, 4) DEFAULT 0 COMMENT '佣金/手续费',
                trade_date DATE NOT NULL COMMENT '交易日期',
                is_closed TINYINT DEFAULT 0 COMMENT '是否已平仓',
                profit_loss_id INT COMMENT '关联的盈亏记录ID',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间'
            )
        """)
        print("✅ 创建/检查 transactions 表成功")
        
        # ============================================================
        # 2. 创建盈亏记录表 profit_loss_records
        # ============================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS profit_loss_records (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL COMMENT '股票代码',
                name VARCHAR(100) COMMENT '股票名称',
                sell_transaction_id INT COMMENT '卖出的交易ID',
                buy_transaction_ids VARCHAR(500) COMMENT '关联的买入交易ID列表',
                sell_quantity INT NOT NULL COMMENT '卖出数量',
                sell_price DECIMAL(10, 4) NOT NULL COMMENT '卖出价格',
                buy_cost DECIMAL(15, 4) NOT NULL COMMENT '买入成本',
                sell_amount DECIMAL(15, 4) NOT NULL COMMENT '卖出金额',
                profit_loss DECIMAL(15, 4) NOT NULL COMMENT '盈亏金额',
                profit_loss_pct DECIMAL(10, 4) NOT NULL COMMENT '盈亏百分比',
                hold_days INT COMMENT '持仓天数',
                sell_date DATE NOT NULL COMMENT '卖出日期',
                realized_profit_loss DECIMAL(15, 4) DEFAULT 0 COMMENT '已实现盈亏',
                total_capital_after DECIMAL(15, 4) DEFAULT 0 COMMENT '交易后总资产',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                INDEX idx_symbol (symbol),
                INDEX idx_sell_date (sell_date)
            )
        """)
        print("✅ 创建/检查 profit_loss_records 表成功")
        
        # ============================================================
        # 3. 创建资金记录表 capital_records
        # ============================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS capital_records (
                id INT AUTO_INCREMENT PRIMARY KEY,
                record_date DATE NOT NULL COMMENT '记录日期',
                total_capital DECIMAL(15, 4) NOT NULL COMMENT '总资产',
                cash_balance DECIMAL(15, 4) NOT NULL COMMENT '现金余额',
                stock_value DECIMAL(15, 4) NOT NULL COMMENT '股票市值',
                total_profit_loss DECIMAL(15, 4) NOT NULL COMMENT '累计盈亏',
                daily_profit_loss DECIMAL(15, 4) DEFAULT 0 COMMENT '当日盈亏',
                daily_return_pct DECIMAL(10, 4) DEFAULT 0 COMMENT '当日收益率%',
                total_return_pct DECIMAL(10, 4) DEFAULT 0 COMMENT '累计收益率%',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                UNIQUE KEY uk_date (record_date)
            )
        """)
        print("✅ 创建/检查 capital_records 表成功")
        
        # ============================================================
        # 4. 创建股票价格表 stock_prices
        # ============================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stock_prices (
                id INT AUTO_INCREMENT PRIMARY KEY,
                symbol VARCHAR(20) NOT NULL COMMENT '股票/ETF代码',
                name VARCHAR(100) COMMENT '股票名称',
                current_price DECIMAL(10, 4) NOT NULL COMMENT '当前价格',
                update_date DATE NOT NULL COMMENT '更新日期',
                update_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '更新时间',
                UNIQUE KEY uk_symbol (symbol)
            )
        """)
        print("✅ 创建/检查 stock_prices 表成功")
        
        # ============================================================
        # 5. 检查并添加缺失的字段（兼容旧数据库）
        # ============================================================
        
        # 检查 transactions 表的 is_closed 字段
        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'transactions' 
            AND COLUMN_NAME = 'is_closed'
        """, (DB_CONFIG['database'],))
        
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
                ALTER TABLE transactions 
                ADD COLUMN is_closed TINYINT DEFAULT 0 COMMENT '是否已平仓' AFTER trade_date,
                ADD COLUMN profit_loss_id INT COMMENT '关联的盈亏记录ID' AFTER is_closed
            """)
            print("✅ 已添加 is_closed 和 profit_loss_id 字段到 transactions 表")
        else:
            print("✅ transactions 表已有 is_closed 字段")
        
        # 检查 stock_prices 表的 name 字段
        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'stock_prices' 
            AND COLUMN_NAME = 'name'
        """, (DB_CONFIG['database'],))
        
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
                ALTER TABLE stock_prices 
                ADD COLUMN name VARCHAR(100) COMMENT '股票名称' AFTER symbol
            """)
            print("✅ 已添加 name 字段到 stock_prices 表")
        else:
            print("✅ stock_prices 表已有 name 字段")
        
        # ============================================================
        # 6. 显示所有表
        # ============================================================
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        print("\n📋 当前数据库中的表:")
        for table in tables:
            print(f"  - {table[0]}")
        
        cursor.close()
        conn.close()
        print("\n✅ 数据库迁移完成！")
        
    except pymysql.err.OperationalError as e:
        print(f"❌ 数据库连接错误: {e}")
        print("请确保 MySQL 服务已启动，且 config.py 中的配置正确")
    except Exception as e:
        print(f"❌ 迁移失败: {e}")
        import traceback
        traceback.print_exc()


def check_tables():
    """检查表结构"""
    try:
        conn = pymysql.connect(
            host=DB_CONFIG['host'],
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            charset=DB_CONFIG['charset']
        )
        cursor = conn.cursor()
        cursor.execute(f"USE {DB_CONFIG['database']}")
        
        tables = ['transactions', 'profit_loss_records', 'capital_records', 'stock_prices']
        
        print("\n📋 表结构检查:")
        for table in tables:
            print(f"\n--- {table} ---")
            cursor.execute(f"DESC {table}")
            columns = cursor.fetchall()
            for col in columns:
                print(f"  {col[0]} {col[1]} {col[2]}")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"❌ 检查失败: {e}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'check':
        check_tables()
    else:
        migrate_database()