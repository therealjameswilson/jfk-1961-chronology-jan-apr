"""Build the public Jan 20-Apr 30, 1961 static site."""
from __future__ import annotations

import calendar
import html
import re
import shutil
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

import markdown

try:
    from .redaction import scrub_security_numbers
except ImportError:
    from redaction import scrub_security_numbers


REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_ROOT = REPO_ROOT / "docs"
START_DATE = date(1961, 1, 20)
END_DATE = date(1961, 4, 30)
MD_EXTENSIONS = ["tables", "fenced_code", "nl2br", "sane_lists"]
MONTH_NAMES = (
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@dataclass(frozen=True)
class EventInfo:
    label: str = ""
    note: str = ""


def main() -> None:
    events = load_key_events(REPO_ROOT / "key_events.yaml")
    day_counts = {day: hit_count_for_day(day) for day in iter_days(START_DATE, END_DATE)}

    if DOCS_ROOT.exists():
        shutil.rmtree(DOCS_ROOT)
    DOCS_ROOT.mkdir(parents=True)
    write_text(DOCS_ROOT / "style.css", site_css())
    write_text(DOCS_ROOT / "index.html", render_landing(day_counts))

    year_root = DOCS_ROOT / "1961"
    year_root.mkdir(parents=True)
    write_text(year_root / "index.html", render_year_index(events, day_counts))
    html_count = 2

    for month in iter_months(START_DATE, END_DATE):
        month_root = year_root / f"{month.month:02d}"
        month_root.mkdir(parents=True)
        month_md = REPO_ROOT / "output/by-month" / f"1961-{month.month:02d}.md"
        write_text(month_root / "index.html", render_month_page(month, month_md))
        html_count += 1

    for current in iter_days(START_DATE, END_DATE):
        day_md = REPO_ROOT / "output/by-day" / f"{current.isoformat()}.md"
        write_text(year_root / f"{current.month:02d}-{current.day:02d}.html", render_day_page(current, day_md))
        html_count += 1

    print(f"HTML files generated: {html_count}")


def render_landing(day_counts: dict[date, int]) -> str:
    total_hits = sum(day_counts.values())
    hit_days = sum(1 for hits in day_counts.values() if hits)
    top_days = sorted(day_counts.items(), key=lambda item: (-item[1], item[0]))[:10]
    top_rows = "".join(
        f"<tr><td><a href=\"1961/{day.month:02d}-{day.day:02d}.html\">{day.isoformat()}</a></td><td>{hits}</td></tr>"
        for day, hits in top_days
    )
    body = f"""
<h1>JFK 1961 Chronology: January 20-April 30</h1>
<p>This public slice contains the first 101 days of the Kennedy presidency covered by the 2025 NARA JFK assassination records release. The chronology separates contemporaneous 1961 records from later retrospective references and preserves verbatim excerpt windows with SSN-like identifiers redacted.</p>
<table>
  <tbody>
    <tr><th>Documents scanned in full pipeline</th><td>2,138</td></tr>
    <tr><th>Date hits in this public slice</th><td>{total_hits:,}</td></tr>
    <tr><th>Days with at least one hit</th><td>{hit_days} / {len(day_counts)}</td></tr>
    <tr><th>Daily files</th><td>{count_files(REPO_ROOT / 'output/by-day', '*.md')}</td></tr>
    <tr><th>Monthly rollups</th><td>{count_files(REPO_ROOT / 'output/by-month', '*.md')}</td></tr>
  </tbody>
</table>
<h2>Browse</h2>
<p><a href="1961/index.html">Open the January-April 1961 calendar</a></p>
<h2>Top Days</h2>
<table><thead><tr><th>Date</th><th>Hits</th></tr></thead><tbody>{top_rows}</tbody></table>
"""
    return page("JFK 1961 Jan-Apr Chronology", body, "style.css")


def render_year_index(events: dict[str, dict[str, EventInfo]], day_counts: dict[date, int]) -> str:
    month_cards = "".join(render_calendar_month(month, events, day_counts) for month in iter_months(START_DATE, END_DATE))
    body = f"""
{breadcrumb([("Home", "../index.html"), ("1961", None)])}
<h1>January 20-April 30, 1961</h1>
<p>Color density: white = 0, light blue = 1-5, medium blue = 6-20, dark blue = 21+.</p>
<div class="calendar-grid">{month_cards}</div>
"""
    return page("1961 Calendar", body, "../style.css")


def render_calendar_month(
    month: date,
    events: dict[str, dict[str, EventInfo]],
    day_counts: dict[date, int],
) -> str:
    cal = calendar.Calendar(firstweekday=6)
    header = "".join(f"<th>{day}</th>" for day in ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"))
    rows = []
    for week in cal.monthdatescalendar(month.year, month.month):
        cells = []
        for current in week:
            if current.month != month.month or current < START_DATE or current > END_DATE:
                cells.append("<td class=\"out-of-scope\"></td>")
                continue
            hits = day_counts.get(current, 0)
            event = events["days"].get(current.isoformat())
            title = f"{event.label}: {hits} hits" if event and event.label else f"{human_date(current)}: {hits} hits"
            cells.append(
                f"<td class=\"{density_class(hits)}\"><a title=\"{html.escape(title, quote=True)}\" "
                f"href=\"{current.month:02d}-{current.day:02d}.html\">{current.day}</a></td>"
            )
        rows.append(f"<tr>{''.join(cells)}</tr>")
    return f"""
<section class="month-card">
  <h2><a href="{month.month:02d}/index.html">{MONTH_NAMES[month.month]}</a></h2>
  <table class="calendar-month"><thead><tr>{header}</tr></thead><tbody>{''.join(rows)}</tbody></table>
</section>
"""


def render_month_page(month: date, markdown_path: Path) -> str:
    body = f"""
{breadcrumb([("Home", "../../index.html"), ("1961", "../index.html"), (MONTH_NAMES[month.month], None)])}
{markdown_to_html(markdown_path.read_text(encoding="utf-8"))}
"""
    return page(f"{MONTH_NAMES[month.month]} 1961", body, "../../style.css")


def render_day_page(current: date, markdown_path: Path) -> str:
    nav = render_day_nav(current)
    body = f"""
{breadcrumb([
    ("Home", "../index.html"),
    ("1961", "index.html"),
    (MONTH_NAMES[current.month], f"{current.month:02d}/index.html"),
    (f"{MONTH_NAMES[current.month]} {current.day}", None),
])}
{nav}
<main class="daily-content">{markdown_with_section_classes(markdown_path.read_text(encoding="utf-8"))}</main>
{nav}
"""
    return page(human_date(current), body, "../style.css")


def render_day_nav(current: date) -> str:
    prev_day = current - timedelta(days=1)
    next_day = current + timedelta(days=1)
    prev_html = (
        f"<a href=\"{prev_day.month:02d}-{prev_day.day:02d}.html\">&larr; {human_date(prev_day)}</a>"
        if prev_day >= START_DATE
        else "<span></span>"
    )
    next_html = (
        f"<a href=\"{next_day.month:02d}-{next_day.day:02d}.html\">{human_date(next_day)} &rarr;</a>"
        if next_day <= END_DATE
        else "<span></span>"
    )
    return f"<nav class=\"day-nav\" aria-label=\"Day navigation\">{prev_html}<a href=\"index.html\">1961 calendar</a>{next_html}</nav>"


def markdown_with_section_classes(raw: str) -> str:
    segments: list[tuple[str | None, list[str]]] = []
    current_title: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_title, current_lines
        if current_lines:
            segments.append((current_title, current_lines))
        current_title = None
        current_lines = []

    for line in raw.splitlines():
        if line.startswith("## "):
            flush()
            current_title = line[3:].strip()
        current_lines.append(line)
    flush()

    parts = []
    for title, lines in segments:
        segment_html = markdown_to_html("\n".join(lines))
        section_class = chronology_section_class(title or "")
        if section_class:
            parts.append(f"<section class=\"chron-section {section_class}\">{segment_html}</section>")
        else:
            parts.append(segment_html)
    return "\n".join(parts)


def markdown_to_html(raw: str) -> str:
    return markdown.markdown(scrub_security_numbers(raw), extensions=MD_EXTENSIONS)


def chronology_section_class(title: str) -> str:
    if title.startswith("Contemporaneous"):
        return "contemporaneous"
    if title.startswith("Retrospective"):
        return "retrospective"
    if title.startswith("Document Date Unknown"):
        return "unknown-date"
    return ""


def page(title: str, body: str, css_href: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="{css_href}">
</head>
<body>
{body}
</body>
</html>
"""


def breadcrumb(items: list[tuple[str, str | None]]) -> str:
    parts = []
    for label, href in items:
        escaped = html.escape(label)
        parts.append(f"<a href=\"{href}\">{escaped}</a>" if href else f"<span>{escaped}</span>")
    return f"<nav class=\"breadcrumb\" aria-label=\"Breadcrumb\">{' &gt; '.join(parts)}</nav>"


def load_key_events(path: Path) -> dict[str, dict[str, EventInfo]]:
    events: dict[str, dict[str, EventInfo]] = {"days": {}, "months": {}}
    section: str | None = None
    current_key: str | None = None
    current_values: dict[str, str] = {}

    def flush() -> None:
        nonlocal current_key, current_values
        if section in events and current_key is not None:
            events[section][current_key] = EventInfo(
                label=current_values.get("label", ""),
                note=current_values.get("note", ""),
            )
        current_key = None
        current_values = {}

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", maxsplit=1)[0].rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        if stripped in {"days:", "months:"}:
            flush()
            section = stripped[:-1]
            continue
        if section not in events:
            continue
        key_match = re.match(r"^(?P<key>\d{4}-\d{2}(?:-\d{2})?):\s*$", stripped)
        if key_match:
            flush()
            current_key = key_match.group("key")
            continue
        value_match = re.match(r"^(?P<field>label|note):\s*(?P<value>.*)$", stripped)
        if current_key is not None and value_match:
            current_values[value_match.group("field")] = strip_yaml_scalar(
                value_match.group("value")
            )
    flush()
    return events


def strip_yaml_scalar(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def hit_count_for_day(day: date) -> int:
    text = (REPO_ROOT / "output/by-day" / f"{day.isoformat()}.md").read_text(encoding="utf-8")
    match = re.search(r"\*(\d+) references? from", text)
    return int(match.group(1)) if match else 0


def iter_days(start_date: date, end_date: date) -> Iterable[date]:
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def iter_months(start_date: date, end_date: date) -> Iterable[date]:
    current = date(start_date.year, start_date.month, 1)
    end_month = date(end_date.year, end_date.month, 1)
    while current <= end_month:
        yield current
        _, days_in_month = calendar.monthrange(current.year, current.month)
        current += timedelta(days=days_in_month)


def density_class(hits: int) -> str:
    if hits == 0:
        return "hit-0"
    if hits <= 5:
        return "hit-low"
    if hits <= 20:
        return "hit-medium"
    return "hit-high"


def count_files(path: Path, pattern: str) -> int:
    return sum(1 for _ in path.glob(pattern))


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def human_date(value: date) -> str:
    return f"{MONTH_NAMES[value.month]} {value.day}, {value.year}"


def site_css() -> str:
    return """body {
  background: #fff;
  color: #202124;
  font-family: Georgia, "Times New Roman", serif;
  line-height: 1.55;
  margin: 0 auto;
  max-width: 800px;
  padding: 2rem 1rem 4rem;
}

a { color: #0b57d0; }

table {
  border-collapse: collapse;
  margin: 1rem 0 1.5rem;
  width: 100%;
}

th, td {
  border-bottom: 1px solid #dadce0;
  padding: 0.45rem 0.5rem;
  text-align: left;
  vertical-align: top;
}

blockquote {
  border-left: 4px solid #dadce0;
  color: #303134;
  margin: 1rem 0;
  padding: 0.25rem 0 0.25rem 1rem;
}

code, pre, .daily-content h3, .daily-content h4 {
  font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
}

.breadcrumb, .day-nav {
  color: #5f6368;
  font-size: 0.95rem;
  margin: 0 0 1rem;
}

.day-nav {
  border-bottom: 1px solid #dadce0;
  border-top: 1px solid #dadce0;
  display: grid;
  gap: 0.5rem;
  grid-template-columns: 1fr auto 1fr;
  padding: 0.65rem 0;
}

.day-nav a:last-child { text-align: right; }

.calendar-grid {
  display: grid;
  gap: 1.25rem;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
}

.month-card h2 {
  font-size: 1.15rem;
  margin-bottom: 0.4rem;
}

.calendar-month th, .calendar-month td {
  border: 1px solid #dadce0;
  padding: 0;
  text-align: center;
}

.calendar-month th {
  font-size: 0.75rem;
  padding: 0.25rem;
}

.calendar-month a {
  color: inherit;
  display: block;
  min-height: 1.9rem;
  padding-top: 0.35rem;
  text-decoration: none;
}

.out-of-scope { background: #f8f9fa; }
.hit-0 { background: #fff; }
.hit-low { background: #d7e8ff; }
.hit-medium { background: #7eb6f6; }
.hit-high { background: #185abc; color: #fff; }

.chron-section {
  border-left: 5px solid #dadce0;
  margin: 1.5rem 0;
  padding-left: 1rem;
}

.chron-section.contemporaneous { border-left-color: #1a73e8; }
.chron-section.retrospective { border-left-color: #f29900; }
.chron-section.unknown-date { border-left-color: #80868b; }
"""


if __name__ == "__main__":
    main()
