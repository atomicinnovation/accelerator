from collections.abc import Mapping

from tests.unit.tasks.mise_platforms import MisePlatform

MISE_PROGRAM_SHA256: Mapping[str, Mapping[MisePlatform, str]] = {
    "2026.10.8": {
        MisePlatform.LINUX_X64: (
            "c72477ae6c3a8e7d817a322f43da70e4643e75ee5c21265f1c19c894273b7428"
        ),
        MisePlatform.LINUX_ARM64: (
            "6ee0bd8173f1347514f4974d55fb1fae13aa7f6de0a55338adbefa0667cad7e5"
        ),
        MisePlatform.MACOS_X64: (
            "a122fd04db5f2da07d24528ed61109bc82142ca44e821d4faafa05650f6ba627"
        ),
        MisePlatform.MACOS_ARM64: (
            "dd77de9a7574e38d8409fb06fa85e1581415896639d075987791d8c4e5a57b73"
        ),
    },
}


def mise_program_sha256(version: object, platform: MisePlatform) -> str | None:
    return MISE_PROGRAM_SHA256.get(str(version), {}).get(platform)
