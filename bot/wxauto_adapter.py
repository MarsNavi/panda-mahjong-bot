"""
wxauto 适配器实现

wxauto 通过 UIAutomation 技术控制 PC 版微信客户端，实现消息收发。
- 零封号风险（模拟人工操作，不涉及协议层）
- 需要 Windows + 微信PC版保持登录
- 不能锁屏（锁屏后UIAutomation失效）

部署方式:
1. Windows服务器安装微信PC版并登录
2. pip install wxauto
3. 运行Bot程序
"""

import asyncio
import logging
import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor

from bot.adapter import WechatAdapter, WechatMessage
from config import settings

logger = logging.getLogger(__name__)


class WxAutoAdapter(WechatAdapter):
    """wxauto 适配器 - 通过控制PC微信实现机器人功能"""

    def __init__(self):
        super().__init__()
        self._running = False
        self._wx = None  # wxauto.WeChat 实例
        self._executor = ThreadPoolExecutor(max_workers=2)
        self._last_msgs: set[str] = set()  # 已处理的消息ID（防重复）
        self._bot_name: str = ""  # 机器人微信昵称

    def _init_wxauto(self):
        """初始化wxauto连接"""
        try:
            from wxauto import WeChat
            self._wx = WeChat()
            self._bot_name = self._wx.A.CurrentUser  # 获取当前登录用户昵称
            logger.info(f"wxauto 连接成功！当前登录用户: {self._bot_name}")
            return True
        except Exception as e:
            logger.error(f"wxauto 初始化失败: {e}")
            logger.error("请确保：1) 微信PC版已登录 2) 微信窗口未最小化 3) 以管理员身份运行")
            return False

    async def start(self):
        """启动适配器"""
        self._running = True

        # 在线程池中初始化wxauto（可能有阻塞操作）
        loop = asyncio.get_event_loop()
        success = await loop.run_in_executor(self._executor, self._init_wxauto)

        if not success:
            logger.error("wxauto 初始化失败，适配器未启动")
            return

        # 启动消息监听循环
        asyncio.create_task(self._poll_messages())
        logger.info("wxauto 消息监听已启动")

    async def stop(self):
        """停止适配器"""
        self._running = False
        self._executor.shutdown(wait=False)
        logger.info("wxauto 适配器已停止")

    async def send_group_message(self, group_name: str, content: str):
        """向指定群发送消息"""
        if not self._wx:
            logger.error("wxauto 未初始化")
            return

        try:
            loop = asyncio.get_event_loop()

            def _send():
                # wxauto 发送群消息的方式：
                # 1. 先切换到目标群聊天窗口
                # 2. 然后发送消息
                self._wx.SendMsg(content, who=group_name)
                logger.info(f"已发送群消息 [{group_name}]: {content[:50]}...")

            await loop.run_in_executor(self._executor, _send)

        except Exception as e:
            logger.error(f"发送群消息失败: {e}")

    async def is_connected(self) -> bool:
        """检查微信是否在线"""
        return self._wx is not None and self._running

    async def _poll_messages(self):
        """轮询监听新消息"""
        while self._running:
            try:
                await asyncio.sleep(1)  # 每秒检查一次

                if not self.message_handler or not self._wx:
                    continue

                loop = asyncio.get_event_loop()

                def _get_messages():
                    """获取新消息（在线程池中运行）"""
                    messages = []
                    try:
                        # wxauto 获取所有未读消息
                        # GetAllMessage 获取当前聊天窗口的消息
                        # 需要遍历所有群来获取消息
                        # 这里使用 GetListenMessage 获取监听中的消息
                        all_msgs = self._wx.GetListenMessage()

                        for chat_name, msg_list in all_msgs.items():
                            for msg in msg_list:
                                # 构造消息ID去重
                                msg_id = f"{chat_name}_{msg.content}_{msg.sender}_{msg.time}"
                                if msg_id in self._last_msgs:
                                    continue
                                self._last_msgs.add(msg_id)

                                # 只保留最近100条ID防止内存泄漏
                                if len(self._last_msgs) > 100:
                                    self._last_msgs = set(list(self._last_msgs)[-50:])

                                messages.append({
                                    "chat_name": chat_name,
                                    "content": msg.content,
                                    "sender": msg.sender,
                                    "msg_type": msg.type,
                                    "time": msg.time,
                                })
                    except Exception as e:
                        logger.debug(f"获取消息异常: {e}")

                    return messages

                raw_messages = await loop.run_in_executor(self._executor, _get_messages)

                for raw in raw_messages:
                    msg = self._parse_message(raw)
                    if msg and msg.is_at_bot:
                        try:
                            reply = await self.message_handler(msg)
                            if reply:
                                await self.send_group_message(msg.group_name, reply)
                        except Exception as e:
                            logger.error(f"处理消息时出错: {e}")

            except Exception as e:
                logger.error(f"消息轮询出错: {e}")
                await asyncio.sleep(3)

    def _parse_message(self, raw: dict) -> WechatMessage | None:
        """解析wxauto消息为统一格式"""
        try:
            content = raw.get("content", "")
            sender = raw.get("sender", "")
            chat_name = raw.get("chat_name", "")
            msg_type = raw.get("msg_type", "")

            # 只处理文本消息
            if msg_type and msg_type != "friend":
                return None

            # wxauto 中，群消息的 chat_name 就是群名
            group_name = chat_name
            is_group = True  # 我们只关注群消息

            # 检查是否 @ 了机器人
            bot_at_marker = f"@{settings.team_name}"
            is_at_bot = bot_at_marker in content

            if is_at_bot:
                # 去除 @机器人 的部分
                content = re.sub(rf"@{re.escape(settings.team_name)}\s*", "", content).strip()

            return WechatMessage(
                msg_id=f"wx_{raw.get('time', time.time())}_{sender}",
                sender_id=sender,
                sender_name=sender,
                group_name=group_name,
                content=content,
                is_at_bot=is_at_bot,
                is_group=is_group,
                timestamp=raw.get("time", time.time()),
            )
        except Exception as e:
            logger.error(f"解析消息失败: {e}")
            return None

    def add_listen_chat(self, chat_name: str):
        """添加监听的聊天窗口"""
        if self._wx:
            try:
                self._wx.AddListenChat(who=chat_name)
                logger.info(f"已添加监听: {chat_name}")
            except Exception as e:
                logger.error(f"添加监听失败 [{chat_name}]: {e}")

    def remove_listen_chat(self, chat_name: str):
        """移除监听的聊天窗口"""
        if self._wx:
            try:
                self._wx.RemoveListenChat(who=chat_name)
                logger.info(f"已移除监听: {chat_name}")
            except Exception as e:
                logger.error(f"移除监听失败 [{chat_name}]: {e}")


