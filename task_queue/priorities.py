"""Queue priorities. Higher numbers run first."""

PRIORITY_BY_NAME = {
    "low": 0,
    "normal": 10,
    "high": 20,
    "urgent": 30,
}
_NAME_BY_VALUE = {value: name for name, value in PRIORITY_BY_NAME.items()}


def priority_name(value: int) -> str:
    return _NAME_BY_VALUE.get(value, str(value))
