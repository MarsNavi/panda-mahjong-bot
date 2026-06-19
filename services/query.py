"""
查询服务 - 赛程查询、战绩查询等
"""

from datetime import date
from sqlalchemy.orm import Session

from database import Match, MatchResult, Player
from services.scoring import ScoringService


class QueryService:
    """查询服务"""

    def __init__(self, db: Session):
        self.db = db
        self.scoring = ScoringService(db)

    def get_schedule(self, scope: str = "upcoming") -> str:
        """
        获取赛程信息

        Args:
            scope: "upcoming"=近期比赛, "all"=全部赛程, "past"=已赛赛程
        """
        today = date.today()

        if scope == "upcoming":
            matches = (
                self.db.query(Match)
                .filter(Match.match_date >= today)
                .order_by(Match.match_date.asc())
                .limit(5)
                .all()
            )
            title = "近期赛程"
        elif scope == "past":
            matches = (
                self.db.query(Match)
                .filter(Match.match_date < today)
                .order_by(Match.match_date.desc())
                .limit(5)
                .all()
            )
            title = "已赛赛程"
        else:
            matches = (
                self.db.query(Match)
                .order_by(Match.match_date.asc())
                .all()
            )
            title = "全部赛程"

        if not matches:
            return f"【{title}】\n暂无赛程记录。"

        lines = [f"【{title}】"]
        for m in matches:
            status = ""
            if m.is_bye:
                status = " [轮空]"
            elif m.match_date < today:
                # 查找结果
                result = (
                    self.db.query(MatchResult)
                    .filter(MatchResult.match_id == m.id)
                    .first()
                )
                if result:
                    emoji = {"win": "胜", "loss": "负", "draw": "平", "bye": "轮空"}.get(result.result, "")
                    status = f" [{emoji} {result.our_total_standard}:{result.opponent_total_standard}]"
                else:
                    status = " [待录入]"
            elif m.match_date == today:
                status = " [今天]"

            opponent_text = f" vs {m.opponent}" if m.opponent else ""
            lines.append(
                f"  {m.round_name}{opponent_text}\n"
                f"    {m.match_date} {m.start_time}{status}"
            )

        return "\n".join(lines)

    def get_team_record(self) -> str:
        """获取队伍总战绩"""
        stats = self.scoring.get_team_stats()

        lines = [
            "【四川熊猫 赛季战绩】",
            f"  已赛：{stats['played']}场",
            f"  战绩：{stats['wins']}胜 {stats['losses']}负 {stats['draws']}平",
        ]
        if stats["byes"] > 0:
            lines.append(f"  轮空：{stats['byes']}场")
        lines.extend([
            f"  联赛积分：{stats['total_league_points']}分",
            f"  标准分：{stats['total_our_standard']} (我方) / {stats['total_opponent_standard']} (对手)",
            f"  净胜标准分：{stats['point_difference']:+d}",
        ])

        return "\n".join(lines)

    def get_player_record(self, wechat_id: str) -> str:
        """获取个人战绩"""
        player = (
            self.db.query(Player)
            .filter(Player.wechat_id == wechat_id, Player.is_active == True)
            .first()
        )
        if not player:
            return "你不在队员名单中，请联系管理员添加。"

        stats = self.scoring.get_player_stats(player.id)
        return stats.get("message", "暂无统计数据。")

    def get_all_player_records(self) -> str:
        """获取所有队员的参赛统计"""
        players = (
            self.db.query(Player)
            .filter(Player.is_active == True)
            .all()
        )

        if not players:
            return "暂无队员记录。"

        lines = ["【队员参赛统计】"]
        player_stats = []
        for p in players:
            stats = self.scoring.get_player_stats(p.id)
            player_stats.append(stats)

        # 按参赛场次排序
        player_stats.sort(key=lambda x: x.get("matches_played", 0), reverse=True)

        for stats in player_stats:
            played = stats.get("matches_played", 0)
            total_pts = stats.get("total_standard_points", 0)
            avg = stats.get("average_points", 0)
            name = stats.get("name", "未知")
            lines.append(f"  {name}: {played}场 {total_pts}分 (场均{avg})")

        return "\n".join(lines)
