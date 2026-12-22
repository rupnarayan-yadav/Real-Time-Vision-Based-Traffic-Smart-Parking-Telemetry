from __future__ import annotations

import json
import logging
import threading
from typing import Any

from confluent_kafka import KafkaException, Producer

LOGGER = logging.getLogger(__name__)


class KafkaEventProducer:
    def __init__(self, bootstrap_servers: str) -> None:
        if not bootstrap_servers.strip():
            raise ValueError("Kafka bootstrap servers cannot be empty")
        self._delivery_errors: list[str] = []
        self._delivery_errors_lock = threading.Lock()
        self._producer = Producer(
            {
                "bootstrap.servers": bootstrap_servers,
                "client.id": "cv-worker",
                "enable.idempotence": True,
                "acks": "all",
                "retries": 5,
                "max.in.flight.requests.per.connection": 5,
            }
        )

    def publish(self, topic: str, event: dict[str, Any], key: str | None = None) -> None:
        if not topic:
            raise ValueError("Kafka topic cannot be empty")
        payload = json.dumps(event, separators=(",", ":"), allow_nan=False).encode("utf-8")
        while True:
            try:
                self._producer.produce(
                    topic=topic,
                    value=payload,
                    key=key,
                    callback=self._on_delivery,
                )
                break
            except BufferError:
                LOGGER.warning("Kafka producer queue is full; waiting for delivery capacity")
                self._producer.poll(0.25)
        self._producer.poll(0)

    def flush(self, timeout: float = 15.0) -> None:
        remaining = self._producer.flush(timeout)
        if remaining:
            raise TimeoutError(f"{remaining} Kafka message(s) were not delivered before timeout")
        with self._delivery_errors_lock:
            errors = list(self._delivery_errors)
            self._delivery_errors.clear()
        if errors:
            raise KafkaException("; ".join(errors))

    def _on_delivery(self, error: Any, message: Any) -> None:
        if error is not None:
            message_error = f"Kafka delivery failed for {message.topic()}: {error}"
            LOGGER.error(message_error)
            with self._delivery_errors_lock:
                self._delivery_errors.append(message_error)
