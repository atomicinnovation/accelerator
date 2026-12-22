from collections.abc import Iterable

from tasks.shared.ci_timing.baseline_inventory import (
    SourcedReference,
    sha256_digest,
)


def references_listing(references: Iterable[SourcedReference]) -> str:
    return "".join(
        f"{sourced.reference.text}\t{sourced.run}\n" for sourced in references
    )


def references_digest(references: Iterable[SourcedReference]) -> str:
    return sha256_digest(references_listing(references).encode())
