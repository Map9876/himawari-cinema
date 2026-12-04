# Himawari-9 三维运镜原型：流程验证与结论（2026-12-04）

用户要求：按 storm-chasers.cn 的「Himawari9 真彩色云图」视频流程尝试：官网下载真彩色 → 渲染 → 贴球面 → 自主运镜。

## 一、已完成的可行流程

1. **数据源（已验证）**：NICT `https://himawari8.nict.go.jp/img/D531106/{n}d/550/{YYYY}/{MM}/{DD}/{HHMMSS}_{x}_{y}.png`
   - `1d` = 单张 550×550 完整圆盘；`4d` = 4×4 分块，每块 550px，拼成 **2200×2200**。
   - 本次下载 2026-12-04 03:00 UTC 的 4d 图，16 块全部 200，Python/Pillow 拼接成功（`docs/assets/himawari/himawari-2200.png`，6.8MB）。
   - 图片为**真彩色地球视图**，能看到西太平洋云系、澳大利亚（红色区域，疑似山火烟霾/气溶胶）、海洋和陆地纹理。
2. **运镜原型（已验证）**：`site/himawari-demo/index.html`，Three.js 0.180 + `THREE.Sprite`（billboard）+ 星点背景 + HUD；
   - 12 秒相机从 Z=26 推近到 Z=8，easeOutCubic，sprite 轻微旋转和放大；
   - 本地 `python3 -m http.server 5600 --directory site/himawari-demo`；
   - 桌面浏览器实测 0 console error，起始/结束帧截图在 `test/shots/v9/himawari-demo-1.png` / `-2.png`。

## 二、关键发现：NICT 这张图不是「原始观测数据」

这张图**已经渲染成球面效果图**：自带明暗渐变、大气蓝色边缘、圆盘外透明。看第一帧很像从宇宙看地球，但它本质是「已经贴好球的一张图」。

所以直接贴到 Three.js 球体上会**二次变形**；当前 billboard 原型推近时（第二帧）暴露了问题：只是整张图放大，没有真实球面透视、边缘弧度和地表旋转。

**这正是用户想要区分的「看起来像」与「真球面」的差别。**

## 三、要真球面，必须换数据源

真球面渲染需要「未渲染的全圆盘原始云图」或「等距柱状投影（equirectangular）贴图」：

- JMA 官方 `data.jma.go.jp/mscweb/.../fldk/...` 的猜测路径全部 404（页面结构已变），需要重新找现行 URL；
- 已找到可参考的下载脚本：
  - `acolite/acolite` → `acolite/himawari/query_download.py`
  - `jpcopela/earth-now` → `satellites.py`
  - `Jay-Pandya-3004/geosat-mosaic` → `backend/src/global_mosaic/acquisition/himawari.py`
  - `pranshukesavmishra/neurasat-isro-ps12` → `src/download_himawari.py`
- 下一步：读其中一个脚本拿到实际 data URL 规律，取原始 Disk 数据 → 提取 RGB 通道合成真彩色 → 作为球面纹理贴在 Three.js `SphereGeometry` 上 → 相机绕球/推近运镜。

## 四、对 storm-chasers 视频里「夜光 + 植被 + 彩色」的判断

Himawari 真彩色本身**没有夜间城市灯光和植被彩色**；那些来自叠加底图：

- 夜光：VIIRS Black Marble / NASA Earth at Night；
- 植被/海温：Blue Marble / MODIS NDVI / NOAA 海温；
- 云：Himawari-9 真彩色或红外增强。

视频里那种「夜间低云分辨能力 + 自然色彩过渡」是专业色彩管线（Filmlight Baselight）多层合成的产物，不是单一卫星源。我们能复刻的是架构：多源图层 → 球面纹理/体渲染 → 运镜；不能靠一个下载链接直接得到同样效果。

## 五、结论

- **流程可行性**：已验证「官网下载真彩色 → 拼接高分图 → Three.js 运镜」完全可行，0 错误。
- **真实差距**：当前是 billboard 假球面；要你说的「真球面 + 可运镜」，卡点不在渲染引擎，而在**数据源必须是原始云图/等距投影**。
- **下一步最小动作**：从找到的下载脚本确定 JMA/Himawari 原始数据 URL，拿一张未渲染全圆盘图，重做球面贴图原型。

## 六、真球 + 多图层原型（用户要求「真的球形 + 多图层融合」）

