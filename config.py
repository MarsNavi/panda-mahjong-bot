"""
四川熊猫国标俱乐部 - 比赛管理系统配置
"""

from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    """应用配置，支持环境变量覆盖"""

    # 项目基础路径
    base_dir: Path = Path(__file__).parent

    # 数据库
    database_url: str = "sqlite:///./panda.db"

    # WeChatPadPro 配置
    wechat_api_base: str = "http://localhost:1238"
    wechat_auth_key: str = ""  # WeChatPadPro 授权码

    # 目标微信群名称（机器人只响应这个群的消息）
    target_group_name: str = "四川熊猫俱乐部国标联赛"

    # 管理员微信ID列表（逗号分隔，可以多个管理员）
    admin_wechat_ids: str = ""

    # 队伍名称
    team_name: str = "四川熊猫"

    # 每场比赛需要的选手数
    players_per_match: int = 2

    # 每场比赛的局数
    rounds_per_match: int = 2

    # 标准分可选值
    valid_standard_points: list[int] = [0, 1, 2, 4]

    # 提醒时间设置
    reminder_days_before: int = 2       # 赛前几天开始提醒
    reminder_hour_early: int = 18       # 赛前2天提醒时间（小时）
    reminder_hour_final: int = 12       # 赛前1天最终提醒时间（小时）

    # Bot服务端口
    bot_port: int = 8000

    @property
    def admin_ids_list(self) -> list[str]:
        if not self.admin_wechat_ids:
            return []
        return [x.strip() for x in self.admin_wechat_ids.split(",") if x.strip()]

    class Config:
        env_file = ".env"
        env_prefix = "PANDA_"


settings = Settings()
