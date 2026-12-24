import os
import pandas as pd, plotly.express as px, plotly.graph_objects as go, streamlit as st
import ask_data

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    return pd.read_parquet("orders_clean.parquet")

df = load()
st.title("Zippto Night Owl: are late-night orders making money?")
st.caption("Cleaned orders (tests, duplicates, refunds, UTC/IST and city spellings fixed). Cancelled orders excluded. "
           "Margin = 22% x (GMV - discount) + delivery fee - rider - packaging - night store cost.")

with st.sidebar:
    st.header("Filters")
    cities = st.multiselect("City", sorted(df.city.unique()), default=sorted(df.city.unique()))
    bands = st.multiselect("Hour band", list(df.band.cat.categories), default=list(df.band.cat.categories))
    wk = st.slider("Week (1 = 3 Aug; night launch = week 9)", 1, 16, (1, 16))
    grp = st.multiselect("Experiment group", ["control", "free_delivery"], default=["control", "free_delivery"])

f = df[df.city.isin(cities) & df.band.isin(bands) & df.week.between(*wk) & df.experiment_group.isin(grp)]
if f.empty:
    st.warning("No orders match these filters."); st.stop()

cust = f.groupby("customer_id").size()
c = st.columns(6)
c[0].metric("Orders", f"{len(f):,}")
c[1].metric("GMV", f"₹{f.gmv.sum()/1e7:.2f} Cr")
c[2].metric("AOV", f"₹{f.gmv.mean():,.0f}")
c[3].metric("Margin / order", f"₹{f.cm.mean():,.1f}")
c[4].metric("Repeat rate (2+ orders)", f"{(cust >= 2).mean():.1%}")
c[5].metric("On-time %", f"{f.on_time.mean():.1%}")

t1, t2, t3, t4, t5, t6 = st.tabs(["Unit economics", "Trends", "Experiment", "Drill-down", "Night forecast", "Ask the data"])

with t1:
    h = f.groupby("hour").agg(orders=("cm", "size"), margin=("cm", "mean")).reset_index()
    st.plotly_chart(px.bar(h, x="hour", y="margin", title="Margin per order by hour (₹)"), width="stretch")
    comp = f.groupby("band", observed=True)[["net_rev", "rider", "pack", "store_cost", "cm"]].mean().round(2)
    st.dataframe(comp, width="stretch")
    cb = f.pivot_table(index="city", columns="band", values="cm", aggfunc="mean", observed=True).round(1)
    st.write("Margin per order, city x hour band (₹)"); st.dataframe(cb, width="stretch")

with t2:
    w = f.groupby(["week", "band"], observed=True).size().reset_index(name="orders")
    st.plotly_chart(px.bar(w, x="week", y="orders", color="band", title="Orders per week by hour band"), width="stretch")
    m = f.groupby("week").agg(margin=("cm", "mean"), on_time=("on_time", "mean")).reset_index()
    st.plotly_chart(px.line(m, x="week", y="margin", title="Margin per order by week (₹)", markers=True), width="stretch")

with t3:
    n = pd.read_csv("experiment_assignment.csv").experiment_group.value_counts()
    nt = df[df.night & df.post & df.city.isin(cities) & df.week.between(*wk)]
    k = nt.groupby(["launch_week", "experiment_group"]).size().reset_index(name="orders")
    k["per_customer"] = k.orders / k.experiment_group.map(n)
    st.plotly_chart(px.line(k, x="launch_week", y="per_customer", color="experiment_group", markers=True,
                            title="Night orders per assigned customer: the free-delivery lift fades"), width="stretch")
    g = nt.groupby("experiment_group").agg(orders=("cm", "size"), aov=("gmv", "mean"), margin_per_order=("cm", "mean"))
    st.dataframe(g.round(2), width="stretch")
    st.caption("Full test results (CIs, randomisation check) are in the report.")

