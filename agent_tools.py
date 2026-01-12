import io
import json
import os
import textwrap
import time
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime

import requests
from smolagents import (
    DuckDuckGoSearchTool,
    OpenAIServerModel,
    VisitWebpageTool,
    tool,
)


DEEPSEEK_API_BASE = "https://api.deepseek.com"
DEFAULT_MODEL_ID = "deepseek-chat"
OPENWEATHER_API_BASE = "https://api.openweathermap.org/data/2.5/forecast"
NOMINATIM_BASE = os.environ.get("NOMINATIM_BASE", "https://nominatim.openstreetmap.org")
OVERPASS_API_BASE = "https://overpass-api.de/api/interpreter"
OPENROUTESERVICE_BASE = "https://api.openrouteservice.org"



def _json_dumps(payload: object) -> str:
    return json.dumps(payload, ensure_ascii=True)


def _request_json(method: str, url: str, *, params=None, headers=None, json_body=None, data=None, timeout=25) -> dict:
    try:
        response = requests.request(
            method,
            url,
            params=params,
            headers=headers,
            json=json_body,
            data=data,
            timeout=timeout,
        )
        if response.status_code >= 400:
            return {
                "error": f"{response.status_code} {response.reason} for url: {response.url}",
                "url": url,
            }
        return response.json()
    except Exception as exc:
        return {"error": str(exc), "url": url}


def _nominatim_headers() -> dict | None:
    user_agent = os.environ.get("NOMINATIM_USER_AGENT")
    if not user_agent:
        return None
    return {
        "User-Agent": user_agent,
        "Accept-Language": "pl,sk,en;q=0.7",
    }




def _load_model(api_key: str | None = None):
    if not api_key:
        api_key = os.environ.get("DEEPSEEK_API_KEY")
        if not api_key:
            return None
    try:
        return OpenAIServerModel(
            model_id=DEFAULT_MODEL_ID,
            api_base=DEEPSEEK_API_BASE,
            api_key=api_key,
        )
    except Exception:
        return None


def _build_web_reader_agent():
    import smolagents

    model = _load_model()
    if not model:
        return None
    tools = [VisitWebpageTool()]
    if hasattr(smolagents, "ToolCallingAgent"):
        return smolagents.ToolCallingAgent(model=model, tools=tools)
    if hasattr(smolagents, "CodeAgent"):
        return smolagents.CodeAgent(
            model=model,
            tools=tools,
            additional_authorized_imports=[
                "json",
                "re",
                "datetime",
                "time",
                "math",
                "statistics",
                "collections",
                "itertools",
            ],
        )
    return None


def _build_route_reader_agent():
    import smolagents

    model = _load_model()
    if not model:
        return None
    if hasattr(smolagents, "CodeAgent"):
        return smolagents.CodeAgent(
            model=model,
            tools=[],
            additional_authorized_imports=[
                "json",
                "re",
                "math",
                "statistics",
                "collections",
                "itertools",
            ],
        )
    return None


@tool
def find_hiking_routes(lat: float, lon: float, radius_m: int = 5000, limit: int = 15) -> str:
    """Find hiking route relations near coordinates via OpenStreetMap Overpass.

    Args:
        lat: Latitude.
        lon: Longitude.
        radius_m: Search radius in meters.
        limit: Max results to return.
    """
    query = textwrap.dedent(
        f"""
        [out:json][timeout:25];
        (
          relation["route"="hiking"](around:{radius_m},{lat},{lon});
          relation["route"="foot"](around:{radius_m},{lat},{lon});
        );
        out tags center;
        """
    ).strip()
    data = _request_json("POST", OVERPASS_API_BASE, data={"data": query})
    if "error" in data:
        return _json_dumps(data)
    results = []
    for item in data.get("elements", []):
        center = item.get("center", {})
        tags = item.get("tags", {})
        results.append(
            {
                "name": tags.get("name") or tags.get("ref"),
                "network": tags.get("network"),
                "osmc_symbol": tags.get("osmc:symbol"),
                "operator": tags.get("operator"),
                "distance": tags.get("distance"),
                "lat": center.get("lat"),
                "lon": center.get("lon"),
                "tags": tags,
            }
        )
        if len(results) >= limit:
            break
    return _json_dumps({"provider": "overpass", "results": results})


