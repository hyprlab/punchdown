-- index ix_api_tokens_user_id
CREATE INDEX ix_api_tokens_user_id ON api_tokens (user_id);

-- index ix_asset_tags_tag_id
CREATE INDEX ix_asset_tags_tag_id ON asset_tags (tag_id);

-- index ix_assets_deleted_at
CREATE INDEX ix_assets_deleted_at ON assets (deleted_at);

-- index ix_assets_host_id
CREATE INDEX ix_assets_host_id ON assets (host_id);

-- index ix_assets_kind
CREATE INDEX ix_assets_kind ON assets (kind);

-- index ix_assets_origin
CREATE INDEX ix_assets_origin ON assets (origin);

-- index ix_assets_updated_at
CREATE INDEX ix_assets_updated_at ON assets (updated_at);

-- index ix_credentials_asset_id
CREATE INDEX ix_credentials_asset_id ON credentials (asset_id);

-- index ix_document_assets_asset_id
CREATE INDEX ix_document_assets_asset_id ON document_assets (asset_id);

-- index ix_document_photos_document_id
CREATE INDEX ix_document_photos_document_id ON document_photos (document_id);

-- index ix_document_tags_tag_id
CREATE INDEX ix_document_tags_tag_id ON document_tags (tag_id);

-- index ix_documents_deleted_at
CREATE INDEX ix_documents_deleted_at ON documents (deleted_at);

-- index ix_documents_origin
CREATE INDEX ix_documents_origin ON documents (origin);

-- index ix_documents_updated_at
CREATE INDEX ix_documents_updated_at ON documents (updated_at);

-- index ix_links_asset_id
CREATE INDEX ix_links_asset_id ON links (asset_id);

-- index ix_links_document_id
CREATE INDEX ix_links_document_id ON links (document_id);

-- index ix_links_target
CREATE INDEX ix_links_target ON links (target);

-- index ix_reveals_at
CREATE INDEX ix_reveals_at ON reveals (at);

-- index ix_tiles_items_asset_id
CREATE INDEX ix_tiles_items_asset_id ON tiles_items (asset_id);

-- index ix_tiles_items_service_id
CREATE INDEX ix_tiles_items_service_id ON tiles_items (service_id);

-- index ix_tiles_items_status
CREATE INDEX ix_tiles_items_status ON tiles_items (status);

-- index ix_users_username
CREATE UNIQUE INDEX ix_users_username ON users (username);

-- table api_tokens
CREATE TABLE api_tokens (
	id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	name VARCHAR(80) NOT NULL,
	token_hash VARCHAR(64) NOT NULL,
	start VARCHAR(8) NOT NULL,
	read_only BOOLEAN NOT NULL,
	created_at DATETIME NOT NULL,
	last_used_at DATETIME,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
	UNIQUE (token_hash)
);

-- table artwork
CREATE TABLE artwork (
	id INTEGER NOT NULL,
	source VARCHAR(300) NOT NULL,
	name VARCHAR(120) NOT NULL,
	mime VARCHAR(40) NOT NULL,
	data BLOB NOT NULL,
	uploaded BOOLEAN NOT NULL,
	themed BOOLEAN NOT NULL,
	tone VARCHAR(8) NOT NULL,
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (source)
);

-- table asset_tags
CREATE TABLE asset_tags (
	asset_id INTEGER NOT NULL,
	tag_id INTEGER NOT NULL,
	PRIMARY KEY (asset_id, tag_id),
	FOREIGN KEY(asset_id) REFERENCES assets (id) ON DELETE CASCADE,
	FOREIGN KEY(tag_id) REFERENCES tags (id) ON DELETE CASCADE
);

-- table assets
CREATE TABLE assets (
	kind VARCHAR(40) NOT NULL,
	name VARCHAR(200) NOT NULL,
	notes TEXT NOT NULL,
	details JSON NOT NULL,
	interfaces JSON NOT NULL,
	extras JSON NOT NULL,
	host_id INTEGER,
	artwork_id INTEGER,
	photo_id INTEGER,
	updated_by_id INTEGER,
	id INTEGER NOT NULL,
	pinned BOOLEAN NOT NULL,
	version INTEGER NOT NULL,
	created_at DATETIME NOT NULL,
	updated_at DATETIME NOT NULL,
	deleted_at DATETIME,
	origin VARCHAR(80),
	PRIMARY KEY (id),
	FOREIGN KEY(host_id) REFERENCES assets (id) ON DELETE SET NULL,
	FOREIGN KEY(artwork_id) REFERENCES artwork (id) ON DELETE SET NULL,
	FOREIGN KEY(photo_id) REFERENCES uploads (id) ON DELETE SET NULL,
	FOREIGN KEY(updated_by_id) REFERENCES users (id) ON DELETE SET NULL
);

-- table credentials
CREATE TABLE credentials (
	id INTEGER NOT NULL,
	asset_id INTEGER NOT NULL,
	label VARCHAR(80) NOT NULL,
	username TEXT NOT NULL,
	password TEXT NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(asset_id) REFERENCES assets (id) ON DELETE CASCADE
);

-- table document_assets
CREATE TABLE document_assets (
	document_id INTEGER NOT NULL,
	asset_id INTEGER NOT NULL,
	PRIMARY KEY (document_id, asset_id),
	FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE,
	FOREIGN KEY(asset_id) REFERENCES assets (id) ON DELETE CASCADE
);

-- table document_photos
CREATE TABLE document_photos (
	id INTEGER NOT NULL,
	document_id INTEGER NOT NULL,
	upload_id INTEGER NOT NULL,
	position INTEGER NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE,
	FOREIGN KEY(upload_id) REFERENCES uploads (id) ON DELETE CASCADE
);

