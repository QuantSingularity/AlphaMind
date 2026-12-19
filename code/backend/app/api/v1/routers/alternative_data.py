"""Alternative data router - the research modules for satellite, sentiment
and SEC filing data, and their connection status.

No alternative-data provider is connected: each module needs a provider
account and API key (for example Sentinel Hub for satellite imagery). Until
one is, every source reports ``status: "not_connected"``, no data points, no
update time and no latency, and the records endpoint returns an empty list.
Nothing here is sample or simulated data.
"""

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

router = APIRouter()

NOT_CONNECTED = "not_connected"


class AlternativeDataSource(BaseModel):
    id: str
    name: str
    type: str
    status: str
    lastUpdate: Optional[str] = None
    dataPoints: Optional[int] = None
    description: str
    latency: Optional[str] = None
    module: str
    requires: str


_SOURCES = [
    {
        "id": "alt-001",
        "name": "SEC 8-K filings",
        "type": "sec",
        "description": "Downloads 8-K filings and scores their text with a "
        "transformer sentiment model.",
        "module": "code/backend/analytics/alternative_data/scrapers/sec_8k_monitor.py",
        "requires": "sec-edgar-downloader and a transformers model; SEC asks "
        "automated clients to identify themselves",
    },
    {
        "id": "alt-002",
        "name": "Satellite imagery features",
        "type": "satellite",
        "description": "Extracts geospatial features (for example parking-lot "
        "or tank activity) from satellite images into time series.",
        "module": "code/backend/analytics/alternative_data/satellite_processing.py",
        "requires": "a Sentinel Hub account and API credentials",
    },
    {
        "id": "alt-003",
        "name": "News and social sentiment",
        "type": "sentiment",
        "description": "A TensorFlow text model that scores financial news "
        "and social posts for sentiment.",
        "module": "code/backend/analytics/alternative_data/sentiment_analysis.py",
        "requires": "a news or social-media data provider and a trained model",
    },
]

for _s in _SOURCES:
    _s.update(status=NOT_CONNECTED, lastUpdate=None, dataPoints=None, latency=None)


@router.get("/sources", response_model=List[AlternativeDataSource])
async def get_sources():
    """Return the alternative-data research modules and their status."""
    return _SOURCES


@router.get("/sources/{source_id}", response_model=AlternativeDataSource)
async def get_source(source_id: str):
    """Return a single alternative data source."""
    src = next((s for s in _SOURCES if s["id"] == source_id), None)
    if not src:
        raise HTTPException(status_code=404, detail="Data source not found")
    return src


@router.get("/{source_id}")
async def get_alternative_data(
    source_id: str,
    ticker: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
):
    """Records from a source. Empty until a provider is connected."""
    src = next((s for s in _SOURCES if s["id"] == source_id), None)
    if not src:
        raise HTTPException(status_code=404, detail="Data source not found")
    return []