@tool
def extract_webpage_info(url: str, focus: str) -> str:
    """Summarize a webpage with a focused prompt.

    Args:
        url: Page URL to read.
        focus: What to extract from the page.
    """
    url = (url or "").strip()
    if not url:
        return _json_dumps({"error": "url is required"})
    focus = (focus or "").strip() or "key hiking details"
    agent = _build_web_reader_agent()
    if not agent:
        return _json_dumps({"error": "Missing DEEPSEEK_API_KEY or web reader agent unavailable."})
    prompt = (
        "You are a focused web reader. Use VisitWebpageTool to read the URL and then "
        "return a concise summary (<=8 bullets) focused only on the requested info.\n"
        f"URL: {url}\n"
        f"Focus: {focus}\n"
        "If the info is not found, say 'not found'."
    )
    buffer = io.StringIO()
    with redirect_stdout(buffer), redirect_stderr(buffer):
        return agent.run(prompt)


@tool
def get_current_datetime() -> str:
    """Return the current local date/time in ISO format.

    Returns JSON with:
      - datetime_iso: full timestamp (local time)
      - date: YYYY-MM-DD
      - time: HH:MM:SS
    """
    now = datetime.now()
    return _json_dumps(
        {
            "datetime_iso": now.isoformat(timespec="seconds"),
            "date": now.date().isoformat(),
            "time": now.time().isoformat(timespec="seconds"),
        }
    )


@tool
def geocode_place(query: str, limit: int = 5) -> str:
    """Geocode a place name to coordinates.

    Args:
        query: Place or summit name.
        limit: Max results to return.
    """
    query = (query or "").strip()
    if not query:
        return _json_dumps({"error": "query is required"})
    headers = _nominatim_headers()
    if not headers:
        return _json_dumps(
            {
                "error": "Missing NOMINATIM_USER_AGENT. Set it to avoid 403 responses.",
                "url": f"{NOMINATIM_BASE}/search",
            }
        )
    params = {"q": query, "format": "json", "limit": max(1, int(limit))}

    data = _request_json("GET", f"{NOMINATIM_BASE}/search", params=params, headers=headers)
    if "error" in data:
        return _json_dumps(data)
    results = []
    for item in data:
        results.append({
            "display_name": item.get("display_name"),
            "lat": item.get("lat"),
            "lon": item.get("lon"),
            "type": item.get("type"),
            "class": item.get("class"),
            "importance": item.get("importance"),
        })
    return _json_dumps({"provider": "nominatim", "results": results})


@tool
def reverse_geocode(lat: float, lon: float) -> str:
    """Reverse geocode coordinates to a place label.

    Args:
        lat: Latitude.
        lon: Longitude.
    """
    headers = _nominatim_headers()
    if not headers:
        return _json_dumps(
            {
                "error": "Missing NOMINATIM_USER_AGENT. Set it to avoid 403 responses.",
                "url": f"{NOMINATIM_BASE}/reverse",
            }
        )
    params = {"lat": lat, "lon": lon, "format": "json"}

    data = _request_json("GET", f"{NOMINATIM_BASE}/reverse", params=params, headers=headers)
    return _json_dumps(data)


@tool
def find_parking(lat: float, lon: float, radius_m: int = 1500, limit: int = 10) -> str:
    """Find parking amenities near coordinates via OpenStreetMap Overpass.

    Args:
        lat: Latitude.
        lon: Longitude.
        radius_m: Search radius in meters.
        limit: Max results to return.
    """
    query = textwrap.dedent(
        f"""
        [out:json][timeout:25];
        (
          node["amenity"="parking"](around:{radius_m},{lat},{lon});
          way["amenity"="parking"](around:{radius_m},{lat},{lon});
          relation["amenity"="parking"](around:{radius_m},{lat},{lon});
        );
        out center tags;
        """
    ).strip()
    data = _request_json("POST", OVERPASS_API_BASE, data={"data": query})
    if "error" in data:
        return _json_dumps(data)
    results = []
    for item in data.get("elements", []):
        if "lat" in item and "lon" in item:
            lat_val = item.get("lat")
            lon_val = item.get("lon")
        else:
            center = item.get("center", {})
            lat_val = center.get("lat")
            lon_val = center.get("lon")
        tags = item.get("tags", {})
        results.append({
            "name": tags.get("name"),
            "lat": lat_val,
            "lon": lon_val,
            "type": item.get("type"),
            "tags": tags,
        })
        if len(results) >= limit:
            break
    return _json_dumps({"provider": "overpass", "results": results})


