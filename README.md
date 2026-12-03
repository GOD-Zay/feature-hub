# FeatureHub · 个人自动化功能库

一款轻量级 Windows 桌面工具箱软件，将零散的 `.bat` / `.cmd` / `.ps1` / `.py` 脚本统一收纳到可视化界面中，支持**功能开关**、**后台服务启停**、**一键运行**、**参数配置**、**桌面脚本一键导入**与**实时日志输出**。

## 功能特性

- **轻量独立桌面窗口**：基于 `pywebview`（Windows 内置 WebView2），双击无黑框启动，免打包热加载新功能。
- **三种交互模式**：
  - `toggle`（开关型）：支持开启/关闭双脚本，可选 `status` 脚本自动探测系统真实状态。
  - `service`（后台服务型）：开启即后台运行并实时输出日志，关闭自动终止完整进程树。
  - `action`（一键运行型）：单次执行脚本，支持运行中随时中断。
- **桌面脚本一键导入**：内置「扫描桌面」功能，一键导入桌面现有的 `.bat` / `.cmd` / `.ps1` 脚本。
- **参数化配置**：在界面中填写自定义参数，自动以环境变量形式注入脚本。
- **实时日志与编码兼容**：自动识别 UTF-8 与 Windows GBK 输出，中文不乱码。
- **效率增强**：分类筛选、常用收藏、`Ctrl+K` 快速搜索、深/浅色主题切换、UAC 管理员提权支持。

## 环境要求

- Windows 10 / 11（内置 Edge WebView2）
- Python 3.10+

## 安装与配置

1. 克隆项目并进入目录：
   ```powershell
   git clone https://github.com/<your-username>/feature-hub.git
   cd feature-hub
   ```

2. 创建虚拟环境并安装依赖：
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -r requirements.txt
   ```

## 使用方法

- **无黑框直接启动**：双击项目根目录下的 `启动功能库.vbs`
- **命令行启动**：
  ```powershell
  .\.venv\Scripts\python.exe app.py
  ```
- **创建桌面快捷方式**：双击 `创建桌面快捷方式.bat`，在桌面生成「FeatureHub 功能库」图标，从此只需保留这一个桌面入口。

## 如何新增功能（热加载，免重启）

在 `features/` 目录下新建子文件夹（例如 `features/my_tool/`），放入 `feature.json` 与脚本文件，然后在软件左下角点击 **「↻ 刷新功能库」** 即可立即生效。

### `feature.json` 规范示例

```json
{
  "id": "my_tool",
  "name": "功能显示名称",
  "description": "一句话说明功能用途",
  "category": "系统工具",
  "icon": "terminal",
  "type": "toggle",
  "admin": false,
  "scripts": {
    "on": "on.bat",
    "off": "off.bat",
    "status": "status.bat"
  },
  "params": [
    {
      "key": "API_TOKEN",
      "label": "示例参数",
      "type": "text",
      "default": "***"
    }
  ]
}
```

### 在脚本中读取参数

界面配置的参数会自动注入为环境变量：
- `.bat`：`%MY_VAR%`
- `.ps1`：`$env:MY_VAR`
- `.py`：`os.environ["MY_VAR"]`

## 内置功能

### AI 联动
- **Antigravity 远程模式** (`toggle`)：以远程调试模式（CDP 9333）启动/关闭 Antigravity，自动检测端口状态。
- **Telegram 机器人** (`service`)：启停 Antigravity Telegram 机器人守护进程（watchdog），实时查看日志。
- **ima 监听模式** (`toggle`)：以无障碍监听模式（`--force-renderer-accessibility`）启动/关闭 `ima.copilot`，自动检测进程状态。
- **ima 笔记监听对话桥接** (`service`)：启停 ima 笔记监听与 Antigravity 双向对话服务（支持自动重启）。
- **Notion 监听模式** (`toggle`)：以无障碍监听模式（`--force-renderer-accessibility`）启动/关闭 Notion 桌面端，自动检测进程状态。
- **Notion 笔记监听对话桥接** (`service`)：1.5 秒实时轮询 Notion「监听与对话」页面，结尾输入 `==` 即可与 Antigravity 双向对话。

### 系统与网络工具
- **Windows 深色模式** (`toggle`)：一键切换 Windows 深浅色主题，启动时自动检测当前状态。
- **防息屏保活助手** (`service`)：后台保持屏幕与系统唤醒，关闭后立即恢复默认策略。
- **刷新 DNS 缓存** (`action`)：一键执行 `ipconfig /flushdns`。
- **清理用户临时文件** (`action`)：安全清理 `%TEMP%` 目录并跳过占用文件。
- **网络连通性测试** (`action` + `params`)：可自定义目标地址与次数的 Ping 测速工具。
