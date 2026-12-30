def comment_above(text: str, needle: str) -> str:
    """The contiguous run of `#` lines immediately above the line matching."""
    lines = text.splitlines()
    index = next(
        position
        for position, line in enumerate(lines)
        if line.strip().startswith(needle)
    )
    comment = []
    cursor = index - 1
    while cursor >= 0 and lines[cursor].lstrip().startswith("#"):
        comment.append(lines[cursor].lstrip().lstrip("#").strip())
        cursor -= 1
    return "\n".join(reversed(comment)).strip()
