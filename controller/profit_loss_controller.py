# controller/profit_loss_controller.py
from model import Database, ProfitLossModel


class ProfitLossController:
    """盈亏控制器"""
    
    def __init__(self):
        self.db = Database()
        self.profit_loss_model = ProfitLossModel(self.db)
    
    def get_list(self, symbol=None, start_date=None, end_date=None):
        """获取盈亏列表"""
        return self.profit_loss_model.get_all(symbol, start_date, end_date)
    
    def get_summary(self):
        """获取盈亏汇总"""
        return self.profit_loss_model.get_summary()