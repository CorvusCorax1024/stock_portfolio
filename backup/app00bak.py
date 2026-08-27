# app.py
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px

# 导入数据库模块
from database import Database

# 页面配置
st.set_page_config(
    page_title="📊 证券持仓管理系统",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 初始化数据库
@st.cache_resource
def init_db():
    return Database()

db = init_db()


# ========== 侧边栏导航 ==========
def sidebar_nav():
    st.sidebar.title("📊 证券持仓管理")
    st.sidebar.markdown("---")
    
    page = st.sidebar.radio(
        "导航",
        ["📈 当前持仓", "📝 添加交易", "📜 历史记录", "📊 统计分析", "💰 价格管理"],
        index=0
    )
    
    st.sidebar.markdown("---")
    st.sidebar.info(
        "**系统说明**\n\n"
        "- 记录股票/ETF交易\n"
        "- 自动计算持仓盈亏\n"
        "- 支持价格更新\n"
        "- 数据导出功能"
    )
    
    return page


# ========== 页面1: 当前持仓 ==========
def page_holdings():
    st.title("📈 当前持仓")
    
    # 刷新按钮
    col1, col2, col3 = st.columns([1, 1, 4])
    with col1:
        if st.button("🔄 刷新数据"):
            st.cache_resource.clear()
            st.rerun()
    
    # 获取持仓数据
    holdings = db.get_current_holdings()
    
    if not holdings:
        st.info("📭 暂无持仓，请先添加交易记录")
        return
    
    # 转换为 DataFrame
    df = pd.DataFrame(holdings)
    
    # 显示总览
    summary = db.get_summary()
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("📊 持仓数量", summary['total_stocks'])
    with col2:
        st.metric("💰 总投入", f"¥{summary['total_cost']:,.2f}")
    with col3:
        st.metric("📈 总市值", f"¥{summary['total_value']:,.2f}")
    with col4:
        color = "normal" if summary['total_profit_loss'] >= 0 else "inverse"
        st.metric(
            "💹 总盈亏", 
            f"¥{summary['total_profit_loss']:,.2f}",
            delta=f"{summary['total_profit_loss_pct']:.2f}%",
            delta_color=color
        )
    with col5:
        st.metric("📝 总交易", summary['total_trades'])
    
    st.markdown("---")
    
    # 持仓表格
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
    st.markdown("---")
    st.subheader("📊 持仓分布")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # 市值分布饼图
        if len(df) > 0:
            fig = px.pie(
                df, 
                values='total_value', 
                names='symbol',
                title='持仓市值分布',
                color_discrete_sequence=px.colors.qualitative.Pastel
            )
            st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # 盈亏分布
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=df['symbol'],
            y=df['profit_loss'],
            name='盈亏',
            marker_color=['green' if x >= 0 else 'red' for x in df['profit_loss']],
            text=df['profit_loss'].map(lambda x: f"¥{x:,.2f}"),
            textposition='outside'
        ))
        fig.update_layout(
            title='各持仓盈亏情况',
            xaxis_title='代码',
            yaxis_title='盈亏 (¥)'
        )
        st.plotly_chart(fig, use_container_width=True)


