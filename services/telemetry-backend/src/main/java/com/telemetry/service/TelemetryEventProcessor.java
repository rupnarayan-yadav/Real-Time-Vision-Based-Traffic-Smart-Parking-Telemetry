package com.telemetry.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.telemetry.TelemetryProperties;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.stereotype.Service;

@Service
public class TelemetryEventProcessor {
    private static final Logger LOGGER = LoggerFactory.getLogger(TelemetryEventProcessor.class);
    private static final String SLOT_EVENT = "SLOT_STATE_CHANGED";
    private static final String CONGESTION_EVENT = "CONGESTION_METRIC";
    private static final String VIOLATION_EVENT = "VIOLATION_DETECTED";
    private static final String VEHICLE_EVENT = "VEHICLE_DETECTED";

    private final ObjectMapper objectMapper;
    private final StringRedisTemplate redisTemplate;
    private final TelemetryPersistenceService persistenceService;
    private final LiveStateService liveStateService;
    private final SimpMessagingTemplate messagingTemplate;
    private final TelemetryProperties properties;

    public TelemetryEventProcessor(
            ObjectMapper objectMapper,
            StringRedisTemplate redisTemplate,
            TelemetryPersistenceService persistenceService,
            LiveStateService liveStateService,
            SimpMessagingTemplate messagingTemplate,
            TelemetryProperties properties) {
        this.objectMapper = objectMapper;
        this.redisTemplate = redisTemplate;
        this.persistenceService = persistenceService;
        this.liveStateService = liveStateService;
        this.messagingTemplate = messagingTemplate;
        this.properties = properties;
    }

    public void process(String topic, String message) {
        JsonNode event = readEvent(message);
        UUID eventId = UUID.fromString(requiredText(event, "event_id"));
        String cameraId = requiredText(event, "camera_id");
        String eventType = requiredText(event, "event_type");
        Instant occurredAt = Instant.parse(requiredText(event, "timestamp"));
        String deduplicationKey = "telemetry:dedupe:" + eventId;

        Boolean alreadyProcessed = redisTemplate.hasKey(deduplicationKey);
        if (alreadyProcessed == null) {
            throw new IllegalStateException("Redis could not determine event deduplication state");
        }
        if (alreadyProcessed) {
            return;
        }

        switch (eventType) {
            case SLOT_EVENT -> {
                String zoneId = requiredText(event, "zone_id");
                String state = requiredText(event, "state");
                if (!state.equals("OCCUPIED") && !state.equals("VACANT")) {
                    throw new IllegalArgumentException("Unsupported parking slot state: " + state);
                }
                persistenceService.persistSlotEvent(
                        eventId,
                        cameraId,
                        zoneId,
                        state,
                        optionalText(event, "track_id"),
                        occurredAt,
                        event);
                liveStateService.recordSlot(cameraId, zoneId, event);
            }
            case CONGESTION_EVENT -> liveStateService.recordCongestion(cameraId, event);
            case VIOLATION_EVENT -> {
                String zoneId = requiredText(event, "zone_id");
                String trackId = requiredText(event, "track_id");
                String violationType = requiredText(event, "violation_type");
                double dwellSeconds = event.path("dwell_seconds").asDouble(Double.NaN);
                if (!Double.isFinite(dwellSeconds) || dwellSeconds < 0) {
                    throw new IllegalArgumentException("Violation dwell_seconds must be non-negative");
                }
                persistenceService.persistViolation(
                        eventId,
                        cameraId,
                        zoneId,
                        trackId,
                        violationType,
                        occurredAt,
                        dwellSeconds,
                        event);
                liveStateService.recordViolation(cameraId, zoneId, event);
            }
            case VEHICLE_EVENT ->
                    liveStateService.recordVehicle(cameraId, requiredText(event, "track_id"));
            default -> LOGGER.warn("Ignoring unsupported event type {} on {}", eventType, topic);
        }

        redisTemplate.opsForValue().set(
                deduplicationKey,
                "1",
                Duration.ofHours(properties.deduplicationTtlHours()));
        messagingTemplate.convertAndSend("/topic/live-updates", event);
    }

    private JsonNode readEvent(String message) {
        try {
            JsonNode event = objectMapper.readTree(message);
            if (event == null || !event.isObject()) {
                throw new IllegalArgumentException("Kafka message must be a JSON object");
            }
            return event;
        } catch (JsonProcessingException exception) {
            throw new IllegalArgumentException("Kafka message is not valid JSON", exception);
        }
    }

    private static String requiredText(JsonNode event, String field) {
        String value = optionalText(event, field);
        if (value == null) {
            throw new IllegalArgumentException("Kafka event is missing required field: " + field);
        }
        return value;
    }

    private static String optionalText(JsonNode event, String field) {
        JsonNode value = event.get(field);
        if (value == null || !value.isTextual() || value.asText().isBlank()) {
            return null;
        }
        return value.asText();
    }
}
