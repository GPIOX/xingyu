from datetime import date, timedelta
from itertools import product

import pytest

from app.interpret import compatibility, horoscope, personality
from app.sky import date_range, lunar_aspect, snapshot
from app.zodiac import INDEX, SIGNS


def test_all_birthdays_have_one_sign_including_feb_29():
    for i in range(366):
        day = (date(2024, 1, 1) + timedelta(days=i)).strftime("%m.%d")
        assert (
            sum(
                (
                    s.start <= day <= s.end
                    if s.start < s.end
                    else day >= s.start or day <= s.end
                )
                for s in SIGNS
            )
            == 1
        )
    assert len(INDEX) == 12
    for s in SIGNS:
        text = personality(s.id)
        assert s.name in text["title"]
        assert text["sections"][0]["paragraphs"][0] == s.strength
        assert s.blind in text["sections"][1]["paragraphs"]


@pytest.mark.parametrize("a,b", list(product(INDEX, repeat=2)))
def test_pair_symmetry_and_roles(a, b):
    pair = compatibility(a, b, "male", "female")
    reverse = compatibility(b, a, "female", "male")
    assert pair["headline"] == reverse["headline"]
    assert pair["facts"][1:] == reverse["facts"][1:]
    assert pair["facts"][2][1].endswith("°")
    assert pair["subtitle"].startswith("我 · " + SIGNS[INDEX[a]].name + "男生")
    assert [p["sign"] for p in pair["portraits"]] == ([a] if a == b else [a, b])
    assert len(pair["sections"]) == 4
    assert all(
        len(p["gift"]) >= 25 and len(p["blind"]) >= 25 for p in pair["portraits"]
    )
    neutrals = compatibility(a, b, "unspecified", "unspecified")
    assert neutrals["sections"] == pair["sections"]


@pytest.mark.parametrize(
    "period,anchor,first,last",
    [
        ("day", "2024-02-29", "2024-02-29", "2024-02-29"),
        ("week", "2027-01-01", "2026-12-28", "2027-01-03"),
        ("week", "2026-12-14", "2026-12-14", "2026-12-20"),
        ("week", "2026-12-20", "2026-12-14", "2026-12-20"),
        ("month", "2024-02-07", "2024-02-01", "2024-02-29"),
        ("month", "2026-02-14", "2026-02-01", "2026-02-28"),
        ("month", "2026-12-31", "2026-12-01", "2026-12-31"),
    ],
)
def test_period_boundaries(period, anchor, first, last):
    got = date_range(period, date.fromisoformat(anchor))
    assert tuple(d.isoformat() for d in got) == (first, last)
    assert horoscope("pisces", period, got[0]) == horoscope("pisces", period, got[1])


@pytest.mark.parametrize("sign,period", list(product(INDEX, ("day", "week", "month"))))
def test_report_content(sign, period):
    d = date(2026, 12, 15)
    c = horoscope(sign, period, d)
    assert c["title"].startswith(SIGNS[INDEX[sign]].name)
    assert [s["title"] for s in c["sections"]] == [
        "综合运势",
        "感情运势",
        "事业运势",
        "财运",
    ]
    assert len({part["text"] for part in c["rhythm"]}) == 3
    assert all(part["text"] not in c["intro"] for part in c["rhythm"])
    assert len(c["sky"]["planets"]) == 7
    assert all(0 <= pos["degree"] < 30 for pos in c["sky"]["planets"])
    assert 0 <= c["sky"]["lit"] <= 100
    assert c["sky"]["time"].endswith("12:00")
    assert c == horoscope(sign, period, d)


def test_moon_angle_wraparound_and_orb():
    def sky(degrees):
        return {
            "time": "2026-12-15 12:00",
            "longitude": {"月亮": 359.0, "金星": degrees},
        }

    assert lunar_aspect([sky(6)]) is None
    assert lunar_aspect([sky(0)])["degrees"] == 1
    assert lunar_aspect([sky(179)])["exact"] == 180
    assert lunar_aspect([sky(89), sky(3)])["aspect"] == "四分相"
    assert lunar_aspect([sky(119)])["aspect"] == "三分相"
    assert lunar_aspect([sky(63)])["aspect"] == "六分相"


def test_sky_reference_and_change():
    # At the 2024 northern spring equinox the tropical solar longitude is near zero.
    at_equinox = snapshot(date(2024, 3, 20))
    angle = at_equinox["longitude"]["太阳"]
    assert min(angle, 360 - angle) < 0.1
    later = snapshot(date(2024, 3, 21))
    assert (
        10 < (later["longitude"]["月亮"] - at_equinox["longitude"]["月亮"]) % 360 < 16
    )


def test_daily_variation_and_no_repeated_actions():
    for sign in INDEX:
        previous = None
        for day in range(1, 32):
            data = horoscope(sign, "day", date(2026, 12, day))
            assert data["headline"] != previous
            previous = data["headline"]
            love = data["sections"][1]["paragraphs"]
            assert love[1].startswith("单身　") and love[2].startswith("有伴　")
            prose = data["intro"] + "".join(
                p for part in data["sections"] for p in part["paragraphs"]
            )
            assert all(r["text"] not in prose for r in data["rhythm"])
