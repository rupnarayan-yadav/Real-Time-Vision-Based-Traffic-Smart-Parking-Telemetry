package com.telemetry;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "telemetry")
public record TelemetryProperties(
        String zoneConfigPath,
        long redisStateTtlSeconds,
        long deduplicationTtlHours) {
    public TelemetryProperties {
        if (redisStateTtlSeconds <= 0) {
            throw new IllegalArgumentException("telemetry.redis-state-ttl-seconds must be positive");
        }
        if (deduplicationTtlHours <= 0) {
            throw new IllegalArgumentException("telemetry.deduplication-ttl-hours must be positive");
        }
    }
}
