"""Apparent geocentric positions, tropical zodiac. UI dates use Asia/Shanghai."""

from calendar import monthrange
from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

import astronomy as astro

from .zodiac import SIGNS

ZONE = ZoneInfo("Asia/Shanghai")
PERIODS = {"day": "每日运势", "week": "每周运势", "month": "每月运势"}
PLANETS = {
    "太阳": "Sun",
    "月亮": "Moon",
    "水星": "Mercury",
    "金星": "Venus",
    "火星": "Mars",
    "木星": "Jupiter",
    "土星": "Saturn",
}
PHASES = ("新月", "娥眉月", "上弦月", "盈凸月", "满月", "亏凸月", "下弦月", "残月")


def today() -> date:
    return datetime.now(ZONE).date()


def date_range(period: str, day: date) -> tuple[date, date]:
    if period == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    if period == "month":
        return day.replace(day=1), day.replace(day=monthrange(day.year, day.month)[1])
    return day, day


def period_label(period: str, start: date, end: date) -> str:
    if period == "day":
        return f"{start.year}年{start.month}月{start.day}日 · 星期{'一二三四五六日'[start.weekday()]}"
    if period == "month":
        return f"{start.year}年{start.month}月"
    second_year = f"{end.year}年" if start.year != end.year else ""
    return f"{start.year}年{start.month}月{start.day}日 – {second_year}{end.month}月{end.day}日"


@lru_cache(maxsize=1500)
def snapshot(d: date, hour: int = 12) -> dict:
    # Only 09:00/12:00/15:00/21:00 are sampled. The allowed date interval is 2000–2099.
    instant = astro.Time.Make(d.year, d.month, d.day, hour - 8, 0, 0.0)
    longitudes = {
        cn: astro.Ecliptic(astro.GeoVector(astro.Body[en], instant, True)).elon % 360
        for cn, en in PLANETS.items()
    }
    angle = astro.MoonPhase(instant)
    return {
        "time": f"{d.isoformat()} {hour:02d}:00",
        "phase": PHASES[int((angle + 22.5) % 360 // 45)],
        "lit": round(astro.Illumination(astro.Body.Moon, instant).phase_fraction * 100),
        "longitude": longitudes,
    }


def period_samples(period: str, start: date, end: date) -> list[dict]:
    if period == "day":
        return [snapshot(start, hour) for hour in (9, 15, 21)]
    days = (end - start).days
    steps = (0, days // 2, days) if period == "week" else (4, 14, min(24, days))
    return [snapshot(start + timedelta(days=offset)) for offset in steps]


def sign_pos(sky: dict, planet: str) -> int:
    return int(sky["longitude"][planet] // 30)


def sky_card(sky: dict) -> dict:
    return {
        "time": sky["time"],
        "phase": sky["phase"],
        "lit": sky["lit"],
        "planets": [
            {
                "planet": planet,
                "sign": SIGNS[sign_pos(sky, planet)].name,
                "degree": int(lon % 30 * 10) / 10,
            }
            for planet, lon in sky["longitude"].items()
        ],
    }


ASPECTS = {0: "合相", 60: "六分相", 90: "四分相", 120: "三分相", 180: "对分相"}


def lunar_aspect(skies: list[dict], orb: float = 4.0) -> dict | None:
    """Closest sampled lunar aspect, without implying an exact time of perfection."""
    best = None
    threshold = orb
    for sky in skies:
        moon = sky["longitude"]["月亮"]
        for name, value in sky["longitude"].items():
            if name == "月亮":
                continue
            separation = abs((value - moon + 180) % 360 - 180)
            exact = min(ASPECTS, key=lambda angle: abs(angle - separation))
            error = abs(exact - separation)
            if error <= threshold:
                threshold = error
                best = {
                    "planet": name,
                    "time": sky["time"],
                    "aspect": ASPECTS[exact],
                    "degrees": round(separation, 2),
                    "exact": exact,
                }
    return best
