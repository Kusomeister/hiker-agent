## Hiker - trail planning agent

A multi-step dispatcher agent that finds nice trails for you = )

## Quick start
1) pip install -r requirements.txt
2) Populate .env (see .env.example)
3) Start the server:
   streamlit run web_ui.py
3) Open:
   http://localhost:8501

## Agent structure

```mermaid
flowchart LR
  %% Core agent and model
  A[Main Agent - smolagents CodeAgent] -->|LLM inference| DSK[DeepSeek model endpoint]

  %% Tools
  subgraph T[Tools]
    DDG[DuckDuckGoSearchTool]
    DT[get_current_datetime]
    EXW[extract_webpage_info]
    GEO[geocode_place]
    RGE[reverse_geocode]
    PARK[find_parking]
    ROUTES[find_hiking_routes]
    SUM[summarize_route]
    WTH[get_weather_forecast]
  end

  %% Main agent -> tools
  A --> DDG
  A --> DT
  A --> EXW
  A --> GEO
  A --> RGE
  A --> PARK
  A --> ROUTES
  A --> SUM
  A --> WTH

  %% Helper agents
  subgraph H[Internal Helper Agents]
    WRA[Web Reader Agent]
    VWP[VisitWebpageTool]
    RRA[Route Reader Agent]
  end

  %% extract_webpage_info chain
  EXW -->|delegate| WRA
  WRA -->|fetch page| VWP
  VWP -->|HTTP GET| WEB[Web page - generic URL]

  %% External APIs
  subgraph E[External APIs]
    DDGAPI[DuckDuckGo]
    NOM[Nominatim - OSM]
    OVP[Overpass API - OSM]
    ORS[OpenRouteService]
    OWE[OpenWeather]
  end

  %% Tools -> external APIs
  DDG -->|query| DDGAPI
  GEO -->|forward geocode| NOM
  RGE -->|reverse geocode| NOM
  PARK -->|OSM query| OVP
  ROUTES -->|OSM query| OVP
  WTH -->|forecast request - start/end| OWE

  %% summarize_route chain (uses ORS response)
  SUM -->|route request| ORS
  SUM -->|delegate summary| RRA
  ORS -->|route response| RRA
  RRA -->|summary| SUM

```
## Sample results

[Sample results](sample_result.pdf) are included in a PDF print of an response.

## CLI

There is also a simple CLI version included. It is undocumented and untested as for now it is just a development artifact.