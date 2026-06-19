"""
赛程初始化脚本

根据竞赛规程和抽签结果预置赛程数据。
我们是H队（四川熊猫）。

使用方式: python -m data.seed_schedule
"""

from datetime import date
from database import init_db, get_db_direct, Match

# 队伍编号
OUR_TEAM = "H"
OUR_TEAM_NAME = "四川熊猫"

# 赛程数据（根据竞赛规程 + 抽签结果）
# bye_team: 本轮轮空队伍编号（9支队伍轮流轮空）
SCHEDULE = [
    # ========== 常规赛第一阶段（9轮，固定对阵+瑞士移位）==========
    {"round_name": "常规赛第1轮",  "match_date": date(2026, 6, 25), "start_time": "13:30",
     "stage": "regular", "bye_team": "I", "is_our_bye": False},
    {"round_name": "常规赛第2轮",  "match_date": date(2026, 6, 25), "start_time": "18:30",
     "stage": "regular", "bye_team": "H", "is_our_bye": True},   # ← 我们轮空！
    {"round_name": "常规赛第3轮",  "match_date": date(2026, 6, 28), "start_time": "18:30",
     "stage": "regular", "bye_team": "G", "is_our_bye": False},
    {"round_name": "常规赛第4轮",  "match_date": date(2026, 7, 2),  "start_time": "18:30",
     "stage": "regular", "bye_team": "F", "is_our_bye": False},
    {"round_name": "常规赛第5轮",  "match_date": date(2026, 7, 5),  "start_time": "18:30",
     "stage": "regular", "bye_team": "E", "is_our_bye": False},
    {"round_name": "常规赛第6轮",  "match_date": date(2026, 7, 5),  "start_time": "13:30",
     "stage": "regular", "bye_team": "D", "is_our_bye": False},
    {"round_name": "常规赛第7轮",  "match_date": date(2026, 7, 9),  "start_time": "18:30",
     "stage": "regular", "bye_team": "C", "is_our_bye": False},
    {"round_name": "常规赛第8轮",  "match_date": date(2026, 7, 9),  "start_time": "18:30",
     "stage": "regular", "bye_team": "B", "is_our_bye": False},
    {"round_name": "常规赛第9轮",  "match_date": date(2026, 7, 16), "start_time": "13:30",
     "stage": "regular", "bye_team": "A", "is_our_bye": False},

    # ========== 常规赛第二阶段（前8名进入，2轮）==========
    {"round_name": "常规赛第二阶段第1轮", "match_date": date(2026, 7, 22), "start_time": "13:30",
     "stage": "regular", "bye_team": None, "is_our_bye": False,
     "notes": "常规赛第3/4/5/6名参赛"},
    {"round_name": "常规赛第二阶段第2轮", "match_date": date(2026, 7, 22), "start_time": "18:30",
     "stage": "regular", "bye_team": None, "is_our_bye": False,
     "notes": "根据上一轮结果确定对阵"},

    # ========== 季后赛 ==========
    {"round_name": "季后赛第1轮",  "match_date": date(2026, 7, 23), "start_time": "10:00",
     "stage": "playoff", "bye_team": None, "is_our_bye": False,
     "notes": "常规赛第3名 vs 第4名, 季后赛第1轮第1名 vs 第2名"},
    {"round_name": "季后赛第2轮",  "match_date": date(2026, 7, 23), "start_time": "18:30",
     "stage": "playoff", "bye_team": None, "is_our_bye": False,
     "notes": "决赛轮，根据上一轮结果确定对阵"},
]


def seed():
    """初始化赛程数据"""
    init_db()
    db = get_db_direct()

    try:
        # 检查是否已有数据
        existing = db.query(Match).count()
        if existing > 0:
            print(f"数据库已有 {existing} 条赛程记录，跳过初始化。")
            print("如需重新初始化，请先清空 matches 表。")
            return

        for item in SCHEDULE:
            is_bye = item.get("is_our_bye", False)
            match = Match(
                round_name=item["round_name"],
                opponent=None,  # 瑞士移位制，对阵由积分排名决定
                match_date=item["match_date"],
                start_time=item["start_time"],
                stage=item["stage"],
                is_bye=is_bye,
                bye_team=item.get("bye_team"),
                notes=item.get("notes"),
            )
            db.add(match)

        db.commit()
        print(f"成功初始化 {len(SCHEDULE)} 条赛程记录（我们是{OUR_TEAM}队 {OUR_TEAM_NAME}）：")
        for item in SCHEDULE:
            bye_mark = " [我方轮空]" if item.get("is_our_bye") else ""
            print(f"  {item['round_name']}  {item['match_date']}  {item['start_time']}{bye_mark}")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
