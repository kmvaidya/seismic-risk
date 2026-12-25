"""Country names, ISO codes and basic facts, from a table shipped with the package.

The table (``countries.json``) was taken in December 2026 from the open-source
REST Countries dataset, after its public API was retired. It covers every
country code that reverse_geocoder can return. Populations are recent estimates
and are not used for scoring.
"""

from __future__ import annotations

import json
from functools import cache
from importlib.resources import files
from typing import Any


@cache
def _load_countries() -> dict[str, dict[str, Any]]:
    text = files("seismic_risk.data").joinpath("countries.json").read_text(encoding="utf-8")
    countries: dict[str, dict[str, Any]] = json.loads(text)["countries"]
    return countries


def get_country(iso_alpha2: str) -> dict[str, Any]:
    """Return one country's metadata, keyed by ``CountryRiskResult`` field name.

    Raises ``LookupError`` for an unknown code, so that a gap in the table stops
    the run instead of publishing a report with blank countries.
    """
    country = _load_countries().get(iso_alpha2)
    if country is None:
        raise LookupError(f"Country code {iso_alpha2!r} is missing from data/countries.json")
    return country
