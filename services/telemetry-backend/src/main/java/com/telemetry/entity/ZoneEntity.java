package com.telemetry.entity;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.time.Instant;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "zones")
public class ZoneEntity {
    @Id
    @Column(name = "zone_id", length = 120)
    private String zoneId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "camera_id", nullable = false)
    private CameraEntity camera;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(name = "zone_type", nullable = false, length = 32)
    private String zoneType;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(nullable = false, columnDefinition = "jsonb")
    private JsonNode polygon;

    @Column(name = "created_at", insertable = false, updatable = false)
    private Instant createdAt;

    public ZoneEntity() {
    }

    public String getZoneId() {
        return zoneId;
    }

    public void setZoneId(String zoneId) {
        this.zoneId = zoneId;
    }

    public CameraEntity getCamera() {
        return camera;
    }

    public void setCamera(CameraEntity camera) {
        this.camera = camera;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getZoneType() {
        return zoneType;
    }

    public void setZoneType(String zoneType) {
        this.zoneType = zoneType;
    }

    public JsonNode getPolygon() {
        return polygon;
    }

    public void setPolygon(JsonNode polygon) {
        this.polygon = polygon;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
