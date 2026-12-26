"""What the demo's records are written with."""

from datetime import date, timedelta


def day(ahead: int) -> str:
    """The date so many days from today, or before it."""
    return (date.today() + timedelta(days=ahead)).isoformat()


def port(name: str, ip: str = "", mac: str = "") -> dict:
    return {"name": name, "ip": ip, "mac": mac}


def login(label: str, username: str) -> dict:
    return {"label": label, "username": username, "password": "example-only"}


def record(kind: str, name: str, days: float, tags: str = "", **more) -> dict:
    """One piece of hardware or software. What isn't named here is a field of its kind."""
    own = {
        key: more.pop(key) for key in ("host", "logo", "interfaces", "credentials", "notes") if key in more
    }
    details = {"status": "In use", **more}
    return {"kind": kind, "name": name, "days": days, "tags": tags.split(), "details": details, **own}
