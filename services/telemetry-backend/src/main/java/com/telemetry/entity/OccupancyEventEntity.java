package com.telemetry.entity;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "occupancy_events")
public class OccupancyEventEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "event_id", nullable = false, unique = true)
    private UUID eventId;

    @Column(name = "camera_id", nullable = false, length = 100)
    private String cameraId;

    @Column(name = "zone_id", nullable = false, length = 120)
    private String zoneId;

    @Column(name = "event_type", nullable = false, length = 64)
    private String eventType;

    @Column(name = "occupancy_state", nullable = false, length = 16)
    private String occupancyState;

    @Column(name = "track_id", length = 120)
    private String trackId;

    @Column(name = "occurred_at", nullable = false)
    private Instant occurredAt;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(nullable = false, columnDefinition = "jsonb")
    private JsonNode payload;

    public OccupancyEventEntity() {
    }

    public void setEventId(UUID eventId) {
        this.eventId = eventId;
    }

    public void setCameraId(String cameraId) {
        this.cameraId = cameraId;
    }

    public void setZoneId(String zoneId) {
        this.zoneId = zoneId;
    }

    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    public void setOccupancyState(String occupancyState) {
        this.occupancyState = occupancyState;
    }

    public void setTrackId(String trackId) {
        this.trackId = trackId;
    }

    public void setOccurredAt(Instant occurredAt) {
        this.occurredAt = occurredAt;
    }

    public void setPayload(JsonNode payload) {
        this.payload = payload;
    }
}
