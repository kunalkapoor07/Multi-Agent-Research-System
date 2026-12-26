"""ASGI entrypoint, used by Vercel to serve the Streamlit app."""
from pathlib import Path

import streamlit as st

app = st.App(Path(__file__).with_name("app.py"))
