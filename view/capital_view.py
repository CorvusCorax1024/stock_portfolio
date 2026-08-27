# view/capital_view.py
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import plotly.graph_objects as go


class CapitalView:
    """资金视图"""
    
    def __init__(self, controller):
        self.controller = controller
    
    def render(self):
        st.title("💰 资金管理")
        
        # 更新资金
        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("🔄 更新资金记录"):
                success, msg = self.controller.update()
                if success:
                    st.success(f"✅ {msg}")
                    st.rerun()
                else:
                    st.error(f"❌ {msg}")
        
        # 汇总
        summary = self.controller.get_summary()
        if summary:
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("💰 总资产", f"¥{summary.get('total_capital', 0):,.2f}")
            with col2:
                st.metric("💵 现金余额", f"¥{summary.get('cash_balance', 0):,.2f}")
            with col3:
                st.metric("📈 股票市值", f"¥{summary.get('stock_value', 0):,.2f}")
            with col4:
                pl = summary.get('total_pl', 0)
                color = "normal" if pl >= 0 else "inverse"
                st.metric("💹 总盈亏", f"¥{pl:,.2f}", delta_color=color)
            
            if summary.get('total_trades', 0) > 0:
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("📊 总交易", summary.get('total_trades', 0))
                with col2:
                    st.metric("✅ 胜率", f"{summary.get('win_rate', 0):.1f}%")
                with col3:
                    st.metric("📈 总盈利/亏损", 
                             f"¥{summary.get('total_win', 0):,.2f} / ¥{summary.get('total_loss', 0):,.2f}")
        
        st.markdown("---")
        
        # 资金走势
        records = self.controller.get_records(limit=365)
        
        if records:
            df = pd.DataFrame(records)
            df = df.sort_values('record_date')
            
            fig = go.Figure()
            
            fig.add_trace(go.Scatter(
                x=df['record_date'], y=df['total_capital'],
                name='总资产', mode='lines+markers',
                line=dict(color='blue', width=2),
                fill='tozeroy', fillcolor='rgba(0,0,255,0.1)'
            ))
            
            fig.add_trace(go.Scatter(
                x=df['record_date'], y=df['cash_balance'],
                name='现金余额', mode='lines',
                line=dict(color='green', width=1, dash='dash')
            ))
            
            fig.add_trace(go.Scatter(
                x=df['record_date'], y=df['stock_value'],
                name='股票市值', mode='lines',
                line=dict(color='orange', width=1, dash='dash')
            ))
            
            fig.update_layout(
                title='资产走势',
                xaxis_title='日期',
                yaxis_title='金额 (¥)',
                hovermode='x unified'
            )
            st.plotly_chart(fig, use_container_width=True)
            
            # 资金明细表
            st.subheader("📋 资金明细")
            display_df = df.copy()
            display_df['total_capital'] = display_df['total_capital'].map(lambda x: f"¥{x:,.2f}")
            display_df['cash_balance'] = display_df['cash_balance'].map(lambda x: f"¥{x:,.2f}")
            display_df['stock_value'] = display_df['stock_value'].map(lambda x: f"¥{x:,.2f}")
            display_df['total_profit_loss'] = display_df['total_profit_loss'].map(lambda x: f"¥{x:,.2f}")
            display_df['daily_profit_loss'] = display_df['daily_profit_loss'].map(lambda x: f"¥{x:,.2f}")
            display_df['daily_return_pct'] = display_df['daily_return_pct'].map(lambda x: f"{x:.2f}%")
            
            st.dataframe(display_df, use_container_width=True, hide_index=True)
        else:
            st.info("📭 暂无资金记录")