with t4:
    city = st.selectbox("City", ["All"] + sorted(f.city.unique()))
    s = f if city == "All" else f[f.city == city]
    stores = s.groupby("store_id").agg(orders=("cm", "size"), gmv=("gmv", "sum"), margin_per_order=("cm", "mean"),
                                       total_margin=("cm", "sum"), on_time=("on_time", "mean")).round(2).sort_values("total_margin")
    st.dataframe(stores, width="stretch")
    sid = st.selectbox("Store", stores.index)
    daily = s[s.store_id == sid].groupby("date").agg(orders=("cm", "size"), margin=("cm", "sum")).reset_index()
    st.plotly_chart(px.bar(daily, x="date", y="margin", title=f"{sid}: daily margin (₹)"), width="stretch")

with t5:
    st.subheader("Night demand: next 4 weeks")
    hist = pd.read_csv("night_daily_orders.csv", index_col=0, parse_dates=True)
    fc = pd.read_csv("night_forecast_28d.csv", parse_dates=["date"])
    wkf = pd.read_csv("night_forecast_weekly.csv")
    scope = st.selectbox("Scope", ["Total", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])
    f = fc[fc.city == scope]
    fig = go.Figure()
    fig.add_scatter(x=hist.index, y=hist[scope], name="actual", mode="lines")
    fig.add_scatter(x=f.date, y=f.high80, line=dict(width=0), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=f.date, y=f.low80, fill="tonexty", line=dict(width=0), name="80% range", fillcolor="rgba(99,110,250,0.2)")
    fig.add_scatter(x=f.date, y=f.forecast, name="forecast", line=dict(dash="dash"))
    fig.update_layout(title=f"Night orders per day: {scope}", yaxis_title="orders")
    st.plotly_chart(fig, width="stretch")
    w = wkf[wkf.city == scope].round(0).astype({"forecast": int, "low80": int, "high80": int})
    st.dataframe(w[["week", "forecast", "low80", "high80"]].set_index("week"), width="stretch")
    st.caption("Method: average of the last 14 days x a day-of-week factor (+/-3%). On a back-test of the final 2 weeks this beat a linear trend "
               "(2-week total off by 1.0% vs 3.3%). Free-delivery demand has faded to the control level, so volume is flat. "
               "The range covers day-to-day noise only, not a change in policy. If the fee is restored for everyone, expect about 2% fewer night orders.")

with t6:
    st.subheader("Ask the data")
    con = st.cache_resource(ask_data.connect)()
    presets = ask_data.preset_questions()
    pick = st.selectbox("Preset questions (no API key needed)", list(presets))
    if st.button("Run preset"):
        st.code(presets[pick], language="sql"); st.dataframe(ask_data.run(con, presets[pick]), width="stretch")
    try:
        key = os.environ.get("ANTHROPIC_API_KEY") or st.secrets["ANTHROPIC_API_KEY"]
    except Exception:      # no secrets configured: preset questions only
        key = None
    if key: os.environ["ANTHROPIC_API_KEY"] = key
    st.divider()
    if not key:
        st.info("Free-text questions need an ANTHROPIC_API_KEY in the app's secrets. The preset questions above work without one.")
    else:
        st.session_state.setdefault("chat", []); st.session_state.setdefault("n_asked", 0)
        for m in st.session_state.chat:
            with st.chat_message(m["role"]):
                st.write(m["text"])
                if m.get("sql"): st.code(m["sql"], language="sql")
                if m.get("df") is not None: st.dataframe(m["df"], width="stretch")
        q = st.chat_input("e.g. Which store has the worst night margin per order since launch?")
        if q:
            st.session_state.chat.append({"role": "user", "text": q})
            if st.session_state.n_asked >= 10:
                st.session_state.chat.append({"role": "assistant", "text": "Question limit reached for this session. Please refresh the page."})
            else:
                st.session_state.n_asked += 1
                try:
                    r = ask_data.ask(con, q)
                    st.session_state.chat.append({"role": "assistant", "text": r["answer"], "sql": r["sql"], "df": r["df"]})
                except Exception as e:
                    st.session_state.chat.append({"role": "assistant", "text": f"Sorry, I could not answer that: {e}"})
            st.rerun()
