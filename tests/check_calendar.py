"""Optional exhaustive offline check. Run with uv run python -m tests.check_calendar."""

from collections import Counter
from datetime import date, timedelta
from itertools import product

from app.interpret import compatibility, horoscope
from app.sky import date_range
from app.zodiac import INDEX


def check_calendar():
    counts = Counter()
    start = date(2000, 1, 1)
    stop = date(2100, 1, 1)
    previous = {}
    for offset in range((stop - start).days):
        day = start + timedelta(days=offset)
        periods = ["day"]
        if day.weekday() == 0 or not offset:
            periods.append("week")
        if day.day == 1:
            periods.append("month")
        for period in periods:
            first, last = date_range(period, day)
            for sign in INDEX:
                data = horoscope(sign, period, day)
                sections = data["sections"]
                assert len(sections) == 4 and len(data["sky"]["planets"]) == 7
                assert first <= date.fromisoformat(data["sky"]["time"][:10]) <= last
                assert 0 <= data["sky"]["lit"] <= 100
                assert all(0 <= p["degree"] < 30 for p in data["sky"]["planets"])
                aspect = data["sky"]["aspect"]
                if aspect:
                    assert abs(aspect["degrees"] - aspect["exact"]) <= 4
                assert (
                    len(data["rhythm"]) == 3
                    and len({p["text"] for p in data["rhythm"]}) == 3
                )
                prose = data["intro"] + "".join(
                    p for s in sections for p in s["paragraphs"]
                )
                assert all(item["text"] not in prose for item in data["rhythm"]), (
                    sign,
                    period,
                    day,
                )
                assert all(
                    len(s["paragraphs"]) >= 2 and all(s["paragraphs"]) for s in sections
                )
                if period == "day":
                    assert previous.get(sign) != data["headline"], (sign, period, day)
                    previous[sign] = data["headline"]
                counts[period] += 1
        if day.year % 10 == 9 and day.month == 12 and day.day == 31:
            print("Checked through", day, dict(counts), flush=True)
    genders = ["male", "female", "unspecified"]
    for a, b, x, y in product(INDEX, INDEX, genders, genders):
        data = compatibility(a, b, x, y)
        assert len(data["sections"]) == 4
        assert len(data["portraits"]) == (1 if a == b else 2)
        assert data["headline"] == compatibility(b, a, y, x)["headline"]
        counts["pair"] += 1
    print("All dates and roles passed", dict(counts), flush=True)


if __name__ == "__main__":
    check_calendar()
