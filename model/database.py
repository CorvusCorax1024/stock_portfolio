# model/database.py
import pymysql
from datetime import datetime
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_CONFIG


class Database:
    """数据库连接基础类"""
    
    def __init__(self):
        self.connection = None
        self.connect()
    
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
            self._init_database()
        except Exception as e:
            print(f"❌ 数据库连接失败: {e}")
            self.connection = None
    
    def _init_database(self):
        """初始化数据库"""
        if not self.connection:
            return
        
        cursor = self.connection.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_CONFIG['database']}")
        cursor.execute(f"USE {DB_CONFIG['database']}")
        cursor.close()
        print("✅ 数据库初始化完成")
    
    def execute(self, sql, params=None):
        """执行SQL"""
        if not self.connection:
            return None
        
        cursor = self.connection.cursor()
        cursor.execute(f"USE {DB_CONFIG['database']}")
        cursor.execute(sql, params or ())
        result = cursor.fetchall()
        cursor.close()
        return result
    
    def execute_one(self, sql, params=None):
        """执行SQL并返回单条结果"""
        result = self.execute(sql, params)
        return result[0] if result else None
    
    def execute_update(self, sql, params=None):
        """执行更新SQL"""
        if not self.connection:
            return None
        
        cursor = self.connection.cursor()
        cursor.execute(f"USE {DB_CONFIG['database']}")
        cursor.execute(sql, params or ())
        last_id = cursor.lastrowid
        cursor.close()
        return last_id
    
    def close(self):
        if self.connection:
            self.connection.close()
            print("✅ 数据库连接已关闭")