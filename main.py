"""
四川熊猫国标俱乐部 - 比赛管理系统
应用入口
"""

import logging
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from config import settings
from database import init_db
from bot.commands import CommandHandler
from bot.handler import MessageHandler
from bot.wechat_padpro import WeChatPadProAdapter, MockAdapter
from services.reminder import ReminderService

# 尝试导入wxauto适配器（仅Windows可用）
try:
    from bot.wxauto_adapter import WxAutoAdapter
    HAS_WXAUTO = True
except ImportError:
    HAS_WXAUTO = False

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("panda_bot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# 全局组件
adapter: WeChatPadProAdapter | MockAdapter | None = None
if HAS_WXAUTO:
    adapter = adapter  # type hint placeholder

reminder_service: ReminderService | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global adapter, reminder_service

    # === 启动阶段 ===
    logger.info("=" * 50)
    logger.info("四川熊猫国标俱乐部 - 比赛管理系统 启动中...")
    logger.info("=" * 50)

    # 1. 初始化数据库
    init_db()
    logger.info("数据库已初始化")

    # 2. 初始化组件
    command_handler = CommandHandler()
    message_handler = MessageHandler(command_handler)

    # 3. 选择适配器
    use_mock = "--mock" in sys.argv
    use_wxauto = "--wxauto" in sys.argv

    if use_mock:
        adapter = MockAdapter()
        logger.info("使用模拟适配器（本地测试模式）")
    elif use_wxauto:
        if not HAS_WXAUTO:
            logger.error("wxauto 适配器不可用！请确保已安装 wxauto: pip install wxauto")
            sys.exit(1)
        adapter = WxAutoAdapter()
        logger.info("使用 wxauto 适配器（PC微信自动化模式）")
    else:
        adapter = WeChatPadProAdapter()
        logger.info(f"使用 WeChatPadPro 适配器 (API: {settings.wechat_api_base})")

    # 4. 注册消息处理器
    adapter.on_message(message_handler.handle)

    # 5. 初始化提醒服务
    async def send_to_group(text: str):
        await adapter.send_group_message(settings.target_group_name, text)

    reminder_service = ReminderService(send_callback=send_to_group)
    reminder_service.start()
    logger.info("定时提醒服务已启动")

    # 6. 启动适配器
    await adapter.start()
    logger.info("微信适配器已启动")

    logger.info("=" * 50)
    logger.info("系统启动完成！等待消息...")
    if use_mock:
        logger.info("模拟模式：在控制台输入指令进行测试")
        logger.info("格式: [昵称] 指令 （例如：张三 报名）")
    logger.info("=" * 50)

    yield

    # === 关闭阶段 ===
    logger.info("系统正在关闭...")
    if reminder_service:
        reminder_service.stop()
    if adapter:
        await adapter.stop()
    logger.info("系统已关闭")


# 创建 FastAPI 应用
app = FastAPI(
    title="Panda Bot - 四川熊猫国标俱乐部",
    description="麻将比赛管理微信机器人",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
async def root():
    return {"status": "ok", "service": "Panda Bot"}


@app.get("/health")
async def health():
    connected = False
    if adapter:
        connected = await adapter.is_connected()
    return {
        "status": "ok",
        "wechat_connected": connected,
        "adapter_type": type(adapter).__name__ if adapter else "none",
    }


def main():
    """主入口"""
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.bot_port,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
