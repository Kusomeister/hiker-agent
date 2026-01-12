import streamlit as st

from dotenv import load_dotenv
from hiker_runner import run_hiker


load_dotenv()

st.set_page_config(page_title="Hiker agent", layout="wide", page_icon="⛰️")
st.title("Hiker agent")
st.caption("Plan scenic loop hikes with real data and a clear set of constraints.")

with st.form("planner"):
    col1, col2 = st.columns(2)
    with col1:
        target = st.text_input("Target summit/area")
        distance_km = st.text_input("Distance limit")
        ascent_m = st.text_input("Ascent limit")
        time_hours = st.text_input("Time limit")
    with col2:

        fitness = st.text_input("Fitness level")
        date = st.text_input("Date")
        additional_info = st.text_area("Additional information", height=152)

    submitted = st.form_submit_button("Plan hike")

if submitted:
    payload = {
        "target": target or None,
        "distance": distance_km or None,
        "ascent": ascent_m or None,
        "additional_info": additional_info or None,
        "time": time_hours or None,
        "fitness": fitness or None,
        "date": date or None,
    }
    try:
        result = run_hiker(payload)
    except RuntimeError as exc:
        st.error(str(exc))
    else:
        st.markdown(result["result"])