def _parse_coordinates(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None
    return value




def _get_route_data(coords: list[list[float]], profile: str) -> dict:
    api_key = os.environ.get("OPENROUTESERVICE_API_KEY")
    if not api_key:
        return {"error": "Missing OPENROUTESERVICE_API_KEY."}
    headers = {"Authorization": api_key, "Content-Type": "application/json"}
    url = f"{OPENROUTESERVICE_BASE}/v2/directions/{profile}"
    payload = {
        "coordinates": coords,
        "instructions": False,
        "elevation": True,
        "extra_info": ["waytype", "surface", "steepness"],
    }
    return _request_json("POST", url, headers=headers, json_body=payload)




@tool
def summarize_route(coordinates: list[list[float]], focus: str, profile: str = "foot-hiking") -> str:
    """Summarize a route response from OpenRouteService based on a focus prompt.

    Args:
        coordinates: List of [lon, lat] pairs.
        focus: What to extract (e.g., total ascent, surfaces, timings).
        profile: Routing profile, e.g. foot-hiking.
    """
    coords = _parse_coordinates(coordinates)
    if not coords or not isinstance(coords, list) or len(coords) < 2:
        return _json_dumps({"error": "coordinates must be a list of [lon, lat] pairs (length >= 2)."})
    data = _get_route_data(coords, profile)
    if "error" in data:
        return _json_dumps(data)
   

    agent = _build_route_reader_agent()
    if not agent:
        return _json_dumps({"error": "Missing DEEPSEEK_API_KEY or route reader agent unavailable."})
    prompt = (
        "Summarize the route details based on the focus. Use only the provided data.\n"
        f"Focus: {focus}\n"
        f"Route data: {json.dumps(data, ensure_ascii=True)}\n"
        "Return a concise JSON object with only the fields requested by focus."
    )
    return agent.run(prompt)


@tool
def get_weather_forecast(lat: float, lon: float, start_date: str | None = None, end_date: str | None = None) -> str:
    """Get a weather forecast summary from OpenWeather.

    Args:
        lat: Latitude.
        lon: Longitude.
        start_date: Start date in YYYY-MM-DD.
        end_date: End date in YYYY-MM-DD.
    """
    api_key = os.environ.get("OPENWEATHER_API_KEY")
    if not api_key:
        return _json_dumps({"error": "Missing OPENWEATHER_API_KEY."})
    params = {"lat": lat, "lon": lon, "appid": api_key, "units": "metric"}
    data = _request_json("GET", OPENWEATHER_API_BASE, params=params)
    if "error" in data:
        return _json_dumps(data)

    forecasts = data.get("list", [])
    target_start = None
    target_end = None
    if start_date:
        try:
            target_start = datetime.strptime(start_date, "%Y-%m-%d").date()
        except ValueError:
            target_start = None
    if end_date:
        try:
            target_end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError:
            target_end = None
    if target_start and not target_end:
        target_end = target_start

    def summarize(entry):
        weather = entry.get("weather", [{}])[0]
        return {
            "dt_txt": entry.get("dt_txt"),
            "temp_c": entry.get("main", {}).get("temp"),
            "wind_mps": entry.get("wind", {}).get("speed"),
            "weather": weather.get("main"),
            "description": weather.get("description"),
            "rain_mm": (entry.get("rain") or {}).get("3h"),
            "snow_mm": (entry.get("snow") or {}).get("3h"),
        }

    if target_start and target_end:
        window = []
        for entry in forecasts:
            dt_txt = entry.get("dt_txt")
            if not dt_txt:
                continue
            try:
                dt = datetime.strptime(dt_txt, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if target_start <= dt.date() <= target_end:
                window.append(summarize(entry))
        if window:
            return _json_dumps({
                "provider": "openweather",
                "forecast": window,
                "range": {
                    "start_date": target_start.isoformat(),
                    "end_date": target_end.isoformat(),
                },
            })

    return _json_dumps({
        "provider": "openweather",
        "forecast": [summarize(entry) for entry in forecasts[:8]],
    })


def get_tools():
    return [
        DuckDuckGoSearchTool(),
        get_current_datetime,
        extract_webpage_info,
        geocode_place,
        reverse_geocode,
        find_parking,
        find_hiking_routes,
        summarize_route,
        get_weather_forecast,
    ]
