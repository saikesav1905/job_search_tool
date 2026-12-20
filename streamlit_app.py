import os
import subprocess
import sys

import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

CSV_PATH = os.path.join(ROOT, "data", "candidates.csv")

st.set_page_config(page_title="Job Search Tool", layout="wide")
st.title("Job Search Tool")

# Pass API keys from Streamlit Secrets to the pipeline
env = os.environ.copy()
try:
    for key, value in st.secrets.items():
        if isinstance(value, str):
            env[key] = value
except Exception:
    pass

# ---------- Run controls ----------
c1, c2, c3 = st.columns(3)
skip_discovery = c1.checkbox("Skip discovery", value=True)
skip_aggregators = c2.checkbox("Skip aggregators", value=False)
skip_companies = c3.checkbox("Skip companies", value=False)
company = st.text_input("Only one company slug (optional)")

if st.button("Run pipeline", type="primary"):
    cmd = [sys.executable, "-m", "app.main"]
    if skip_discovery:
        cmd.append("--skip-discovery")
    if skip_aggregators:
        cmd.append("--skip-aggregators")
    if skip_companies:
        cmd.append("--skip-companies")
    if company.strip():
        cmd += ["--company", company.strip()]

    with st.spinner("Running pipeline, this can take a few minutes..."):
        result = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    st.session_state["log"] = result.stdout + (
        "\n" + result.stderr if result.returncode != 0 else ""
    )
    if result.returncode != 0:
        st.error(f"Pipeline exited with code {result.returncode}")

if "log" in st.session_state:
    with st.expander("Run log"):
        st.code(st.session_state["log"])

# ---------- Results table ----------
st.header("Candidates")

if not os.path.exists(CSV_PATH):
    st.info("No results yet. Click Run pipeline.")
    st.stop()

df = pd.read_csv(CSV_PATH)
st.caption(f"{len(df)} rows, {len(df.columns)} columns")

search = st.text_input("Search all columns")
if search:
    mask = df.astype(str).apply(
        lambda col: col.str.contains(search, case=False, na=False)
    ).any(axis=1)
    df = df[mask]

# Dropdown filters for columns with few distinct values (company, location, etc.)
filter_cols = [c for c in df.columns if 1 < df[c].nunique() <= 40 and df[c].dtype == object]
chosen = st.multiselect("Filter by column", filter_cols)
for col in chosen:
    picks = st.multiselect(col, sorted(df[col].dropna().unique()))
    if picks:
        df = df[df[col].isin(picks)]

# Make URL columns clickable
col_config = {}
for c in df.columns:
    if "url" in c.lower() or "link" in c.lower():
        col_config[c] = st.column_config.LinkColumn(c)

st.dataframe(df, use_container_width=True, column_config=col_config, hide_index=True)

st.download_button(
    "Download CSV",
    df.to_csv(index=False).encode("utf-8"),
    file_name="candidates.csv",
    mime="text/csv",
)
