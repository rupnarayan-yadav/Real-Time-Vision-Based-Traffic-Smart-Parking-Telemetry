package com.telemetry.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.telemetry.ApiDtos.CongestionDto;
import com.telemetry.ApiDtos.LiveCameraDto;
import com.telemetry.ApiDtos.LiveSlotDto;
import com.telemetry.ApiDtos.LiveStateDto;
import com.telemetry.TelemetryProperties;
import com.telemetry.entity.CameraEntity;
import com.telemetry.entity.ZoneEntity;
import com.telemetry.repository.CameraRepository;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LiveStateService {
    private final StringRedisTemplate redisTemplate;
    private final CameraRepository cameraRepository;
    private final ObjectMapper objectMapper;
    private final TelemetryProperties properties;

    public LiveStateService(
            StringRedisTemplate redisTemplate,
            CameraRepository cameraRepository,
            ObjectMapper objectMapper,
            TelemetryProperties properties) {
        this.redisTemplate = redisTemplate;
        this.cameraRepository = cameraRepository;
        this.objectMapper = objectMapper;
        this.properties = properties;
    }

    public void recordSlot(String cameraId, String zoneId, JsonNode event) {
        putJson(slotsKey(cameraId), zoneId, event);
    }

    public void recordCongestion(String cameraId, JsonNode event) {
        putJson(metricsKey(cameraId), "latest", event);
    }

    public void recordViolation(String cameraId, String zoneId, JsonNode event) {
        putJson(violationsKey(cameraId), zoneId, event);
    }

    public void recordVehicle(String cameraId, String trackId) {
        String key = vehiclesKey(cameraId);
        long now = Instant.now().toEpochMilli();
        redisTemplate.opsForZSet().add(key, trackId, now);
        redisTemplate.opsForZSet().removeRangeByScore(key, 0, now - Duration.ofSeconds(60).toMillis());
        redisTemplate.expire(key, Duration.ofSeconds(properties.redisStateTtlSeconds()));
    }

    @Transactional(readOnly = true)
    public LiveStateDto getLiveState() {
        List<LiveCameraDto> cameras = cameraRepository.findAllByOrderByCameraIdAsc().stream()
                .map(this::toLiveCamera)
                .toList();
        return new LiveStateDto(cameras, Instant.now());
    }

    private LiveCameraDto toLiveCamera(CameraEntity camera) {
        String cameraId = camera.getCameraId();
        Map<Object, Object> cachedSlots = redisTemplate.opsForHash().entries(slotsKey(cameraId));
        Map<Object, Object> activeViolations =
                redisTemplate.opsForHash().entries(violationsKey(cameraId));
        Map<Object, Object> cachedMetrics = redisTemplate.opsForHash().entries(metricsKey(cameraId));
        int activeVehicles = getActiveVehicleCount(vehiclesKey(cameraId));

        List<LiveSlotDto> slots = new ArrayList<>();
        for (ZoneEntity zone : camera.getZones()) {
            if (!zone.getZoneType().equals("PARKING_SLOT")
                    && !zone.getZoneType().equals("NO_PARKING")) {
                continue;
            }
            JsonNode cached = parseJson(cachedSlots.get(zone.getZoneId()));
            boolean noParking = zone.getZoneType().equals("NO_PARKING");
            boolean violationActive = noParking && activeViolations.containsKey(zone.getZoneId());
            String state = noParking ? "NO_PARKING" : cached.path("state").asText("UNKNOWN");
            slots.add(new LiveSlotDto(
                    zone.getZoneId(),
                    zone.getName(),
                    zone.getZoneType(),
                    state,
                    !noParking && cached.path("occupied").asBoolean(state.equals("OCCUPIED")),
                    violationActive,
                    cached.path("timestamp").asText(null)));
        }
        slots.sort((first, second) -> first.zoneId().compareTo(second.zoneId()));

        JsonNode metrics = parseJson(cachedMetrics.get("latest"));
        CongestionDto congestion = new CongestionDto(
                metrics.path("vehicle_count").asInt(),
                metrics.path("vehicles_per_minute").asInt(),
                metrics.path("congestion_level").asText("LOW"),
                metrics.path("timestamp").asText(null));
        return new LiveCameraDto(
                cameraId,
                camera.getName(),
                activeVehicles,
                slots,
                congestion);
    }

    private int getActiveVehicleCount(String key) {
        long cutoff = Instant.now().minusSeconds(60).toEpochMilli();
        redisTemplate.opsForZSet().removeRangeByScore(key, 0, cutoff);
        Long count = redisTemplate.opsForZSet().zCard(key);
        if (count == null) {
            throw new IllegalStateException("Redis could not read active vehicle count");
        }
        return Math.toIntExact(count);
    }

    private void putJson(String key, String field, JsonNode event) {
        try {
            redisTemplate.opsForHash().put(key, field, objectMapper.writeValueAsString(event));
            redisTemplate.expire(key, Duration.ofSeconds(properties.redisStateTtlSeconds()));
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Could not serialize live telemetry event", exception);
        }
    }

    private JsonNode parseJson(Object value) {
        if (!(value instanceof String json)) {
            return objectMapper.createObjectNode();
        }
        try {
            return objectMapper.readTree(json);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Redis contains invalid telemetry JSON", exception);
        }
    }

    private static String slotsKey(String cameraId) {
        return "telemetry:camera:" + cameraId + ":slots";
    }

    private static String metricsKey(String cameraId) {
        return "telemetry:camera:" + cameraId + ":metrics";
    }

    private static String violationsKey(String cameraId) {
        return "telemetry:camera:" + cameraId + ":violations";
    }

    private static String vehiclesKey(String cameraId) {
        return "telemetry:camera:" + cameraId + ":vehicle-tracks";
    }
}
