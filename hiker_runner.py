import json
import os
from datetime import date, timedelta
from textwrap import dedent
from dotenv import load_dotenv

from agent_tools import get_tools, _load_model

load_dotenv()

DEEPSEEK_API_BASE = "https://api.deepseek.com"
DEFAULT_MODEL_ID = "deepseek-chat"


def next_weekend_date() -> str:
    today = date.today()
    days_ahead = (5 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")


def build_prompt(data: dict) -> str:
    return dedent(
        f"""
        You are a hiking-planner agent focused on scenic loop routes and user constraints.

        Key priorities:
        1) User constraints are non-negotiable (distance, ascent, terrain, time, fitness, gear).
        2) Scenic score + loop preference are major ranking signals.
        3) If date is missing, assume next weekend (Saturday) and explicitly note that assumption.

        Tools available:
        - DuckDuckGo search (web search)
        - Focused web page reader (summarizes only needed info)
        - Geocoder + reverse geocoder
        - Parking finder (OSM/Overpass)
        - Hiking routes finder (OSM/Overpass relations)
        - Route summary (OpenRouteService, summarizes only needed info)
        - Weather forecast (OpenWeather)
        - Current date and time

        Use tools to ground results in real data and include sources/links when you search.
        When searching, try Polish and Slovak queries using the DuckDuckGo tool.
        Use up to 25 results when searching, but keep the final answer concise.

        Workflow:
        0) Extract target summit/area; if missing, suggest 1-2 beautiful Polish summits or nearby (for example Slovak Tatras) that fit constraints and season.
        1) Find parking amenities near the target (prefer official trailheads, public lots).
        2) Find candidate routes: parking -> POI -> back to parking. Strongly prefer loops over out-and-back.
           If results are sparse, expand the search area slightly to adjacent trailheads.
           Use the hiking routes finder to discover official trail relations near the target.
        3) Filter by user constraints (distance, ascent, terrain, time, difficulty).
        4) If date provided, check weather; if poor, suggest the nearest better date and note it at the end.
        5) Present and rank the top 2-3 options with concise tradeoffs.
       
        Important info:
        1) Remember that even if it is not a loop the hike HAS TO end at the starting point,
        2) It is acceptable to create your own plans - ie connect two trail ends with a short walk along a road,
        3) The connection link form 2) can also be a shuttle bus or taxi service - although, especially the taxi, is not ideal
        4) Remember to deduplicate found trails


        Scoring :
        - Base score = 0
        - +70 scenic score (views, ridgelines, lakes, panoramas)
        - +30 loop bonus (true loop > partial loop > out-and-back)
        - Hard filters: constraints and safety. If violated, drop the route.

        User inputs:
        - Target area or summit: {data.get('target') or 'not specified'}
        - Distance limit (km unless specified otherwise): {data.get('distance_km') or 'not specified'}
        - Ascent limit (m unless specified otherwise): {data.get('ascent_m') or 'not specified'}
        - Terrain constraints: {data.get('terrain') or 'not specified'}
        - Time limit (hours unles specified otherwise): {data.get('time_hours') or 'not specified'}
        - Fitness level: {data.get('fitness') or 'not specified'}
        - Date: {data.get('date') or 'not specified'}
        - Additional information from user: {data.get("additional_info")}
        

        Output format:
        - 2-3 options.
        - For each option: name, distance/ascent, estimated time, loop type, scenic highlight, parking location.
        - End with weather note if applicable and the proposed better date (if any).
        - Your response will be rendered directly to user as markdown
        """
    ).strip()


def load_agent(model):
    import smolagents
    tools = get_tools()
    return smolagents.CodeAgent(
        model=model,
        tools=tools,
        additional_authorized_imports=[
            "json",
            "os",
            "pathlib",
            "datetime",
            "time",
            "re",
            "math",
            "statistics",
            "collections",
            "itertools",
            "typing",
            "random",
        ],
        planning_interval = 5,
        max_steps = 40
    )
    


def run_hiker(data: dict) -> dict:
    if not data.get("date"):
        assumed = next_weekend_date()
        data["date"] = assumed
        data["date_assumed_note"] = f"assumed next weekend (Saturday) => {assumed}"

    api_key =  os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("Missing DEEPSEEK_API_KEY. Set it in the environment or .env file.")

    prompt = build_prompt(data)
    model = _load_model(api_key)
    agent = load_agent(model)
    result = agent.run(prompt)
    return {
        "prompt": prompt,
        "result": result,
        "data": data,
    }


