"""
工具函数
"""

from datetime import date, datetime, timedelta


def format_date(d: date) -> str:
    """格式化日期为中文格式"""
    weekday_names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    return f"{d.month}月{d.day}日 {weekday_names[d.weekday()]}"


def days_until(target: date) -> int:
    """计算距离目标日期的天数"""
    return (target - date.today()).days


def time_until(target_date: date, time_str: str = "18:30") -> timedelta:
    """计算距离目标日期时间的剩余时间"""
    h, m = map(int, time_str.split(":"))
    target_dt = datetime.combine(target_date, datetime.min.time().replace(hour=h, minute=m))
    return target_dt - datetime.now()
