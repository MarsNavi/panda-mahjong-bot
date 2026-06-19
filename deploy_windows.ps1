# ======================================================
# 四川熊猫俱乐部 - Windows 一键部署脚本
# 在全新的 Windows Server 上以管理员身份运行此脚本
#
# 使用方法: 以管理员身份打开PowerShell，执行:
#   Set-ExecutionPolicy Bypass -Scope Process -Force
#   .\deploy_windows.ps1
# ======================================================

$ErrorActionPreference = "Stop"
$DeployDir = "C:\panda-bot"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  熊猫俱乐部比赛管理系统 - Windows部署" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. 安装 Python (如果没有)
Write-Host "[1/6] 检查Python..." -ForegroundColor Yellow
$pythonPath = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonPath) {
    Write-Host "  安装 Python 3.12..."
    $pythonUrl = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
    $installer = "$env:TEMP\python-installer.exe"
    Invoke-WebRequest -Uri $pythonUrl -OutFile $installer -UseBasicParsing
    Start-Process -Wait -FilePath $installer -ArgumentList "/quiet", "InstallAllUsers=1", "PrependPath=1", "Include_pip=1"
    Remove-Item $installer -Force
    # 刷新PATH
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
    Write-Host "  Python 安装完成" -ForegroundColor Green
} else {
    Write-Host "  Python 已安装: $(python --version)" -ForegroundColor Green
}

# 2. 安装微信PC版 (如果没有)
Write-Host "[2/6] 检查微信..." -ForegroundColor Yellow
$wechatPath = "C:\Program Files (x86)\Tencent\WeChat\WeChat.exe"
if (-not (Test-Path $wechatPath)) {
    $wechatPath2 = "C:\Program Files\Tencent\WeChat\WeChat.exe"
    if (-not (Test-Path $wechatPath2)) {
        Write-Host "  下载安装微信PC版..."
        $wechatUrl = "https://dldir1.qq.com/weixin/Windows/WeChatSetup.exe"
        $wechatInstaller = "$env:TEMP\WeChatSetup.exe"
        Invoke-WebRequest -Uri $wechatUrl -OutFile $wechatInstaller -UseBasicParsing
        Start-Process -Wait -FilePath $wechatInstaller -ArgumentList "/S"
        Remove-Item $wechatInstaller -Force
        Write-Host "  微信安装完成" -ForegroundColor Green
    } else {
        Write-Host "  微信已安装" -ForegroundColor Green
    }
} else {
    Write-Host "  微信已安装" -ForegroundColor Green
}

# 3. 创建项目目录并部署代码
Write-Host "[3/6] 部署项目代码..." -ForegroundColor Yellow
if (-not (Test-Path $DeployDir)) {
    New-Item -ItemType Directory -Path $DeployDir -Force | Out-Null
}

# 如果代码已经上传到服务器，跳过下载
# 这里假设代码会通过SCP或其他方式传到 C:\panda-bot
Write-Host "  项目目录: $DeployDir" -ForegroundColor Green

# 4. 创建Python虚拟环境并安装依赖
Write-Host "[4/6] 安装Python依赖..." -ForegroundColor Yellow
Set-Location $DeployDir
if (-not (Test-Path "$DeployDir\venv")) {
    python -m venv venv
}
& "$DeployDir\venv\Scripts\pip.exe" install -r "$DeployDir\requirements.txt" --quiet
& "$DeployDir\venv\Scripts\pip.exe" install wxauto --quiet
Write-Host "  依赖安装完成" -ForegroundColor Green

# 5. 初始化数据库
Write-Host "[5/6] 初始化数据库..." -ForegroundColor Yellow
Set-Location $DeployDir
& "$DeployDir\venv\Scripts\python.exe" -m data.seed_schedule
& "$DeployDir\venv\Scripts\python.exe" -m data.seed_players
Write-Host "  数据库初始化完成" -ForegroundColor Green

# 6. 创建启动脚本
Write-Host "[6/6] 创建启动脚本..." -ForegroundColor Yellow

# 创建启动批处理
$batContent = @"
@echo off
cd /d $DeployDir
call venv\Scripts\activate.bat
python main.py --wxauto
pause
"@
Set-Content -Path "$DeployDir\start.bat" -Value $batContent -Encoding UTF8

# 创建开机自启任务
$taskName = "PandaBot"
$action = New-ScheduledTaskAction -Execute "$DeployDir\venv\Scripts\python.exe" -Argument "main.py --wxauto" -WorkingDirectory $DeployDir
$trigger = New-ScheduledTaskTrigger -AtStartup
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -User "SYSTEM" -RunLevel Highest -Force | Out-Null
Write-Host "  开机自启任务已创建" -ForegroundColor Green

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  部署完成！" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "后续步骤:" -ForegroundColor Yellow
Write-Host "  1. 打开微信PC版，用独立微信号扫码登录"
Write-Host "  2. 将微信号拉进「四川熊猫俱乐部国标联赛」群"
Write-Host "  3. 运行 $DeployDir\start.bat 启动机器人"
Write-Host "  4. 在群里 @微信号 发送「帮助」测试"
Write-Host ""
Write-Host "提示: 服务器不能锁屏，否则wxauto无法工作" -ForegroundColor Red
Write-Host "  可在电源设置中关闭屏幕但不休眠" -ForegroundColor Red
