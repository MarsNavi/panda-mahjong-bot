"""
数据库模型定义和初始化
"""

from datetime import date, datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Boolean, Date,
    DateTime, ForeignKey, UniqueConstraint, CheckConstraint, Text
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session

from config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},  # SQLite 需要
    echo=False,
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


class Player(Base):
    """队员"""
    __tablename__ = "players"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, comment="姓名")
    nickname = Column(String(100), nullable=True, comment="微信昵称")
    wechat_id = Column(String(100), nullable=True, unique=True, comment="微信ID")
    is_active = Column(Boolean, default=True, comment="是否在册")
    created_at = Column(DateTime, default=datetime.now)

    registrations = relationship("Registration", back_populates="player")
    scores = relationship("Score", back_populates="player")

    def __repr__(self):
        return f"<Player {self.name}>"


class Match(Base):
    """赛程"""
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True, autoincrement=True)
    round_name = Column(String(100), nullable=False, comment="轮次名称，如'常规赛第1轮'")
    opponent = Column(String(100), nullable=True, comment="对手队名")
    match_date = Column(Date, nullable=False, comment="比赛日期")
    start_time = Column(String(10), default="18:30", comment="开赛时间")
    stage = Column(String(20), default="regular", comment="阶段: regular/playoff")
    is_bye = Column(Boolean, default=False, comment="是否轮空")
    bye_team = Column(String(10), nullable=True, comment="本轮轮空队伍编号")
    notes = Column(Text, nullable=True, comment="备注")
    created_at = Column(DateTime, default=datetime.now)

    registrations = relationship("Registration", back_populates="match")
    scores = relationship("Score", back_populates="match")
    result = relationship("MatchResult", back_populates="match", uselist=False)

    def __repr__(self):
        return f"<Match {self.round_name} {self.match_date}>"


class Registration(Base):
    """报名记录"""
    __tablename__ = "registrations"
    __table_args__ = (
        UniqueConstraint("match_id", "player_id", name="uq_match_player"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(Integer, ForeignKey("matches.id"), nullable=False)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False)
    table_num = Column(Integer, nullable=True, comment="台号 1/2")
    seat = Column(String(10), nullable=True, comment="座位：东/南/西/北")
    registered_at = Column(DateTime, default=datetime.now)

    match = relationship("Match", back_populates="registrations")
    player = relationship("Player", back_populates="registrations")


class Score(Base):
    """每局成绩"""
    __tablename__ = "scores"
    __table_args__ = (
        UniqueConstraint(
            "match_id", "round_num", "table_num", "player_id",
            name="uq_match_round_table_player"
        ),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(Integer, ForeignKey("matches.id"), nullable=False)
    round_num = Column(Integer, nullable=False, comment="局号 1/2")
    table_num = Column(Integer, nullable=False, comment="台号 1/2")
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False)
    our_points = Column(Integer, nullable=False, comment="我方选手标准分")
    opponent_points = Column(Integer, nullable=False, comment="对手标准分")
    recorded_at = Column(DateTime, default=datetime.now)

    match = relationship("Match", back_populates="scores")
    player = relationship("Player", back_populates="scores")


class MatchResult(Base):
    """比赛结果汇总"""
    __tablename__ = "match_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    match_id = Column(Integer, ForeignKey("matches.id"), unique=True, nullable=False)
    our_total_standard = Column(Integer, default=0, comment="我方标准分总和")
    opponent_total_standard = Column(Integer, default=0, comment="对手标准分总和")
    result = Column(String(10), comment="结果: win/loss/draw/bye")
    league_points = Column(Integer, default=0, comment="本场获得联赛积分")
    recorded_at = Column(DateTime, default=datetime.now)

    match = relationship("Match", back_populates="result")


def init_db():
    """创建所有表"""
    Base.metadata.create_all(bind=engine)


def get_db() -> Session:
    """获取数据库session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_direct() -> Session:
    """直接获取数据库session（非generator，用于非web场景）"""
    return SessionLocal()
