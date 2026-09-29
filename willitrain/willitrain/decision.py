"""Pure forecast decision and summary logic."""

from dataclasses import dataclass
from typing import List, Sequence


@dataclass(frozen=True)
class RainWindow:
    """A contiguous range of hours meeting the rain threshold."""

    start_hour: int
    end_hour: int

    @property
    def duration(self) -> int:
        """Return the number of forecast hours in this window."""
        return self.end_hour - self.start_hour + 1


@dataclass(frozen=True)
class Analysis:
    """Summary of probability and precipitation forecast arrays."""

    verdict: str
    peak_probability: float
    peak_hour: int
    total_volume_mm: float
    intensity: str
    rain_windows: List[RainWindow]
    pattern: str


def decide(probabilities: Sequence[float], volumes: Sequence[float], threshold: float) -> Analysis:
    """Analyze forecast values without performing any I/O."""
    if not probabilities or not volumes:
        raise ValueError("forecast arrays must not be empty")
    if len(probabilities) != len(volumes):
        raise ValueError("probability and precipitation arrays must have equal lengths")
    peak = max(range(len(probabilities)), key=lambda i: probabilities[i])
    rainy = [value >= threshold for value in probabilities]
    windows: List[RainWindow] = []
    start = None
    for hour, is_rainy in enumerate(rainy + [False]):
        if is_rainy and start is None:
            start = hour
        elif not is_rainy and start is not None:
            windows.append(RainWindow(start, hour - 1))
            start = None
    maximum = max(volumes)
    if maximum < 0.1:
        intensity = "None"
    elif maximum <= 2.5:
        intensity = "Light"
    elif maximum <= 7.6:
        intensity = "Moderate"
    else:
        intensity = "Heavy"
    if not windows:
        pattern = "dry"
    elif len(windows) > 1:
        pattern = "intermittent"
    elif windows[0].duration <= 2:
        pattern = "brief shower"
    elif windows[0].duration >= 4:
        pattern = "prolonged"
    else:
        pattern = "steady"
    return Analysis(
        verdict="YES" if any(rainy) else "NO",
        peak_probability=probabilities[peak],
        peak_hour=peak,
        total_volume_mm=sum(volumes),
        intensity=intensity,
        rain_windows=windows,
        pattern=pattern,
    )
