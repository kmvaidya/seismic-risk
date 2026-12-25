"""Tests for the bundled country table."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
import reverse_geocoder

from seismic_risk.data.countries import get_country
from seismic_risk.models import CountryRiskResult


def _geocoder_country_codes() -> list[str]:
    """Every country code reverse_geocoder can assign to an epicenter."""
    path = Path(reverse_geocoder.__file__).parent / reverse_geocoder.RG_FILE
    with open(path, encoding="utf-8", newline="") as f:
        return sorted({row["cc"] for row in csv.DictReader(f)})


def test_every_geocoder_code_has_a_name_and_iso3_code():
    codes = _geocoder_country_codes()
    assert len(codes) > 200

    countries = [get_country(cc) for cc in codes]
    assert all(c["country"] for c in countries)
    assert all(len(c["iso_alpha3"]) == 3 for c in countries)
    assert len({c["iso_alpha3"] for c in countries}) == len(codes)


def test_every_entry_fills_a_result():
    for cc in _geocoder_country_codes():
        CountryRiskResult(iso_alpha2=cc, **get_country(cc))


def test_known_country():
    japan = get_country("JP")
    assert japan["country"] == "Japan"
    assert japan["iso_alpha3"] == "JPN"
    assert japan["capital"] == "Tokyo"
    assert japan["currencies"] == [{"code": "JPY", "name": "Japanese yen"}]


def test_unknown_code_raises():
    with pytest.raises(LookupError, match="'XX'"):
        get_country("XX")
