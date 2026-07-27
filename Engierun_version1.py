import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import requests
from bs4 import BeautifulSoup
import re
import urllib.parse

# Set page title and layout
st.set_page_config(page_title="TFRRS Runner Profiler", layout="wide", page_icon="🏃")

# Custom Dark Theme Styling
st.markdown("""
    <style>
    .stApp { background-color: #0e1117; color: #ffffff; }
    div[data-testid="stMetricValue"] { font-size: 20px; color: #00e676; }
    .stTextInput>div>div>input { background-color: #1f293d; color: #ffffff; font-size: 15px; font-weight: bold; }
    </style>
""", unsafe_allow_html=True)

# Instant Pre-indexed Top NCAA Runners
POPULAR_RUNNERS = {
    "nico young": "https://www.tfrrs.org/athletes/7711751/Northern_Arizona/Nico_Young.html",
    "graham blanks": "https://www.tfrrs.org/athletes/7919013/Harvard/Graham_Blanks.html",
    "parker valby": "https://www.tfrrs.org/athletes/7724281/Florida/Parker_Valby.html",
    "habtom samuel": "https://www.tfrrs.org/athletes/8664426/New_Mexico/Habtom_Samuel.html",
    "ky robinson": "https://www.tfrrs.org/athletes/7732283/Stanford/Ky_Robinson.html",
    "drew bosley": "https://www.tfrrs.org/athletes/7367375/Northern_Arizona/Drew_Bosley.html",
    "yared nuguse": "https://www.tfrrs.org/athletes/6429958/Notre_Dame/Yared_Nuguse.html",
    "cole hocker": "https://www.tfrrs.org/athletes/7492160/Oregon/Cole_Hocker.html",
    "katelyn tuohy": "https://www.tfrrs.org/athletes/7724810/NC_State/Katelyn_Tuohy.html"
}

def find_tfrrs_url_by_name(runner_name):
    """Searches web engines to convert runner name to TFRRS URL."""
    if not runner_name or not runner_name.strip():
        return None
        
    clean_name = runner_name.strip().lower()

    # 1. Direct URL check
    if "tfrrs.org/athletes/" in clean_name:
        return runner_name.strip() if clean_name.startswith("http") else "https://" + runner_name.strip()

    # 2. Instant Lookup Match
    if clean_name in POPULAR_RUNNERS:
        return POPULAR_RUNNERS[clean_name]

    # 3. Google/DuckDuckGo HTML query fallback
    try:
        query = f'site:tfrrs.org/athletes/ "{runner_name}"'
        search_url = "https://html.duckduckgo.com/html/"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.post(search_url, data={'q': query}, headers=headers, timeout=5)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            for a in soup.find_all('a', class_='result__url'):
                href = a.get('href', '')
                decoded_href = urllib.parse.unquote(href)
                match = re.search(r'https?://(?:www\.)?tfrrs\.org/athletes/\d+/[^&\s"]+', decoded_href)
                if match:
                    return match.group(0)
    except Exception:
        pass

    return None

def scrape_tfrrs_profile(url):
    """Scrapes athlete personal bests table directly from TFRRS."""
    prs = {"800m": "", "1500m/Mile": "", "3000m": "", "5000m": "", "10000m": "", "XC 8k/10k": ""}
    display_name = "Unknown Athlete"

    if not url:
        return display_name, prs
        
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        resp = requests.get(url, headers=headers, timeout=6)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            # Extract Athlete Name from Profile Header
            header_tag = soup.find("h3") or soup.find("h2") or soup.find("title")
            if header_tag:
                raw_text = header_tag.text.strip().split("\n")[0]
                display_name = re.sub(r'\s+', ' ', raw_text).replace(" - TFRRS", "").strip()

            # Extract PBs from tables
            tables = soup.find_all("table")
            for table in tables:
                for row in table.find_all("tr"):
                    cols = row.find_all(["td", "th"])
                    if len(cols) >= 2:
                        event = cols[0].text.strip().lower()
                        mark_raw = cols[1].text.strip()
                        mark = mark_raw.split()[0] if mark_raw else ""

                        if "800" in event and prs["800m"] == "":
                            prs["800m"] = mark
                        elif ("1500" in event or "mile" in event) and prs["1500m/Mile"] == "":
                            prs["1500m/Mile"] = mark
                        elif "3000" in event and prs["3000m"] == "":
                            prs["3000m"] = mark
                        elif ("5000" in event or "5k" in event) and prs["5000m"] == "":
                            prs["5000m"] = mark
                        elif ("10,000" in event or "10000" in event) and prs["10000m"] == "":
                            prs["10000m"] = mark
                        elif ("8k" in event or "xc" in event) and prs["XC 8k/10k"] == "":
                            prs["XC 8k/10k"] = mark
    except Exception as e:
        st.error(f"Scraping Notice: Could not extract data from URL. ({e})")

    return display_name, prs

