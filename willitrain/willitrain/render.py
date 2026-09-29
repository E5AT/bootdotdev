"""Dependency-free terminal dashboard rendering."""

import re
import shutil
import unicodedata
from datetime import datetime
from typing import List, Optional, Sequence

from .decision import Analysis
from .weather import Location

CHART_HEIGHT = 8
BAR_BLOCKS = "▁▂▃▄▅▆▇█"
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
RESET = "\x1b[0m"
COLORS = {"green": "\x1b[32m", "yellow": "\x1b[33m", "red": "\x1b[31m", "gray": "\x1b[90m", "blue": "\x1b[34m", "cyan": "\x1b[96m", "bold": "\x1b[1m", "underline": "\x1b[4m", "dim": "\x1b[2m"}


def visible_width(text: str) -> int:
    """Measure terminal columns, excluding ANSI escapes and counting wide glyphs."""
    plain = ANSI_RE.sub("", text)
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 0 if unicodedata.combining(char) else 1 for char in plain)


def _paint(text: str, color: str, enabled: bool) -> str:
    return COLORS[color] + text + RESET if enabled else text


def _time_label(value: str, use_24h: bool = False) -> str:
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.strftime("%Hh" if use_24h else "%I%p").lstrip("0")
    except ValueError:
        return value[-5:]


def _truncate(text: str, width: int) -> str:
    if visible_width(text) <= width:
        return text
    out = ""
    for char in text:
        if visible_width(out + char + "…") > width:
            break
        out += char
    return out + "…"


def histogram(probabilities: Sequence[float], labels: Sequence[str], threshold: float, width: int, color: bool, use_24h: bool = False) -> List[str]:
    """Render an eight-row probability histogram bounded by available width."""
    shown = len(probabilities)
    gap = min(3, max(0, (width - 8 - shown) // max(1, shown - 1)))
    values = probabilities[:shown]
    rows: List[str] = []
    for level in range(CHART_HEIGHT, 0, -1):
        cutoff = (level - 1) * 100 / CHART_HEIGHT
        axis_labels = {8: "100", 6: " 75", 4: " 50", 2: " 25"}
        label = f"{axis_labels.get(level, '   ')}% ┤"
        cells = []
        for value in values:
            eighths = round(value / 100 * CHART_HEIGHT * 8)
            full = eighths // 8
            fraction = eighths % 8
            row_from_bottom = level - 1
            char = " "
            if value == 0 and level == 1:
                char = "·"
            elif row_from_bottom < full:
                char = "█"
            elif row_from_bottom == full and fraction:
                char = BAR_BLOCKS[fraction - 1]
            cells.append(char)
        segments = []
        for i, char in enumerate(cells):
            value = values[i]
            shade = "red" if value >= 70 else "cyan" if value >= threshold else "blue" if value >= 20 else "gray"
            segments.append(_paint(char, shade, color))
        rows.append(label + " " + (" " * gap).join(segments))
    baseline = "  0% ┼" + "─" * max(1, shown + gap * max(0, shown - 1))
    rows.append(baseline)
    hour_labels = []
    for i in range(shown):
        label = _time_label(labels[i], use_24h) if i < len(labels) else str(i)
        if i == max(range(len(probabilities)), key=lambda j: probabilities[j]):
            label = "▲" + label
        label_width = max(1, gap)
        hour_labels.append(label.center(label_width) if label_width >= visible_width(label) else label)
    rows.append("     " + (" " * gap).join(hour_labels))
    return rows


def render(analysis: Analysis, probabilities: Sequence[float], volumes: Sequence[float], times: Sequence[str], location: Location,
           threshold: float, units: str = "mm", color: bool = True, gaps: int = 0, use_24h: bool = False, shortfall: int = 0) -> str:
    """Build the complete terminal dashboard."""
    terminal_width = shutil.get_terminal_size((60, 24)).columns
    width = min(60, max(44, terminal_width))
    border_color = "red" if analysis.verdict == "YES" and analysis.peak_probability >= 70 else "yellow" if analysis.verdict == "YES" else "green"
    umbrella = "☂" if color else "U"
    pin = "📍" if color else "@"
    peak_dt = datetime.fromisoformat(times[analysis.peak_hour])
    peak_time = peak_dt.strftime("%H:%M" if use_24h else "%I:%M %p")
    if not use_24h:
        peak_time = peak_time.lstrip("0")
    lines = [f"{umbrella}  {analysis.verdict} — {'BRING AN UMBRELLA' if analysis.verdict == 'YES' else 'NO UMBRELLA NEEDED'}",
             f"Peak chance: {analysis.peak_probability:g}% at {peak_time}",
             _truncate(pin + " " + location.display_name, width - 6)]
    inner_width = max(38, width - 4)
    box = ["╔" + "═" * inner_width + "╗"]
    for line in lines:
        content_width = inner_width - 2
        padded = line + " " * max(0, content_width - visible_width(line))
        box.append("║ " + _paint(padded, border_color, color) + " ║")
    box.append("╚" + "═" * inner_width + "╝")
    chart = histogram(probabilities, times, threshold, width, color, use_24h)
    total = analysis.total_volume_mm * (1 / 25.4 if units == "in" else 1)
    unit = "in" if units == "in" else "mm"
    window = "None"
    if analysis.rain_windows:
        first, last = analysis.rain_windows[0], analysis.rain_windows[-1]
        start = "Starting now" if first.start_hour == 0 else _time_label(times[first.start_hour], use_24h)
        window = f"{start} → {_time_label(times[last.end_hour], use_24h)} ({sum(w.duration for w in analysis.rain_windows)}h)"
    metrics = [f"Total volume   {total:.2f} {unit}", f"Intensity      {analysis.intensity}", f"Rain window    {window}", f"Pattern        {analysis.pattern.title()}"]
    if analysis.verdict == "NO" and analysis.peak_probability > 0:
        metrics.insert(0, f"Low risk       Peak {analysis.peak_probability:g}% at {_time_label(times[analysis.peak_hour], use_24h)}")
    if gaps:
        metrics.append(f"Data gaps      {gaps} null value(s) treated as 0")
    if shortfall:
        metrics.append(f"Forecast       {len(times)} of requested hours returned")
    return "\n".join(box + [""] + chart + [""] + metrics)
