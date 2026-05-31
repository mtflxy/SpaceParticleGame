# 太空粒子手控游戏 - 启动脚本
# 在系统 PowerShell 中运行，绕过沙盒限制

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "  太空粒子特效手控游戏" -ForegroundColor Cyan
Write-Host "  Space Particle Hand Game" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

$PYTHON_PATH = "D:/anaconda/envs/learn/python.exe"
$GAME_PATH = "d:/论文代码构建/Auto-claude-code-research-in-sleep-main/particle_game/space_hand_game.py"

if (-not (Test-Path $PYTHON_PATH)) {
    Write-Host "错误：找不到 Python 解释器：$PYTHON_PATH" -ForegroundColor Red
    Write-Host "请检查路径是否正确" -ForegroundColor Yellow
    pause
    exit 1
}

if (-not (Test-Path $GAME_PATH)) {
    Write-Host "错误：找不到游戏文件：$GAME_PATH" -ForegroundColor Red
    pause
    exit 1
}

Write-Host "正在启动游戏..." -ForegroundColor Green
Write-Host "Python: $PYTHON_PATH" -ForegroundColor Gray
Write-Host "游戏：$GAME_PATH" -ForegroundColor Gray
Write-Host ""

& $PYTHON_PATH $GAME_PATH

Write-Host ""
Write-Host "游戏已退出" -ForegroundColor Yellow
pause
