# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Union
from zoneinfo import ZoneInfo


def get_now_time_to_start_time_minute(start_time: datetime) -> int:
    # 获取当前时间
    # Get the current time.
    current_time = datetime.now()
    logging.info(f"start current_time: {current_time}, start_time: {start_time}")
    if hasattr(current_time, 'tzinfo') and current_time.tzinfo is not None:
        current_time = current_time.astimezone(timezone.utc).replace(tzinfo=None)
    if hasattr(start_time, 'tzinfo') and start_time.tzinfo is not None:
        start_time = start_time.astimezone(timezone.utc).replace(tzinfo=None)

    # 计算时间间隔（分钟）
    # Calculate the time interval in minutes.
    time_difference = current_time - start_time
    minutes_diff = time_difference.total_seconds() / 60
    logging.info(f"end current_time: {current_time}, start_time: {start_time}, minutes_diff: {minutes_diff}")
    return int(minutes_diff)


def get_current_timestamp(unit: str = "milliseconds") -> Union[int, float]:
    """获取当前时间戳

    Args:
        unit: 时间戳单位，可选值为 "seconds"（秒）或 "milliseconds"（毫秒），默认为 "milliseconds"

    Returns:
        Union[int, float]: 当前时间戳。如果单位为毫秒，返回整数；如果单位为秒，返回浮点数

    Examples:
        >>> get_current_timestamp()  # 返回毫秒级时间戳，如 1702629045123
        >>> get_current_timestamp("seconds")  # 返回秒级时间戳，如 1702629045.123456

    Get the current timestamp.

    Args:
        unit: "seconds" or "milliseconds"; defaults to "milliseconds".

    Returns:
        Union[int, float]: An integer for milliseconds or a float for seconds.
    """
    current_time = get_now_bjt_time()

    if unit == "milliseconds":
        # 返回毫秒级时间戳（整数）
        # Return an integer millisecond timestamp.
        return int(current_time.timestamp() * 1000)
    elif unit == "seconds":
        # 返回秒级时间戳（浮点数，包含微秒精度）
        # Return a floating-point second timestamp with microsecond precision.
        return current_time.timestamp()
    else:
        raise ValueError(f"不支持的unit参数: {unit}。请使用 'seconds' 或 'milliseconds'")


def get_current_timestamp_ms() -> int:
    """获取当前毫秒级时间戳（快捷方法）

    Returns:
        int: 当前毫秒级时间戳

    Examples:
        >>> get_current_timestamp_ms()  # 返回如 1702629045123

    Get the current millisecond timestamp (shortcut).

    Returns:
        int: Current timestamp in milliseconds.
    """
    return get_current_timestamp("milliseconds")


def get_current_timestamp_s() -> float:
    """获取当前秒级时间戳（快捷方法）

    Returns:
        float: 当前秒级时间戳（包含微秒精度）

    Examples:
        >>> get_current_timestamp_s()  # 返回如 1702629045.123456

    Get the current second timestamp (shortcut).

    Returns:
        float: Current timestamp in seconds with microsecond precision.
    """
    return get_current_timestamp("seconds")


def get_now_bjt_time() -> datetime:
    bjt_time = datetime.now(ZoneInfo('Asia/Shanghai'))
    return bjt_time

def set_bjt_time(dt: datetime) -> datetime|None:
    if dt is None:
        return None
    return dt.replace(tzinfo=ZoneInfo('Asia/Shanghai'))


def to_bjt_naive_time(dt: datetime) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(ZoneInfo('Asia/Shanghai')).replace(tzinfo=None)


def parse_alert_time_utc(value: str | datetime | None) -> datetime | None:
    """返回 UTC 查询时间；输入无效时返回 None，无时区值按 UTC+8 解释。

    Return UTC query time, or None on invalid input; naive values use UTC+8.
    """
    if value is None:
        return None
    try:
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, str):
            value = value.strip()
            if not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?",
                value,
            ):
                logging.warning("invalid alarm query time format: %s", value)
                return None
            # 保持与 MySQL 比较表达式相同的微秒精度。
            # Keep the same microsecond precision as the MySQL comparison expression.
            value = re.sub(r"\.(\d+)", lambda match: "." + match.group(1)[:6], value)
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            logging.warning("invalid alarm query time type: %s", type(value).__name__)
            return None
        offset = parsed.utcoffset()
        if offset is None:
            parsed = parsed.replace(tzinfo=timezone(timedelta(hours=8)))
        elif abs(offset.total_seconds()) > 14 * 3600:
            logging.warning("alarm query timezone offset exceeds 14 hours")
            return None
        return parsed.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError, TypeError, OverflowError):
        logging.warning("failed to parse alarm query time: %s", value)
        return None


def get_processing_duration_ms(start_time: datetime, end_time: datetime) -> int | None:
    start_time_naive = to_bjt_naive_time(start_time)
    end_time_naive = to_bjt_naive_time(end_time)
    if start_time_naive is None or end_time_naive is None:
        return None
    return max(0, int((end_time_naive - start_time_naive).total_seconds() * 1000))


def from_timestamp(timestamp: int) -> datetime:
    return datetime.fromtimestamp(timestamp, tz=ZoneInfo('Asia/Shanghai'))


def convert_datetime_to_timestamp(datetime_str: str, format_str: str = '%Y-%m-%d %H:%M:%S') -> Union[int, None]:
    """将日期时间字符串转换为秒级时间戳

    Args:
        datetime_str: 日期时间字符串，如 '2025-12-01 19:27:24'
        format_str: 日期时间格式字符串，默认为 '%Y-%m-%d %H:%M:%S'

    Returns:
        int: 秒级时间戳

    Examples:
        >>> convert_datetime_to_timestamp('2025-12-01 19:27:24')
        1733052444
        >>> convert_datetime_to_timestamp('2025/12/01 19:27:24', '%Y/%m/%d %H:%M:%S')
        1733052444

    Convert a datetime string to a second timestamp.

    Args:
        datetime_str: Datetime string, such as '2025-12-01 19:27:24'.
        format_str: Format string; defaults to '%Y-%m-%d %H:%M:%S'.

    Returns:
        int: Timestamp in seconds.
    """
    try:
        dt = datetime.strptime(datetime_str, format_str)
        return int(dt.timestamp())
    except Exception:
        logging.error(f"日期时间字符串 '{datetime_str}' 格式不正确，期望格式: {format_str}")
        return None


def timestamp_to_datetime(timestamp: int, format_str: str = '%Y-%m-%d %H:%M:%S') -> str:
    """将秒级时间戳转换为日期时间字符串

    Args:
        timestamp: 秒级时间戳
        format_str: 日期时间格式字符串，默认为 '%Y-%m-%d %H:%M:%S'

    Returns:
        str: 格式化后的日期时间字符串

    Examples:
        >>> timestamp_to_datetime(1733052444)
        '2025-12-01 19:27:24'

    Convert a second timestamp to a datetime string.

    Args:
        timestamp: Timestamp in seconds.
        format_str: Format string; defaults to '%Y-%m-%d %H:%M:%S'.

    Returns:
        str: Formatted datetime string.
    """
    dt = datetime.fromtimestamp(timestamp)
    return dt.strftime(format_str)


if __name__ == "__main__":
    start_time = datetime(2023, 12, 25, 10, 0, 0)
    minutes_diff = get_now_time_to_start_time_minute(start_time)
    print(minutes_diff)
