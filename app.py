# -*- coding: utf-8 -*-
"""
北京补贴/申报通知雷达 · Streamlit 展示端（只读 · 商业版界面 v2 美化版）
数据：Cloudflare R2 上的加密 DuckDB（每日自动更新）；密钥只在 Streamlit Secrets。
展示口径按申报人习惯：先看「还来得及报的」，按截止日从近到远，剩余天数重点突出。
v2 变化（仅表现层，数据/筛选/口径逻辑与上一版完全一致）：
  - 顶部渐变品牌横幅 + 数据更新时间胶囊
  - 四个指标改为大号 KPI 卡片（白底、阴影、悬停上浮）
  - 通知卡片按紧迫度加左侧色条，标题/徽章/元信息层级重排
  - 隐藏 Streamlit 默认菜单与页脚，整体圆角、留白、字体统一
  - 深色模式自适应（跟随系统/浏览器主题）
"""
import datetime, os, tempfile, urllib.request

import duckdb
import streamlit as st

DATA_URL = st.secrets.get("DATA_URL", "https://aihot.questdblab.org/data/public/subsidy-beijing/subsidy_beijing.duckdb")
KEY = st.secrets.get("DUCKDB_KEY", "")

st.set_page_config(page_title="北京补贴雷达 · 申报通知与截止日提醒", page_icon="📋", layout="wide")

st.markdown("""<style>
:root{
  --ink:#1a2332; --sub:#5b6b80; --faint:#8a97a8;
  --card-bg:#ffffff; --line:#e7ecf2; --page:#f4f6fa;
  --red:#d92d20; --orange:#e8730c; --green:#12805c; --blue:#2471a3; --gray:#98a2b3;
  --shadow:0 1px 3px rgba(16,24,40,.06),0 4px 14px rgba(16,24,40,.06);
  --shadow-hover:0 2px 6px rgba(16,24,40,.08),0 10px 24px rgba(16,24,40,.10);
}
@media (prefers-color-scheme: dark){
  :root{
    --ink:#e8eef6; --sub:#a7b4c6; --faint:#7d8ea3;
    --card-bg:#161d29; --line:#263145; --page:#0d1320;
    --shadow:0 1px 3px rgba(0,0,0,.4),0 4px 14px rgba(0,0,0,.35);
    --shadow-hover:0 2px 6px rgba(0,0,0,.5),0 10px 24px rgba(0,0,0,.45);
  }
}
html,body,[class*="css"]{font-family:"PingFang SC","Microsoft YaHei","Noto Sans SC",-apple-system,"Segoe UI",sans-serif}
.stApp{background:var(--page)}
.block-container{max-width:1180px;padding-top:1.2rem;padding-bottom:2rem}
#MainMenu,footer,[data-testid="stDeployButton"],[data-testid="stToolbar"]{display:none!important}
header[data-testid="stHeader"]{background:transparent}
/* ---------- 品牌横幅 ---------- */
.hero{background:linear-gradient(120deg,#0b3b6e 0%,#1160a8 55%,#0e7c86 100%);
  border-radius:16px;padding:26px 30px 22px;margin-bottom:18px;color:#fff;
  box-shadow:0 8px 28px rgba(11,59,110,.28)}
.hero h1{font-size:30px;margin:0 0 6px;font-weight:800;letter-spacing:.5px;color:#fff}
.hero p{margin:0;font-size:14.5px;color:rgba(255,255,255,.85)}
.hero .pill{display:inline-block;margin-top:12px;background:rgba(255,255,255,.16);
  border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:3px 12px;font-size:12.5px;color:#fff}
/* ---------- KPI 指标卡（按钮改造） ---------- */
div[data-testid="stButton"]>button{
  background:var(--card-bg);border:1px solid var(--line);border-radius:14px;
  box-shadow:var(--shadow);padding:14px 10px 12px;min-height:96px;width:100%;
  transition:transform .15s ease,box-shadow .15s ease;white-space:pre-line}
div[data-testid="stButton"]>button:hover{transform:translateY(-2px);box-shadow:var(--shadow-hover);border-color:var(--line)}
div[data-testid="stButton"]>button p{font-size:14px;color:var(--sub);line-height:1.5}
div[data-testid="stButton"]>button strong{font-size:27px;color:var(--ink);font-weight:800}
/* ---------- 通知卡片 ---------- */
.card{background:var(--card-bg);border:1px solid var(--line);border-left:5px solid var(--blue);
  border-radius:12px;padding:14px 18px 12px;margin:10px 0;box-shadow:var(--shadow);
  transition:transform .15s ease,box-shadow .15s ease}
.card:hover{transform:translateY(-1px);box-shadow:var(--shadow-hover)}
.card.c-red{border-left-color:var(--red)} .card.c-orange{border-left-color:var(--orange)}
.card.c-green{border-left-color:var(--green)} .card.c-gray{border-left-color:var(--gray)}
.card a{font-size:16.5px;font-weight:700;text-decoration:none;color:var(--ink)}
.card a:hover{color:#1160a8;text-decoration:underline}
.meta{color:var(--sub);font-size:13px;margin-top:6px;display:flex;align-items:center;flex-wrap:wrap;gap:6px}
.snip{color:var(--faint);font-size:12px;margin-top:5px}
.new{color:var(--red);font-weight:700;font-size:12.5px}
.badge{display:inline-block;padding:2px 11px;border-radius:999px;color:#fff;font-size:12.5px;font-weight:600}
.b-red{background:var(--red)} .b-orange{background:var(--orange)} .b-green{background:var(--green)}
.b-gray{background:var(--gray)} .b-blue{background:var(--blue)}
/* ---------- 区块标题与控件 ---------- */
h2,h3{color:var(--ink)}
[data-testid="stSubheader"]{font-size:19px;font-weight:750;margin-top:1.1rem}
div[data-testid="stTextInput"] input,div[data-testid="stSelectbox"] div[data-baseweb="select"]{
  border-radius:10px;background:var(--card-bg)}
[data-testid="stCaptionContainer"] p{color:var(--faint);font-size:12.5px}
hr{border-color:var(--line)}
</style>""", unsafe_allow_html=True)

