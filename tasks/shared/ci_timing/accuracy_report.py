from tasks.shared.ci_timing.accuracy import (
    AccuracyReport,
    FigureResult,
    FigureStatus,
)

_STATUS_WIDTH = max(len(status) for status in FigureStatus) + 2


def _line(result: FigureResult) -> str:
    detail = (
        result.measured
        if result.expected is None
        else f"expected {result.expected}, measured {result.measured}"
    )
    return f"{result.status:<{_STATUS_WIDTH}}{result.figure_id}: {detail}\n"


def _tally(report: AccuracyReport) -> str:
    counts = ", ".join(
        f"{status} "
        f"{sum(1 for result in report.results if result.status is status)}"
        for status in FigureStatus
    )
    return f"Figures: {len(report.results)}; {counts}\n"


def accuracy_report(report: AccuracyReport) -> str:
    text = "".join(_line(result) for result in report.results)
    text += "\n" + _tally(report)
    if report.failing:
        text += "\nFailing:\n" + "".join(
            _line(result) for result in report.failing
        )
    return text
