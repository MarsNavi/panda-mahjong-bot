"""
报名服务 - 处理选手报名和取消报名
"""

from datetime import date, datetime
from sqlalchemy.orm import Session

from database import Match, Player, Registration
from config import settings


class RegistrationService:
    """报名管理服务"""

    def __init__(self, db: Session):
        self.db = db

    def get_next_match(self) -> Match | None:
        """获取下一场未进行的比赛（日期 >= 今天）"""
        today = date.today()
        return (
            self.db.query(Match)
            .filter(Match.match_date >= today, Match.is_bye == False)
            .order_by(Match.match_date.asc(), Match.id.asc())
            .first()
        )

    def get_upcoming_matches(self, days: int = 7) -> list[Match]:
        """获取未来N天内的比赛"""
        today = date.today()
        end_date = date(today.year, today.month, today.day + days) if days <= 28 else today.replace(day=today.day + days)
        return (
            self.db.query(Match)
            .filter(
                Match.match_date >= today,
                Match.match_date <= end_date,
                Match.is_bye == False,
            )
            .order_by(Match.match_date.asc())
            .all()
        )

    def get_registrations(self, match_id: int) -> list[Registration]:
        """获取某场比赛的报名记录"""
        return (
            self.db.query(Registration)
            .filter(Registration.match_id == match_id)
            .order_by(Registration.registered_at.asc())
            .all()
        )

    def get_player_by_wechat(self, wechat_id: str) -> Player | None:
        """通过微信ID查找队员"""
        return (
            self.db.query(Player)
            .filter(Player.wechat_id == wechat_id, Player.is_active == True)
            .first()
        )

    def get_player_by_name(self, name: str) -> Player | None:
        """通过姓名查找队员"""
        return (
            self.db.query(Player)
            .filter(Player.name == name, Player.is_active == True)
            .first()
        )

    def register(self, wechat_id: str, player_name: str | None = None) -> dict:
        """
        报名参赛

        Returns:
            {
                "success": bool,
                "message": str,
                "match": Match | None,
                "current_count": int,
                "max_count": int,
            }
        """
        # 查找队员
        player = self.get_player_by_wechat(wechat_id)
        if not player:
            if player_name:
                # 尝试用名字查找
                player = self.get_player_by_name(player_name)
            if not player:
                return {
                    "success": False,
                    "message": "你不在队员名单中，请联系管理员添加。",
                    "match": None,
                    "current_count": 0,
                    "max_count": settings.players_per_match,
                }

        # 获取下一场比赛
        match = self.get_next_match()
        if not match:
            return {
                "success": False,
                "message": "当前没有待报名的比赛。",
                "match": None,
                "current_count": 0,
                "max_count": settings.players_per_match,
            }

        # 检查是否已报名
        existing = (
            self.db.query(Registration)
            .filter(
                Registration.match_id == match.id,
                Registration.player_id == player.id,
            )
            .first()
        )
        if existing:
            return {
                "success": False,
                "message": f"你已经报名了【{match.round_name}】，不需要重复报名。",
                "match": match,
                "current_count": len(self.get_registrations(match.id)),
                "max_count": settings.players_per_match,
            }

        # 检查是否已满
        current_regs = self.get_registrations(match.id)
        if len(current_regs) >= settings.players_per_match:
            return {
                "success": False,
                "message": f"【{match.round_name}】报名已满（{settings.players_per_match}/{settings.players_per_match}）。如需替换请联系管理员。",
                "match": match,
                "current_count": len(current_regs),
                "max_count": settings.players_per_match,
            }

        # 报名成功
        reg = Registration(
            match_id=match.id,
            player_id=player.id,
            registered_at=datetime.now(),
        )
        self.db.add(reg)
        self.db.commit()

        new_count = len(current_regs) + 1
        if new_count >= settings.players_per_match:
            # 报名满了，列出所有人
            all_regs = self.get_registrations(match.id)
            names = "、".join([r.player.name for r in all_regs])
            msg = (
                f"收到！{player.name} 已报名【{match.round_name}】"
                f"({new_count}/{settings.players_per_match})，报名已满！\n"
                f"本场阵容：{names}"
            )
        else:
            msg = (
                f"收到！{player.name} 已报名【{match.round_name}】"
                f"({new_count}/{settings.players_per_match})"
            )

        return {
            "success": True,
            "message": msg,
            "match": match,
            "current_count": new_count,
            "max_count": settings.players_per_match,
        }

    def cancel(self, wechat_id: str) -> dict:
        """取消报名"""
        player = self.get_player_by_wechat(wechat_id)
        if not player:
            return {"success": False, "message": "你不在队员名单中。"}

        match = self.get_next_match()
        if not match:
            return {"success": False, "message": "当前没有待报名的比赛。"}

        reg = (
            self.db.query(Registration)
            .filter(
                Registration.match_id == match.id,
                Registration.player_id == player.id,
            )
            .first()
        )
        if not reg:
            return {
                "success": False,
                "message": f"你没有报名【{match.round_name}】。",
            }

        self.db.delete(reg)
        self.db.commit()

        remaining = self.get_registrations(match.id)
        count = len(remaining)
        names = "、".join([r.player.name for r in remaining]) if remaining else "暂无"

        return {
            "success": True,
            "message": (
                f"已取消 {player.name} 的【{match.round_name}】报名。\n"
                f"当前报名({count}/{settings.players_per_match})：{names}"
            ),
        }

    def check_status(self) -> dict:
        """查看当前报名情况"""
        match = self.get_next_match()
        if not match:
            return {"message": "当前没有待报名的比赛。", "match": None}

        regs = self.get_registrations(match.id)
        count = len(regs)

        if count == 0:
            names_text = "暂无报名"
        else:
            names_text = "、".join([r.player.name for r in regs])

        msg = (
            f"【{match.round_name}】\n"
            f"比赛时间：{match.match_date} {match.start_time}\n"
            f"对手：{match.opponent or '待定'}\n"
            f"报名({count}/{settings.players_per_match})：{names_text}"
        )
        return {"message": msg, "match": match, "count": count}
