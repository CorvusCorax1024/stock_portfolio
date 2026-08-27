# run.py
import subprocess
import sys

if __name__ == "__main__":
    print("=" * 50)
    print("📊 证券持仓管理系统")
    print("=" * 50)
    print("正在启动...")
    subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py"])