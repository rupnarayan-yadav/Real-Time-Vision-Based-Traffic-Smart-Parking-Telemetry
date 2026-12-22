package com.telemetry.service;

import com.telemetry.ApiDtos.CameraDto;
import com.telemetry.ApiDtos.ZoneDto;
import com.telemetry.repository.CameraRepository;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CameraQueryService {
    private final CameraRepository cameraRepository;

    public CameraQueryService(CameraRepository cameraRepository) {
        this.cameraRepository = cameraRepository;
    }

    @Transactional(readOnly = true)
    public List<CameraDto> getCameras() {
        return cameraRepository.findAllByOrderByCameraIdAsc().stream()
                .map(camera -> new CameraDto(
                        camera.getCameraId(),
                        camera.getName(),
                        camera.getSourceUri(),
                        camera.isEnabled(),
                        camera.getZones().stream()
                                .sorted((first, second) -> first.getZoneId().compareTo(second.getZoneId()))
                                .map(zone -> new ZoneDto(
                                        zone.getZoneId(),
                                        zone.getName(),
                                        zone.getZoneType(),
                                        zone.getPolygon()))
                                .toList()))
                .toList();
    }
}
