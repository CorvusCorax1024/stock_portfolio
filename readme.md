# 1. 激活虚拟环境
conda activate stock_portfolio

# 2. 安装依赖
pip install -r requirements.txt

# 3. 运行迁移脚本（先创建表）
python -c "from migrate_full import migrate_database; migrate_database()"

# 4. 运行程序
streamlit run app.py
# 或
python run.py