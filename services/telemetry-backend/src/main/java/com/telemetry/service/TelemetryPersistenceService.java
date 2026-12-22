package com.telemetry.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.telemetry.entity.OccupancyEventEntity;
import com.telemetry.entity.ViolationEntity;
import com.telemetry.repository.OccupancyEventRepository;
import com.telemetry.repository.ViolationRepository;
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TelemetryPersistenceService {
    private final OccupancyEventRepository occupancyEventRepository;
    private final ViolationRepository violationRepository;

    public TelemetryPersistenceService(
            OccupancyEventRepository occupancyEventRepository,
            ViolationRepository violationRepository) {
        this.occupancyEventRepository = occupancyEventRepository;
        this.violationRepository = violationRepository;
    }

    @Transactional
    public void persistSlotEvent(
            UUID eventId,
            String cameraId,
            String zoneId,
            String state,
            String trackId,
            Instant occurredAt,
            JsonNode payload) {
        if (occupancyEventRepository.existsByEventId(eventId)) {
            return;
        }
        OccupancyEventEntity entity = new OccupancyEventEntity();
        entity.setEventId(eventId);
        entity.setCameraId(cameraId);
        entity.setZoneId(zoneId);
        entity.setEventType("SLOT_STATE_CHANGED");
        entity.setOccupancyState(state);
        entity.setTrackId(trackId);
        entity.setOccurredAt(occurredAt);
        entity.setPayload(payload);
        occupancyEventRepository.save(entity);
    }

    @Transactional
    public void persistViolation(
            UUID eventId,
            String cameraId,
            String zoneId,
            String trackId,
            String violationType,
            Instant detectedAt,
            double dwellSeconds,
            JsonNode payload) {
        if (violationRepository.existsByEventId(eventId)) {
            return;
        }
        ViolationEntity entity = new ViolationEntity();
        entity.setEventId(eventId);
        entity.setCameraId(cameraId);
        entity.setZoneId(zoneId);
        entity.setTrackId(trackId);
        entity.setViolationType(violationType);
        entity.setDetectedAt(detectedAt);
        entity.setDwellSeconds(dwellSeconds);
        entity.setPayload(payload);
        violationRepository.save(entity);
    }
}
