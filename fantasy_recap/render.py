"""Render Jinja2 HTML templates to crisp PNGs via Playwright Chromium."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from fantasy_recap.config import OUT_DIR, TEMPLATES_DIR, TIEBREAKER
from fantasy_recap.acquisitions import AcquisitionsData
from fantasy_recap.form_sos import FormSosData
from fantasy_recap.heatmap import HeatmapData
from fantasy_recap.insights import InsightsData
from fantasy_recap.playoffs import PlayoffData
from fantasy_recap.standings import StandingRow, format_movement
from fantasy_recap.swings import SwingsData
from fantasy_recap.weekly import CatHighlight


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )


def render_results_html(
    period: int,
    winners: list[CatHighlight],
    losers: list[CatHighlight],
    records: list[dict[str, Any]],
) -> str:
    tmpl = _env().get_template("results.html")
    return tmpl.render(
        period=period,
        winners=winners,
        losers=losers,
        records=records,
    )


def render_standings_html(period: int, standings: list[StandingRow]) -> str:
    tmpl = _env().get_template("standings.html")
    return tmpl.render(
        period=period,
        standings=standings,
        tiebreaker=TIEBREAKER,
        format_movement=format_movement,
    )


def render_insights_html(data: InsightsData) -> str:
    tmpl = _env().get_template("insights.html")
    return tmpl.render(data=data)


def render_heatmap_html(data: HeatmapData) -> str:
    tmpl = _env().get_template("heatmap.html")
    return tmpl.render(data=data)


def render_form_sos_html(data: FormSosData) -> str:
    tmpl = _env().get_template("form_sos.html")
    return tmpl.render(data=data)


def render_playoffs_html(data: PlayoffData) -> str:
    tmpl = _env().get_template("playoffs.html")
    return tmpl.render(data=data)


def render_impact_html(
    period: int, acquisitions: AcquisitionsData, swings: SwingsData
) -> str:
    tmpl = _env().get_template("impact.html")
    return tmpl.render(period=period, acquisitions=acquisitions, swings=swings)


def html_to_png(html: str, out_path: Path, *, device_scale_factor: float = 2.0) -> Path:
    """Render HTML string to PNG at 2x device scale for crisp iMessage delivery."""
    from playwright.sync_api import sync_playwright

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": 980, "height": 800},
            device_scale_factor=device_scale_factor,
        )
        page.set_content(html, wait_until="networkidle")
        dims = page.evaluate(
            """() => {
              const body = document.body;
              const rect = body.getBoundingClientRect();
              return {
                width: Math.ceil(Math.max(rect.width, body.scrollWidth)),
                height: Math.ceil(Math.max(rect.height, body.scrollHeight)),
              };
            }"""
        )
        page.set_viewport_size(
            {"width": max(dims["width"], 920), "height": max(dims["height"], 400)}
        )
        page.screenshot(path=str(out_path), full_page=True, type="png")
        browser.close()
    return out_path


def write_week_images(
    period: int,
    winners: list[CatHighlight],
    losers: list[CatHighlight],
    records: list[dict[str, Any]],
    standings: list[StandingRow],
    insights: InsightsData,
    heatmap: HeatmapData,
    form_sos: FormSosData,
    playoffs: PlayoffData,
    acquisitions: AcquisitionsData,
    swings: SwingsData,
    out_dir: Path = OUT_DIR,
) -> tuple[Path, Path, Path, Path, Path, Path, Path]:
    results_html = render_results_html(period, winners, losers, records)
    standings_html = render_standings_html(period, standings)
    insights_html = render_insights_html(insights)
    heatmap_html = render_heatmap_html(heatmap)
    form_sos_html = render_form_sos_html(form_sos)
    playoffs_html = render_playoffs_html(playoffs)
    impact_html = render_impact_html(period, acquisitions, swings)
    results_path = out_dir / f"week_{period}_results.png"
    standings_path = out_dir / f"week_{period}_standings.png"
    insights_path = out_dir / f"week_{period}_pulse.png"
    heatmap_path = out_dir / f"week_{period}_heatmap.png"
    form_sos_path = out_dir / f"week_{period}_form_sos.png"
    playoffs_path = out_dir / f"week_{period}_playoffs.png"
    impact_path = out_dir / f"week_{period}_impact.png"
    html_to_png(results_html, results_path)
    html_to_png(standings_html, standings_path)
    html_to_png(insights_html, insights_path)
    html_to_png(heatmap_html, heatmap_path)
    html_to_png(form_sos_html, form_sos_path)
    html_to_png(playoffs_html, playoffs_path)
    html_to_png(impact_html, impact_path)
    return (
        results_path,
        standings_path,
        insights_path,
        heatmap_path,
        form_sos_path,
        playoffs_path,
        impact_path,
    )