@st.cache_data(ttl=1800)
def load_data():
    req = urllib.request.Request(DATA_URL, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=60).read()
    fd, path = tempfile.mkstemp(suffix=".duckdb")
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
    con = duckdb.connect()
    con.execute(f"ATTACH '{path}' AS enc (ENCRYPTION_KEY '{KEY}', READ_ONLY)")
    rows = con.execute("""SELECT title, org, pub_date, deadline, url, is_apply, deadline_snippet, source, first_seen
                          FROM enc.notices""").fetchall()
    upd = con.execute("SELECT v FROM enc.meta WHERE k='updated_at'").fetchone()
    con.close()
    os.remove(path)
    return rows, (upd[0] if upd else "")

def days_left(dl, today):
    try:
        return (datetime.date.fromisoformat(dl) - today).days
    except Exception:
        return None

def badge_html(dl, today):
    d = days_left(dl, today) if dl else None
    if d is None:
        return '<span class="badge b-blue">截止日见原文</span>'
    if d < 0:
        return f'<span class="badge b-gray">{dl} 已截止</span>'
    if d <= 7:
        return f'<span class="badge b-red">⏰ 剩 {d} 天 · {dl} 截止</span>'
    if d <= 30:
        return f'<span class="badge b-orange">剩 {d} 天 · {dl} 截止</span>'
    return f'<span class="badge b-green">{dl} 截止 · 剩 {d} 天</span>'

def card_class(dl, today):
    d = days_left(dl, today) if dl else None
    if d is None:
        return ""
    if d < 0:
        return "c-gray"
    if d <= 7:
        return "c-red"
    if d <= 30:
        return "c-orange"
    return "c-green"

def card(r, today):
    title, org, pub_date, deadline, url, is_apply, snippet, source, first_seen = r
    is_new = False
    try:
        is_new = (today - datetime.date.fromisoformat(first_seen)).days <= 7
    except Exception:
        pass
    new_tag = ' <span class="new">🆕 本周新增</span>' if is_new else ""
    snip = f'<div class="snip">截止依据：…{snippet}…</div>' if snippet else ""
    st.markdown(f"""<div class="card {card_class(deadline, today)}"><a href="{url}" target="_blank">{title}</a>{new_tag}
    <div class="meta">{badge_html(deadline, today)}<span>{org} · 发布 {pub_date} · {source}</span></div>{snip}</div>""",
                unsafe_allow_html=True)

