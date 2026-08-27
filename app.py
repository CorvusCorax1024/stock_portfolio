# app.py
import streamlit as st
from controller import (
    HoldingsController, TransactionController, 
    ProfitLossController, CapitalController,
    PriceController
)
from view import (
    HoldingsView, TransactionView, 
    ProfitLossView, CapitalView,
    PriceView
)


# 初始化控制器
@st.cache_resource
def init_controllers():
    return {
        'holdings': HoldingsController(),
        'transaction': TransactionController(),
        'profit_loss': ProfitLossController(),
        'capital': CapitalController(),
        'price': PriceController()
    }


# 初始化视图
def init_views(controllers):
    return {
        'holdings': HoldingsView(controllers['holdings']),
        'transaction': TransactionView(controllers['transaction']),
        'profit_loss': ProfitLossView(controllers['profit_loss']),
        'capital': CapitalView(controllers['capital']),
        'price': PriceView(controllers['price'])
    }


def main():
    # 页面配置
    st.set_page_config(
        page_title="📊 证券持仓管理系统",
        page_icon="📈",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    # 初始化
    controllers = init_controllers()
    views = init_views(controllers)
    
    # 侧边栏
    st.sidebar.title("📊 证券持仓管理")
    st.sidebar.markdown("---")
    
    page = st.sidebar.radio(
        "导航",
        ["📈 当前持仓", "📝 交易管理", "📊 盈亏记录", "💰 资金管理", "💹 价格管理"],
        index=0
    )
    
    # 显示资金摘要
    capital_summary = controllers['capital'].get_summary()
    if capital_summary and capital_summary.get('total_capital', 0) > 0:
        st.sidebar.markdown("---")
        st.sidebar.subheader("💼 资金摘要")
        st.sidebar.metric("总资产", f"¥{capital_summary.get('total_capital', 0):,.2f}")
        pl = capital_summary.get('total_pl', 0)
        st.sidebar.metric("总盈亏", f"¥{pl:,.2f}", 
                         delta=f"{capital_summary.get('win_rate', 0):.1f}%")
    
    st.sidebar.markdown("---")
    st.sidebar.info(
        "**功能说明**\n\n"
        "- 📈 查看当前持仓\n"
        "- 📝 添加/修改交易\n"
        "- 📊 查看盈亏记录\n"
        "- 💰 追踪资金变动\n"
        "- 💹 管理股票价格"
    )
    
    # 路由
    if page == "📈 当前持仓":
        views['holdings'].render()
    elif page == "📝 交易管理":
        views['transaction'].render()
    elif page == "📊 盈亏记录":
        views['profit_loss'].render()
    elif page == "💰 资金管理":
        views['capital'].render()
    elif page == "💹 价格管理":
        views['price'].render()


if __name__ == "__main__":
    main()