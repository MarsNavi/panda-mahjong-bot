"""
WeChatPadPro 适配器实现

基于 WeChatPadPro v861 的 REST API 对接。
API 文档: http://服务器IP:1238/docs/

关键接口:
  - GET  /login/GetLoginStatus?key=AUTH_KEY   检查登录状态
  - POST /message/SendTextMessage?key=AUTH_KEY 发送文本消息
  - POST /message/HttpSyncMsg?key=AUTH_KEY     HTTP轮询获取新消息
  - GET  /group/GroupList                      获取群列表
  - POST /group/GetChatRoomInfo                获取群详情
  - POST /webhook/Config                       配置Webhook回调
"""

import asyncio
import json
import logging
import time
import re
from typing import Any

import httpx

from bot.adapter import WechatAdapter, WechatMessage
from config import settings

logger = logging.getLogger(__name__)


class WeChatPadProAdapter(WechatAdapter):
    """WeChatPadPro 适配器"""

    def __init__(self):
        super().__init__()
        self.api_base = settings.wechat_api_base
        self.auth_key = settings.wechat_auth_key
        self.client: httpx.AsyncClient | None = None
        self._running = False
        self._group_wxid_cache: dict[str, str] = {}  # group_name -> wxid
        self._bot_wxid: str = ""  # 机器人自己的wxid

    async def _api_request(
        self, method: str, path: str, data: dict | None = None, use_auth: bool = True
    ) -> dict:
        """发送 API 请求"""
        if not self.client:
            raise RuntimeError("适配器未启动，请先调用 start()")

        url = f"{self.api_base}{path}"
        params = {}
        if use_auth and self.auth_key:
            params["key"] = self.auth_key

        try:
            if method == "GET":
                resp = await self.client.get(url, params=params, timeout=15)
            else:
                resp = await self.client.post(url, params=params, json=data or {}, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPError as e:
            logger.error(f"API 请求失败: {method} {path} - {e}")
            raise

    async def start(self):
        """启动适配器"""
        self.client = httpx.AsyncClient()
        self._running = True

        # 检查登录状态
        try:
            status = await self._api_request("GET", "/login/GetLoginStatus")
            logger.info(f"WeChatPadPro 登录状态: {status}")
        except Exception as e:
            logger.warning(f"WeChatPadPro 连接检查失败: {e}")
            logger.warning("请确保 WeChatPadPro Docker 容器已启动并完成扫码登录")

        # 获取机器人自己的wxid
        try:
            profile = await self._api_request("GET", "/user/GetProfile")
            if profile.get("Code") == 200:
                self._bot_wxid = profile.get("Data", {}).get("UserName", "")
                logger.info(f"机器人wxid: {self._bot_wxid}")
        except Exception as e:
            logger.warning(f"获取机器人Profile失败: {e}")

        # 缓存群列表
        await self._refresh_group_cache()

        # 启动消息轮询
        asyncio.create_task(self._poll_messages())

    async def stop(self):
        """停止适配器"""
        self._running = False
        if self.client:
            await self.client.aclose()
            self.client = None

    async def send_group_message(self, group_name: str, content: str):
        """向指定群发送消息"""
        try:
            # 查找群wxid
            group_wxid = self._group_wxid_cache.get(group_name)
            if not group_wxid:
                # 刷新缓存再试
                await self._refresh_group_cache()
                group_wxid = self._group_wxid_cache.get(group_name)
                if not group_wxid:
                    logger.error(f"找不到群「{group_name}」的wxid，请确认机器人在该群中")
                    return

            result = await self._api_request("POST", "/message/SendTextMessage", {
                "Wxid": group_wxid,
                "Content": content,
            })
            if result.get("Code") == 200:
                logger.info(f"已发送群消息 [{group_name}]: {content[:50]}...")
            else:
                logger.error(f"发送群消息失败: {result}")
        except Exception as e:
            logger.error(f"发送群消息失败: {e}")

    async def is_connected(self) -> bool:
        """检查是否在线"""
        try:
            status = await self._api_request("GET", "/login/GetLoginStatus")
            # 通常 Code=200 且 Data 中有在线信息
            return status.get("Code") == 200
        except Exception:
            return False

    async def _refresh_group_cache(self):
        """刷新群列表缓存"""
        try:
            result = await self._api_request("GET", "/group/GroupList")
            if result.get("Code") == 200:
                groups = result.get("Data", [])
                if isinstance(groups, list):
                    for g in groups:
                        name = g.get("NickName", "") or g.get("name", "")
                        wxid = g.get("UserName", "") or g.get("wxid", "")
                        if name and wxid:
                            self._group_wxid_cache[name] = wxid
                logger.info(f"群列表已缓存，共 {len(self._group_wxid_cache)} 个群")
        except Exception as e:
            logger.warning(f"刷新群列表缓存失败: {e}")

    async def _poll_messages(self):
        """HTTP轮询获取新消息"""
        while self._running:
            try:
                await asyncio.sleep(2)

                if not self.message_handler:
                    continue

                # 使用 HttpSyncMsg 接口轮询新消息
                result = await self._api_request("POST", "/message/HttpSyncMsg", {})

                if result.get("Code") != 200:
                    continue

                messages = result.get("Data", [])
                if not isinstance(messages, list):
                    # 有时候Data可能是单条消息
                    messages = [messages] if isinstance(messages, dict) else []

                for raw_msg in messages:
                    msg = self._parse_message(raw_msg)
                    if msg and msg.is_at_bot:
                        try:
                            reply = await self.message_handler(msg)
                            if reply:
                                await self.send_group_message(msg.group_name, reply)
                        except Exception as e:
                            logger.error(f"处理消息时出错: {e}")

            except Exception as e:
                logger.error(f"轮询消息时出错: {e}")
                await asyncio.sleep(5)

    def _parse_message(self, raw: dict) -> WechatMessage | None:
        """解析原始消息为统一格式"""
        try:
            # WeChatPadPro HttpSyncMsg 消息格式
            content = raw.get("Content", "") or raw.get("content", "")
            from_wxid = raw.get("FromUserName", "") or raw.get("from_wxid", "")
            to_wxid = raw.get("ToUserName", "") or raw.get("to_wxid", "")
            msg_type = raw.get("MsgType", raw.get("msg_type", 0))

            # 只处理文本消息 (MsgType=1)
            if msg_type != 1:
                return None

            # 判断是否群消息（群消息FromUserName包含@chatroom或者在群列表缓存中）
            is_group = False
            group_name = ""
            sender_wxid = from_wxid
            sender_name = from_wxid

            # 群消息的FromUserName是群wxid，实际发送者在content中
            if "@chatroom" in from_wxid:
                is_group = True
                # 查找群名
                for name, wxid in self._group_wxid_cache.items():
                    if wxid == from_wxid:
                        group_name = name
                        break
                if not group_name:
                    group_name = from_wxid  # fallback

                # 群消息中，实际发送者的wxid在content的第一行
                # 格式: "发送者wxid:\n消息内容"
                if ":\n" in content:
                    parts = content.split(":\n", 1)
                    sender_wxid = parts[0]
                    content = parts[1] if len(parts) > 1 else ""

            # 检查是否 @ 了机器人
            bot_at_marker = f"@{settings.team_name}"
            is_at_bot = bot_at_marker in content

            if is_at_bot:
                # 去除 @机器人 及其后面的空格
                content = re.sub(rf"@{re.escape(settings.team_name)}\s*", "", content).strip()

            return WechatMessage(
                msg_id=raw.get("MsgId", raw.get("msg_id", str(time.time()))),
                sender_id=sender_wxid,
                sender_name=sender_name,
                group_name=group_name,
                content=content,
                is_at_bot=is_at_bot,
                is_group=is_group,
                timestamp=raw.get("CreateTime", raw.get("timestamp", time.time())),
            )
        except Exception as e:
            logger.error(f"解析消息失败: {e}", exc_info=True)
            return None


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

        import asyncio
        asyncio.create_task(self._console_loop())

    async def stop(self):
        self._running = False

    async def send_group_message(self, group_name: str, content: str):
        print(f"\n[Bot → {group_name}]\n{content}\n")

    async def is_connected(self) -> bool:
        return True

    async def _console_loop(self):
        """控制台交互循环"""
        import asyncio

        while self._running:
            try:
                # 在异步环境中使用 run_in_executor 读取控制台输入
                line = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: input(">> ").strip()
                )
                if line.lower() == "quit":
                    break

                if not line:
                    continue

                # 解析输入: "昵称 消息内容"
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
