CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS cameras (
    camera_id       VARCHAR(100) PRIMARY KEY,
    name            VARCHAR(200) NOT NULL,
    source_uri      TEXT NOT NULL,
    enabled         BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS zones (
    zone_id         VARCHAR(120) PRIMARY KEY,
    camera_id       VARCHAR(100) NOT NULL REFERENCES cameras(camera_id) ON DELETE CASCADE,
    name            VARCHAR(200) NOT NULL,
    zone_type       VARCHAR(32) NOT NULL CHECK (zone_type IN ('PARKING_SLOT', 'NO_PARKING', 'TRAFFIC')),
    polygon         JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT zones_polygon_is_array CHECK (jsonb_typeof(polygon) = 'array')
);

CREATE INDEX IF NOT EXISTS idx_zones_camera_id ON zones(camera_id);

CREATE TABLE IF NOT EXISTS occupancy_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id        UUID NOT NULL UNIQUE,
    camera_id       VARCHAR(100) NOT NULL REFERENCES cameras(camera_id),
    zone_id         VARCHAR(120) NOT NULL REFERENCES zones(zone_id),
    event_type      VARCHAR(64) NOT NULL,
    occupancy_state VARCHAR(16) NOT NULL CHECK (occupancy_state IN ('OCCUPIED', 'VACANT')),
    track_id        VARCHAR(120),
    occurred_at     TIMESTAMPTZ NOT NULL,
    payload         JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_occupancy_events_camera_time
    ON occupancy_events(camera_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS idx_occupancy_events_zone_time
    ON occupancy_events(zone_id, occurred_at DESC);

CREATE TABLE IF NOT EXISTS violations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id        UUID NOT NULL UNIQUE,
    camera_id       VARCHAR(100) NOT NULL REFERENCES cameras(camera_id),
    zone_id         VARCHAR(120) NOT NULL REFERENCES zones(zone_id),
    track_id        VARCHAR(120) NOT NULL,
    violation_type  VARCHAR(64) NOT NULL,
    detected_at     TIMESTAMPTZ NOT NULL,
    dwell_seconds   DOUBLE PRECISION NOT NULL CHECK (dwell_seconds >= 0),
    payload         JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_violations_detected_at
    ON violations(detected_at DESC);
CREATE INDEX IF NOT EXISTS idx_violations_camera_detected_at
    ON violations(camera_id, detected_at DESC);
