"""Adaptador de mensajería sobre Amazon SQS (emulado con AWS Emulator)."""

from collections import deque
from typing import Any

from app.domain.models import CloudEvent
from app.domain.ports import EventQueuePort


class SQSEventQueue(EventQueuePort):
    """Publica eventos de auditoría y pipeline en Amazon SQS."""

    def __init__(self, sqs_client, queue_name: str) -> None:
        self._client = sqs_client
        self._queue_name = queue_name
        self._queue_url: str | None = None
        self._recent_events: deque[dict[str, Any]] = deque(maxlen=50)

    def ensure_queue(self) -> str:
        resp = self._client.create_queue(QueueName=self._queue_name)
        self._queue_url = resp["QueueUrl"]
        return self._queue_url

    @property
    def queue_url(self) -> str:
        if not self._queue_url:
            return self.ensure_queue()
        return self._queue_url

    def publish(self, event: CloudEvent) -> str:
        body = event.model_dump_json()
        resp = self._client.send_message(
            QueueUrl=self.queue_url,
            MessageBody=body,
        )
        msg_id = resp.get("MessageId", event.event_id)
        record = event.model_dump()
        record["sqs_message_id"] = msg_id
        self._recent_events.appendleft(record)
        return msg_id

    def peek_recent_events(self) -> list[dict[str, Any]]:
        return list(self._recent_events)

    def get_queue_stats(self) -> dict[str, Any]:
        try:
            attrs = self._client.get_queue_attributes(
                QueueUrl=self.queue_url,
                AttributeNames=[
                    "ApproximateNumberOfMessages",
                    "ApproximateNumberOfMessagesNotVisible",
                ],
            ).get("Attributes", {})
        except Exception:
            attrs = {}
        return {
            "queue_name": self._queue_name,
            "queue_url": self._queue_url,
            "messages_available": int(attrs.get("ApproximateNumberOfMessages", 0)),
            "messages_in_flight": int(attrs.get("ApproximateNumberOfMessagesNotVisible", 0)),
            "recent_published_count": len(self._recent_events),
        }
