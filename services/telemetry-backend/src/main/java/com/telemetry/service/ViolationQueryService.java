package com.telemetry.service;

import com.telemetry.ApiDtos.ViolationDto;
import com.telemetry.repository.ViolationRepository;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ViolationQueryService {
    private final ViolationRepository violationRepository;

    public ViolationQueryService(ViolationRepository violationRepository) {
        this.violationRepository = violationRepository;
    }

    @Transactional(readOnly = true)
    public List<ViolationDto> getRecentViolations() {
        return violationRepository.findTop100ByOrderByDetectedAtDesc().stream()
                .map(violation -> new ViolationDto(
                        violation.getEventId(),
                        violation.getCameraId(),
                        violation.getZoneId(),
                        violation.getTrackId(),
                        violation.getViolationType(),
                        violation.getDetectedAt(),
                        violation.getDwellSeconds(),
                        violation.getPayload()))
                .toList();
    }
}
