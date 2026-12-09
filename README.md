# Remote Desktop (Ubuntu 18.04 Compatible Branch)

跨平台远程桌面控制，本分支面向 **Ubuntu 18.04**（glibc 2.27）：默认使用 **PySide2 / Qt5**。

设计说明见 [docs/AGENTS.md](./docs/AGENTS.md)。Python 包布局见 [zlink/README.md](./zlink/README.md)。

## 系统要求（Ubuntu 18.04）

| 项 | 要求 |
|----|------|
| OS | Ubuntu 18.04 LTS |
| Python | **3.8+**（推荐 deadsnakes 的 3.8） |
| GUI | PySide2 5.15.x（Qt5） |
| 字体 | `fonts-noto-cjk` 或 `fonts-wqy-microhei` |

> 现代系统（Python ≥ 3.11）会自动走 PySide6 回退，代码同一套（`qt_bind.py`）。

## Ubuntu 18.04 安装

```bash
sudo apt update
sudo apt install -y software-properties-common
sudo add-apt-repository -y ppa:deadsnakes/ppa
sudo apt update
sudo apt install -y python3.8 python3.8-venv python3.8-dev \
  libxcb-xinerama0 libxkbcommon-x11-0 libgl1-mesa-glx \
  fonts-noto-cjk

cd remote
python3.8 -m venv .venv
source .venv/bin/activate
pip install -U pip setuptools wheel
pip install -r requirements-ubuntu1804.txt

python main.py
```

若中文显示异常：

```bash
sudo apt install -y fonts-noto-cjk
# 或
sudo apt install -y fonts-wqy-microhei
```

## 功能

- Qt 设备管理界面（中英文、主题切换）
- 本机远控开关 / 设备卡片列表 / 在线探测
- 远程画面防闪烁合帧渲染
- 键鼠控制
- **剪贴板同步**：文字/文件（分块传输，默认无单文件大小上限）
- **远程文件传输**：独立通道互传文件（256KiB 分块，默认无单文件大小上限），保存到 `Downloads/ZLink`
- **远程终端**：类似 SSH，可从主界面直接连接交互式 shell（PTY），无需先开远程桌面

### 会话权限与连接工具

- 在被控端「设置」中分别配置远程键鼠、剪贴板、文件传输和终端。关闭键鼠即可只观看画面。保存权限变更后，当前连接会断开，重连后按新权限进入。
- 被控端托盘菜单显示当前连接数量和来源地址。选择「断开连接并关闭远控」会同时结束桌面与独立终端会话。
- 在远程窗口的工具菜单查看往返延迟、接收帧率、画面码率、JPEG 质量和缩放比例。连接失败时显示具体原因。
- 被控端连接了多台显示器时，在同一菜单下选择「远程显示器」即可切换。

### 文件传输怎么用

| 方向 | 操作 |
|------|------|
| 控制端 → 被控端 | 远程窗口顶部滑出条点「发送文件」 |
| 控制端 ← 被控端 | 远程窗口顶部滑出条点「浏览远程文件」，浏览并下载 |

- **拖拽上传**：从本机文件管理器把文件拖到远程画面，或拖到「浏览远程文件」的列表。一次拖入多个文件会依次上传。
- **拖拽下载**：在「浏览远程文件」中把远程文件拖到列表下方的本机下载区域。

接收/下载的文件默认落在用户下载目录下的 `ZLink` 文件夹。在远程窗口选择「工具 → 文件传输任务」查看进度、取消，或在重连后选择「重试 / 继续」。

两端均为新版时，上传和下载会校验 SHA-256；断线后可在同一远程窗口重试并从已保存位置继续。关闭远程窗口会清理本地未完成的下载；停止被控端远控会清理尚未完成的上传。被控端保留未完成上传最多 30 分钟。连接旧版时，重试从头传输。

### 远程终端怎么用

| 入口 | 操作 |
|------|------|
| 设备卡片 | 点「终端」直接连接（不打开远程桌面） |
| 快速连接 | 填 IP / 验证码后点「终端」 |
| 右键菜单 |「终端」 |

Windows 被控端需安装 `pywinpty`；Linux/macOS 使用系统 PTY。终端会话与远程桌面可并行。

### 剪贴板怎么用

