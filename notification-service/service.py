"""Notification Service — a queue, a worker, and pluggable providers.

Producers enqueue email / sms / push style messages. A worker pulls them off
the queue and delivers each one through the provider registered for its
channel. Providers are stubs that log every delivery, which keeps the whole
service runnable offline while preserving the shape of a real system:
swap a stub for a real SDK client and nothing else changes.

Delivery policy:
    - a failed delivery is retried with exponential backoff
      (base_delay * 2 ** attempt)
    - after `max_attempts` failures the message moves to the dead letter
      list instead of being retried forever

Run the demo:
    python demo.py
"""

import time
import uuid
from collections import deque
from dataclasses import dataclass, field

CHANNELS = ("email", "sms", "push")


@dataclass
class Message:
    channel: str
    recipient: str
    body: str
    subject: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    attempts: int = 0

    def __post_init__(self):
        if self.channel not in CHANNELS:
            raise ValueError(f"unknown channel: {self.channel!r}")


class ProviderError(Exception):
    """Raised by a provider when a delivery attempt fails."""


class LogProvider:
    """Provider stub: 'delivers' by appending a line to a log list.

    `fail_times` makes the first N delivery attempts raise ProviderError,
    which is how the demo and the tests exercise the retry path.
    """

    def __init__(self, name, fail_times=0):
        self.name = name
        self.fail_times = fail_times
        self.log = []
        self._calls = 0

    def send(self, message):
        self._calls += 1
        if self._calls <= self.fail_times:
            raise ProviderError(f"{self.name}: simulated delivery failure")
        line = (
            f"[{self.name}] -> {message.recipient}: "
            f"{(message.subject + ' ' if message.subject else '')}{message.body}"
        )
        self.log.append(line)
        return line


class NotificationService:
    def __init__(self, providers, max_attempts=3, base_delay=0.05, sleep=time.sleep):
        self.providers = providers  # channel -> provider
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self._sleep = sleep
        self.queue = deque()
        self.dead_letters = []
        self.delivered = []

    def enqueue(self, channel, recipient, body, subject=""):
        message = Message(channel=channel, recipient=recipient, body=body, subject=subject)
        self.queue.append(message)
        return message

    def _deliver(self, message):
        provider = self.providers[message.channel]
        while True:
            message.attempts += 1
            try:
                provider.send(message)
                self.delivered.append(message)
                return True
            except ProviderError:
                if message.attempts >= self.max_attempts:
                    self.dead_letters.append(message)
                    return False
                self._sleep(self.base_delay * (2 ** (message.attempts - 1)))

    def process_all(self):
        """Drain the queue; returns (delivered_count, dead_letter_count)."""
        delivered_before = len(self.delivered)
        dead_before = len(self.dead_letters)
        while self.queue:
            self._deliver(self.queue.popleft())
        return len(self.delivered) - delivered_before, len(self.dead_letters) - dead_before


def default_providers():
    return {channel: LogProvider(channel) for channel in CHANNELS}
