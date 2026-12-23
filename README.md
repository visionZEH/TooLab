# ToolLab

这里收录了我自己写的 Windows 小工具。目前有两个，一个用来解决 PS5 手柄连接电脑后的声音和震动问题，另一个用来查 NBA 赛程、设置开赛提醒和看直播。

点击下面的工具名称，就能看到对应的安装步骤和使用说明。两个工具可以分别安装。

## [🎮 PS_DualSound](PS_DualSound/)

如果你用 DualSense 手柄在电脑上玩游戏，想用音箱播放游戏声音，同时保留手柄震动，可以使用这个工具。

用 USB 连接时，它能保留游戏原生的触觉反馈。用蓝牙连接时，它会根据游戏声音产生震动。如果你想体验游戏专门为 DualSense 设计的触觉效果，请使用 USB 连接。

## [🏀 NBA Stream Desktop](NBA_Stream/)

打开应用就能查看当天的 NBA 赛程。比赛时间会根据公网 IP 所在的时区自动换算。点击一场比赛，可以查看双方的球员名单。

想看某场比赛时，点 **+ Follow**，让应用在系统托盘里运行。开赛前 5 分钟，Windows 会弹出提醒。如果应用找到了可用的第三方直播链接，点 **Watch** 就能在浏览器里观看。

## Contributors

- [@visionZEH](https://github.com/visionZEH) — ToolLab 作者，负责工具设计、开发与维护。
- [OpenAI Codex](https://openai.com/codex/) — AI 编程助手，协助开发和测试 NBA Stream Desktop，并整理工具使用说明。

## 许可协议

[MIT](LICENSE)
