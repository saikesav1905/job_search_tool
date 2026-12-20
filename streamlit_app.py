import os
import subprocess
import sys

import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)  # makes `from app import ...` work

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

extra_args = st.text_input(
    "Extra arguments for app.main (optional)",
    placeholder="e.g. --help",
)

if st.button("Run pipeline", type="primary"):
    cmd = [sys.executable, "-m", "app.main"] + extra_args.split()
    with st.spinner("Running..."):
        result = subprocess.run(
            cmd, cwd=ROOT, env=env, capture_output=True, text=True
        )
    st.subheader("Output")
    st.code(result.stdout or "(no output)")
    if result.returncode != 0:
        st.error(f"Exited with code {result.returncode}")
        st.code(result.stderr)
