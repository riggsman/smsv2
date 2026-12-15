"""School days: Monday to Friday inside a term, without Cameroon's public holidays.

Only holidays with a fixed or computable date are counted. Islamic holidays (Eid al-Fitr,
Eid al-Adha) follow the moon and are announced each year, so they are not included.
"""

from datetime import date, timedelta


def easter_sunday(year: int) -> date:
    """Gregorian Easter (anonymous Gregorian algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def cameroon_public_holidays(year: int) -> set[date]:
    easter = easter_sunday(year)
    return {
        date(year, 1, 1),    # New Year's Day
        date(year, 2, 11),   # Youth Day
        date(year, 5, 1),    # Labour Day
        date(year, 5, 20),   # National Day
        date(year, 8, 15),   # Assumption
        date(year, 12, 25),  # Christmas
        easter - timedelta(days=2),   # Good Friday
        easter + timedelta(days=39),  # Ascension
    }


def school_dates(start: date, end: date) -> list[date]:
    if not start or not end or end < start:
        return []
    holidays: set[date] = set()
    for year in range(start.year, end.year + 1):
        holidays |= cameroon_public_holidays(year)
    days = []
    current = start
    while current <= end:
        if current.weekday() < 5 and current not in holidays:
            days.append(current)
        current += timedelta(days=1)
    return days


def count_school_days(start: date, end: date) -> int:
    return len(school_dates(start, end))
