package com.telemetry;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.telemetry.repository.CameraSeedService;
import java.io.IOException;
import java.nio.file.Path;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
public class CameraConfigSeeder implements ApplicationRunner {
    private static final Logger LOGGER = LoggerFactory.getLogger(CameraConfigSeeder.class);

    private final ObjectMapper objectMapper;
    private final TelemetryProperties properties;
    private final CameraSeedService cameraSeedService;
    private final KafkaListenerEndpointRegistry listenerRegistry;

    public CameraConfigSeeder(
            ObjectMapper objectMapper,
            TelemetryProperties properties,
            CameraSeedService cameraSeedService,
            KafkaListenerEndpointRegistry listenerRegistry) {
        this.objectMapper = objectMapper;
        this.properties = properties;
        this.cameraSeedService = cameraSeedService;
        this.listenerRegistry = listenerRegistry;
    }

    @Override
    public void run(ApplicationArguments args) throws IOException {
        Path configPath = Path.of(properties.zoneConfigPath());
        JsonNode configuration = objectMapper.readTree(configPath.toFile());
        cameraSeedService.seed(configuration);
        var listener = listenerRegistry.getListenerContainer("telemetry-events");
        if (listener == null) {
            throw new IllegalStateException("Kafka telemetry listener was not registered");
        }
        listener.start();
        LOGGER.info("Loaded camera and zone configuration from {}", configPath);
    }
}
