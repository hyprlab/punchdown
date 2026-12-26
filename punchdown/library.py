"""The library: hardware and software (Asset), documents, tags, and how they
are joined.

The library belongs to the instance, not to one account: whoever is signed in
reads all of it, and accounts that may edit change it. A delete only sets
deleted_at, so Undo and the trash bring back the same record with its links;
the worker removes it for good later (worker.py).
"""

from sqlalchemy.orm import foreign

from .catalog import KINDS, Kind
from .models import User, db, utcnow

CASCADE = {"ondelete": "CASCADE"}

document_assets = db.Table(
    "document_assets",
    db.Column("document_id", db.ForeignKey("documents.id", **CASCADE), primary_key=True),
    db.Column("asset_id", db.ForeignKey("assets.id", **CASCADE), primary_key=True, index=True),
)

# inline: written as #tag in the text rather than given in the tags field, so
# taking it out of the text takes it off the document.
document_tags = db.Table(
    "document_tags",
    db.Column("document_id", db.ForeignKey("documents.id", **CASCADE), primary_key=True),
    db.Column("tag_id", db.ForeignKey("tags.id", **CASCADE), primary_key=True, index=True),
    db.Column("inline", db.Boolean, nullable=False, default=False),
)

asset_tags = db.Table(
    "asset_tags",
    db.Column("asset_id", db.ForeignKey("assets.id", **CASCADE), primary_key=True),
    db.Column("tag_id", db.ForeignKey("tags.id", **CASCADE), primary_key=True, index=True),
)


class Tag(db.Model):
    """Lower case, words joined with dashes. A slash nests it: network/vlan
    is also found under network."""

    __tablename__ = "tags"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    # Made in Settings before anything had it, so it stays when nothing does.
    kept = db.Column(db.Boolean, default=False, server_default=db.false(), nullable=False)


class Record:
    """What a document and an asset have in common."""

    id = db.Column(db.Integer, primary_key=True)
    pinned = db.Column(db.Boolean, default=False, nullable=False)
    # Counts saves, so a form opened before someone else's save is refused
    # rather than written over it.
    version = db.Column(db.Integer, default=1, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    deleted_at = db.Column(db.DateTime, index=True)
    # Where an imported record came from (hyprvolt:12), so importing again
    # adds only what is new.
    origin = db.Column(db.String(80), index=True)

    @classmethod
    def live(cls):
        return cls.query.filter(cls.deleted_at.is_(None))

    @property
    def ref(self) -> str:
        """How links and the search index name it: document:12."""
        return f"{self.type}:{self.id}"


class Asset(Record, db.Model):
    """One piece of hardware or software."""

    __tablename__ = "assets"
    type = "asset"

    kind = db.Column(db.String(40), nullable=False, index=True)
    name = db.Column(db.String(200), nullable=False)
    notes = db.Column(db.Text, default="", nullable=False)
    details = db.Column(db.JSON, default=dict, nullable=False)  # catalog field key: value
    interfaces = db.Column(db.JSON, default=list, nullable=False)  # [{name, ip, mac}]
    extras = db.Column(db.JSON, default=list, nullable=False)  # [{label, value}], the person's own fields
    host_id = db.Column(db.ForeignKey("assets.id", ondelete="SET NULL"), index=True)
    artwork_id = db.Column(db.ForeignKey("artwork.id", ondelete="SET NULL"))
    photo_id = db.Column(db.ForeignKey("uploads.id", ondelete="SET NULL"))
    updated_by_id = db.Column(db.ForeignKey("users.id", ondelete="SET NULL"))

    tags = db.relationship(Tag, secondary=asset_tags, order_by=Tag.name, backref="assets")
    credentials = db.relationship(
        "Credential", order_by="Credential.id", cascade="all, delete-orphan", backref="asset"
    )
    host = db.relationship("Asset", remote_side="Asset.id", backref="guests")
    artwork = db.relationship("Artwork")
    photo = db.relationship("Upload")

    @property
    def title(self) -> str:
        return self.name

    @property
    def body(self) -> str:
        return self.notes

    @property
    def spec(self) -> Kind:
        return KINDS[self.kind]

    @property
    def icon(self) -> str:
        """What icon() draws for it: the one chosen, or that of its kind."""
        return self.artwork.icon if self.artwork else self.spec.icon

    @property
    def address(self) -> str:
        """The first IP address, for a list row."""
        return next((row["ip"] for row in self.interfaces if row.get("ip")), "")

    @property
    def make(self) -> str:
        return " ".join(filter(None, (self.details.get("maker"), self.details.get("model"))))

    @property
    def live_host(self) -> "Asset | None":
        return self.host if self.host and self.host.deleted_at is None else None

    @property
    def live_guests(self) -> list["Asset"]:
        return sorted((a for a in self.guests if a.deleted_at is None), key=lambda a: a.name.lower())


class Document(Record, db.Model):
    """A page of Markdown, about any number of assets."""

    __tablename__ = "documents"
    type = "document"

    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, default="", nullable=False)
    updated_by_id = db.Column(db.ForeignKey("users.id", ondelete="SET NULL"))
    cover_id = db.Column(db.ForeignKey("uploads.id", ondelete="SET NULL"))

    # Written by tagging.py, which knows the inline ones from the given.
    tags = db.relationship(
        Tag, secondary=document_tags, order_by=Tag.name, backref="documents", viewonly=True
    )
    assets = db.relationship(Asset, secondary=document_assets, order_by=Asset.name, backref="documents")
    editor = db.relationship(User)
    cover = db.relationship("Upload")
    gallery = db.relationship(
        "DocumentPhoto", order_by="DocumentPhoto.position", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def live_assets(self) -> list[Asset]:
        return [a for a in self.assets if a.deleted_at is None]

    @property
    def photos(self) -> list["Upload"]:
        return [row.photo for row in self.gallery]


class DocumentPhoto(db.Model):
    """One photo of a document's gallery, and its place in it."""

    __tablename__ = "document_photos"

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.ForeignKey("documents.id", **CASCADE), nullable=False, index=True)
    upload_id = db.Column(db.ForeignKey("uploads.id", **CASCADE), nullable=False)
    position = db.Column(db.Integer, nullable=False)

    photo = db.relationship("Upload")


