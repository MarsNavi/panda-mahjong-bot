"""
消息处理器 - 解析指令并路由到对应的处理函数
"""

import logging
import re

from bot.adapter import WechatMessage
from bot.commands import CommandHandler
from config import settings

logger = logging.getLogger(__name__)


class MessageHandler:
    """消息处理器"""

    def __init__(self, command_handler: CommandHandler):
        self.command_handler = command_handler

    async def handle(self, msg: WechatMessage) -> str | None:
        """
        处理收到的微信消息，返回回复文本。
        返回 None 表示不需要回复。
        """
        # 只处理群消息
        if not msg.is_group:
            return None

        # 只处理目标群的消息
        if msg.group_name != settings.target_group_name:
            logger.debug(f"忽略非目标群消息: {msg.group_name}")
            return None

        # 只处理 @ 机器人的消息
        if not msg.is_at_bot:
            return None

        content = msg.content.strip()
        if not content:
            return "你好！发送「帮助」查看可用指令。"

        logger.info(f"收到指令 [{msg.sender_name}]: {content}")

        # 路由到指令处理器
        try:
            return await self._dispatch(content, msg)
        except Exception as e:
            logger.error(f"处理指令出错: {e}", exc_info=True)
            return "处理指令时出了点问题，请稍后再试。"

    async def _dispatch(self, content: str, msg: WechatMessage) -> str | None:
        """根据指令内容分发到对应处理器"""

        # 报名
        if content in ("报名", "报名参赛"):
            return await self.command_handler.handle_register(msg)

        # 取消报名
        if content in ("取消报名", "取消", "退赛"):
            return await self.command_handler.handle_cancel(msg)

        # 查看报名
        if content in ("查看报名", "报名情况", "报名状态"):
            return await self.command_handler.handle_check_registration(msg)

        # 赛程查询
        if content in ("赛程", "近期赛程", "查看赛程"):
            return await self.command_handler.handle_schedule(msg, "upcoming")

        if content in ("全部赛程", "完整赛程"):
            return await self.command_handler.handle_schedule(msg, "all")

        if content in ("已赛赛程", "历史赛程"):
            return await self.command_handler.handle_schedule(msg, "past")

        # 战绩查询
        if content in ("战绩", "队伍战绩", "总战绩"):
            return await self.command_handler.handle_team_record(msg)

        # 个人统计
        if content in ("我的统计", "个人统计", "我的战绩"):
            return await self.command_handler.handle_player_record(msg)

        # 所有队员统计
        if content in ("队员统计", "全员统计", "参赛统计"):
            return await self.command_handler.handle_all_player_records(msg)

        # 成绩录入（管理员指令）
        if content.startswith("录入") or content.startswith("录入成绩"):
            return await self.command_handler.handle_record_scores(msg, content)

        # 帮助
        if content in ("帮助", "指令", "help", "?", "？"):
            return self.command_handler.handle_help(msg)

        # 未识别的指令
        return (
            f"不认识的指令「{content}」\n"
            f"发送「帮助」查看可用指令。"
        )
