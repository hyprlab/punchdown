"""What is matched with Tiles, and what waits for someone to decide."""

from ..library import Asset
from ..models import db, utcnow

WAITING, APPLIED, KEPT = "waiting", "applied", "kept"


class TilesLink(db.Model):
    """A service of Tiles and the asset it is. Without an asset it is one left
    out on purpose, so nobody is asked about it again."""

    __tablename__ = "tiles_links"

    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.String(64), unique=True, nullable=False)
    asset_id = db.Column(db.ForeignKey("assets.id", ondelete="SET NULL"), unique=True)
    name = db.Column(db.String(200), default="", nullable=False)  # as Tiles calls it
    # What each side had when they were last compared: {field: [Tiles, here]}.
    # What differs from it since is what changed, and on which side.
    base = db.Column(db.JSON, default=dict, nullable=False)
    # Which of the asset's addresses is the service's, and of how many.
    spot = db.Column(db.JSON, default=list, nullable=False)

    # How this one is kept in sync (compare.OWN_WAYS), "" as Settings says.
    way = db.Column(db.String(10), default="", server_default="", nullable=False)

    asset = db.relationship(Asset)

    @classmethod
    def matched(cls):
        return cls.query.filter(cls.asset_id.is_not(None))


class TilesItem(db.Model):
    """One change: waiting, or what became of it."""

    __tablename__ = "tiles_items"

    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.String(64), nullable=False, index=True)
    asset_id = db.Column(db.ForeignKey("assets.id", ondelete="SET NULL"), index=True)
    name = db.Column(db.String(200), nullable=False)
    kind = db.Column(db.String(10), nullable=False)  # change, new, gone or trashed
    side = db.Column(db.String(5), default="tiles", nullable=False)  # where: tiles, here or both
    field = db.Column(db.String(20), default="", nullable=False)
    theirs = db.Column(db.Text, default="", nullable=False)
    ours = db.Column(db.Text, default="", nullable=False)
    status = db.Column(db.String(10), default=WAITING, nullable=False, index=True)
    at = db.Column(db.DateTime, default=utcnow, nullable=False)
    done_at = db.Column(db.DateTime)
    who = db.Column(db.String(120), default="", nullable=False)  # "" when it went by itself

    asset = db.relationship(Asset)

    @classmethod
    def waiting(cls):
        return cls.query.filter_by(status=WAITING)