class Credential(db.Model):
    """A sign-in for an asset. Both parts are encrypted (vault.py) and are
    never in the search index."""

    __tablename__ = "credentials"

    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.ForeignKey("assets.id", **CASCADE), nullable=False, index=True)
    label = db.Column(db.String(80), default="", nullable=False)
    username = db.Column(db.Text, default="", nullable=False)
    password = db.Column(db.Text, default="", nullable=False)


class Link(db.Model):
    """A link written in a record's text. target is the title it names, in
    lower case, or the ref of a record linked by address (links.py). Kept by
    title, so a link to a document nobody has written yet starts working the
    day someone does."""

    __tablename__ = "links"

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.ForeignKey("documents.id", **CASCADE), index=True)
    asset_id = db.Column(db.ForeignKey("assets.id", **CASCADE), index=True)
    target = db.Column(db.String(200), nullable=False, index=True)

    document = db.relationship(Document, primaryjoin=foreign(document_id) == Document.id, viewonly=True)
    asset = db.relationship(Asset, primaryjoin=foreign(asset_id) == Asset.id, viewonly=True)

    @property
    def source(self) -> Document | Asset:
        return self.document or self.asset


class Upload(db.Model):
    """A file put in a document: an image, a manual, a config; or a photo. The
    bytes are in DATA_DIR/uploads under the token."""

    __tablename__ = "uploads"

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(32), unique=True, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    mime = db.Column(db.String(80), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class Artwork(db.Model):
    """An icon chosen for something: one of a library's, copied, or an upload
    (artwork.py)."""

    __tablename__ = "artwork"

    id = db.Column(db.Integer, primary_key=True)
    # "mdi:server#4488cc", "plex.svg", or "upload:" and something random.
    source = db.Column(db.String(300), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    mime = db.Column(db.String(40), nullable=False)
    data = db.Column(db.LargeBinary, nullable=False)
    uploaded = db.Column(db.Boolean, default=False, nullable=False)
    themed = db.Column(db.Boolean, default=False, nullable=False)  # drawn in the text's color
    tone = db.Column(db.String(8), default="", nullable=False)  # nearly all "pale" or "dark"
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    @property
    def icon(self) -> str:
        """Its address, which says how it is drawn (icons.py, suggest.js)."""
        return f"/artwork/{self.id}{'#i' if self.themed else ''}{f'?{self.tone}' if self.tone else ''}"


MODELS = {"document": Document, "asset": Asset}
