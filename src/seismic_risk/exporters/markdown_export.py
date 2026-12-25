"""Markdown exporter for seismic risk results."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from seismic_risk.history import TrendSummary
from seismic_risk.models import CountryRiskResult


def _trend_cell(iso3: str, trends: TrendSummary) -> str:
    """Return a trend indicator string for the given country."""
    ct = trends.country_trends.get(iso3)
    if ct is None or ct.is_new:
        return "NEW"
    if ct.score_delta > 0.5:
        return f"+{ct.score_delta:.1f}"
    if ct.score_delta < -0.5:
        return f"{ct.score_delta:.1f}"
    return "~"


def _airport_trend_cell(iata: str, trends: TrendSummary) -> str:
    """Return a trend indicator string for the given airport."""
    at = trends.airport_trends.get(iata)
    if at is None or at.is_new:
        return "NEW"
    if at.score_delta > 0.5:
        return f"+{at.score_delta:.1f}"
    if at.score_delta < -0.5:
        return f"{at.score_delta:.1f}"
    return "~"


def export_markdown(
    results: list[CountryRiskResult],
    output_path: Path,
    *,
    trends: TrendSummary | None = None,
) -> Path:
    """Export risk results as Markdown with country summary and airport detail tables."""
    timestamp = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")
    lines: list[str] = [
        "# Seismic Risk Report",
        f"Generated: {timestamp}",
        "",
    ]

    # -- Trend Summary section (only when history > 1 day) --
    if trends is not None and trends.history_days > 1:
        lines.extend([
            "## Trend Summary",
            "",
            f"Based on {trends.history_days} snapshots ({trends.history_start} to {trends.date}).",
            "",
        ])

        if trends.new_countries:
            names = [
                trends.country_trends[iso3].country
                for iso3 in trends.new_countries
            ]
            lines.append(f"**New entries**: {', '.join(names)}")

        if trends.gone_countries:
            names = [
                trends.country_trends[iso3].country
                for iso3 in trends.gone_countries
            ]
            lines.append(f"**Dropped off**: {', '.join(names)}")

        movers = sorted(
            [
                ct for ct in trends.country_trends.values()
                if not ct.is_gone and not ct.is_new
            ],
            key=lambda ct: abs(ct.score_delta),
            reverse=True,
        )[:5]
        if movers:
            lines.extend(["", "**Top score changes**:", ""])
            for ct in movers:
                arrow = "+" if ct.score_delta > 0 else ""
                lines.append(
                    f"- {ct.country} ({ct.iso_alpha3}):"
                    f" {arrow}{ct.score_delta:.1f}"
                )

        if trends.airport_trends:
            airport_movers = sorted(
                [
                    at for at in trends.airport_trends.values()
                    if not at.is_gone and not at.is_new
                ],
                key=lambda at: abs(at.score_delta),
                reverse=True,
            )[:5]
            if airport_movers:
                lines.extend(["", "**Top airport exposure changes**:", ""])
                for at in airport_movers:
                    arrow = "+" if at.score_delta > 0 else ""
                    lines.append(
                        f"- {at.name} ({at.iata_code}, {at.country_iso3}):"
                        f" {arrow}{at.score_delta:.1f}"
                    )

        lines.append("")

    # -- Country Summary table --
    if trends is not None:
        lines.extend([
            "## Country Summary",
            "",
            "| Country | ISO | Region | Score | Trend | Avg Mag"
            " | Strongest | Quakes | Airports | Alert"
            " | Tsunami | Sig. Events |",
            "|:--------|:----|:-------|------:|:------|--------:"
            "|:----------|-------:|---------:|:------"
            "|:--------|------------:|",
        ])
    else:
        lines.extend([
            "## Country Summary",
            "",
            "| Country | ISO | Region | Score | Avg Mag | Strongest | Quakes"
            " | Airports | Alert | Tsunami | Sig. Events |",
            "|:--------|:----|:-------|------:|--------:|:----------|-------:"
            "|---------:|:------|:--------|------------:|",
        ])

    for r in results:
        strongest = r.strongest_earthquake
        strongest_str = (
            f"M{strongest.magnitude} ({strongest.date})" if strongest else "-"
        )
        if trends is not None:
            trend_str = _trend_cell(r.iso_alpha3, trends)
            lines.append(
                f"| {r.country} | {r.iso_alpha3} | {r.region}"
                f" | {r.seismic_hub_risk_score:.1f}"
                f" | {trend_str}"
                f" | {r.avg_magnitude:.1f} | {strongest_str}"
                f" | {r.earthquake_count} | {len(r.exposed_airports)}"
                f" | {r.highest_pager_alert or '-'}"
                f" | {'Yes' if r.tsunami_warning_issued else 'No'}"
                f" | {r.significant_events_count} |"
            )
        else:
            lines.append(
                f"| {r.country} | {r.iso_alpha3} | {r.region}"
                f" | {r.seismic_hub_risk_score:.1f}"
                f" | {r.avg_magnitude:.1f} | {strongest_str}"
                f" | {r.earthquake_count} | {len(r.exposed_airports)}"
                f" | {r.highest_pager_alert or '-'}"
                f" | {'Yes' if r.tsunami_warning_issued else 'No'}"
                f" | {r.significant_events_count} |"
            )

    # -- Airport Details table --
    # Check if any airport has ShakeMap PGA data
    has_pga = any(
        nq.pga_g is not None
        for r in results
        for ap in r.exposed_airports
        for nq in ap.nearby_quakes
    )
    has_airport_trends = trends is not None and bool(trends.airport_trends)

    # Build header parts
    header_base = "| Airport | IATA | Municipality | Country | Exposure"
    sep_base = "|:--------|:-----|:-------------|:--------|--------:"
    trend_col = " | Trend" if has_airport_trends else ""
    trend_sep = "|:------" if has_airport_trends else ""
    if has_pga:
        header_end = " | Max PGA (g) | Closest Quake (km) | Nearby Quakes |"
        sep_end = "|------------:|-------------------:|--------------:|"
    else:
        header_end = " | Closest Quake (km) | Nearby Quakes |"
        sep_end = "|-------------------:|--------------:|"

    lines.extend([
        "",
        "## Airport Details",
        "",
        header_base + trend_col + header_end,
        sep_base + trend_sep + sep_end,
    ])

    for r in results:
        for airport in sorted(
            r.exposed_airports,
            key=lambda a: a.exposure_score,
            reverse=True,
        ):
            trend_val = ""
            if has_airport_trends:
                assert trends is not None  # for mypy
                trend_val = f" | {_airport_trend_cell(airport.iata_code, trends)}"

            if has_pga:
                pga_vals = [
                    nq.pga_g for nq in airport.nearby_quakes if nq.pga_g is not None
                ]
                pga_str = f"{max(pga_vals):.4f}" if pga_vals else "-"
                lines.append(
                    f"| {airport.name} | {airport.iata_code}"
                    f" | {airport.municipality} | {r.country}"
                    f" | {airport.exposure_score:.1f}"
                    f"{trend_val}"
                    f" | {pga_str}"
                    f" | {airport.closest_quake_distance_km}"
                    f" | {len(airport.nearby_quakes)} |"
                )
            else:
                lines.append(
                    f"| {airport.name} | {airport.iata_code}"
                    f" | {airport.municipality} | {r.country}"
                    f" | {airport.exposure_score:.1f}"
                    f"{trend_val}"
                    f" | {airport.closest_quake_distance_km}"
                    f" | {len(airport.nearby_quakes)} |"
                )

    lines.append("")  # trailing newline

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return output_path