def str_to_sec(time_str):
    try:
        clean_str = re.sub(r'[^0-9.:]', '', str(time_str))
        if not clean_str: return None
        parts = clean_str.split(":")
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        return float(parts[0])
    except:
        return None

def sec_to_str(seconds):
    if seconds is None:
        return "N/A"
    m = int(seconds // 60)
    s = seconds % 60
    return f"{m}:{s:04.1f}"

def calculate_riegel_5k(time_1500_sec):
    if not time_1500_sec:
        return None
    return time_1500_sec * ((5000 / 1500) ** 1.06)

# --- HEADER ---
st.title("🏃 TFRRS Collegiate Runner Profiler")
st.caption("Search by athlete name OR paste a direct TFRRS profile link below.")
st.divider()

# --- INPUT CONTROLS ---
st.subheader("1️⃣ Runner A & B Selection")
col_in1, col_in2 = st.columns(2)

with col_in1:
    st.markdown("#### Runner A")
    name_input_a = st.text_input("Runner A Name", value="Nico Young")
    direct_url_a = st.text_input("Direct TFRRS Link A (Backup/Override)", value="", placeholder="https://www.tfrrs.org/athletes/...")

with col_in2:
    st.markdown("#### Runner B")
    name_input_b = st.text_input("Runner B Name", value="Graham Blanks")
    direct_url_b = st.text_input("Direct TFRRS Link B (Backup/Override)", value="", placeholder="https://www.tfrrs.org/athletes/...")

# URL Resolution Logic
url_a = direct_url_a.strip() if direct_url_a.strip() else find_tfrrs_url_by_name(name_input_a)
url_b = direct_url_b.strip() if direct_url_b.strip() else find_tfrrs_url_by_name(name_input_b)

# Fetch Data
with st.spinner("Loading athlete profiles..."):
    name_a, prs_a = scrape_tfrrs_profile(url_a) if url_a else (name_input_a, {"800m": "", "1500m/Mile": "", "3000m": "", "5000m": "", "10000m": "", "XC 8k/10k": ""})
    name_b, prs_b = scrape_tfrrs_profile(url_b) if url_b else (name_input_b, {"800m": "", "1500m/Mile": "", "3000m": "", "5000m": "", "10000m": "", "XC 8k/10k": ""})

# Status Badge Displays
col_stat1, col_stat2 = st.columns(2)
with col_stat1:
    if url_a:
        st.success(f"🔗 Loaded: [{name_a}]({url_a})")
    else:
        st.warning(f"⚠️ Search could not find '{name_input_a}'. Paste their TFRRS link above or edit their times below.")

with col_stat2:
    if url_b:
        st.success(f"🔗 Loaded: [{name_b}]({url_b})")
    else:
        st.warning(f"⚠️ Search could not find '{name_input_b}'. Paste their TFRRS link above or edit their times below.")

st.divider()

# --- EDITABLE PR TABLE ---
st.subheader(f"2️⃣ Personal Bests Comparison")

df_prs = pd.DataFrame({
    "Event": ["800m", "1500m/Mile", "3000m", "5000m", "10000m", "XC 8k/10k"],
    name_input_a: [prs_a["800m"], prs_a["1500m/Mile"], prs_a["3000m"], prs_a["5000m"], prs_a["10000m"], prs_a["XC 8k/10k"]],
    name_input_b: [prs_b["800m"], prs_b["1500m/Mile"], prs_b["3000m"], prs_b["5000m"], prs_b["10000m"], prs_b["XC 8k/10k"]]
})

edited_df = st.data_editor(df_prs, use_container_width=True, num_rows="fixed")

st.divider()

# --- SPEED VS STAMINA ENGINE ---
st.subheader("3️⃣ Speed vs. Stamina Assessment")
col1, col2 = st.columns(2)

a_1500_str = edited_df.iloc[1, 1]
a_5k_str = edited_df.iloc[3, 1]

a_1500_sec = str_to_sec(a_1500_str)
a_5k_sec = str_to_sec(a_5k_str)
a_pred_5k = calculate_riegel_5k(a_1500_sec)

with col1:
    st.markdown(f"### {name_input_a}")
    if a_5k_sec and a_pred_5k:
        diff_a = a_pred_5k - a_5k_sec
        if diff_a > 5:
            status_a = "🫁 Aerobic Engine (Outperforms short speed at 5k)"
        elif diff_a < -5:
            status_a = "⚡ Speed Demon (1500m speed outpaces 5k stamina)"
        else:
            status_a = "⚖️ Balanced Speed & Endurance Profile"
        st.metric("Profile Classification", status_a)
        st.write(f"**Predicted 5k (from 1500m PR):** `{sec_to_str(a_pred_5k)}`")
        st.write(f"**Actual 5k PR:** `{a_5k_str}`")
    else:
        st.info("Fill in 1500m and 5000m times above to generate calculation.")

b_1500_str = edited_df.iloc[1, 2]
b_5k_str = edited_df.iloc[3, 2]

b_1500_sec = str_to_sec(b_1500_str)
b_5k_sec = str_to_sec(b_5k_str)
b_pred_5k = calculate_riegel_5k(b_1500_sec)

with col2:
    st.markdown(f"### {name_input_b}")
    if b_5k_sec and b_pred_5k:
        diff_b = b_pred_5k - b_5k_sec
        if diff_b > 5:
            status_b = "🫁 Aerobic Engine (Outperforms short speed at 5k)"
        elif diff_b < -5:
            status_b = "⚡ Speed Demon (1500m speed outpaces 5k stamina)"
        else:
            status_b = "⚖️ Balanced Speed & Endurance Profile"
        st.metric("Profile Classification", status_b)
        st.write(f"**Predicted 5k (from 1500m PR):** `{sec_to_str(b_pred_5k)}`")
        st.write(f"**Actual 5k PR:** `{b_5k_str}`")
    else:
        st.info("Fill in 1500m and 5000m times above to generate calculation.")

st.divider()

# --- RADAR CHART ---
st.subheader("4️⃣ Profile Radar Comparison")

categories = ['Short Speed (800/1500)', '3k Speed-Endurance', '5k/10k Aerobic Engine']

a_speed_score = min(100, max(50, 100 - (a_1500_sec - 210) * 1.5)) if a_1500_sec else 75
a_stamina_score = min(100, max(50, 100 - (a_5k_sec - 780) * 0.4)) if a_5k_sec else 75

b_speed_score = min(100, max(50, 100 - (b_1500_sec - 210) * 1.5)) if b_1500_sec else 75
b_stamina_score = min(100, max(50, 100 - (b_5k_sec - 780) * 0.4)) if b_5k_sec else 75

fig = go.Figure()
fig.add_trace(go.Scatterpolar(r=[a_speed_score, 88, a_stamina_score], theta=categories, fill='toself', name=name_input_a))
fig.add_trace(go.Scatterpolar(r=[b_speed_score, 85, b_stamina_score], theta=categories, fill='toself', name=name_input_b))

fig.update_layout(
    polar=dict(radialaxis=dict(visible=True, range=[50, 100])),
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    font=dict(color="white"),
    height=450
)

st.plotly_chart(fig, use_container_width=True)