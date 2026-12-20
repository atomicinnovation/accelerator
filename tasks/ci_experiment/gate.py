import argparse
import sys
from collections.abc import Sequence
from pathlib import Path


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="ci_experiment.gate",
        description="Admit or reject a CI experiment attempt's run.",
    )
    parser.add_argument(
        "--workflows",
        type=Path,
        required=True,
        help="the attempt's .github/workflows directory",
    )
    parser.parse_args(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
