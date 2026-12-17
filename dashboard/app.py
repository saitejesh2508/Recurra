import os, requests, streamlit as st, plotly.express as px
st.set_page_config(page_title="RECURRA", layout="wide")
API = os.getenv("API_URL", "http://localhost:8000")
key = st.sidebar.text_input("Team API key", type="password")
page = st.sidebar.radio("RECURRA", ["Command center", "Investigate", "Memory", "Intelligence", "Benchmark", "System health"])
st.title(page)
if not key: st.info("Enter your team API key to load data."); st.stop()

def api(method, path, **kw):
    try: r = requests.request(method, API + path, headers={"x-api-key": key}, timeout=200, **kw)
    except requests.RequestException: st.error("Backend unreachable. Start the API."); st.stop()
    if not r.ok: st.error(r.json().get("detail")); st.stop()
    return r.json()

def form(button):
    with st.form(button):
        v = {"title": st.text_input("Title"), "service": st.text_input("Service", "orders-api"),
             "description": st.text_area("What is happening?"), "deployment": st.text_input("Recent deployment")}
        f = st.file_uploader("Log file", type=["log", "txt"])
        v["logs"] = st.text_area("Or paste logs")
        if st.form_submit_button(button):
            if f: v["logs"] = f.getvalue().decode(errors="replace")[-20000:]
            return v

def show(d):
    for h in d["hypotheses"]:
        st.markdown(f"**Hypothesis ({h['confidence']:.0%}):** {h['cause']}"); st.write(h["evidence"])
    for k in ["avoid", "differences", "steps", "risks", "verification", "cited_incidents"]:
        if d[k]: st.subheader(k.replace("_", " ").capitalize()); st.write(d[k])

if page == "Command center":
    a = api("get", "/analytics"); x = api("get", "/incidents")
    for c, k in zip(st.columns(4), ["total", "open", "resolved"]): c.metric(k.capitalize(), a[k])
    st.dataframe([{k: d[k] for k in ["id", "service", "title", "status"]} for d in x[:20]], use_container_width=True)
elif page == "Investigate":
    if v := form("Investigate incident"):
        iid = api("post", "/incidents", json=v)["id"]
        with st.spinner("Recalling past incidents"): st.session_state.cur = api("post", f"/incidents/{iid}/investigate")
    if d := st.session_state.get("cur"):
        show(d["diagnosis"])
        with st.expander("Recalled memories"): st.write(d["memories"])
        with st.form("resolve"):
            r = {k: st.text_area(k.replace("_", " ").capitalize()) for k in ["root_cause", "fix", "evidence", "failed_attempts", "approved_by"]}
            ok = st.checkbox("I verified this resolution")
            if st.form_submit_button("Retain resolution") and ok:
                api("post", f"/incidents/{d['id']}/resolve", json=r); st.success("Resolution retained")
elif page == "Memory":
    if q := st.text_input("Search memory", "failed fixes and verified resolutions"):
        for m in api("get", "/memory", params={"q": q}): st.markdown(f"`{m['id']}` {m['text']}")
elif page == "Intelligence":
    a = api("get", "/analytics")
    for k in ["causes", "services"]:
        if a[k]: st.plotly_chart(px.bar(x=list(a[k].values()), y=list(a[k]), orientation="h", title=k.capitalize(), template="plotly_dark"))
    st.subheader("Recurring root causes"); st.write(a["recurring"] or "None yet")
    st.caption("A shared root-cause label links incidents. It does not prove one caused another.")
elif page == "Benchmark":
    if v := form("Compare agents"):
        r = api("post", "/benchmark", json=v)
        for c, k, n in zip(st.columns(2), ["no_memory", "with_memory"], ["No memory", "Hindsight memory"]):
            with c:
                st.header(n); st.metric("Past incidents cited", len(r[k]["cited_incidents"])); st.metric("Failed fixes flagged", len(r[k]["avoid"])); show(r[k])
else: st.json(api("get", "/health"))
