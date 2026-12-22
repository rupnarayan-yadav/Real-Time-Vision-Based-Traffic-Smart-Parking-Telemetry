package com.telemetry.repository;

import com.telemetry.entity.ViolationEntity;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ViolationRepository extends JpaRepository<ViolationEntity, UUID> {
    boolean existsByEventId(UUID eventId);

    List<ViolationEntity> findTop100ByOrderByDetectedAtDesc();
}
