from typing import Dict, Optional, Tuple

# What went wrong, and what usually helps. The checker decides which of these
# it was; nothing here is guessed from the text of an error.
PROBLEMS: Dict[str, Tuple[str, str]] = {
    "DNS": (
        "Its address can't be found",
        "Check the domain's DNS records, and that the domain has not expired."
    ),
    "PRIVATE": (
        "Its address points to a private network",
        "HealStack only checks addresses on the public internet. Check the "
        "domain's DNS records."
    ),
    "REFUSED": (
        "Nothing is listening at this address",
        "The server is on, but your program is probably not running, or it "
        "uses a different port."
    ),
    "UNREACHABLE": (
        "The server can't be reached",
        "It may be switched off, or its network has a problem."
    ),
    "TIMEOUT": (
        "It did not answer in time",
        "The server may be off or overloaded, a firewall may block it, or a "
        "slow database query may hold it up."
    ),
    "CERTIFICATE": (
        "Its HTTPS certificate is not valid",
        "Most often it has expired. Renew it, and check that it covers this "
        "domain."
    ),
    "CLOSED": (
        "It closed the connection without a proper answer",
        "Your program may be crashing while it handles requests. Look at its "
        "logs."
    ),
    "REDIRECTS": (
        "Its redirects don't lead anywhere",
        "They may point at each other, for example between http and https, or "
        "to an address that can't be checked."
    ),
}

STATUS_PROBLEMS: Dict[int, Tuple[str, str]] = {
    401: (
        "It asks for a login",
        "HealStack checks without one. Use an address that anyone may open, "
        "such as /health."
    ),
    403: (
        "It refuses the request",
        "A firewall or bot protection may block HealStack, or the address "
        "needs a login."
    ),
    404: (
        "This address does not exist",
        "Check the path. It may have changed in your last release."
    ),
    429: (
        "It receives too many requests",
        "Its rate limit has been reached. Check who is sending so many."
    ),
    500: (
        "Your program has an error",
        "Look at its logs from this time, and at what you changed last."
    ),
}

GATEWAY = (
    "Your program does not answer the web server in front of it",
    "It may have crashed, be overloaded or still be starting. The web server "
    "itself works."
)


def explain(problem: str, status_code: Optional[int]) -> Tuple[str, str]:
    """The likely cause and what to do about it."""
    if problem != "STATUS":
        return PROBLEMS[problem]

    if status_code in (502, 503, 504):
        cause, advice = GATEWAY
    elif status_code in STATUS_PROBLEMS:
        cause, advice = STATUS_PROBLEMS[status_code]
    elif status_code >= 500:
        cause, advice = STATUS_PROBLEMS[500]
    else:
        cause = "It answers with an error"
        advice = "Check that this address works in a browser."

    return f"{cause} (status {status_code})", advice