| 操作 | 说明 |
|------|------|
| 自动同步 | 任一端复制后，约 0.5s 内同步到另一端系统剪贴板 |
| 远程窗口内 `Ctrl+V` | 先把**本机**剪贴板推到被控端，再在被控端粘贴 |
| `Ctrl+Alt+C`（远程窗口内） | **强制推送**：把本机剪贴板推到对方 |
| `Ctrl+Alt+V`（远程窗口内） | **强制拉取**：向对方要剪贴板并写入本机 |

用法：在**本机**其它窗口 `Ctrl+C` 复制 → 点进远程画面 → `Ctrl+V` 粘贴到对方。  
被控端须用 GUI「开启远控」；两端都要协议 v2。

### 局域网唤醒与远程登录

1. 在设备卡片右键选择「编辑」，填入被控端有线网卡的 MAC 地址。被控端需在 BIOS/UEFI 和系统网卡设置中启用 Wake-on-LAN。
2. 如需锁屏或无人登录时连接，先在被控端启用 Windows 远程桌面（专业版、企业版或教育版）或 Linux xrdp，然后在设备设置里填入远程登录端口（通常是 `3389`）。
3. 设备休眠时，右键选择「唤醒」。卡片会等待对应 TCP 端口就绪，最多 60 秒。若只配置了 MAC，等待 ZLink 端口；配置了 RDP 时，等待 RDP 端口。端口就绪后可右键选择「远程登录（RDP）」，由 Windows 的远程桌面连接或 Linux 上安装的 FreeRDP 提示登录。

唤醒包发往控制端所在的局域网广播域，跨网唤醒需要目标网段内的设备代发。关机唤醒取决于硬件、网卡供电和关机方式。xrdp 通常建立独立的远程图形会话，本地屏幕上已打开的窗口可能不会出现在远程会话中。现有「远程控制」继续共享当前桌面。

## 使用

```bash
python main.py          # GUI
python main.py host ... # CLI 被控
python main.py client --host <IP> --password <code>
```

主题：设置 → 主题（浅色 / 深色 / 森绿），立即生效并写入本地配置。

## MCP 接入 AI 助手

ZLink 提供本地 stdio MCP 服务。AI 助手可以读取被控端默认显示器的截图，移动、单击、双击、拖动或滚动鼠标，发送按键、组合键和文本。

1. 在被控电脑开启 ZLink 的本机远控，并在设置中启用「允许远程键鼠」。
2. 在运行 AI 助手的 Windows 电脑上安装 ZLink。安装包会将 `zlink-mcp.exe` 放在 `ZLink.exe` 同一目录，默认是 `C:\Program Files\ZLink`。可执行文件已包含运行环境。
3. 在支持本地 stdio 的 MCP 客户端中添加服务器。以下示例使用 `mcpServers` 格式。将 `command` 改为实际安装路径，`--host` 填被控端 IP。同一台电脑运行时填 `127.0.0.1`。默认端口是 `5959`，可通过 `--port` 指定。

   ```json
   {
     "mcpServers": {
       "zlink": {
         "command": "C:/Program Files/ZLink/zlink-mcp.exe",
         "args": ["--host", "192.168.1.20"],
         "env": {
           "ZLINK_MCP_PASSWORD": "被控端的连接验证码"
         }
       }
     }
   }
   ```

AI 助手会根据配置自动启动 `zlink-mcp.exe`。可先用 `desktop_status` 查看连接、会话占用、输入权限和最近一帧的时间（Unix 秒）。新版被控端可在不占用桌面会话的情况下返回状态。

- `list_monitors` 列出显示器编号、尺寸和位置。用 `screenshot(monitor=编号)` 抓取对应屏幕，结果包含 JPEG 和其显示器编号、像素尺寸。鼠标工具使用相同的 `monitor` 参数，默认值为 `0`。坐标从左上角 `(0, 0)` 到右下角 `(1, 1)`。
- `paste_text` 将文本写入被控端剪贴板并向当前焦点发送粘贴快捷键。适用于网址、中文和多行文本，需要在被控端 GUI 中启用键鼠和剪贴板权限，并会替换被控端的剪贴板内容。
- `list_windows` 列出 Windows 被控端可见的窗口，包括标题、程序名、窗口 ID 和焦点状态。用 `focus_window` 按 ID 或唯一匹配的标题或程序名激活现有窗口。需要键鼠权限。若 Windows 拒绝切换前台，工具会返回错误。

