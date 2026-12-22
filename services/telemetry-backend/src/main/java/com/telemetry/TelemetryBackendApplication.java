package com.telemetry;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class TelemetryBackendApplication {
    public static void main(String[] args) {
        SpringApplication.run(TelemetryBackendApplication.class, args);
    }
}
