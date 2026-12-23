# NADIR / 星下点

把你所在地上空的近实时卫星云图变成 Windows 桌面壁纸。画面嵌在桌面图标后面，每 10 分钟检查一次有没有新图。

- 鼠标移到屏幕中心，显示天气、24 小时温度、风、空气质量、即将经过头顶的卫星和它的星下点。滚动滚轮可以切换，并停在选中的那一项。点击空白处关闭，鼠标离开中心再回来会重新打开。
- 鼠标移到云上的小十字，查看这片云的速度、方向和走过的路径，画面同时换成同一时刻的红外热力图。
- 桌面图标会有淡淡的阴影。程序只读取图标的位置和形状，不读取文件名。

## 安装

需要 Windows 10/11、[.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0)、Python 3 和 Microsoft Edge WebView2 Runtime。

```powershell
pip install -r requirements.txt
dotnet publish host -c Release -o app
.\app\NADIR.exe
```

第一次运行要下载 14 小时的云图，大约需要两分钟。在系统托盘的 NADIR 图标上点右键，可以重播开场、立即更新、切换中英文、设置开机启动或退出。

## 更改位置

默认位置是东京。先运行一次，然后退出程序，修改 `data/place.json` 里的名称和经纬度，再重新打开。云图来自向日葵 9 号，只适用于亚太地区。

## 数据来源

- 云图与红外图：Himawari-9，经 [CIRA SLIDER](https://slider.cira.colostate.edu/) 获取。通常比实际时间晚 20 到 50 分钟。这不是官方开放接口，以后可能会变。
- 天气与空气质量：[Open-Meteo](https://open-meteo.com/)，免费用于非商业用途。
- 卫星轨道与发射信息：[CelesTrak](https://celestrak.org/)。
