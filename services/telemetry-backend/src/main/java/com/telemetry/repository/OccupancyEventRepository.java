package com.telemetry.repository;

import com.telemetry.entity.OccupancyEventEntity;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OccupancyEventRepository extends JpaRepository<OccupancyEventEntity, UUID> {
    boolean existsByEventId(UUID eventId);
}
