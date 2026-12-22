package com.telemetry.messaging;

import com.telemetry.service.TelemetryEventProcessor;
import org.springframework.kafka.support.KafkaHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class KafkaTelemetryConsumer {
    private final TelemetryEventProcessor eventProcessor;

    public KafkaTelemetryConsumer(TelemetryEventProcessor eventProcessor) {
        this.eventProcessor = eventProcessor;
    }

    @KafkaListener(
            id = "telemetry-events",
            topics = {
                "parking.slot.events",
                "traffic.congestion.metrics",
                "parking.violations"
            },
            idIsGroup = false,
            autoStartup = "false")
    public void consume(
            String message,
            @Header(KafkaHeaders.RECEIVED_TOPIC) String topic) {
        eventProcessor.process(topic, message);
    }
}
