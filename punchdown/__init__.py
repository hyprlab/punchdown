"""Application factory.

create_app() assembles the app from modules that each do one thing: the
SQLite connection (database), the session CSRF token and headers (security),
the first-run gate (setup), error pages (errors), what templates see
(templating), migrations, and the background worker. Blueprints hold the
routes; those for programs are in api/.
"""

import logging

from flask import Flask

from . import (
    account,
    admin,
    artwork,
    assets,
    auth,
    backups,
    cli,
    documents,
    encryption,
    errors,
    files,
    find,
    guide,
    health,
    imports,
    index,
    labels,
    main,
    migrations,
    records,
    security,
    setup,
    site,
    tags,
    templating,
    turnstile,
    updates,
    worker,
)
from .api import mcp, rest, tokens
from .config import Config
from .models import db
from .tiles import loop as tiles_loop
from .tiles import routes as tiles_routes
from .tiles import settings as tiles_settings

#: The single source of truth for the version. tools/bump-version.sh edits this
#: line; the About section, /healthz, the release scripts and the Docker tags all
#: read it from here.
__version__ = "1.0.4"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

BLUEPRINTS = (
    auth.bp,
    main.bp,
    documents.bp,
    assets.bp,
    tags.bp,
    find.bp,
    records.bp,
    files.bp,
    artwork.bp,
    labels.bp,
    imports.bp,
    tiles_routes.bp,
    tiles_settings.bp,
    setup.bp,
    guide.bp,
    account.bp,
    admin.bp,
    encryption.bp,
    backups.bp,
    tokens.bp,
    rest.bp,
    mcp.bp,
    turnstile.bp,
    updates.bp,
    health.bp,
    site.bp,
)


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    if app.config["TRUST_PROXY"] > 0:
        from werkzeug.middleware.proxy_fix import ProxyFix

        hops = app.config["TRUST_PROXY"]
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops, x_host=hops)

    db.init_app(app)
    auth.init_app(app)
    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)
    cli.register(app)

    # In this order: a fresh install goes to the wizard before CSRF is checked.
    setup.init_app(app)
    security.init_app(app)
    errors.init_app(app)
    templating.init_app(app, __version__)

    with app.app_context():
        db.create_all()
        migrations.migrate(app)
        index.ensure()

    worker.start(app)
    tiles_loop.start(app)
    return app
