"""
微信接入抽象层 - 定义统一接口，方便切换不同的微信机器人框架
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Callable, Awaitable


@dataclass
class WechatMessage:
    """统一的微信消息结构"""
    msg_id: str            # 消息ID
    sender_id: str         # 发送者微信ID
    sender_name: str       # 发送者昵称
    group_name: str        # 群名称
    content: str           # 消息内容（去除@部分后的纯文本）
    is_at_bot: bool        # 是否@了机器人
    is_group: bool         # 是否群消息
    timestamp: float       # 消息时间戳


class WechatAdapter(ABC):
    """微信适配器基类"""

    def __init__(self):
        self.message_handler: Callable[[WechatMessage], Awaitable[str | None]] | None = None

    def on_message(self, handler: Callable[[WechatMessage], Awaitable[str | None]]):
        """注册消息处理回调"""
        self.message_handler = handler

    @abstractmethod
    async def start(self):
        """启动适配器，开始监听消息"""
        pass

    @abstractmethod
    async def stop(self):
        """停止适配器"""
        pass

    @abstractmethod
    async def send_group_message(self, group_name: str, content: str):
        """向指定群发送消息"""
        pass

    @abstractmethod
    async def is_connected(self) -> bool:
        """检查是否已连接"""
        pass
