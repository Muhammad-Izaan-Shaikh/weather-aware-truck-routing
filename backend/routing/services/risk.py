"""Weather risk rules from the brief, kept free of I/O so they are easy to test.

Levels are ordered integers so routes can be compared and averaged:
0 Low, 1 Moderate, 2 High, 3 Severe, 4 No Travel.
"""
from dataclasses import dataclass

LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]
LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)

# Lower bound of Moderate, High, Severe, No Travel for each condition.
# Wind is mph; rain and snow are inches per hour.
WIND_BOUNDS = (25.0, 35.0, 45.0, 55.0)
RAIN_BOUNDS = (0.10, 0.25, 0.50, 1.00)
SNOW_BOUNDS = (0.5, 1.0, 2.0, 3.0)


def _level(value: float, bounds, top_exclusive: bool) -> int:
    """Map a value onto Low..No Travel.

    The brief writes No Travel as ">1.00" for rain and ">3.0" for snow (the Severe band
    includes its upper edge) but as ">=55 mph" for wind, hence `top_exclusive`.
    """
    level = LOW
    for i, b in enumerate(bounds[:3]):
        if value >= b:
            level = i + 1
    top = bounds[3]
    if (value > top) if top_exclusive else (value >= top):
        level = NO_TRAVEL
    return level


def wind_level(mph: float, load_lb: float) -> int:
    level = _level(mph, WIND_BOUNDS, top_exclusive=False)
    # Load rules only ever raise the level.
    if 45 <= mph < 55 and load_lb > 30_000:
        level = NO_TRAVEL
    elif 35 <= mph < 45 and load_lb > 40_000:
        level = max(level, SEVERE)
    return level


def rain_level(in_per_hr: float) -> int:
    return _level(in_per_hr, RAIN_BOUNDS, top_exclusive=True)


def snow_level(in_per_hr: float) -> int:
    return _level(in_per_hr, SNOW_BOUNDS, top_exclusive=True)


@dataclass(frozen=True)
class Assessment:
    level: int
    wind: int
    rain: int
    snow: int

    @property
    def label(self) -> str:
        return LEVELS[self.level]

    @property
    def causes(self) -> list[str]:
        """Which conditions set the overall level (empty when Low)."""
        if self.level == LOW:
            return []
        return [n for n, v in (("wind", self.wind), ("rain", self.rain), ("snow", self.snow)) if v == self.level]


def assess(wind_mph: float, rain_in: float, snow_in: float, load_lb: float) -> Assessment:
    w, r, s = wind_level(wind_mph, load_lb), rain_level(rain_in), snow_level(snow_in)
    return Assessment(level=max(w, r, s), wind=w, rain=r, snow=s)


def _position(value: float, bounds) -> float:
    """Continuous 0..4 position of a value within the bands, for the smooth heatmap."""
    edges = (0.0, *bounds)
    for i in range(4):
        lo, hi = edges[i], edges[i + 1]
        if value < hi:
            return i + (value - lo) / (hi - lo)
    return 4.0


def risk_index(wind_mph: float, rain_in: float, snow_in: float, load_lb: float) -> float:
    """0..4 heat value: the discrete level plus how far into its band the worst condition is."""
    a = assess(wind_mph, rain_in, snow_in, load_lb)
    cont = max(_position(wind_mph, WIND_BOUNDS), _position(rain_in, RAIN_BOUNDS), _position(snow_in, SNOW_BOUNDS))
    # Load rules can lift the level above what the raw value says; never show less than the level.
    return round(min(4.0, max(cont, float(a.level))), 2)
