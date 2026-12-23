# 🏀 NBA Stream Desktop

Windows 桌面工具，用于查看 NBA 赛程、双方阵容和第三方直播线路，支持开赛前 **5 分钟**提醒。界面为英文，所有开赛时间按**公网 IP 对应的当地时间**显示，含夏令时。

**第一次使用**请从下面第 1 步开始。已安装依赖的用户可以直接看[日常启动](#start)或[观看比赛](#watch)。

## 1. 下载并解压

1. 准备 Windows 电脑，安装 [Python 3.13](https://www.python.org/downloads/windows/) 和 Chrome 或 Edge。安装 Python 时勾选 **Add python.exe to PATH**，保留 Tcl/Tk 组件。
2. [下载 ToolLab 源码 ZIP](https://github.com/visionZEH/ToolLab/archive/refs/heads/main.zip)，右键选择「全部解压」。压缩包包含整个工具库。
3. 打开解压后的 **ToolLab-main → NBA_Stream**。确认能看到 `nba_schedule.py` 和 `requirements.txt`。公开仓库提供源码，想直接双击启动可按文末说明自行打包。
4. 在这个文件夹的地址栏输入 `powershell`，按回车。下面的命令都在这个窗口运行。

## 2. 首次安装依赖

逐行运行以下命令。第一行应显示 Python 3.13.x，最后一行需要联网下载依赖。

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

如果找不到 `python`，先重新打开 PowerShell。若已安装 Python 启动器，可用 `py -3.13 -m venv .venv` 创建环境，再执行最后一行。无需激活虚拟环境或修改 PowerShell 执行策略。

<a id="start"></a>
## 3. 日常启动

在 **NBA_Stream** 文件夹打开 PowerShell，运行这一行即可。使用源码版时请保持终端打开。

```powershell
.\.venv\Scripts\python.exe nba_schedule.py
```

启动后会加载赛程并在后台静音检查第三方页面。**只看赛程和阵容无需等待线路检查完成。** 赛程来自 NBA.com，必要时使用 ESPN。点击日期两侧的 **‹ / ›** 切换日期，**Today** 返回当前时区的今天。点击比赛卡片，在右栏滚动查看双方名单。赛前名单可能尚未公布。

<a id="watch"></a>
## 4. 观看比赛

1. 选中比赛，查看卡片上的线路状态。距离开赛较远时，点 **Check now** 可以提前检查。
2. 出现 **HD ready** 后，点 **Watch**。按钮会显示旋转图标和 **Opening…**，表示播放器正在加载。请等 Chrome 或 Edge 播放窗口出现，不用重复点击。如果启动失败，按钮会恢复，方便重试。
3. 移动鼠标显示控制栏。按 **空格** 暂停或继续，**↑ / ↓** 调音量，**M** 静音或恢复，**F** 或双击画面切换全屏，**Esc** 退出全屏。

**Open in browser** 使用系统默认浏览器直接打开原网页，不带独立控制栏和弹窗拦截。**Copy link** 复制当前验证通过的链接。链接可能变化，失效时请点 **Refresh** 重新获取。

### Watch 灰色或没有出现怎么办？

| 界面显示 | 含义和操作 |
|---|---|
| Checking… / Checking streams | 正在检查。选中的比赛通过后即可观看，无需等其他场次。 |
| On demand / Check now | 已找到候选链接，暂缓播放检查。点 **Check now**，通过后再点 **Watch**。 |
| Not listed / No lines yet | 还没匹配到比赛或站点尚未提供线路。临近开赛时再点 **Refresh**。 |
| No HD main / Below HD | 没找到符合条件的主线路，或实际画面低于 720p。当前版本不自动切换低清线路。 |
| No video / No audio yet / Timed out | 未检测到连续画面、音频解码或检查超时。检查网络和浏览器是否可用，稍后刷新。 |
| Final | 比赛已结束，停止直播检查。 |

## 5. 关注比赛和接收提醒

- 在未开赛的比赛卡片上点 **+ Follow**。按钮变成 **Following** 表示已保存，再点一次取消。
- 例如当地时间 11:00 开赛，应用会在 10:55 发送 Windows 通知。如果在最后 5 分钟内才关注，会立即提醒一次。点击通知可返回对应比赛。
- 点击主窗口右上角的 **×** 可将窗口隐藏到系统托盘。单击托盘图标恢复窗口，右键 **Following** 查看关注列表，**Quit** 彻底退出。找不到图标时，展开任务栏右下角的隐藏图标。
- 请让电脑保持唤醒、应用保持运行，并允许 Windows 通知。程序不会自动随 Windows 启动。重启电脑后请重新打开应用。

## 6. 时区和刷新规则

启动、点击 **Refresh** 和每小时自动检测时，应用会向 [IPinfo](https://ipinfo.io/timezone) 查询公网 IP 对应的时区，失败后尝试 [IPWho](https://ipwho.is/)。服务会看到请求的公网 IP，应用不保存 IP 地址。两者都不可用时，顶部显示 **System time**，使用电脑系统时区。

顶部显示当前时区。赛程日期、开赛时间、关注列表和提醒使用同一时区，自动处理夏令时。使用 VPN 或代理时，可能显示网络出口所在地的时间。切换网络后点击 **Refresh** 即可重新识别。

每次刷新都会从 88 看球的 NBA 列表按日期和对阵寻找一条高清主线路。优先验证已关注的比赛，然后是直播中和开赛前 15 分钟内的比赛。最多同时检查两条线路。主窗口显示时约每 5 分钟自动刷新，地址未变时可复用 15 分钟内的成功结果。手动 **Refresh** 会重新验证符合条件的比赛。隐藏到托盘后暂停定时视频检查，关注提醒继续运行。

把鼠标移到刷新完成的状态文字上，可查看找链接、验证和缓存统计。计时从线路查找开始，不含最初获取赛程的时间。

**HD ready** 表示检查时检测到连续画面、至少 1280 × 720 的分辨率和音频解码，不能保证英文解说或持续可用。检查及播放可能自动点击第三方页面，仍可能出现广告或跳转。请仅观看你有权访问的内容。本项目与 NBA 无隶属关系，不提供视频文件。球队标志和球员照片从外部网站加载，相关权利归原权利人所有。

## 可选：打包成 Windows 桌面程序

完成第 2 步后，在同一目录运行以下命令。

```powershell
.\.venv\Scripts\python.exe -m PyInstaller "NBA赛程.spec"
```

打开 `dist\NBA赛程\`，双击 `NBA赛程.exe`。可右键为它创建桌面快捷方式。**移动程序时请复制整个 NBA赛程 文件夹**，保留旁边的 `_internal`。目标电脑仍需安装 Chrome 或 Edge。公开版使用系统字体和 Qt 播放图标。

## 开发与测试

在项目目录运行以下离线测试，分别检查线路筛选和分级调度。

```powershell
.\.venv\Scripts\python.exe test_discovery.py
.\.venv\Scripts\python.exe test_tiers.py
```

`test_watch.py` 使用 Chrome 和本地模拟视频检查播放控制。设计参考了 [Streamlink](https://github.com/streamlink/streamlink) 的线路解析方式和 [async-lru](https://github.com/aio-libs/async-lru) 的并发去重思路。