粘贴和窗口工具需要升级被控端。键鼠和粘贴工具返回的是发送结果，可以用截图确认应用实际响应。

首次操作时建立 ZLink 会话。如果被控端报告 `busy`，请关闭正在使用该设备的查看窗口或让另一个助手调用 `disconnect`。使用完毕后调用 `disconnect` 可释放会话，退出 MCP 进程也会断开。MCP 进程的 stdio 在本地运行，连接被控端时使用 ZLink 原有的 TCP 协议，请在本机或可信网络内使用。

从源码运行时，使用 Python 3.10+ 执行 `python -m pip install -r requirements-mcp.txt`，再让客户端启动 `python main.py mcp --host <被控端 IP>`。

## 打包可执行文件 / 安装包

在**目标平台本机**打包（PyInstaller 交叉编译 Qt 应用不可靠）：

| 平台　　　　　　　　　　| 脚本　　　　　　　　　　　　　　　　　　　　　　　　　　　　　　　　 |
| -------------------------| ----------------------------------------------------------------------|
| Windows　　　　　　　　 | `powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1` |
| Linux（二进制）　　　　 | `bash scripts/build_linux.sh`　　　　　　　　　　　　　　　　　　　　|
| Ubuntu/Debian（`.deb`） | `bash scripts/build_deb.sh`　　　　　　　　　　　　　　　　　　　　　|
| macOS　　　　　　　　　 | `bash scripts/build_macos.sh`　　　　　　　　　　　　　　　　　　　　|

### Windows 安装包（推荐）

Windows 打包机需要 Python 3.10 或更新版本。默认生成：

1. 应用目录：`dist/ZLink/ZLink.exe` 与 `dist/ZLink/zlink-mcp.exe`
2. 安装包：`dist/ZLink-Setup-<version>.exe`（Inno Setup）

```powershell
# 若尚未安装 Inno Setup 6，可让脚本自动安装：
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -InstallInnoSetup

# 或先手动安装：
winget install --id JRSoftware.InnoSetup -e
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
```

只要应用目录、不要安装包：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -NoInstaller
```

便携版输出两个独立可执行文件 `dist/ZLink.exe` 和 `dist/zlink-mcp.exe`：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1 -NoInstaller -OneFile
```

### Ubuntu / Debian 安装包（`.deb`）

在 Ubuntu 本机执行（推荐与目标系统同版本，例如 18.04）：

```bash
sudo apt update
sudo apt install -y dpkg-dev python3-venv
# 若按上文装过运行依赖，可跳过；打包机仍需 Qt/X11 相关库

bash scripts/build_deb.sh
```

产物：

1. 应用目录：`dist/ZLink/ZLink`
2. 安装包：`dist/zlink_<version>_<arch>.deb`

安装 / 卸载：

```bash
sudo apt install ./dist/zlink_*.deb
# 或
sudo dpkg -i ./dist/zlink_*.deb && sudo apt-get install -f -y

sudo apt remove zlink
```

安装后可从应用菜单启动 **ZLink**，或命令行运行 `zlink`。  
若已有 `dist/ZLink`、只想重打 deb：

```bash
DEB_ONLY=1 bash scripts/build_deb.sh
# 等价：python scripts/build.py --deb-only
```

### 通用入口

```bash
pip install -r requirements.txt -r requirements-build.txt
python scripts/build.py --clean
# Windows 安装包：
python scripts/build.py --clean --installer
# Ubuntu/Debian 安装包：
python scripts/build.py --clean --deb
```

调试 CLI 可加 `--console` 保留终端窗口。

## 与主分支差异

| | 本分支 `compat/remote-ubuntu-18.04` | 现代分支（PySide6） |
|--|--|--|
| Qt | PySide2 优先 | PySide6 |
| Python | ≥3.8 | ≥3.10 |
| glibc | 2.27 OK | 通常要 ≥2.28 |

## 许可证

本项目采用 [MIT License](./LICENSE) 开源。你可以自由使用、修改和分发本软件，但需保留版权声明与许可全文。

## 限制

- 仅直连 TCP，无公网中继
- 传输未加密
- Ubuntu 18.04 已 EOL，仅作兼容维护
