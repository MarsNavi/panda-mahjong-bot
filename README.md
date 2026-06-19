# 四川熊猫国标俱乐部 - 比赛管理系统

微信群机器人，自动管理麻将俱乐部的比赛报名、成绩录入和统计。

## 功能

- **选手报名**：群内@机器人发送「报名」，先到先得，每场2人
- **成绩录入**：管理员录入每局标准分（4/2/1/0），自动计算胜负
- **赛程查询**：查看近期赛程、已赛赛程
- **战绩查询**：查看队伍总战绩、个人参赛统计
- **自动提醒**：赛前2天未报满自动提醒群内报名

## 快速开始

### 本地测试（不需要微信连接）

```bash
# 安装依赖
pip install -r requirements.txt

# 初始化赛程和队员数据
python -m data.seed_schedule
python -m data.seed_players

# 以模拟模式启动（控制台交互）
python main.py --mock
```

模拟模式下，在控制台输入指令测试：
```
>> 张三 报名
>> 李四 报名
>> 张三 查看报名
>> 张三 赛程
>> 张三 战绩
>> 张三 帮助
```

### Docker 部署（生产环境）

```bash
# 1. 复制并编辑环境变量
cp .env.example .env
vim .env

# 2. 启动服务（包括WeChatPadPro和Bot）
docker-compose up -d

# 3. 查看WeChatPadPro登录二维码
# 打开 http://服务器IP:5001 扫码登录

# 4. 初始化数据
docker exec -it panda-bot python -m data.seed_schedule
docker exec -it panda-bot python -m data.seed_players

# 5. 查看日志
docker logs -f panda-bot
```

## 指令列表

| 指令 | 说明 |
|------|------|
| 报名 | 报名下一场比赛 |
| 取消报名 | 取消当前报名 |
| 查看报名 | 查看当前比赛报名情况 |
| 赛程 | 查看近期赛程 |
| 全部赛程 | 查看完整赛程 |
| 战绩 | 查看队伍总战绩 |
| 我的统计 | 查看个人参赛统计 |
| 队员统计 | 查看全员参赛统计 |
| 帮助 | 查看所有可用指令 |

管理员指令：

| 指令 | 格式 | 说明 |
|------|------|------|
| 录入成绩 | `录入 第X轮` + 成绩明细 | 录入比赛成绩 |

成绩录入格式示例：
```
录入 第3轮
台1局1: 4,2  台1局2: 1,0
台2局1: 2,4  台2局2: 0,1
```
每组数字为「我方标准分, 对手标准分」。

## 项目结构

```
Panda/
├── main.py              # 应用入口
├── config.py            # 配置管理
├── database.py          # 数据库模型
├── bot/
│   ├── adapter.py       # 微信接入抽象层
│   ├── wechat_padpro.py # WeChatPadPro 适配器
│   ├── handler.py       # 消息路由
│   └── commands.py      # 指令处理
├── services/
│   ├── registration.py  # 报名服务
│   ├── scoring.py       # 成绩服务
│   ├── query.py         # 查询服务
│   └── reminder.py      # 定时提醒
├── data/
│   ├── seed_schedule.py # 赛程初始化
│   └── seed_players.py  # 队员初始化
├── docker-compose.yml   # Docker部署
├── Dockerfile
└── .env.example         # 环境变量模板
```

## 技术架构

- **语言**: Python 3.11+
- **Web框架**: FastAPI
- **数据库**: SQLite + SQLAlchemy
- **定时任务**: APScheduler
- **微信接入**: WeChatPadPro (Docker, iPad协议)

## 配置

通过环境变量或 `.env` 文件配置，支持参数见 `.env.example`。

主要配置项：
- `PANDA_WECHAT_API_BASE` - WeChatPadPro API 地址
- `PANDA_TARGET_GROUP_NAME` - 目标微信群名称
- `PANDA_ADMIN_WECHAT_IDS` - 管理员微信ID
- `PANDA_PLAYERS_PER_MATCH` - 每场比赛选手数（默认2）

## 注意事项

- 微信机器人存在封号风险，建议使用独立微信号
- 赛程数据需等组委会通知后手动更新 `data/seed_schedule.py`
- 建议定期备份 `panda.db` 数据库文件