class MockAdapter(WechatAdapter):
    """
    模拟适配器 - 用于本地测试，不需要真实微信连接

    通过控制台输入/输出模拟微信消息交互。
    """

    def __init__(self):
        super().__init__()
        self._running = False
        self.test_group = settings.target_group_name

    async def start(self):
        """启动模拟适配器"""
        self._running = True
        logger.info("模拟适配器已启动，在控制台输入消息进行测试")
        logger.info("格式: [昵称] 消息内容 （例如：张三 报名）")
        logger.info("输入 quit 退出")

        asyncio.create_task(self._console_loop())

    async def stop(self):
        self._running = False

    async def send_group_message(self, group_name: str, content: str):
        print(f"\n[Bot → {group_name}]\n{content}\n")

    async def is_connected(self) -> bool:
        return True

    async def _console_loop(self):
        """控制台交互循环"""
        while self._running:
            try:
                line = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: input(">> ").strip()
                )
                if line.lower() == "quit":
                    break

                if not line:
                    continue

                parts = line.split(maxsplit=1)
                if len(parts) < 2:
                    print("格式: [昵称] 消息内容")
                    continue

                sender_name, content = parts
                msg = WechatMessage(
                    msg_id=f"mock_{int(time.time())}",
                    sender_id=f"mock_{sender_name}",
                    sender_name=sender_name,
                    group_name=self.test_group,
                    content=content,
                    is_at_bot=True,
                    is_group=True,
                    timestamp=time.time(),
                )

                if self.message_handler:
                    reply = await self.message_handler(msg)
                    if reply:
                        await self.send_group_message(self.test_group, reply)

            except (EOFError, KeyboardInterrupt):
                break
            except Exception as e:
                logger.error(f"控制台交互出错: {e}")
