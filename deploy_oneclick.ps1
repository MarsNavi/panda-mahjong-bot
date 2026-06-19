# ====================================================
# 四川熊猫俱乐部 - 一键部署脚本
# 在阿里云Workbench终端中以管理员身份运行
# ====================================================
$ErrorActionPreference = "Stop"
$DeployDir = "C:\panda-bot"

Write-Host "=== 熊猫俱乐部 一键部署 ===" -ForegroundColor Cyan

# 1. 安装Python
Write-Host "[1/7] 安装Python..." -ForegroundColor Yellow
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    $url = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
    $file = "$env:TEMP\python.exe"
    (New-Object Net.WebClient).DownloadFile($url, $file)
    Start-Process -Wait $file -ArgumentList "/quiet","InstallAllUsers=1","PrependPath=1","Include_pip=1"
    $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine")
}
python --version

# 2. 安装Git
Write-Host "[2/7] 安装Git..." -ForegroundColor Yellow
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    $url = "https://github.com/git-for-windows/git/releases/download/v2.47.1.windows.2/Git-2.47.1.2-64-bit.exe"
    $file = "$env:TEMP\git.exe"
    (New-Object Net.WebClient).DownloadFile($url, $file)
    Start-Process -Wait $file -ArgumentList "/VERYSILENT","/NORESTART"
    $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine")
}
git --version

# 3. 创建项目目录
Write-Host "[3/7] 创建项目..." -ForegroundColor Yellow
New-Item -ItemType Directory -Path $DeployDir -Force | Out-Null
Set-Location $DeployDir

# 4. 下载微信
Write-Host "[4/7] 安装微信..." -ForegroundColor Yellow
$wechatPath = "C:\Program Files (x86)\Tencent\WeChat\WeChat.exe"
if (-not (Test-Path $wechatPath)) {
    $url = "https://dldir1.qq.com/weixin/Windows/WeChatSetup.exe"
    $file = "$env:TEMP\WeChatSetup.exe"
    (New-Object Net.WebClient).DownloadFile($url, $file)
    Start-Process -Wait $file -ArgumentList "/S"
    Write-Host "微信安装完成，请先打开微信并扫码登录！" -ForegroundColor Red
    Write-Host "登录后回到此终端按回车继续..." -ForegroundColor Red
    Read-Host
}

# 5. 克隆代码（直接从已创建的项目复制）
Write-Host "[5/7] 部署代码..." -ForegroundColor Yellow
# 创建所有必要的Python文件
# 这里内嵌完整代码，因为git clone需要仓库
