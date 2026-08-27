# view/holdings_view.py
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px


class HoldingsView:
    """持仓视图"""
    
    def __init__(self, controller):
        self.controller = controller
    
    def render(self):
        st.title("📈 当前持仓")
        
        # 刷新按钮
        col1, col2, col3 = st.columns([1, 1, 4])
        with col1:
            if st.button("🔄 刷新数据"):
                st.cache_resource.clear()
                st.rerun()
        
        # 获取数据
        holdings = self.controller.get_holdings()
        
        if not holdings:
            st.info("📭 暂无持仓，请先添加交易记录")
            return
        
        df = pd.DataFrame(holdings)
        
        # 显示总览
        summary = self.controller.get_summary()
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.metric("📊 持仓数量", summary.get('total_stocks', 0))
        with col2:
            st.metric("💰 总投入", f"¥{summary.get('total_cost', 0):,.2f}")
        with col3:
            st.metric("📈 总市值", f"¥{summary.get('total_value', 0):,.2f}")
        with col4:
            pl = summary.get('total_profit_loss', 0)
            color = "normal" if pl >= 0 else "inverse"
            st.metric("💹 总盈亏", f"¥{pl:,.2f}", 
                     delta=f"{summary.get('total_profit_loss_pct', 0):.2f}%",
                     delta_color=color)
        with col5:
            st.metric("📝 总交易", summary.get('total_trades', 0))
        
        st.markdown("---")
        
        # 表格
        display_df = df.copy()
        display_df['avg_cost'] = display_df['avg_cost'].map(lambda x: f"¥{x:.2f}")
        display_df['current_price'] = display_df['current_price'].map(lambda x: f"¥{x:.2f}")
        display_df['total_cost'] = display_df['total_cost'].map(lambda x: f"¥{x:,.2f}")
        display_df['total_value'] = display_df['total_value'].map(lambda x: f"¥{x:,.2f}")
        display_df['profit_loss'] = display_df['profit_loss'].map(lambda x: f"¥{x:,.2f}")
        display_df['profit_loss_pct'] = display_df['profit_loss_pct'].map(lambda x: f"{x:.2f}%")
        
        st.dataframe(
            display_df,
            column_config={
                "symbol": "代码",
                "name": "名称",
                "total_quantity": "持仓数量",
                "avg_cost": "平均成本",
                "current_price": "当前价格",
                "total_cost": "总成本",
                "total_value": "总市值",
                "profit_loss": "盈亏",
                "profit_loss_pct": "盈亏%"
            },
            use_container_width=True,
            hide_index=True
        )
        
        # 图表
        if len(df) > 0:
            st.markdown("---")
            col1, col2 = st.columns(2)
            
            with col1:
                fig = px.pie(df, values='total_value', names='symbol', 
                            title='持仓市值分布',
                            color_discrete_sequence=px.colors.qualitative.Pastel)
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                fig = go.Figure()
                colors = ['green' if x >= 0 else 'red' for x in df['profit_loss']]
                fig.add_trace(go.Bar(x=df['symbol'], y=df['profit_loss'], 
                                     name='盈亏', marker_color=colors,
                                     text=df['profit_loss'].map(lambda x: f"¥{x:,.2f}"),
                                     textposition='outside'))
                fig.update_layout(title='各持仓盈亏', xaxis_title='代码', yaxis_title='盈亏 (¥)')
                st.plotly_chart(fig, use_container_width=True)