"""Arachne Web MVP - Streamlit 入口文件。

资产状态红绿灯仪表盘的 Web 界面。
"""

import streamlit as st

from database import init_db

# 页面配置
st.set_page_config(
    page_title="Arachne Dashboard",
    page_icon="🕷️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main():
    """主入口函数。"""
    # 初始化数据库
    init_db()

    st.title("🕷️ Arachne - 资产状态仪表盘")
    st.markdown("---")

    # 占位内容 - 后续 QUEST 中实现
    st.info("🚧 仪表盘功能开发中... (QUEST W-03)")

    # 侧边栏
    with st.sidebar:
        st.header("导航")
        st.markdown("""
        - 📊 资产看板
        - 📝 指令输入
        - 📈 统计报表
        """)

        st.markdown("---")
        st.caption("Arachne Web MVP v0.1.0")


if __name__ == "__main__":
    main()
