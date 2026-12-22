package com.telemetry;

import com.fasterxml.jackson.databind.JsonNode;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public final class ApiDtos {
    private ApiDtos() {
    }

    public record ZoneDto(String zoneId, String name, String zoneType, JsonNode polygon) {
    }

    public record CameraDto(
            String cameraId,
            String name,
            String sourceUri,
            boolean enabled,
            List<ZoneDto> zones) {
    }

    public record LiveSlotDto(
            String zoneId,
            String name,
            String zoneType,
            String state,
            boolean occupied,
            boolean violationActive,
            String timestamp) {
    }

    public record CongestionDto(
            int vehicleCount,
            int vehiclesPerMinute,
            String congestionLevel,
            String timestamp) {
    }

    public record LiveCameraDto(
            String cameraId,
            String cameraName,
            int activeVehicles,
            List<LiveSlotDto> slots,
            CongestionDto congestion) {
    }

    public record LiveStateDto(List<LiveCameraDto> cameras, Instant updatedAt) {
    }

    public record ViolationDto(
            UUID eventId,
            String cameraId,
            String zoneId,
            String trackId,
            String violationType,
            Instant detectedAt,
            double dwellSeconds,
            JsonNode payload) {
    }
}
