"""Demo: enqueue a few notifications and watch the worker deliver them.

One provider is flaky (fails twice, then succeeds) to show the retry path,
and one message goes to a provider that never succeeds, to show the
dead letter path.

    python demo.py
"""

from service import LogProvider, NotificationService

FLAKY_CHANNEL = "sms"
DOWN_CHANNEL = "push"


def main():
    providers = {
        "email": LogProvider("email"),
        "sms": LogProvider("sms", fail_times=2),   # fails twice, then works
        "push": LogProvider("push", fail_times=99),  # never works
    }
    service = NotificationService(providers, max_attempts=3, base_delay=0.05)

    service.enqueue("email", "aryan@example.com", "Your weekly report is ready",
                    subject="Report")
    service.enqueue("sms", "+1-555-0100", "Your code is 481516")
    service.enqueue("push", "device-42", "You have a new follower")
    service.enqueue("email", "team@example.com", "Deploy finished successfully",
                    subject="CI")

    print("Queued 4 messages. Worker starting...\n")
    delivered, dead = service.process_all()

    for channel in ("email", "sms", "push"):
        for line in providers[channel].log:
            print("DELIVERED", line)
    print()
    for message in service.dead_letters:
        print(f"DEAD LETTER [{message.channel}] -> {message.recipient}: "
              f"{message.body} (after {message.attempts} attempts)")
    print(f"\nSummary: {delivered} delivered, {dead} dead lettered, "
          f"{sum(m.attempts for m in service.delivered)} attempts spent on delivered messages")


if __name__ == "__main__":
    main()
