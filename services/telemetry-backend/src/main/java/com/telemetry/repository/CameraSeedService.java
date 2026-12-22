package com.telemetry.repository;

import com.fasterxml.jackson.databind.JsonNode;
import com.telemetry.entity.CameraEntity;
import com.telemetry.entity.ZoneEntity;
import java.util.Iterator;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CameraSeedService {
    private final CameraRepository cameraRepository;
    private final ZoneRepository zoneRepository;

    public CameraSeedService(CameraRepository cameraRepository, ZoneRepository zoneRepository) {
        this.cameraRepository = cameraRepository;
        this.zoneRepository = zoneRepository;
    }

    @Transactional
    public void seed(JsonNode configuration) {
        JsonNode cameras = configuration.path("cameras");
        if (!cameras.isArray() || cameras.isEmpty()) {
            throw new IllegalArgumentException("Camera zone configuration must contain cameras");
        }

        for (JsonNode cameraConfig : cameras) {
            String cameraId = requiredText(cameraConfig, "camera_id");
            CameraEntity camera = cameraRepository.findById(cameraId).orElseGet(CameraEntity::new);
            camera.setCameraId(cameraId);
            camera.setName(requiredText(cameraConfig, "name"));
            camera.setSourceUri(requiredText(cameraConfig, "source"));
            camera.setEnabled(true);
            cameraRepository.saveAndFlush(camera);

            JsonNode zones = cameraConfig.path("zones");
            if (!zones.isArray()) {
                throw new IllegalArgumentException("Camera " + cameraId + " must define a zones array");
            }
            Iterator<JsonNode> zoneIterator = zones.elements();
            while (zoneIterator.hasNext()) {
                JsonNode zoneConfig = zoneIterator.next();
                String zoneId = requiredText(zoneConfig, "zone_id");
                JsonNode polygon = zoneConfig.get("polygon");
                if (polygon == null || !polygon.isArray() || polygon.size() < 3) {
                    throw new IllegalArgumentException("Zone " + zoneId + " has an invalid polygon");
                }
                ZoneEntity zone = zoneRepository.findById(zoneId).orElseGet(ZoneEntity::new);
                zone.setZoneId(zoneId);
                zone.setCamera(camera);
                zone.setName(requiredText(zoneConfig, "name"));
                zone.setZoneType(requiredText(zoneConfig, "zone_type"));
                zone.setPolygon(polygon);
                zoneRepository.save(zone);
            }
        }
    }

    private static String requiredText(JsonNode object, String field) {
        JsonNode value = object.get(field);
        if (value == null || !value.isTextual() || value.asText().isBlank()) {
            throw new IllegalArgumentException("Missing or invalid configuration field: " + field);
        }
        return value.asText();
    }
}
