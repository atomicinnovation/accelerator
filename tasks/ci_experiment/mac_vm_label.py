from collections.abc import Iterable

MAC_VM_LABEL_PREFIX = "accelerator-mac-vm-"


def asks_for_a_mac_vm(labels: Iterable[str]) -> bool:
    """GitHub matches labels without regard to case, and so does this."""
    return any(
        label.lower().startswith(MAC_VM_LABEL_PREFIX) for label in labels
    )