用户明确否决 billboard：视频效果是渲染出来的，要真球 + 多图层。已实现 `site/himawari-demo/globe.html`：

- **真球**：Three.js `SphereGeometry(4, 96, 96)`，相机关键帧推近 + 绕行，球面透视随距离变化（边缘弧度、地表旋转都是真 3D）。
- **多图层 ShaderMaterial**（自定义 GLSL）：
  1. Blue Marble 地表（植被/沙漠/海洋，`turban/webgl-earth` 的 `2_no_clouds_4k.jpg`）；
  2. 地形 bump（`elev_bump_4k.jpg`）用于夜光近似掩膜；
  3. 全球静态云层（`fair_clouds_4k.png`），可滑动调节；
  4. **Himawari-9 真彩色圆盘层**：按卫星位于东经 140° 的正交投影近似，把球面法线映射为圆盘 UV，只在卫星可见半球叠加，边缘羽化；可滑动调节；
  5. 昼/夜半球光照 + 城市灯光近似（`uNightMix`）+ 边缘大气散射 + 独立大气光晕球。
- **交互**：云层 / 夜光 / Himawari 三个滑杆实时调权；「重新运镜」按钮；星空背景 `galaxy_starfield.png`。
- **验证**：浏览器实测 0 console error；截图 `test/shots/v9/globe-multilayer-1.png`（起始，真球可见西太平洋）、`globe-multilayer-2.png`（推近后球面透视明显）、`globe-himawari-layer.png`（Himawari 叠加后云系与澳大利亚真彩色）。
- 访问：`python3 -m http.server 5600 --directory site/himawari-demo` → `http://127.0.0.1:5600/globe.html`

## 七、现成遥感/GIS/气象数据源项目（不再猜 URL）

用户要求「不要试路径，搜现成整理的遥感/GIS 数据项目」。GitHub API 多轮搜索结果：

| 类别 | 项目 | star / 时间 | 用途 |
|---|---|---|---|
| 通用 Earth Observation 聚合 | **CS-SI/eodag** | ★444 / 2019 → 活跃 | Earth Observation Data Access Gateway，统一访问多个卫星数据中心 |
| NASA 数据 | **earthaccess-dev/earthaccess** | ★657 / 2021 → 活跃 | NASA Earthdata API 的 Python 库 |
| Copernicus 气候 | **ecmwf/cdsapi** | ★325 / 2019 → 活跃 | Copernicus Climate Data Store API |
| Sentinel 影像 | **sentinel-hub/sentinelhub-py** | ★916 / 2017 | Sentinel Hub 卫星影像下载与处理 |
| MODIS/VIIRS/GPM | **ptaconet/modisfast** | ★44 / 2020 | 快速获取 MODIS/VIIRS/GPM |
| ISRO 数据 | **geovicco-dev/bhoonidhi-downloader** | ★22 / 2024 | ISRO Bhoonidhi 门户 CLI/SDK |
| 地理数据下载 | **gaopengbin/geo-downloader** | ★468 / 2025-12 | OSM/XYZ 等多源地理数据下载器 |
| 印度气象雷达/卫星 | **nikhil5562/imd-kochi-data** | ★0 / 2026-09 | IMD Kochi DWR + INSAT 卫星批量下载 |
| Himawari 下载脚本 | `acolite/acolite` → `acolite/himawari/query_download.py`；`jpcopela/earth-now` → `satellites.py`；`Jay-Pandya-3004/geosat-mosaic` → `himawari.py` | — | 直接读源码拿现行 Himawari 数据 URL 规律 |

结论：不用自己猜 JMA 路径。`eodag` / `earthaccess` / `cdsapi` 是「整合型」入口，`sentinelhub-py` / `modisfast` / `bhoonidhi-downloader` 是「特定源」入口，Himawari 用现成脚本的 URL 规律即可。

## 八、与 storm-chasers 视频的差距（诚实说明）

- 已实现：真球 + 多图层融合 + 相机运镜 + Himawari 真彩色局部叠加 + 可调权重，是同一类架构。
- 未实现：视频里的 Filmlight Baselight 电影级调色、真实多时相云图序列（15 天）、真实夜晚灯光贴图（当前是地形 bump 近似）、原始 Himawari 通道数据（当前是 NICT 已渲染好的圆盘图）。
- 下一版优先：接 `acolite/himawari/query_download.py` 的原始数据 URL 拿通道合成真彩色；用真正的夜光纹理替换近似；把多帧串成可回放动画。
