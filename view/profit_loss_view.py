# view/profit_loss_view.py
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import plotly.graph_objects as go


class ProfitLossView:
    """盈亏视图"""
    
    def __init__(self, controller):
        self.controller = controller
    
    def render(self):
        st.title("📊 盈亏记录")
        
        # 汇总
        summary = self.controller.get_summary()
        if summary:
            col1, col2, col3, col4, col5 = st.columns(5)
            with col1:
                st.metric("📊 总交易", summary.get('total_trades', 0))
            with col2:
                pl = summary.get('total_profit_loss', 0)
                color = "normal" if pl >= 0 else "inverse"
                st.metric("💹 总盈亏", f"¥{pl:,.2f}", delta_color=color)
            with col3:
                st.metric("✅ 胜率", f"{summary.get('win_rate', 0):.1f}%",
                         delta=f"胜 {summary.get('win_count', 0)} / 负 {summary.get('loss_count', 0)}")
            with col4:
                st.metric("📈 最大盈利", f"¥{summary.get('max_profit', 0):,.2f}")
            with col5:
                st.metric("📉 最大亏损", f"¥{summary.get('max_loss', 0):,.2f}")
            st.markdown("---")
        
        # 筛选
        col1, col2, col3 = st.columns([2, 2, 2])
        with col1:
            symbol = st.text_input("🔍 筛选代码", placeholder="输入代码", key="pl_symbol")
        with col2:
            start_date = st.date_input("开始日期", value=datetime.now() - timedelta(days=365), key="pl_start")
        with col3:
            end_date = st.date_input("结束日期", value=datetime.now(), key="pl_end")
        
        records = self.controller.get_list(
            symbol=symbol if symbol else None,
            start_date=start_date.strftime('%Y-%m-%d'),
            end_date=end_date.strftime('%Y-%m-%d')
        )
        
        if not records:
            st.info("📭 暂无盈亏记录")
            return
        
        df = pd.DataFrame(records)
        
        # 图表
        col1, col2 = st.columns(2)
        with col1:
            fig = go.Figure()
            colors = ['green' if x >= 0 else 'red' for x in df['profit_loss']]
            fig.add_trace(go.Bar(x=df['symbol'], y=df['profit_loss'],
                                name='盈亏', marker_color=colors,
                                text=df['profit_loss'].map(lambda x: f"¥{x:,.2f}"),
                                textposition='outside'))
            fig.update_layout(title='各股票盈亏', xaxis_title='代码', yaxis_title='盈亏 (¥)')
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=df['sell_date'], y=df['profit_loss'],
                                name='每日盈亏', marker_color='blue'))
            fig.update_layout(title='每日盈亏趋势', xaxis_title='日期', yaxis_title='盈亏 (¥)')
            st.plotly_chart(fig, use_container_width=True)
        
        # 表格
        display_df = df.copy()
        display_df['sell_price'] = display_df['sell_price'].map(lambda x: f"¥{x:.2f}")
        display_df['buy_cost'] = display_df['buy_cost'].map(lambda x: f"¥{x:,.2f}")
        display_df['sell_amount'] = display_df['sell_amount'].map(lambda x: f"¥{x:,.2f}")
        display_df['profit_loss'] = display_df['profit_loss'].map(lambda x: f"¥{x:,.2f}")
        display_df['profit_loss_pct'] = display_df['profit_loss_pct'].map(lambda x: f"{x:.2f}%")
        
        st.dataframe(display_df, use_container_width=True, hide_index=True)