-- table document_tags
CREATE TABLE document_tags (
	document_id INTEGER NOT NULL,
	tag_id INTEGER NOT NULL,
	inline BOOLEAN NOT NULL,
	PRIMARY KEY (document_id, tag_id),
	FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE,
	FOREIGN KEY(tag_id) REFERENCES tags (id) ON DELETE CASCADE
);

-- table documents
CREATE TABLE documents (
	title VARCHAR(200) NOT NULL,
	body TEXT NOT NULL,
	updated_by_id INTEGER,
	cover_id INTEGER,
	id INTEGER NOT NULL,
	pinned BOOLEAN NOT NULL,
	version INTEGER NOT NULL,
	created_at DATETIME NOT NULL,
	updated_at DATETIME NOT NULL,
	deleted_at DATETIME,
	origin VARCHAR(80),
	PRIMARY KEY (id),
	FOREIGN KEY(updated_by_id) REFERENCES users (id) ON DELETE SET NULL,
	FOREIGN KEY(cover_id) REFERENCES uploads (id) ON DELETE SET NULL
);

-- table label_logo
CREATE TABLE label_logo (
	id INTEGER NOT NULL,
	mime VARCHAR(40) NOT NULL,
	data BLOB NOT NULL,
	updated_at DATETIME NOT NULL,
	PRIMARY KEY (id)
);

-- table links
CREATE TABLE links (
	id INTEGER NOT NULL,
	document_id INTEGER,
	asset_id INTEGER,
	target VARCHAR(200) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(document_id) REFERENCES documents (id) ON DELETE CASCADE,
	FOREIGN KEY(asset_id) REFERENCES assets (id) ON DELETE CASCADE
);

-- table reveals
CREATE TABLE reveals (
	id INTEGER NOT NULL,
	at DATETIME NOT NULL,
	who VARCHAR(120) NOT NULL,
	asset_id INTEGER,
	asset_name VARCHAR(200) NOT NULL,
	label VARCHAR(80) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(asset_id) REFERENCES assets (id) ON DELETE SET NULL
);

-- table search_index
CREATE VIRTUAL TABLE search_index USING fts5(
    ref UNINDEXED, title, tags, extra, body,
    tokenize = 'porter unicode61 remove_diacritics 2', prefix = '2 3'
);

-- table search_index_config
CREATE TABLE 'search_index_config'(k PRIMARY KEY, v) WITHOUT ROWID;

-- table search_index_content
CREATE TABLE 'search_index_content'(id INTEGER PRIMARY KEY, c0, c1, c2, c3, c4);

-- table search_index_data
CREATE TABLE 'search_index_data'(id INTEGER PRIMARY KEY, block BLOB);

-- table search_index_docsize
CREATE TABLE 'search_index_docsize'(id INTEGER PRIMARY KEY, sz BLOB);

-- table search_index_idx
CREATE TABLE 'search_index_idx'(segid, term, pgno, PRIMARY KEY(segid, term)) WITHOUT ROWID;

-- table settings
CREATE TABLE settings (
	"key" VARCHAR(50) NOT NULL,
	value VARCHAR(500) NOT NULL,
	PRIMARY KEY ("key")
);

-- table tags
CREATE TABLE tags (
	id INTEGER NOT NULL,
	name VARCHAR(80) NOT NULL,
	kept BOOLEAN DEFAULT 0 NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (name)
);

-- table tiles_items
CREATE TABLE tiles_items (
	id INTEGER NOT NULL,
	service_id VARCHAR(64) NOT NULL,
	asset_id INTEGER,
	name VARCHAR(200) NOT NULL,
	kind VARCHAR(10) NOT NULL,
	side VARCHAR(5) NOT NULL,
	field VARCHAR(20) NOT NULL,
	theirs TEXT NOT NULL,
	ours TEXT NOT NULL,
	status VARCHAR(10) NOT NULL,
	at DATETIME NOT NULL,
	done_at DATETIME,
	who VARCHAR(120) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(asset_id) REFERENCES assets (id) ON DELETE SET NULL
);

-- table tiles_links
CREATE TABLE tiles_links (
	id INTEGER NOT NULL,
	service_id VARCHAR(64) NOT NULL,
	asset_id INTEGER,
	name VARCHAR(200) NOT NULL,
	base JSON NOT NULL,
	spot JSON NOT NULL,
	way VARCHAR(10) DEFAULT '' NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (service_id),
	UNIQUE (asset_id),
	FOREIGN KEY(asset_id) REFERENCES assets (id) ON DELETE SET NULL
);

-- table uploads
CREATE TABLE uploads (
	id INTEGER NOT NULL,
	token VARCHAR(32) NOT NULL,
	name VARCHAR(200) NOT NULL,
	mime VARCHAR(80) NOT NULL,
	size INTEGER NOT NULL,
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (token)
);

-- table users
CREATE TABLE users (
	id INTEGER NOT NULL,
	username VARCHAR(80) NOT NULL,
	name VARCHAR(120),
	password_hash VARCHAR(256) NOT NULL,
	is_admin BOOLEAN NOT NULL,
	can_edit BOOLEAN NOT NULL,
	theme VARCHAR(10) NOT NULL,
	view_mode VARCHAR(10) NOT NULL,
	infinite_scroll BOOLEAN NOT NULL,
	photo_id INTEGER,
	created_at DATETIME NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(photo_id) REFERENCES uploads (id) ON DELETE SET NULL
);
