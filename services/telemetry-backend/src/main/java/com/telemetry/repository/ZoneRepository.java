package com.telemetry.repository;

import com.telemetry.entity.ZoneEntity;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ZoneRepository extends JpaRepository<ZoneEntity, String> {
}
