"""Read-only search of BIS's public Indian Standards catalogue."""
from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

SEARCH_URL = "https://standardsadmin.bis.gov.in/review-service/searchKnowStandards"
CATALOGUE_URL = "https://standards.bis.gov.in/website/know-your-standards"


class BISCatalogueError(Exception):
    """Raised when the public BIS standards catalogue cannot be searched."""


async def search_bis_standards(search_text: str) -> list[dict[str, Any]]:
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(SEARCH_URL, json={"searchText": search_text})
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise BISCatalogueError("The BIS standards catalogue request failed.") from exc

    if not isinstance(payload, dict) or payload.get("status") != "SUCCESS":
        raise BISCatalogueError("The BIS standards catalogue returned an invalid response.")

    records = payload.get("data")
    if not isinstance(records, list):
        raise BISCatalogueError("The BIS standards catalogue returned invalid results.")

    return [
        record
        for record in records
        if isinstance(record, dict)
        and record.get("standardNumber")
        and record.get("standardName")
        and record.get("withdrawStatus") != 1
    ]
