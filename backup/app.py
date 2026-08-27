# app.py
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px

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
        ["📈 当前持仓", "📝 添加交易", "📜 历史记录", "📊 盈亏记录", "💰 价格管理"],
        index=0
    )
    
    st.sidebar.markdown("---")
    st.sidebar.info(
        "**系统说明**\n\n"
        "- 记录股票/ETF交易\n"
        "- 自动计算持仓盈亏\n"
        "- FIFO 盈亏记录\n"
        "- 支持修改交易记录"
    )
    
    return page


# ========== 页面1: 当前持仓 ==========
def page_holdings():
    st.title("📈 当前持仓")
    
    col1, col2, col3 = st.columns([1, 1, 4])
    with col1:
        if st.button("🔄 刷新数据"):
            st.cache_resource.clear()
            st.rerun()
    
    holdings = db.get_current_holdings()
    
    if not holdings:
        st.info("📭 暂无持仓，请先添加交易记录")
        return
    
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


# ========== 页面2: 添加交易 ==========
def page_add_transaction():
    st.title("📝 添加交易记录")
    
    with st.form("add_transaction_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            symbol = st.text_input("📌 股票/ETF代码", placeholder="例如: AAPL, 000001.SZ")
            name = st.text_input("🏷️ 股票名称", placeholder="例如: 苹果公司")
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


# ========== 页面3: 历史记录（含修改功能） ==========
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
    display_df['is_closed'] = display_df['is_closed'].map(lambda x: "✅ 已平仓" if x else "📌 持仓中")
    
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
            "is_closed": "状态",
            "created_at": "创建时间"
        },
        use_container_width=True,
        hide_index=True
    )
    
    st.markdown("---")
    
    # ========== 修改交易记录 ==========
    st.subheader("✏️ 修改交易记录")
    
    with st.expander("点击展开修改交易记录"):
        col1, col2 = st.columns([1, 3])
        
        with col1:
            edit_id = st.number_input("输入要修改的记录 ID", min_value=1, step=1)
        
        with col2:
            if st.button("📂 加载记录"):
                # 获取要修改的记录
                trans = db.get_transactions(limit=1000)
                target = next((t for t in trans if t['id'] == edit_id), None)
                
                if target:
                    st.session_state['edit_transaction'] = target
                    st.success(f"✅ 已加载记录: {target['symbol']} - {target['trade_type']}")
                else:
                    st.error("❌ 未找到记录")
        
        if 'edit_transaction' in st.session_state:
            target = st.session_state['edit_transaction']
            
            with st.form("edit_transaction_form"):
                st.info(f"修改记录 ID: {target['id']}")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    edit_symbol = st.text_input("代码", value=target['symbol'])
                    edit_name = st.text_input("名称", value=target['name'] or '')
                    edit_trade_type = st.selectbox(
                        "交易类型",
                        options=["BUY", "SELL"],
                        format_func=lambda x: "买入" if x == "BUY" else "卖出",
                        index=0 if target['trade_type'] == 'BUY' else 1
                    )
                
                with col2:
                    edit_quantity = st.number_input("数量", min_value=1, step=1, value=target['quantity'])
                    edit_price = st.number_input("价格", min_value=0.01, step=0.01, 
                                                   format="%.2f", value=float(target['price']))
                    edit_commission = st.number_input("手续费", min_value=0.0, step=0.01,
                                                       format="%.2f", value=float(target['commission']))
                    edit_trade_date = st.date_input("交易日期", value=target['trade_date'])
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    if st.form_submit_button("✅ 确认修改", type="primary"):
                        success, message = db.update_transaction(
                            transaction_id=target['id'],
                            symbol=edit_symbol,
                            name=edit_name,
                            trade_type=edit_trade_type,
                            quantity=edit_quantity,
                            price=edit_price,
                            commission=edit_commission,
                            trade_date=edit_trade_date.strftime('%Y-%m-%d')
                        )
                        if success:
                            st.success(f"✅ {message}")
                            del st.session_state['edit_transaction']
                            st.rerun()
                        else:
                            st.error(f"❌ {message}")
                
                with col2:
                    if st.form_submit_button("🗑️ 删除记录", type="secondary"):
                        success, message = db.delete_transaction(target['id'])
                        if success:
                            st.success(f"✅ {message}")
                            del st.session_state['edit_transaction']
                            st.rerun()
                        else:
                            st.error(f"❌ {message}")
                
                with col3:
                    if st.form_submit_button("取消"):
                        del st.session_state['edit_transaction']
                        st.rerun()


# ========== 页面4: 盈亏记录 ==========
def page_profit_loss():
    st.title("📊 盈亏记录")
    
    # 筛选条件
    col1, col2, col3 = st.columns([2, 2, 2])
    
    with col1:
        symbol_filter = st.text_input("🔍 筛选代码", placeholder="输入代码", key="pl_symbol")
    
    with col2:
        start_date = st.date_input("开始日期", value=datetime.now() - timedelta(days=365), key="pl_start")
    
    with col3:
        end_date = st.date_input("结束日期", value=datetime.now(), key="pl_end")
    
    # 获取盈亏记录
    records = db.get_profit_loss_records(
        symbol=symbol_filter if symbol_filter else None,
        start_date=start_date.strftime('%Y-%m-%d'),
        end_date=end_date.strftime('%Y-%m-%d')
    )
    
    # 获取汇总
    summary = db.get_profit_loss_summary()
    
    if summary:
        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            st.metric("📊 总交易次数", summary['total_trades'])
        with col2:
            color = "normal" if summary['total_profit_loss'] >= 0 else "inverse"
            st.metric("💹 总盈亏", f"¥{summary['total_profit_loss']:,.2f}", delta_color=color)
        with col3:
            st.metric("✅ 胜率", f"{summary['win_rate']:.1f}%", 
                     delta=f"胜 {summary['win_count']} / 负 {summary['loss_count']}")
        with col4:
            st.metric("📈 最大盈利", f"¥{summary['max_profit']:,.2f}")
        with col5:
            st.metric("📉 最大亏损", f"¥{summary['max_loss']:,.2f}")
        
        st.markdown("---")
    
    if not records:
        st.info("