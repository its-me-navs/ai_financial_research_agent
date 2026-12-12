"""Check that numbers in a piece of text come from the data it was given."""
import re

NUMBER = re.compile(r"(?<![A-Za-z])\d[\d,]*(?:\.\d+)?")
SCALES = (1, 1e5, 1e7, 1e9, 1e12)  # plain, lakh, crore, billion, trillion
# Window lengths that are part of an indicator's name, not a data claim.
LABELS = {14, 20, 50, 52, 200}


def values_in(data) -> list[float]:
    if isinstance(data, dict):
        return [v for item in data.values() for v in values_in(item)]
    if isinstance(data, list):
        return [v for item in data for v in values_in(item)]
    if isinstance(data, (int, float)) and not isinstance(data, bool):
        return [abs(float(data))]
    return []


def unsupported_numbers(text: str, data) -> list[str]:
    """Numbers in `text` that match no value in `data`, allowing for rounding and units."""
    known = values_in(data)
    bad = []
    for token in NUMBER.findall(text):
        raw = token.replace(",", "").rstrip(".")
        number = float(raw)
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        if decimals == 0 and (number < 13 or number in LABELS or 1990 <= number <= 2035):
            continue  # list numbers, periods, years
        tolerance = 0.5 * 10 ** -decimals + 1e-9
        if not any(abs(value / scale - number) <= tolerance for value in known for scale in SCALES):
            bad.append(token)
    return bad
