"""
指令处理函数 - 具体指令的业务逻辑
"""

import logging

from bot.adapter import WechatMessage
from database import get_db_direct
from services.registration import RegistrationService
from services.scoring import ScoringService
from services.query import QueryService
from config import settings

logger = logging.getLogger(__name__)


class CommandHandler:
    """指令处理器"""

    def _get_db(self):
        """获取数据库session（每次操作独立session）"""
        return get_db_direct()

    def _is_admin(self, msg: WechatMessage) -> bool:
        """检查是否是管理员"""
        admin_ids = settings.admin_ids_list
        if not admin_ids:
            # 如果未配置管理员，默认所有人都可以（开发阶段）
            return True
        return msg.sender_id in admin_ids

    # ==================== 报名相关 ====================

    async def handle_register(self, msg: WechatMessage) -> str:
        """处理报名指令"""
        db = self._get_db()
        try:
            svc = RegistrationService(db)
            result = svc.register(
                wechat_id=msg.sender_id,
                player_name=msg.sender_name,
            )
            return result["message"]
        finally:
            db.close()

    async def handle_cancel(self, msg: WechatMessage) -> str:
        """处理取消报名指令"""
        db = self._get_db()
        try:
            svc = RegistrationService(db)
            result = svc.cancel(wechat_id=msg.sender_id)
            return result["message"]
        finally:
            db.close()

    async def handle_check_registration(self, msg: WechatMessage) -> str:
        """处理查看报名指令"""
        db = self._get_db()
        try:
            svc = RegistrationService(db)
            result = svc.check_status()
            return result["message"]
        finally:
            db.close()

    # ==================== 查询相关 ====================

    async def handle_schedule(self, msg: WechatMessage, scope: str = "upcoming") -> str:
        """处理赛程查询指令"""
        db = self._get_db()
        try:
            svc = QueryService(db)
            return svc.get_schedule(scope)
        finally:
            db.close()

    async def handle_team_record(self, msg: WechatMessage) -> str:
        """处理队伍战绩查询"""
        db = self._get_db()
        try:
            svc = QueryService(db)
            return svc.get_team_record()
        finally:
            db.close()

    async def handle_player_record(self, msg: WechatMessage) -> str:
        """处理个人战绩查询"""
        db = self._get_db()
        try:
            svc = QueryService(db)
            return svc.get_player_record(msg.sender_id)
        finally:
            db.close()

    async def handle_all_player_records(self, msg: WechatMessage) -> str:
        """处理全员统计查询"""
        db = self._get_db()
        try:
            svc = QueryService(db)
            return svc.get_all_player_records()
        finally:
            db.close()

    # ==================== 成绩录入（管理员） ====================

    async def handle_record_scores(self, msg: WechatMessage, content: str) -> str:
        """处理成绩录入指令"""
        if not self._is_admin(msg):
            return "成绩录入仅限管理员操作。"

        db = self._get_db()
        try:
            svc = ScoringService(db)
            parsed = svc.parse_score_input(content)

            if not parsed:
                return (
                    "成绩格式不正确，请按以下格式录入：\n"
                    "录入 第X轮\n"
                    "台1局1: 我方分,对手分  台1局2: 我方分,对手分\n"
                    "台2局1: 我方分,对手分  台2局2: 我方分,对手分\n\n"
                    "示例：\n"
                    "录入 第3轮\n"
                    "台1局1: 4,2  台1局2: 1,0\n"
                    "台2局1: 2,4  台2局2: 0,1"
                )

            # 需要关联报名选手的 player_id
            reg_svc = RegistrationService(db)
            match_round = parsed["round"]

            # 查找比赛
            from database import Match
            match = (
                db.query(Match)
                .filter(Match.round_name.like(f"%第{match_round}轮%"))
                .order_by(Match.id.desc())
                .first()
            )
            if not match:
                return f"找不到第{match_round}轮比赛。"

            # 获取报名选手
            regs = reg_svc.get_registrations(match.id)
            if len(regs) < settings.players_per_match:
                return f"【{match.round_name}】报名不满{settings.players_per_match}人，无法录入成绩。"

            # 将选手ID填入成绩数据
            # 台1对应第一个报名选手，台2对应第二个
            score_data = {}
            for (table_num, round_num), entry in parsed["scores"].items():
                # 找到对应台的选手
                player_idx = table_num - 1
                if player_idx < len(regs):
                    entry["player_id"] = regs[player_idx].player_id
                else:
                    return f"台{table_num}没有对应的报名选手。"
                score_data[(table_num, round_num)] = entry

            result = svc.record_scores(match_round, score_data)
            return result["message"]

        finally:
            db.close()

    # ==================== 帮助 ====================

    def handle_help(self, msg: WechatMessage) -> str:
        """处理帮助指令"""
        is_admin = self._is_admin(msg)

        lines = [
            "【熊猫俱乐部 比赛管理】",
            "",
            "选手指令：",
            "  报名 - 报名下一场比赛",
            "  取消报名 - 取消报名",
            "  查看报名 - 查看当前报名情况",
            "  赛程 - 查看近期赛程",
            "  战绩 - 查看队伍总战绩",
            "  我的统计 - 查看个人参赛统计",
            "  队员统计 - 查看全员参赛统计",
        ]

        if is_admin:
            lines.extend([
                "",
                "管理员指令：",
                "  录入 第X轮 - 录入比赛成绩",
            ])

        lines.extend([
            "",
            "发送指令时请先 @我 哦！",
        ])

        return "\n".join(lines)
