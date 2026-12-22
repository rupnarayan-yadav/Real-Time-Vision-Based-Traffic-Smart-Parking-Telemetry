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
@Table(name = "violations")
public class ViolationEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "event_id", nullable = false, unique = true)
    private UUID eventId;

    @Column(name = "camera_id", nullable = false, length = 100)
    private String cameraId;

    @Column(name = "zone_id", nullable = false, length = 120)
    private String zoneId;

    @Column(name = "track_id", nullable = false, length = 120)
    private String trackId;

    @Column(name = "violation_type", nullable = false, length = 64)
    private String violationType;

    @Column(name = "detected_at", nullable = false)
    private Instant detectedAt;

    @Column(name = "dwell_seconds", nullable = false)
    private double dwellSeconds;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(nullable = false, columnDefinition = "jsonb")
    private JsonNode payload;

    public ViolationEntity() {
    }

    public UUID getEventId() {
        return eventId;
    }

    public String getCameraId() {
        return cameraId;
    }

    public String getZoneId() {
        return zoneId;
    }

    public String getTrackId() {
        return trackId;
    }

    public String getViolationType() {
        return violationType;
    }

    public Instant getDetectedAt() {
        return detectedAt;
    }

    public double getDwellSeconds() {
        return dwellSeconds;
    }

    public JsonNode getPayload() {
        return payload;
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

    public void setTrackId(String trackId) {
        this.trackId = trackId;
    }

    public void setViolationType(String violationType) {
        this.violationType = violationType;
    }

    public void setDetectedAt(Instant detectedAt) {
        this.detectedAt = detectedAt;
    }

    public void setDwellSeconds(double dwellSeconds) {
        this.dwellSeconds = dwellSeconds;
    }

    public void setPayload(JsonNode payload) {
        this.payload = payload;
    }
}
