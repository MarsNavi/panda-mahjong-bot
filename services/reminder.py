"""
定时提醒服务 - 赛前自动提醒报名
"""

import logging
from datetime import date, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session

from database import Match, Registration, get_db_direct
from config import settings

logger = logging.getLogger(__name__)


class ReminderService:
    """赛前提醒服务"""

    def __init__(self, send_callback=None):
        """
        Args:
            send_callback: 发送消息的回调函数 async def send(text: str)
        """
        self.send_callback = send_callback
        self.scheduler = AsyncIOScheduler()

    def start(self):
        """启动定时任务"""
        # 每天18:00检查是否需要提醒
        self.scheduler.add_job(
            self.check_reminders,
            "cron",
            hour=settings.reminder_hour_early,
            minute=0,
            id="early_reminder",
            name="赛前2天提醒",
        )
        # 每天12:00最后一次提醒
        self.scheduler.add_job(
            self.check_reminders,
            "cron",
            hour=settings.reminder_hour_final,
            minute=0,
            id="final_reminder",
            name="赛前1天最终提醒",
        )
        self.scheduler.start()
        logger.info("定时提醒服务已启动")

    def stop(self):
        """停止定时任务"""
        self.scheduler.shutdown(wait=False)
        logger.info("定时提醒服务已停止")

    async def check_reminders(self):
        """检查是否需要发送提醒"""
        if not self.send_callback:
            logger.warning("未配置发送回调，跳过提醒")
            return

        db = get_db_direct()
        try:
            today = date.today()

            # 检查赛前2天的比赛
            target_date = today + timedelta(days=settings.reminder_days_before)
            matches = (
                db.query(Match)
                .filter(
                    Match.match_date == target_date,
                    Match.is_bye == False,
                )
                .all()
            )

            for match in matches:
                reg_count = (
                    db.query(Registration)
                    .filter(Registration.match_id == match.id)
                    .count()
                )

                if reg_count < settings.players_per_match:
                    remaining = settings.players_per_match - reg_count
                    msg = (
                        f"提醒：后天{match.start_time}有【{match.round_name}】比赛"
                        f"{'（vs ' + match.opponent + '）' if match.opponent else ''}，\n"
                        f"目前报名{reg_count}/{settings.players_per_match}，还差{remaining}人，"
                        f"请大家尽快报名！\n\n"
                        f"报名方式：@我 发送「报名」"
                    )
                    await self.send_callback(msg)
                    logger.info(f"已发送赛前提醒: {match.round_name}")

            # 检查明天的比赛（最终提醒）
            tomorrow = today + timedelta(days=1)
            tomorrow_matches = (
                db.query(Match)
                .filter(
                    Match.match_date == tomorrow,
                    Match.is_bye == False,
                )
                .all()
            )

            for match in tomorrow_matches:
                reg_count = (
                    db.query(Registration)
                    .filter(Registration.match_id == match.id)
                    .count()
                )

                if reg_count < settings.players_per_match:
                    remaining = settings.players_per_match - reg_count
                    msg = (
                        f"最后提醒：明天{match.start_time}有【{match.round_name}】比赛"
                        f"{'（vs ' + match.opponent + '）' if match.opponent else ''}，\n"
                        f"目前报名{reg_count}/{settings.players_per_match}，还差{remaining}人！\n"
                        f"请未报名的队员尽快报名！"
                    )
                    await self.send_callback(msg)
                    logger.info(f"已发送最终赛前提醒: {match.round_name}")

        except Exception as e:
            logger.error(f"检查提醒时出错: {e}")
        finally:
            db.close()
