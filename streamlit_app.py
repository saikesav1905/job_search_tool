import os
import re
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

# ---------------- Run pipeline ----------------
env = os.environ.copy()
try:
    for key, value in st.secrets.items():
        if isinstance(value, str):
            env[key] = value
except Exception:
    pass

with st.expander("Run pipeline", expanded=False):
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
        st.code(st.session_state["log"])

# ---------------- Load data ----------------
if not os.path.exists(CSV_PATH):
    st.info("No results yet. Run the pipeline first.")
    st.stop()

df = pd.read_csv(CSV_PATH).fillna("")
for col in ["company", "title", "location", "url", "posted_at"]:
    if col not in df.columns:
        df[col] = ""

# ---------------- Derived columns ----------------
REGIONS = {
    "India": ["india", "bengaluru", "bangalore", "hyderabad", "chennai", "pune",
              "mumbai", "delhi", "gurgaon", "gurugram", "noida", "kolkata",
              "ahmedabad", "kochi", "coimbatore", "jaipur", "chandigarh"],
    "Canada": ["canada", "toronto", "vancouver", "montreal", "montréal", "ottawa",
               "calgary", "edmonton", "waterloo", "kitchener", "winnipeg", ", on", ", bc", ", qc", ", ab"],
    "USA": ["united states", "usa", "u.s.", "new york", "san francisco", "seattle",
            "austin", "boston", "chicago", "los angeles", "denver", "atlanta",
            "california", "texas", ", ca", ", ny", ", wa", ", tx", ", ma"],
    "UK/Europe": ["united kingdom", "uk", "london", "ireland", "dublin", "germany", "berlin",
                  "france", "paris", "netherlands", "amsterdam", "spain", "poland",
                  "europe", "emea", "portugal", "sweden"],
    "APAC (other)": ["singapore", "australia", "sydney", "melbourne", "japan", "tokyo",
                     "philippines", "apac", "china", "korea", "malaysia"],
}

DOMAINS = {
    "Data / Analytics": ["data engineer", "data analyst", "data scientist", "analytics",
                         "business intelligence", "bi ", "etl", "data platform"],
    "AI / ML": ["machine learning", "ml ", "ai ", "artificial intelligence", "nlp",
                "computer vision", "llm", "deep learning", "research scientist"],
    "Software Engineering": ["software engineer", "developer", "backend", "back-end",
                             "frontend", "front-end", "full stack", "full-stack",
                             "sde", "swe", "mobile", "ios", "android", "engineer"],
    "DevOps / Cloud / SRE": ["devops", "sre", "site reliability", "cloud", "infrastructure",
                             "platform engineer", "kubernetes", "systems engineer"],
    "Security": ["security", "infosec", "appsec", "penetration", "soc "],
    "QA / Testing": ["qa", "quality assurance", "test engineer", "sdet", "automation test"],
    "Product": ["product manager", "product owner", "product management", "program manager"],
    "Design / UX": ["designer", "ux", "ui ", "design"],
    "Sales / Marketing": ["sales", "account executive", "marketing", "growth",
                          "business development", "sdr", "customer success"],
    "Finance / Accounting": ["finance", "accountant", "accounting", "controller", "fp&a", "payroll"],
    "HR / Recruiting": ["recruiter", "talent", "people ops", "human resources", "hr "],
    "Support / Operations": ["support", "operations", "customer service", "implementation",
                             "technical account"],
    "Legal": ["legal", "counsel", "compliance"],
}


def first_match(text, mapping, default):
    t = " " + text.lower() + " "
    for label, kws in mapping.items():
        if any(k in t for k in kws):
            return label
    return default


def work_mode(text):
    t = text.lower()
    if "hybrid" in t:
        return "Hybrid"
    if "remote" in t or "work from home" in t or "wfh" in t:
        return "Remote"
    if "on-site" in t or "onsite" in t or "on site" in t or "in office" in t:
        return "On-site"
    return "Not specified"


def parse_date(v):
    try:
        x = float(v)
        unit = "ms" if x > 1e11 else "s"
        return pd.to_datetime(x, unit=unit, utc=True)
    except (ValueError, TypeError):
        return pd.to_datetime(str(v), utc=True, errors="coerce")


def all_regions(loc):
    t = " " + loc.lower() + " "
    found = [r for r, kws in REGIONS.items() if any(k in t for k in kws)]
    return found or ["Other / Unknown"]


df["regions"] = df["location"].apply(all_regions)
df["domain"] = df["title"].apply(lambda t: first_match(t, DOMAINS, "Other"))
df["mode"] = (df["title"] + " " + df["location"]).apply(work_mode)
df["posted"] = df["posted_at"].apply(parse_date).dt.tz_convert(None).dt.date

# ---------------- Sidebar filters ----------------
st.sidebar.header("Filters")

search = st.sidebar.text_input("Search title / company")

all_region_names = sorted({r for rs in df["regions"] for r in rs})
sel_regions = st.sidebar.multiselect("Country / region", all_region_names,
                                     default=[r for r in ["India"] if r in all_region_names])
loc_text = st.sidebar.text_input("City / location contains (e.g. Chennai)")

sel_domains = st.sidebar.multiselect("Domain", sorted(df["domain"].unique()))
sel_modes = st.sidebar.multiselect("Work mode", ["Remote", "Hybrid", "On-site", "Not specified"])
sel_companies = st.sidebar.multiselect("Company", sorted(df["company"].unique()))

view = df
if search:
    s = search.lower()
    view = view[view["title"].str.lower().str.contains(s, regex=False)
                | view["company"].str.lower().str.contains(s, regex=False)]
if sel_regions:
    view = view[view["regions"].apply(lambda rs: any(r in sel_regions for r in rs))]
if loc_text:
    view = view[view["location"].str.lower().str.contains(loc_text.lower(), regex=False)]
if sel_domains:
    view = view[view["domain"].isin(sel_domains)]
if sel_modes:
    view = view[view["mode"].isin(sel_modes)]
if sel_companies:
    view = view[view["company"].isin(sel_companies)]

# ---------------- Show ----------------
m1, m2, m3 = st.columns(3)
m1.metric("Total in file", len(df))
m2.metric("Matching filters", len(view))
m3.metric("India jobs in file", int(df["regions"].apply(lambda rs: "India" in rs).sum()))

if len(df) and not df["regions"].apply(lambda rs: "India" in rs).any():
    st.warning("The CSV has no India jobs. Loosen the location filter in filters.yaml "
               "and run the pipeline again.")

show = view[["company", "title", "domain", "mode", "location", "posted", "url"]]
st.dataframe(
    show.sort_values("posted", ascending=False),
    use_container_width=True,
    hide_index=True,
    column_config={"url": st.column_config.LinkColumn("url", display_text="Open")},
)

st.download_button(
    "Download filtered CSV",
    show.to_csv(index=False).encode("utf-8"),
    file_name="jobs_filtered.csv",
    mime="text/csv",
)
