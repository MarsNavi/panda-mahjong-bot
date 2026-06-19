"""
队员初始化脚本

预置8名队员的基本信息。
微信ID和昵称在队员首次使用机器人时自动关联，
也可以通过管理员指令手动设置。

使用方式: python -m data.seed_players
"""

from database import init_db, get_db_direct, Player


# 队员名单
# 格式: (姓名, 微信昵称, 微信ID)
# 昵称和ID在队员首次@机器人报名时自动关联
PLAYERS = [
    ("李睿",   None, None),
    ("马江伟", None, None),
    ("吴太康", None, None),
    ("王鑫",   None, None),
    ("黄曌",   None, None),
    ("相涛",   None, None),
    ("李程",   None, None),
    ("葛睿",   None, None),
]


def seed():
    """初始化队员数据"""
    init_db()
    db = get_db_direct()

    try:
        existing = db.query(Player).count()
        if existing > 0:
            print(f"数据库已有 {existing} 名队员，跳过初始化。")
            print("如需重新初始化，请先清空 players 表。")
            return

        for name, nickname, wechat_id in PLAYERS:
            player = Player(
                name=name,
                nickname=nickname,
                wechat_id=wechat_id,
                is_active=True,
            )
            db.add(player)

        db.commit()
        print(f"成功初始化 {len(PLAYERS)} 名队员：")
        for name, _, _ in PLAYERS:
            print(f"  {name}")

        print("\n提示：请在配置中设置管理员微信ID（PANDA_ADMIN_WECHAT_IDS）")
        print("队员的微信ID可以在首次报名时自动关联，或通过数据库手动更新。")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
