package com.telemetry.api;

import com.telemetry.ApiDtos.CameraDto;
import com.telemetry.ApiDtos.LiveStateDto;
import com.telemetry.ApiDtos.ViolationDto;
import com.telemetry.service.CameraQueryService;
import com.telemetry.service.LiveStateService;
import com.telemetry.service.ViolationQueryService;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1")
public class TelemetryController {
    private final CameraQueryService cameraQueryService;
    private final LiveStateService liveStateService;
    private final ViolationQueryService violationQueryService;

    public TelemetryController(
            CameraQueryService cameraQueryService,
            LiveStateService liveStateService,
            ViolationQueryService violationQueryService) {
        this.cameraQueryService = cameraQueryService;
        this.liveStateService = liveStateService;
        this.violationQueryService = violationQueryService;
    }

    @GetMapping("/cameras")
    public List<CameraDto> cameras() {
        return cameraQueryService.getCameras();
    }

    @GetMapping("/state/live")
    public LiveStateDto liveState() {
        return liveStateService.getLiveState();
    }

    @GetMapping("/violations")
    public List<ViolationDto> violations() {
        return violationQueryService.getRecentViolations();
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "UP");
    }
}
