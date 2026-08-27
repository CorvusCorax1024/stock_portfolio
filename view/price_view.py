# view/price_view.py
import streamlit as st
import pandas as pd


class PriceView:
    """价格管理视图"""
    
    def __init__(self, controller):
        self.controller = controller
    
    def render(self):
        st.title("💹 价格管理")
        
        tab1, tab2 = st.tabs(["📋 当前价格", "✏️ 更新价格"])
        
        with tab1:
            self._render_price_list()
        
        with tab2:
            self._render_update_price()
    
    def _render_price_list(self):
        """显示价格列表"""
        prices = self.controller.get_all_prices()
        
        if not prices:
            st.info("📭 暂无价格数据，请先更新股票价格")
            return
        
        df = pd.DataFrame(prices)
        df['current_price'] = df['current_price'].map(lambda x: f"¥{x:.2f}")
        
        st.dataframe(
            df,
            column_config={
                "symbol": "代码",
                "name": "名称",
                "current_price": "当前价格",
                "update_date": "更新日期"
            },
            use_container_width=True,
            hide_index=True
        )
    
    def _render_update_price(self):
        """更新价格"""
        # 获取股票列表
        stocks = self.controller.get_stock_list()
        
        if not stocks:
            st.info("📭 暂无交易记录，请先添加交易")
            return
        
        # 选择股票
        stock_options = {f"{s['symbol']} - {s['name']}": s['symbol'] for s in stocks}
        selected = st.selectbox("📌 选择股票", list(stock_options.keys()))
        symbol = stock_options[selected]
        
        # 获取当前价格
        current_price = self.controller.get_price(symbol)
        
        col1, col2 = st.columns(2)
        with col1:
            price = st.number_input(
                "💰 当前价格 (¥)", 
                min_value=0.01, 
                step=0.01, 
                format="%.2f",
                value=float(current_price) if current_price else 0.01
            )
        
        with col2:
            name = st.text_input("🏷️ 名称（可选）", value="")
        
        if st.button("🔄 更新价格", type="primary"):
            success, msg = self.controller.update_price(symbol, price, name if name else None)
            if success:
                st.success(f"✅ {msg}")
                st.rerun()
            else:
                st.error(f"❌ {msg}")
        
        # 快速更新：批量更新
        st.markdown("---")
        st.subheader("📊 批量更新")
        
        # 获取所有持仓
        prices = self.controller.get_all_prices()
        if prices:
            df = pd.DataFrame(prices)
            st.dataframe(df, use_container_width=True, hide_index=True)