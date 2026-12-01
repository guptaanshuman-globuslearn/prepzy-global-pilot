"""Shared helpers: registry R[row] = (value, working, confidence)."""
R = {}
def r(i, val, work, conf="high"):
    R[i] = (val, work, conf)
def U(i, why):
    R[i] = (None, why, "unsure")

APPROX = set()   # rows whose question asks for an approximate / nearest value


def ra(i, val, work, conf="medium"):
    """Like r(), but the question asks for the nearest option (the driver picks the closest, within 5%)."""
    R[i] = (val, work, conf)
    APPROX.add(i)
