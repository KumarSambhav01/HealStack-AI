from datetime import datetime, timezone


def utc_now() -> datetime:
    """
    The current time in UTC, without a time zone marker.

    The reading and anomaly tables store their times this way.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
