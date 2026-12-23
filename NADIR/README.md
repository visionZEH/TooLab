# NADIR / 星下点

中文 | [English](README.en.md)

![NADIR 运行动图：扫描开场、云的移动、中间的信息和红外热力图](images/nadir.webp)

把你所在地上空的近实时卫星云图变成 Windows 桌面壁纸。画面嵌在桌面图标后面，每 10 分钟检查一次有没有新图。

- 鼠标移到屏幕中心，显示天气、24 小时温度、风、空气质量、即将经过头顶的卫星和它的星下点。滚动滚轮可以切换，并停在选中的那一项。点击空白处关闭，鼠标离开中心再回来会重新打开。
- 鼠标移到云上的小十字，查看这片云的速度、方向和走过的路径，画面同时换成同一时刻的红外热力图。
- 桌面图标会有淡淡的阴影。程序只读取图标的位置和形状，不读取文件名。

## 画面

<p>
  <img src="images/scan.jpg" width="49%" alt="扫描开场">
  <img src="images/clouds.jpg" width="49%" alt="平时的画面，十字标记可以查看的云">
  <img src="images/weather.jpg" width="49%" alt="天气">
  <img src="images/day.jpg" width="49%" alt="未来 24 小时温度">
  <img src="images/satellite.jpg" width="49%" alt="即将经过头顶的卫星">
  <img src="images/nadir.jpg" width="49%" alt="卫星的星下点">
  <img src="images/air.jpg" width="49%" alt="空气质量">
  <img src="images/infrared.jpg" width="49%" alt="悬停在云上时的红外热力图">
</p>

图中的位置是东京。

## 安装

需要 Windows 10/11、[.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0)、Python 3 和 Microsoft Edge WebView2 Runtime。

```powershell
pip install -r requirements.txt
dotnet publish host -c Release -o app
.\app\NADIR.exe
```

第一次运行要下载 14 小时的云图，大约需要两分钟。在系统托盘的 NADIR 图标上点右键，可以重播开场、立即更新、切换中英文、设置开机启动或退出。

## 位置与隐私

<img src="images/prompt.png" width="450" alt="首次运行的定位和免责提示窗">

第一次运行时，程序会用英文提示窗问你要不要定位。界面默认是英文，可以在托盘菜单的 Language 里换成中文。

- **同意**：你的公网 IP 会发送一次给外部服务 [ipwho.is](https://ipwho.is/)，用来估算你所在的城市。结果可能不准，例如使用 VPN 时。NADIR 不保存 IP。
- **不同意**：不会查询 IP 所在的城市，先显示东京。

城市名和坐标只存在你电脑上的 `data/place.json` 里，其中坐标会发给 Open-Meteo 用来获取天气。和访问任何网站一样，下载云图、天气和轨道数据时，对应的服务也能看到你的 IP。

以后想重新定位，在托盘菜单选 Find my city by IP address（中文菜单是“按 IP 定位城市”）。想手动指定，退出程序，修改 `data/place.json` 里的名称和经纬度，再重新打开。云图来自向日葵 9 号，只适用于亚太地区；定位到范围以外时，位置不会改变，第一次运行则显示东京。

## 免责声明

> The pictures, weather, air quality and satellite positions are for viewing only. They may be late, missing or wrong, and come without any warranty. Do not rely on them for navigation, aviation, emergencies, health or other safety decisions.

云图、天气、空气质量和卫星位置仅供观赏参考，可能延迟、缺失或有误，不提供任何保证。请勿用于航行、航空、防灾、健康等安全决策，这类信息请以当地官方机构发布的为准。NADIR 是个人项目，与下列数据提供方没有从属或合作关系。

## 数据来源

- 云图与红外图：Himawari-9，经 [CIRA SLIDER](https://slider.cira.colostate.edu/) 获取。通常比实际时间晚 20 到 50 分钟。这不是官方开放接口，以后可能会变。
- 天气与空气质量：[Open-Meteo](https://open-meteo.com/)，免费用于非商业用途。
- 卫星轨道与发射信息：[CelesTrak](https://celestrak.org/)。
