from collections.abc import Iterable

MAC_VM_LABEL_PREFIX = "accelerator-mac-vm-"


def asks_for_a_mac_vm(labels: Iterable[str]) -> bool:
    return any(label.startswith(MAC_VM_LABEL_PREFIX) for label in labels)
