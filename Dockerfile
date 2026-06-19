FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 初始化数据库和赛程
RUN python -c "from database import init_db; init_db()"

# 启动应用
CMD ["python", "main.py"]
