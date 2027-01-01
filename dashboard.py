"""DASHBOARD TEMPS REEL : MongoDB -> Streamlit (se met a jour tout seul)."""
from datetime import datetime, timedelta
import plotly.graph_objects as go
import streamlit as st
from pymongo import MongoClient

COLORS = {"T101": "#5BB8FF", "T102": "#34D3B0", "T103": "#FFB547"}
MUTED, LINE, PANEL = "#7F9BB3", "#1F3A52", "#13283C"

st.set_page_config(page_title="Parc éolien en direct", page_icon="🌬️", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;600;700&display=swap');
html, body, .stApp, [class*="css"] { font-family: 'Sora', sans-serif; }
.stApp { background: #0B1824; color: #DCE8F3; }
footer, #MainMenu { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.4rem; max-width: 1500px; }
section[data-testid="stSidebar"] { background: #0F2133; border-right: 1px solid #1F3A52; }
h1 { font-weight: 700; letter-spacing: -0.03em; margin: 0; }
.sub { color: #7F9BB3; font-size: .9rem; margin-top: .2rem; }
.live { display: inline-flex; align-items: center; gap: .5rem; color: #34D3B0; font-size: .85rem; }
.dot { width: 9px; height: 9px; border-radius: 50%; background: #34D3B0; animation: pulse 1.6s infinite; }
@keyframes pulse { 0% { box-shadow: 0 0 0 0 rgba(52,211,176,.6); } 100% { box-shadow: 0 0 0 10px rgba(52,211,176,0); } }
@media (prefers-reduced-motion: reduce) { .dot { animation: none; } }
.band { display: flex; border-top: 1px solid #1F3A52; border-bottom: 1px solid #1F3A52; margin: 1.1rem 0 1.6rem; }
.band > div { flex: 1; padding: 14px 22px; border-left: 1px solid #1F3A52; }
.band > div:first-child { border-left: 0; padding-left: 0; }
.k { font-size: .78rem; color: #7F9BB3; }
.v { font-size: 1.9rem; font-weight: 600; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.u { font-size: .9rem; color: #7F9BB3; margin-left: .3rem; font-weight: 400; }
.tur { display: flex; align-items: center; justify-content: space-between; border-bottom: 2px solid; padding-bottom: .4rem; }
.tn { font-size: 1.25rem; font-weight: 700; }
.chip { font-size: .75rem; padding: 3px 10px; border-radius: 99px; }
.ok { background: rgba(52,211,176,.15); color: #34D3B0; }
.idle { background: rgba(255,181,71,.15); color: #FFB547; }
.off { background: rgba(255,107,107,.15); color: #FF8A8A; }
.foot { color: #7F9BB3; font-size: .85rem; text-align: center; margin-top: -.6rem; }
table.feed { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
table.feed th { text-align: left; color: #7F9BB3; font-weight: 400; font-size: .8rem; padding: 8px 12px; border-bottom: 1px solid #1F3A52; }
table.feed td { padding: 8px 12px; border-bottom: 1px solid #13283C; }
.nul { color: #7F9BB3; }
h3 { font-weight: 600; font-size: 1.05rem !important; }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def get_col():
    return MongoClient("127.0.0.1", 27018)["wind_farm"]["measures"]


col = get_col()


def agg(pipeline):
    return list(col.aggregate(pipeline))


def fr(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ")


def style(fig, h=300, legend=True):
    fig.update_layout(
        height=h, margin=dict(l=10, r=10, t=10, b=10), showlegend=legend,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Sora", color="#DCE8F3"),
        legend=dict(orientation="h", y=1.12, x=0),
        xaxis=dict(gridcolor=LINE, zeroline=False), yaxis=dict(gridcolor=LINE, zeroline=False))
    return fig


# ---------- Barre laterale ----------
st.sidebar.header("Réglages")
window = st.sidebar.selectbox("Fenêtre de temps", ["2 min", "5 min", "15 min", "1 h", "Tout"], index=1)
turbines = st.sidebar.multiselect("Éoliennes", list(COLORS), default=list(COLORS))
refresh = st.sidebar.select_slider("Rafraîchissement (secondes)", [1, 2, 5, 10], value=2)
pause = st.sidebar.checkbox("Mettre en pause")
minutes = {"2 min": 2, "5 min": 5, "15 min": 15, "1 h": 60}.get(window)

if not turbines:
    st.info("Choisissez au moins une éolienne dans la barre latérale.")
    st.stop()


@st.fragment(run_every=None if pause else refresh)
def live():
    now = datetime.now()
    match = {"turbine_id": {"$in": turbines}}
    if minutes:
        match["ts"] = {"$gte": now - timedelta(minutes=minutes)}

    # ---------- En-tete ----------
    c1, c2 = st.columns([3, 1])
    c1.markdown("# Parc éolien")
    c1.markdown('<div class="sub">Mesures des éoliennes T101, T102 et T103, lues dans MongoDB</div>',
                unsafe_allow_html=True)
    c2.markdown(f'<div style="text-align:right;padding-top:1rem"><span class="live"><span class="dot"></span>'
                f'{"En pause" if pause else "En direct"}, mis à jour à {now:%H:%M:%S}</span></div>', unsafe_allow_html=True)

    if col.find_one({}, {"_id": 1}) is None:
        st.warning("MongoDB est vide. Lancez les générateurs, ingest.py et store.py.")
        return

    # ---------- Bandeau d'indicateurs ----------
    tot = agg([{"$match": {"turbine_id": {"$in": turbines}}},
               {"$group": {"_id": "$turbine_id", "kwh": {"$sum": "$energy"}, "n": {"$sum": 1}}}])
    win = agg([{"$match": match},
               {"$group": {"_id": None, "n": {"$sum": 1},
                           "nulls": {"$sum": {"$cond": [{"$eq": ["$wind_speed", None]}, 1, 0]}}}}])
    rate = col.count_documents({"turbine_id": {"$in": turbines}, "ts": {"$gte": now - timedelta(seconds=60)}})
    tot_kwh = sum(r["kwh"] for r in tot)
    tot_n = sum(r["n"] for r in tot)
    n_win = win[0]["n"] if win else 0
    null_pct = 100 * win[0]["nulls"] / n_win if n_win else 0
    st.markdown(f"""
    <div class="band">
      <div><div class="k">Énergie totale exportée</div><div class="v">{fr(tot_kwh)}<span class="u">kWh</span></div></div>
      <div><div class="k">Mesures stockées</div><div class="v">{fr(tot_n)}</div></div>
      <div><div class="k">Arrivée des données</div><div class="v">{rate}<span class="u">mesures / min</span></div></div>
      <div><div class="k">Valeurs manquantes (fenêtre)</div><div class="v">{null_pct:.1f}<span class="u">%</span></div></div>
    </div>""", unsafe_allow_html=True)

    # ---------- Jauges par eolienne ----------
    cols = st.columns(len(turbines))
    for c, t in zip(cols, turbines):
        last = col.find_one({"turbine_id": t}, sort=[("ts", -1)]) or {}
        age = (now - last["ts"]).total_seconds() if last else 9999
        p, w = last.get("power"), last.get("wind_speed")
        if age > 10:
            chip, label = "off", "Hors ligne"
        elif p is None:
            chip, label = "idle", "Signal manquant"
        elif p <= 0:
            chip, label = "idle", "À l'arrêt"
        else:
            chip, label = "ok", "En production"
        total_t = next((r["kwh"] for r in tot if r["_id"] == t), 0)
        with c:
            st.markdown(f'<div class="tur" style="border-color:{COLORS[t]}"><span class="tn" '
                        f'style="color:{COLORS[t]}">{t}</span><span class="chip {chip}">{label}</span></div>',
                        unsafe_allow_html=True)
            fig = go.Figure(go.Indicator(
                mode="gauge+number", value=max(p or 0, 0),
                number=dict(suffix=" kW", font=dict(size=34, family="Sora")),
                gauge=dict(axis=dict(range=[0, 2100], tickcolor=MUTED, nticks=5),
                           bar=dict(color=COLORS[t], thickness=0.3), bgcolor=PANEL, borderwidth=0)))
            st.plotly_chart(style(fig, 200, False), width="stretch", key=f"g{t}")
            st.markdown(f'<div class="foot">Vent {fr(w, 1) if w is not None else "-"} m/s, '
                        f'total {fr(total_t)} kWh</div>', unsafe_allow_html=True)

    st.markdown("&nbsp;")
    left, right = st.columns([2, 1])

    # ---------- Puissance en direct ----------
    with left:
        st.markdown("### Puissance en direct")
        docs = list(col.find(match, {"_id": 0, "turbine_id": 1, "ts": 1, "power": 1})
                    .sort("ts", -1).limit(900))
        docs.reverse()
        if docs:
            fig = go.Figure()
            for t in turbines:
                d = [x for x in docs if x["turbine_id"] == t]
                fig.add_trace(go.Scatter(x=[x["ts"] for x in d], y=[x["power"] for x in d], name=t,
                                         mode="lines", line=dict(color=COLORS[t], width=1.8),
                                         connectgaps=False))
            fig.update_yaxes(title="kW")
            st.plotly_chart(style(fig, 320), width="stretch", key="power")

    # ---------- Efficacite ----------
    with right:
        st.markdown("### Efficacité (kW par m/s)")
        eff = agg([{"$match": {**match, "wind_speed": {"$gt": 0}, "power": {"$ne": None}}},
                   {"$project": {"turbine_id": 1, "e": {"$divide": ["$power", "$wind_speed"]}}},
                   {"$group": {"_id": "$turbine_id", "eff": {"$avg": "$e"}}}, {"$sort": {"_id": 1}}])
        if eff:
            fig = go.Figure(go.Bar(x=[r["_id"] for r in eff], y=[r["eff"] for r in eff],
                                   marker_color=[COLORS[r["_id"]] for r in eff],
                                   text=[round(r["eff"], 1) for r in eff], textposition="outside"))
            st.plotly_chart(style(fig, 320, False), width="stretch", key="eff")

    left, right = st.columns(2)

    # ---------- Vent moyen par minute ----------
    with left:
        st.markdown("### Vitesse moyenne du vent par minute")
        rows = agg([{"$match": {**match, "wind_speed": {"$ne": None}}},
                    {"$group": {"_id": {"t": "$turbine_id",
                                        "m": {"$dateToString": {"format": "%Y-%m-%d %H:%M", "date": "$ts"}}},
                                "v": {"$avg": "$wind_speed"}}}])
        if rows:
            fig = go.Figure()
            for t in turbines:
                d = sorted((r for r in rows if r["_id"]["t"] == t), key=lambda r: r["_id"]["m"])
                fig.add_trace(go.Scatter(x=[r["_id"]["m"] for r in d], y=[r["v"] for r in d], name=t,
                                         mode="lines+markers", line=dict(color=COLORS[t], width=2),
                                         marker=dict(size=5)))
            fig.update_yaxes(title="m/s")
            st.plotly_chart(style(fig, 300), width="stretch", key="wind")

    # ---------- Energie quotidienne ----------
    with right:
        st.markdown("### Énergie quotidienne exportée")
        rows = agg([{"$match": {"turbine_id": {"$in": turbines}}},
                    {"$group": {"_id": {"t": "$turbine_id",
                                        "d": {"$dateToString": {"format": "%Y-%m-%d", "date": "$ts"}}},
                                "kwh": {"$sum": "$energy"}}}])
        if rows:
            fig = go.Figure()
            for t in turbines:
                d = sorted((r for r in rows if r["_id"]["t"] == t), key=lambda r: r["_id"]["d"])
                fig.add_trace(go.Bar(x=[r["_id"]["d"] for r in d], y=[r["kwh"] for r in d],
                                     name=t, marker_color=COLORS[t]))
            fig.update_layout(barmode="group")
            fig.update_yaxes(title="kWh")
            st.plotly_chart(style(fig, 300), width="stretch", key="daily")

    # ---------- Flux des dernieres mesures ----------
    st.markdown("### Dernières mesures reçues")
    last_rows = list(col.find({"turbine_id": {"$in": turbines}}, {"_id": 0})
                     .sort("ts", -1).limit(12))

    def cell(v, d=1):
        return '<span class="nul">null</span>' if v is None else fr(v, d)

    body = "".join(
        f'<tr><td style="color:{COLORS[r["turbine_id"]]};font-weight:600">{r["turbine_id"]}</td>'
        f'<td>{r["ts"]:%H:%M:%S}</td><td>{cell(r.get("wind_speed"))}</td>'
        f'<td>{cell(r.get("power"))}</td><td>{cell(r.get("energy"), 2)}</td></tr>'
        for r in last_rows)
    st.markdown('<table class="feed"><tr><th>Éolienne</th><th>Heure</th><th>Vent (m/s)</th>'
                '<th>Puissance (kW)</th><th>Énergie (kWh)</th></tr>' + body + '</table>',
                unsafe_allow_html=True)

live()
