-- Relational model for matter intake. Table and column names follow Dataverse conventions (publisher prefix hr_),
-- so the same design can be created as Dataverse tables (see docs/power_platform_build_guide.md).
CREATE TABLE hr_client (
  hr_clientid      TEXT PRIMARY KEY,
  hr_name          TEXT NOT NULL,
  hr_sector        TEXT,
  hr_relationship_partner TEXT NOT NULL
);
CREATE TABLE hr_party (                      -- every organisation or person that appears on a matter
  hr_partyid       TEXT PRIMARY KEY,
  hr_name          TEXT NOT NULL,
  hr_normalised    TEXT NOT NULL,            -- for conflict search: lower-case, no punctuation or company suffix
  hr_country       TEXT
);
CREATE TABLE hr_matter (
  hr_matterid      TEXT PRIMARY KEY,
  hr_matternumber  TEXT UNIQUE NOT NULL,
  hr_clientid      TEXT NOT NULL REFERENCES hr_client(hr_clientid),
  hr_mattertype    TEXT NOT NULL CHECK (hr_mattertype IN ('NDA','Commercial contract','M&A','Employment','Data protection','Disputes')),
  hr_status        TEXT NOT NULL CHECK (hr_status IN ('Submitted','Conflict check','Awaiting approval','Approved','Rejected','Open','Closed')),
  hr_estimated_value_eur REAL,
  hr_risk          TEXT CHECK (hr_risk IN ('Low','Medium','High')),
  hr_requested_by  TEXT NOT NULL,
  hr_submitted_on  TEXT NOT NULL,
  hr_decided_on    TEXT
);
CREATE TABLE hr_matterparty (                -- many-to-many: parties on a matter and their role
  hr_matterid      TEXT NOT NULL REFERENCES hr_matter(hr_matterid),
  hr_partyid       TEXT NOT NULL REFERENCES hr_party(hr_partyid),
  hr_role          TEXT NOT NULL CHECK (hr_role IN ('Client','Counterparty','Adverse party','Related party')),
  PRIMARY KEY (hr_matterid, hr_partyid, hr_role)
);
CREATE TABLE hr_approval (
  hr_approvalid    TEXT PRIMARY KEY,
  hr_matterid      TEXT NOT NULL REFERENCES hr_matter(hr_matterid),
  hr_approver_role TEXT NOT NULL,
  hr_reason        TEXT NOT NULL,
  hr_outcome       TEXT CHECK (hr_outcome IN ('Pending','Approved','Rejected')),
  hr_requested_on  TEXT NOT NULL,
  hr_responded_on  TEXT
);
CREATE TABLE hr_generateddocument (
  hr_documentid    TEXT PRIMARY KEY,
  hr_matterid      TEXT NOT NULL REFERENCES hr_matter(hr_matterid),
  hr_template      TEXT NOT NULL,
  hr_template_version TEXT NOT NULL,
  hr_answers_hash  TEXT NOT NULL,
  hr_created_on    TEXT NOT NULL
);
CREATE INDEX ix_party_norm ON hr_party(hr_normalised);
CREATE INDEX ix_matter_client ON hr_matter(hr_clientid);
