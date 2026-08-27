# view/transaction_view.py
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta


class TransactionView:
    """交易视图"""
    
    def __init__(self, controller):
        self.controller = controller
    
    def render(self):
        st.title("📝 交易管理")
        
        tab1, tab2, tab3 = st.tabs(["➕ 添加交易", "📜 历史记录", "✏️ 修改/删除"])
        
        with tab1:
            self._render_add()
        
        with tab2:
            self._render_history()
        
        with tab3:
            self._render_edit()
    
    def _render_add(self):
        """添加交易"""
        with st.form("add_transaction_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                symbol = st.text_input("📌 代码", placeholder="例如: AAPL")
                name = st.text_input("🏷️ 名称", placeholder="苹果公司")
                trade_type = st.selectbox("📊 类型", ["BUY", "SELL"],
                                         format_func=lambda x: "买入" if x == "BUY" else "卖出")
            
            with col2:
                quantity = st.number_input("📦 数量", min_value=1, step=1)
                price = st.number_input("💰 单价 (¥)", min_value=0.01, step=0.01, format="%.2f")
                commission = st.number_input("💸 手续费", min_value=0.0, step=0.01, format="%.2f")
                trade_date = st.date_input("📅 日期", value=datetime.now())
            
            submitted = st.form_submit_button("✅ 提交")
            
            if submitted:
                if not symbol:
                    st.error("请输入代码")
                    return
                if quantity <= 0 or price <= 0:
                    st.error("数量和价格必须大于0")
                    return
                
                success, msg = self.controller.add(
                    symbol, name, trade_type, quantity, price, commission,
                    trade_date.strftime('%Y-%m-%d')
                )
                
                if success:
                    st.success(f"✅ {msg}")
                    st.balloons()
                    # 更新资金记录
                    self.controller.update_capital(trade_date.strftime('%Y-%m-%d'))
                else:
                    st.error(f"❌ {msg}")
    
    def _render_history(self):
        """历史记录"""
        col1, col2, col3, col4 = st.columns([2, 2, 2, 1])
        
        with col1:
            symbol = st.text_input("🔍 筛选代码", placeholder="输入代码", key="history_symbol")
        with col2:
            start_date = st.date_input("开始日期", value=datetime.now() - timedelta(days=365), key="history_start")
        with col3:
            end_date = st.date_input("结束日期", value=datetime.now(), key="history_end")
        with col4:
            limit = st.number_input("记录数", min_value=10, max_value=500, value=100, step=10)
        
        transactions = self.controller.get_list(
            symbol=symbol if symbol else None,
            start_date=start_date.strftime('%Y-%m-%d'),
            end_date=end_date.strftime('%Y-%m-%d'),
            limit=limit
        )
        
        if not transactions:
            st.info("📭 暂无记录")
            return
        
        df = pd.DataFrame(transactions)
        
        # 统计
        total_buy = df[df['trade_type'] == 'BUY']['quantity'].sum() if 'quantity' in df else 0
        total_sell = df[df['trade_type'] == 'SELL']['quantity'].sum() if 'quantity' in df else 0
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("📊 总记录数", len(df))
        with col2:
            st.metric("📥 总买入", f"{total_buy:,.0f}")
        with col3:
            st.metric("📤 总卖出", f"{total_sell:,.0f}")
        
        st.markdown("---")
        
        # 显示
        display_df = df.copy()
        display_df['trade_type'] = display_df['trade_type'].map(lambda x: "🟢买入" if x == "BUY" else "🔴卖出")
        display_df['price'] = display_df['price'].map(lambda x: f"¥{x:.2f}")
        display_df['commission'] = display_df['commission'].map(lambda x: f"¥{x:.2f}")
        
        st.dataframe(display_df, use_container_width=True, hide_index=True)
    
    def _render_edit(self):
        """修改/删除交易"""
        st.subheader("✏️ 修改交易记录")
        
        col1, col2 = st.columns([1, 3])
        with col1:
            edit_id = st.number_input("输入记录 ID", min_value=1, step=1, key="edit_id")
        with col2:
            if st.button("📂 加载"):
                trans = self.controller.get(edit_id)
                if trans:
                    st.session_state['edit_trans'] = trans
                    st.success(f"✅ 已加载: {trans['symbol']} - {trans['trade_type']}")
                else:
                    st.error("❌ 未找到记录")
        
        if 'edit_trans' in st.session_state:
            t = st.session_state['edit_trans']
            with st.form("edit_form"):
                col1, col2 = st.columns(2)
                with col1:
                    e_symbol = st.text_input("代码", value=t['symbol'])
                    e_name = st.text_input("名称", value=t['name'] or '')
                    e_type = st.selectbox("类型", ["BUY", "SELL"],
                                         index=0 if t['trade_type'] == 'BUY' else 1)
                with col2:
                    e_qty = st.number_input("数量", min_value=1, value=t['quantity'])
                    e_price = st.number_input("价格", min_value=0.01, step=0.01, value=float(t['price']))
                    e_comm = st.number_input("手续费", min_value=0.0, step=0.01, value=float(t['commission']))
                    e_date = st.date_input("日期", value=t['trade_date'])
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    if st.form_submit_button("✅ 修改"):
                        success, msg = self.controller.update(
                            t['id'], e_symbol, e_name, e_type, e_qty, e_price, e_comm, e_date
                        )
                        if success:
                            st.success(f"✅ {msg}")
                            del st.session_state['edit_trans']
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")
                with col2:
                    if st.form_submit_button("🗑️ 删除"):
                        success, msg = self.controller.delete(t['id'])
                        if success:
                            st.success(f"✅ {msg}")
                            del st.session_state['edit_trans']
                            st.rerun()
                        else:
                            st.error(f"❌ {msg}")
                with col3:
                    if st.form_submit_button("取消"):
                        del st.session_state['edit_trans']
                        st.rerun()