def main():
    try:
        rows, updated_at = load_data()
    except Exception as e:
        st.markdown("""<div class="hero"><h1>📋 北京补贴雷达</h1>
        <p>北京市科委 · 市经信局官方申报通知 ｜ 按截止日排序，剩几天一眼看清</p></div>""",
                    unsafe_allow_html=True)
        if not KEY:
            st.error("未配置密钥：请在 Streamlit Secrets 中填入 DUCKDB_KEY 后重启应用。")
        else:
            st.error(f"数据加载失败：{e}")
        st.stop()
    st.markdown(f"""<div class="hero"><h1>📋 北京补贴雷达</h1>
    <p>北京市科委 · 市经信局官方申报通知 ｜ 按截止日排序，剩几天一眼看清</p>
    <span class="pill">数据每日自动更新 · 最近更新 {updated_at}</span></div>""",
                unsafe_allow_html=True)
    today = datetime.date.today()
    apply_rows = [r for r in rows if r[5]]
    def dl_of(r):
        return days_left(r[3], today) if r[3] else None
    open_rows = [r for r in apply_rows if dl_of(r) is None or dl_of(r) >= 0]
    urgent7 = [r for r in apply_rows if dl_of(r) is not None and 0 <= dl_of(r) <= 7]
    due30 = [r for r in apply_rows if dl_of(r) is not None and 0 <= dl_of(r) <= 30]
    week_new = [r for r in apply_rows if r[8] and (today - datetime.date.fromisoformat(r[8])).days <= 7]
    # 主要指标重点突出（可点击：点指标即筛选下方列表）
    if "view" not in st.session_state:
        st.session_state.view = "home"
    def goto(view_name):
        st.session_state.view = view_name
        st.session_state.q_input = ""
        st.session_state.src_select = "全部来源"
    k1, k2, k3, k4 = st.columns(4)
    if k1.button(f"🟢 正在申报中\n\n**{len(open_rows)} 条**", use_container_width=True):
        goto("open")
    if k2.button(f"🔴 7 天内截止\n\n**{len(urgent7)} 条**", use_container_width=True):
        goto("urgent7")
    if k3.button(f"🟠 30 天内截止\n\n**{len(due30)} 条**", use_container_width=True):
        goto("due30")
    if k4.button(f"🆕 近 7 天新增\n\n**{len(week_new)} 条**", use_container_width=True):
        goto("new7")
    st.caption(f"库内共 {len(rows)} 条通知（申报类 {len(apply_rows)} 条） · 点上方任一指标可只看该类，再点「查看全部」回到总览")
    # 筛选区
    f1, f2, f3 = st.columns([3, 2, 1])
    q = f1.text_input("🔍 搜索标题关键词", placeholder="如：人工智能 / 融资担保 / 征集", key="q_input")
    src = f2.selectbox("来源", ["全部来源", "北京市科委·申报日历", "北京市经信局·政策文件"], key="src_select")
    only_open = f3.toggle("只看未截止", value=True)
    def show(r):
        if q and q not in r[0]:
            return False
        if src != "全部来源" and r[7] != src:
            return False
        if only_open and dl_of(r) is not None and dl_of(r) < 0:
            return False
        return True
    def by_deadline(rs):
        return sorted(rs, key=lambda r: (dl_of(r) is None, dl_of(r) if dl_of(r) is not None else 9999))
    view = st.session_state.view
    view_titles = {"open": "🟢 正在申报中", "urgent7": "🔥 7 天内截止 · 最急",
                   "due30": "🟠 30 天内截止", "new7": "🆕 近 7 天新增"}
    view_rows = {"open": open_rows, "urgent7": urgent7, "due30": due30, "new7": week_new}
    if view in view_rows:
        hc, bc = st.columns([4, 1])
        hc.subheader(f"{view_titles[view]}（{len([r for r in view_rows[view] if show(r)])} 条）")
        if bc.button("✖ 查看全部", use_container_width=True):
            st.session_state.view = "home"
            st.rerun()
        lst = [r for r in by_deadline(view_rows[view]) if show(r)]
        if lst:
            for r in lst: card(r, today)
        else:
            st.info("当前筛选下没有符合的通知。")
    else:
        st.subheader("🔥 7 天内截止 · 最急")
        lst = [r for r in by_deadline(urgent7) if show(r)]
        if lst:
            for r in lst: card(r, today)
        else:
            st.info("当前筛选下，7 天内没有要截止的申报。")
        st.subheader("⏰ 30 天内截止")
        lst = [r for r in by_deadline(due30) if show(r) and dl_of(r) > 7]
        if lst:
            for r in lst: card(r, today)
        else:
            st.info("当前筛选下，8–30 天内没有要截止的申报。")
        st.subheader("📋 全部申报类 · 按截止日从近到远")
        lst = [r for r in by_deadline(apply_rows) if show(r)]
        for r in lst: card(r, today)
    with st.expander("其他政策文件（非申报类）"):
        for r in [r for r in rows if not r[5] and show(r)]:
            card(r, today)
    st.divider()
    st.caption("数据来源：北京市科学技术委员会、中关村科技园区管理委员会「申报日历」、北京市经济和信息化局「政策文件」（官方公开栏目）。截止日由程序从通知正文提取并附原文片段，个别通知截止日在附件中、显示为「见原文」；申报前请点击标题到原文复核。数据文件经 AES-GCM 加密存储于 Cloudflare R2。")

if __name__ == "__main__":
    main()
