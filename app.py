# -*- coding: utf-8 -*-
"""
北京补贴/申报通知雷达 · Streamlit 展示端（只读）
数据：Cloudflare R2 上的加密 DuckDB 文件（每日由服务器端任务更新并发布）
密钥：只存在 Streamlit Secrets（DUCKDB_KEY），本仓库不含密钥。
"""
import datetime, os, tempfile, urllib.request

import duckdb
import streamlit as st

DATA_URL = st.secrets.get("DATA_URL", "https://aihot.questdblab.org/data/public/subsidy-beijing/subsidy_beijing.duckdb")
KEY = st.secrets.get("DUCKDB_KEY", "")

st.set_page_config(page_title="北京补贴/申报通知雷达", page_icon="📋", layout="centered")

@st.cache_data(ttl=1800)
def load_data():
    req = urllib.request.Request(DATA_URL, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=60).read()
    fd, path = tempfile.mkstemp(suffix=".duckdb")
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
    con = duckdb.connect()
    con.execute(f"ATTACH '{path}' AS enc (ENCRYPTION_KEY '{KEY}', READ_ONLY)")
    rows = con.execute("""SELECT title, org, pub_date, deadline, url, is_apply, deadline_snippet, source
                          FROM enc.notices ORDER BY pub_date DESC, deadline ASC""").fetchall()
    upd = con.execute("SELECT v FROM enc.meta WHERE k='updated_at'").fetchone()
    con.close()
    os.remove(path)
    return rows, (upd[0] if upd else "")

def days_left(dl, today):
    try:
        return (datetime.date.fromisoformat(dl) - today).days
    except Exception:
        return None

def card(r, today):
    title, org, pub_date, deadline, url, is_apply, snippet, source = r
    dl = days_left(deadline, today) if deadline else None
    badge = ""
    if dl is not None:
        if dl < 0: badge = "⚫ 已截止"
        elif dl <= 3: badge = f"🔴 剩 {dl} 天（{deadline}）"
        elif dl <= 15: badge = f"🟠 剩 {dl} 天（{deadline}）"
        else: badge = f"🟢 {deadline} 截止"
    st.markdown(f"**[{title}]({url})** {badge}")
    st.caption(f"{org} · 发布 {pub_date} · 来源 {source}")
    if snippet:
        st.caption(f"截止依据：…{snippet}…")
    st.divider()

def main():
    st.title("北京补贴 / 项目申报通知雷达")
    if not KEY:
        st.error("未配置密钥：请在 Streamlit Secrets 中填入 DUCKDB_KEY 后重启应用。")
        st.stop()
    try:
        rows, updated_at = load_data()
    except Exception as e:
        st.error(f"数据加载失败：{e}")
        st.stop()
    today = datetime.date.today()
    apply_rows = [r for r in rows if r[5]]
    urgent = [r for r in apply_rows if r[3] and (d := days_left(r[3], today)) is not None and 0 <= d <= 15]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("库内通知", len(rows))
    c2.metric("申报类", len(apply_rows))
    c3.metric("15 天内截止", len(urgent))
    c4.metric("数据更新", updated_at[5:] if updated_at else "—")
    q = st.text_input("搜索标题关键词")
    src = st.selectbox("来源", ["全部来源", "北京市科委·申报日历", "北京市经信局·政策文件"])
    def show(r):
        return (not q or q in r[0]) and (src == "全部来源" or r[7] == src)
    st.subheader(f"⏰ 15 天内截止（{len([r for r in urgent if show(r)])}）")
    for r in [r for r in urgent if show(r)]:
        card(r, today)
    st.subheader("📋 全部申报类")
    for r in [r for r in apply_rows if show(r)]:
        card(r, today)
    st.subheader("其他政策文件")
    for r in [r for r in rows if not r[5] and show(r)]:
        card(r, today)
    st.caption("口径：只汇总北京市科委、北京市经信局官方公示信息；截止日由程序从正文提取并附原文片段，申报前请点击标题到原文复核。数据文件经 AES-GCM 加密存储于 Cloudflare R2。")

if __name__ == "__main__":
    main()