# ========== 页面2: 添加交易 ==========
def page_add_transaction():
    st.title("📝 添加交易记录")
    
    with st.form("add_transaction_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            symbol = st.text_input("📌 股票/ETF代码", placeholder="例如: AAPL, 000001.SZ")
            name = st.text_input("🏷️ 名称", placeholder="例如: 苹果公司")
            
            trade_type = st.selectbox(
                "📊 交易类型",
                options=["BUY", "SELL"],
                format_func=lambda x: "买入" if x == "BUY" else "卖出"
            )
        
        with col2:
            quantity = st.number_input("📦 数量", min_value=1, step=1)
            price = st.number_input("💰 成交单价 (¥)", min_value=0.01, step=0.01, format="%.2f")
            commission = st.number_input("💸 佣金/手续费 (¥)", min_value=0.0, step=0.01, format="%.2f")
            trade_date = st.date_input("📅 交易日期", value=datetime.now())
        
        submitted = st.form_submit_button("✅ 提交交易记录")
        
        if submitted:
            if not symbol:
                st.error("请输入股票/ETF代码")
                return
            
            if quantity <= 0 or price <= 0:
                st.error("数量和价格必须大于 0")
                return
            
            success, message = db.add_transaction(
                symbol=symbol,
                name=name,
                trade_type=trade_type,
                quantity=quantity,
                price=price,
                commission=commission,
                trade_date=trade_date.strftime('%Y-%m-%d')
            )
            
            if success:
                st.success(f"✅ {message}")
                st.balloons()
            else:
                st.error(f"❌ {message}")


# ========== 页面3: 历史记录 ==========
def page_history():
    st.title("📜 交易历史记录")
    
    # 筛选条件
    col1, col2, col3, col4 = st.columns([2, 2, 2, 1])
    
    with col1:
        symbol_filter = st.text_input("🔍 筛选代码", placeholder="输入代码")
    
    with col2:
        start_date = st.date_input("开始日期", value=datetime.now() - timedelta(days=365))
    
    with col3:
        end_date = st.date_input("结束日期", value=datetime.now())
    
    with col4:
        limit = st.number_input("记录数", min_value=10, max_value=500, value=100, step=10)
    
    # 获取数据
    transactions = db.get_transactions(
        symbol=symbol_filter if symbol_filter else None,
        start_date=start_date.strftime('%Y-%m-%d'),
        end_date=end_date.strftime('%Y-%m-%d'),
        limit=limit
    )
    
    if not transactions:
        st.info("📭 暂无交易记录")
        return
    
    # 转换为 DataFrame
    df = pd.DataFrame(transactions)
    
    # 显示统计
    total_buy = df[df['trade_type'] == 'BUY']['quantity'].sum()
    total_sell = df[df['trade_type'] == 'SELL']['quantity'].sum()
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("📊 总记录数", len(df))
    with col2:
        st.metric("📥 总买入", f"{total_buy:,.0f}")
    with col3:
        st.metric("📤 总卖出", f"{total_sell:,.0f}")
    
    st.markdown("---")
    
    # 显示表格
    display_df = df.copy()
    display_df['trade_type'] = display_df['trade_type'].map(lambda x: "🟢 买入" if x == "BUY" else "🔴 卖出")
    display_df['price'] = display_df['price'].map(lambda x: f"¥{x:.2f}")
    display_df['commission'] = display_df['commission'].map(lambda x: f"¥{x:.2f}")
    
    # 添加删除按钮
    st.dataframe(
        display_df,
        column_config={
            "id": "ID",
            "symbol": "代码",
            "name": "名称",
            "trade_type": "交易类型",
            "quantity": "数量",
            "price": "价格",
            "commission": "手续费",
            "trade_date": "交易日期",
            "created_at": "创建时间"
        },
        use_container_width=True,
        hide_index=True
    )
    
    # 导出功能
    st.markdown("---")
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("📤 导出为 CSV"):
            import tempfile
            import os
            
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.csv')
            success, message = db.export_to_csv(temp_file.name)
            
            if success:
                with open(temp_file.name, 'rb') as f:
                    st.download_button(
                        label="📥 下载 CSV",
                        data=f.read(),
                        file_name=f"transactions_{datetime.now().strftime('%Y%m%d')}.csv",
                        mime="text/csv"
                    )
                os.unlink(temp_file.name)
            else:
                st.error(message)
    
    with col2:
        # 删除记录
        with st.expander("🗑️ 删除记录"):
            delete_id = st.number_input("输入要删除的记录 ID", min_value=1, step=1)
            if st.button("删除", type="secondary"):
                success, message = db.delete_transaction(delete_id)
                if success:
                    st.success(f"✅ {message}")
                    st.rerun()
                else:
                    st.error(f"❌ {message}")


# ========== 页面4: 统计分析 ==========
def page_statistics():
    st.title("📊 统计分析")
    
    # 获取月度数据
    monthly_stats = db.get_monthly_stats()
    
    if not monthly_stats:
        st.info("📭 暂无数据")
        return
    
    df = pd.DataFrame(monthly_stats)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📈 月度交易金额")
        fig = go.Figure()
        
        fig.add_trace(go.Bar(
            x=df['month'],
            y=df['buy_amount'],
            name='买入金额',
            marker_color='green'
        ))
        fig.add_trace(go.Bar(
            x=df['month'],
            y=df['sell_amount'],
            name='卖出金额',
            marker_color='red'
        ))
        
        fig.update_layout(
            xaxis_title='月份',
            yaxis_title='金额 (¥)',
            barmode='group'
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader("📊 月度交易次数")
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=df['month'],
            y=df['trade_count'],
            name='交易次数',
            marker_color='blue'
        ))
        fig.update_layout(
            xaxis_title='月份',
            yaxis_title='交易次数'
        )
        st.plotly_chart(fig, use_container_width=True)


# ========== 页面5: 价格管理 ==========
def page_price_management():
    st.title("💰 价格管理")
    
    # 显示当前所有价格
    prices = db.get_all_prices()
    
    if prices:
        st.subheader("📋 当前价格列表")
        price_df = pd.DataFrame([
            {'代码': k, '当前价格': f"¥{v:.2f}"}
            for k, v in prices.items()
        ])
        st.dataframe(price_df, use_container_width=True, hide_index=True)
    else:
        st.info("📭 暂无价格数据")
    
    st.markdown("---")
    
    # 更新价格
    st.subheader("✏️ 更新价格")
    
    with st.form("update_price_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            symbol = st.text_input("📌 股票/ETF代码", placeholder="例如: AAPL")
        
        with col2:
            current_price = st.number_input("💰 当前价格 (¥)", min_value=0.01, step=0.01, format="%.2f")
        
        submitted = st.form_submit_button("🔄 更新价格")
        
        if submitted:
            if not symbol:
                st.error("请输入代码")
                return
            
            success, message = db.update_price(symbol, current_price)
            if success:
                st.success(f"✅ {message}")
                st.rerun()
            else:
                st.error(f"❌ {message}")


# ========== 主程序 ==========
def main():
    page = sidebar_nav()
    
    if page == "📈 当前持仓":
        page_holdings()
    elif page == "📝 添加交易":
        page_add_transaction()
    elif page == "📜 历史记录":
        page_history()
    elif page == "📊 统计分析":
        page_statistics()
    elif page == "💰 价格管理":
        page_price_management()


if __name__ == "__main__":
    main()