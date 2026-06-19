"""
成绩录入和统计服务
"""

import re
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import Match, Player, Registration, Score, MatchResult
from config import settings


class ScoringService:
    """成绩录入与统计服务"""

    def __init__(self, db: Session):
        self.db = db

    def record_scores(self, match_round: int, score_data: dict) -> dict:
        """
        录入某场比赛的成绩

        Args:
            match_round: 比赛轮次编号（如 1, 2, 3）
            score_data: 成绩数据，格式：
                {
                    (table_num, round_num): {
                        "player_id": int,
                        "our_points": int,       # 我方标准分
                        "opponent_points": int,   # 对手标准分
                    }
                }

        Returns:
            录入结果
        """
        # 查找比赛
        match = (
            self.db.query(Match)
            .filter(Match.round_name.like(f"%第{match_round}轮%"))
            .order_by(Match.id.desc())
            .first()
        )
        if not match:
            return {"success": False, "message": f"找不到第{match_round}轮比赛。"}

        # 检查是否已有成绩
        existing_result = (
            self.db.query(MatchResult)
            .filter(MatchResult.match_id == match.id)
            .first()
        )
        if existing_result:
            return {
                "success": False,
                "message": f"【{match.round_name}】的成绩已录入过。如需修改请联系管理员手动操作数据库。",
            }

        # 获取报名选手
        regs = (
            self.db.query(Registration)
            .filter(Registration.match_id == match.id)
            .all()
        )
        if not regs:
            return {"success": False, "message": f"【{match.round_name}】还没有报名记录。"}

        # 录入每局成绩
        our_total = 0
        opp_total = 0

        for (table_num, round_num), entry in score_data.items():
            # 验证标准分
            if entry["our_points"] not in settings.valid_standard_points:
                return {
                    "success": False,
                    "message": f"无效的标准分 {entry['our_points']}，有效值为 {settings.valid_standard_points}。",
                }

            score = Score(
                match_id=match.id,
                round_num=round_num,
                table_num=table_num,
                player_id=entry["player_id"],
                our_points=entry["our_points"],
                opponent_points=entry["opponent_points"],
                recorded_at=datetime.now(),
            )
            self.db.add(score)
            our_total += entry["our_points"]
            opp_total += entry["opponent_points"]

        # 判断胜负
        if our_total > opp_total:
            result = "win"
            league_pts = 4  # 按规程：胜场得4分联赛积分
        elif our_total < opp_total:
            result = "loss"
            league_pts = 1  # 负场得1分
        else:
            result = "draw"
            league_pts = 2  # 平局得2分

        # 保存结果汇总
        match_result = MatchResult(
            match_id=match.id,
            our_total_standard=our_total,
            opponent_total_standard=opp_total,
            result=result,
            league_points=league_pts,
            recorded_at=datetime.now(),
        )
        self.db.add(match_result)
        self.db.commit()

        result_emoji = {"win": "胜", "loss": "负", "draw": "平"}.get(result, "")
        return {
            "success": True,
            "message": (
                f"【{match.round_name}】成绩已录入！\n"
                f"我方总分：{our_total}  对手总分：{opp_total}\n"
                f"结果：{result_emoji}\n"
                f"本场获得联赛积分：{league_pts}分"
            ),
            "our_total": our_total,
            "opponent_total": opp_total,
            "result": result,
            "league_points": league_pts,
        }

    def parse_score_input(self, text: str) -> dict | None:
        """
        解析成绩录入指令文本

        支持格式:
            录入 第3轮
            台1局1: 4,2  台1局2: 1,0
            台2局1: 2,4  台2局2: 0,1

        Returns:
            {"round": int, "scores": {(table, round): (our, opp)}}
            或 None（格式不匹配）
        """
        lines = text.strip().split("\n")
        if len(lines) < 2:
            return None

        # 解析轮次
        round_match = re.search(r"第(\d+)轮", lines[0])
        if not round_match:
            return None
        match_round = int(round_match.group(1))

        scores = {}
        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            # 匹配 "台1局1: 4,2" 或 "台1 局1: 4,2"
            pattern = r"台(\d)\s*局(\d)\s*[:：]\s*(\d+)\s*[,，]\s*(\d+)"
            m = re.search(pattern, line)
            if m:
                table = int(m.group(1))
                rnd = int(m.group(2))
                our = int(m.group(3))
                opp = int(m.group(4))
                scores[(table, rnd)] = {"our_points": our, "opponent_points": opp}

        if not scores:
            return None

        return {"round": match_round, "scores": scores}

    def get_team_stats(self) -> dict:
        """获取队伍总体战绩"""
        results = self.db.query(MatchResult).all()

        wins = sum(1 for r in results if r.result == "win")
        losses = sum(1 for r in results if r.result == "loss")
        draws = sum(1 for r in results if r.result == "draw")
        byes = sum(1 for r in results if r.result == "bye")

        total_league_pts = sum(r.league_points for r in results)
        total_our_std = sum(r.our_total_standard for r in results)
        total_opp_std = sum(r.opponent_total_standard for r in results)

        played = wins + losses + draws + byes

        return {
            "played": played,
            "wins": wins,
            "losses": losses,
            "draws": draws,
            "byes": byes,
            "total_league_points": total_league_pts,
            "total_our_standard": total_our_std,
            "total_opponent_standard": total_opp_std,
            "point_difference": total_our_std - total_opp_std,
        }

    def get_player_stats(self, player_id: int) -> dict:
        """获取单个选手的参赛统计"""
        player = self.db.query(Player).filter(Player.id == player_id).first()
        if not player:
            return {"message": "找不到该选手。"}

        scores = (
            self.db.query(Score)
            .filter(Score.player_id == player_id)
            .all()
        )

        if not scores:
            return {
                "name": player.name,
                "matches_played": 0,
                "total_standard_points": 0,
                "average_points": 0,
                "message": f"{player.name} 尚未参赛。",
            }

        # 统计参赛场次（去重 match_id）
        match_ids = set(s.match_id for s in scores)
        total_pts = sum(s.our_points for s in scores)
        rounds_played = len(scores)

        return {
            "name": player.name,
            "matches_played": len(match_ids),
            "rounds_played": rounds_played,
            "total_standard_points": total_pts,
            "average_points": round(total_pts / rounds_played, 2) if rounds_played else 0,
            "message": (
                f"{player.name} 的统计：\n"
                f"参赛场次：{len(match_ids)}场\n"
                f"总局数：{rounds_played}局\n"
                f"标准分总分：{total_pts}分\n"
                f"场均标准分：{round(total_pts / rounds_played, 2) if rounds_played else 0}分"
            ),
        }
