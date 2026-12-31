import json
from pathlib import Path

_GUEST = Path(__file__).with_name("guest")


def program_with(name: str, request: object) -> bytes:
    """Give a guest program that ends by answering one request."""
    given = json.dumps(json.dumps(request))
    ending = f"import json as _json\nanswer(_json.loads({given}))"
    source = (_GUEST / name).read_text()
    return f"{source}\n{ending}\n".encode()


def probe_program(line: bytes) -> bytes:
    request = json.loads(line)
    if not isinstance(request, dict) or "probe" not in request:
        raise ValueError("not a probe")
    return program_with("probe.py", request)
