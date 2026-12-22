package com.telemetry.repository;

import com.telemetry.entity.CameraEntity;
import java.util.List;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CameraRepository extends JpaRepository<CameraEntity, String> {
    @EntityGraph(attributePaths = "zones")
    List<CameraEntity> findAllByOrderByCameraIdAsc();
}
