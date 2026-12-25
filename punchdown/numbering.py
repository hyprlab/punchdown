"""Asset tags: every new piece of hardware gets the next number, such as
PD-1000, unless the person gave it a tag of its own. The prefix, the next
number and its digits are set in Settings > Asset tags."""

from sqlalchemy import cast, func, select
from sqlalchemy.dialects.sqlite import insert

from .library import Asset
from .models import Setting, db, get_setting, int_setting, set_setting
from .validation import bounded_int, clean_text

PREFIX, NEXT, DIGITS = "asset_tag_prefix", "asset_tag_next", "asset_tag_digits"
FIRST = 1000


def scheme() -> dict:
    prefix = get_setting(PREFIX)
    return {
        "prefix": "PD-" if prefix is None else prefix,
        "next": int_setting(NEXT, FIRST),
        "digits": int_setting(DIGITS, 4),
    }


def save(data: dict) -> None:
    """All three are checked before any is saved."""
    prefix = clean_text(data.get("prefix"), 20, "The prefix")
    number = bounded_int(data.get("next"), 0, 999_999_999, "The next number")
    digits = bounded_int(data.get("digits"), 1, 9, "The number of digits")
    for key, value in ((PREFIX, prefix), (NEXT, str(number)), (DIGITS, str(digits))):
        set_setting(key, value)


def written(number: int) -> str:
    found = scheme()
    return f"{found['prefix']}{number:0{found['digits']}d}"


def upcoming() -> str:
    """The tag the next new record gets."""
    number, taken = scheme()["next"], _taken()
    while written(number).lower() in taken:
        number += 1
    return written(number)


def assign(*assets: Asset) -> None:
    """Give new assets their tags, those whose kind has one and that have
    none. Not committed: a number is only used up when its asset is saved."""
    lacking = [
        asset
        for asset in assets
        if not asset.details.get("asset_tag") and any(field.key == "asset_tag" for field in asset.spec.fields)
    ]
    taken = _taken() if lacking else set()
    for asset in lacking:
        tag = written(_take())
        while tag.lower() in taken:
            tag = written(_take())
        asset.details = {**asset.details, "asset_tag": tag}


def _take() -> int:
    """Count one up inside the database, so two saves never get one number."""
    counted = insert(Setting).values(key=NEXT, value=str(FIRST + 1))
    counted = counted.on_conflict_do_update(
        index_elements=[Setting.key], set_={"value": cast(cast(Setting.value, db.Integer) + 1, db.String)}
    )
    return int(db.session.scalar(counted.returning(Setting.value))) - 1


def _taken() -> set[str]:
    """What someone typed, or an import brought. The trash counts too."""
    found = func.json_extract(Asset.details, "$.asset_tag")
    with db.session.no_autoflush:
        return {str(tag).lower() for tag in db.session.scalars(select(found).where(found.is_not(None)))}
