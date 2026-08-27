# controller/transaction_controller.py
from datetime import datetime
from model import Database, TransactionModel, ProfitLossModel


class TransactionController:
    """交易控制器"""
    
    def __init__(self):
        self.db = Database()
        self.transaction_model = TransactionModel(self.db)
        self.profit_loss_model = ProfitLossModel(self.db)
    
    def add(self, symbol, name, trade_type, quantity, price, commission=0, trade_date=None):
        """添加交易"""
        if trade_date is None:
            trade_date = datetime.now().strftime('%Y-%m-%d')
        
        # 卖出时检查持仓
        if trade_type.upper() == 'SELL':
            holdings = self._get_current_holdings(symbol)
            if holdings and holdings[0]['total_quantity'] < quantity:
                return False, f"持仓不足！当前持有 {holdings[0]['total_quantity']} 股"
        
        transaction_id = self.transaction_model.add(
            symbol, name, trade_type, quantity, price, commission, trade_date
        )
        
        if not transaction_id:
            return False, "添加失败"
        
        # 如果是卖出，计算盈亏
        if trade_type.upper() == 'SELL':
            self._calculate_profit_loss(symbol, transaction_id, quantity, price, trade_date)
        
        return True, "添加成功"
    
    def update(self, transaction_id, symbol, name, trade_type, quantity, price, commission, trade_date):
        """修改交易"""
        # 获取原交易
        old_trans = self.transaction_model.get(transaction_id)
        if not old_trans:
            return False, "交易记录不存在"
        
        # 如果是卖出，检查持仓
        if trade_type.upper() == 'SELL':
            holdings = self._get_current_holdings_excluding(symbol, transaction_id)
            if holdings and holdings[0]['total_quantity'] < quantity:
                return False, f"持仓不足！当前持有 {holdings[0]['total_quantity']} 股"
        
        # 更新交易
        self.transaction_model.update(transaction_id, symbol, name, trade_type, 
                                      quantity, price, commission, trade_date)
        
        # 如果原来有盈亏记录，删除
        if old_trans['trade_type'] == 'SELL':
            self.profit_loss_model.delete_by_sell_transaction(transaction_id)
            self.transaction_model.mark_closed(transaction_id, None)
        
        # 如果现在有盈亏，重新计算
        if trade_type.upper() == 'SELL':
            self._calculate_profit_loss(symbol, transaction_id, quantity, price, trade_date)
        
        return True, "修改成功"
    
    def delete(self, transaction_id):
        """删除交易"""
        trans = self.transaction_model.get(transaction_id)
        if trans and trans['trade_type'] == 'SELL' and trans['profit_loss_id']:
            self.profit_loss_model.delete_by_sell_transaction(transaction_id)
        
        self.transaction_model.delete(transaction_id)
        return True, "删除成功"
    
    def get_list(self, symbol=None, start_date=None, end_date=None, limit=100):
        """获取交易列表"""
        return self.transaction_model.get_all(symbol, start_date, end_date, limit)
    
    def get(self, transaction_id):
        """获取单条交易"""
        return self.transaction_model.get(transaction_id)
    
    def _calculate_profit_loss(self, symbol, sell_transaction_id, sell_quantity, sell_price, sell_date):
        """计算盈亏 (FIFO)"""
        buy_records = self.transaction_model.get_buy_records(symbol)
        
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
                self.transaction_model.mark_closed(buy_id, None)
            else:
                self.transaction_model.update_quantity(buy_id, buy_qty - used_qty)
        
        sell_amount = sell_quantity * sell_price
        profit_loss = sell_amount - total_buy_cost
        profit_loss_pct = (profit_loss / total_buy_cost) * 100 if total_buy_cost > 0 else 0
        avg_hold_days = total_hold_days // buy_count if buy_count > 0 else 0
        
        # 获取名称
        trans = self.transaction_model.get(sell_transaction_id)
        stock_name = trans['name'] if trans else ''
        
        # 保存盈亏记录
        data = {
            'symbol': symbol.upper(),
            'name': stock_name,
            'sell_transaction_id': sell_transaction_id,
            'buy_transaction_ids': ','.join(buy_ids),
            'sell_quantity': sell_quantity,
            'sell_price': sell_price,
            'buy_cost': total_buy_cost,
            'sell_amount': sell_amount,
            'profit_loss': profit_loss,
            'profit_loss_pct': profit_loss_pct,
            'hold_days': avg_hold_days,
            'sell_date': sell_date,
            'total_capital_after': 0
        }
        
        profit_loss_id = self.profit_loss_model.add(data)
        
        if profit_loss_id:
            self.transaction_model.mark_closed(sell_transaction_id, profit_loss_id)
        
        return True, f"盈亏计算完成: {profit_loss:+.2f}"
    
    def _get_current_holdings(self, symbol):
        """获取当前持仓"""
        sql = """
            SELECT 
                symbol,
                SUM(CASE WHEN trade_type = 'BUY' THEN quantity ELSE -quantity END) as total_quantity
            FROM transactions
            WHERE symbol = %s
            GROUP BY symbol
            HAVING total_quantity > 0
        """
        result = self.db.execute(sql, (symbol.upper(),))
        if result:
            return [{'symbol': result[0][0], 'total_quantity': float(result[0][1])}]
        return []
    
    def _get_current_holdings_excluding(self, symbol, exclude_id):
        """获取排除某条记录的持仓"""
        sql = """
            SELECT 
                symbol,
                SUM(CASE WHEN trade_type = 'BUY' THEN quantity ELSE -quantity END) as total_quantity
            FROM transactions
            WHERE symbol = %s AND id != %s
            GROUP BY symbol
            HAVING total_quantity > 0
        """
        result = self.db.execute(sql, (symbol.upper(), exclude_id))
        if result:
            return [{'symbol': result[0][0], 'total_quantity': float(result[0][1])}]
        return []