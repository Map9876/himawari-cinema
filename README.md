# Himawari Cinema

Himawari-9 气象卫星数据 → 电影级三维地球云层动画。从 NOAA Open Data 取真实 L2 云产品，生成 3D 密度场，离线 raymarching 渲染，球面运镜。

**与 Cadence 音乐项目无关**，独立仓库。

## 管线层级（L1–L14）

| 层 | 内容 | 状态 |
|---|---|---|
| L1 | 数据源：NOAA `noaa-himawari8` S3 公开桶，CHGT/CMSK/CPHS L2 产品 | ✅ |
| L2 | 数据下载与缓存脚本（10 分钟帧，5500²） | ✅ |
| L3 | 云掩膜 + 概率 + 云顶高度 + 光学深度 + 相态提取 | ✅ |
| L4 | 2D L2 场 → 3D 密度体（垂直剖面 + FBM/Perlin-Worley 侵蚀） | ✅ |
| L5 | CPU raymarching：Beer-Lambert + Frostbite 能量守恒积分 | ✅ |
| L6 | 双叶 HG 相位 + silver lining + powder effect | ✅ |
| L7 | 朝太阳自阴影（4 次指数步长） | ✅ |
| L8 | Aerial perspective + ambient + SH 环境光 | ✅ |
| L9 | 球面投影：全圆盘 L2 → 球壳纹理（GOES-R PUG §5.1.2.8） | ⬜ |
| L10 | 地表底图（Blue Marble）+ 夜光（Black Marble）叠加 | ⬜ |
| L11 | 时间序列：多帧 L2 → VDB 序列 + 光流插值 | ⬜ |
| L12 | 相机轨迹：从太空一镜到底到地面（keyframe + slerp） | ⬜ |
| L13 | 高质量离线渲染：Blender/Houdini 或 GPU raymarch + EXR 分 pass | ⬜ |
| L14 | 后期：Filmlight 风格调色 + 合成 + 视频编码 | ⬜ |

## 数据获取

```bash
python3 scripts/fetch_l2.py 2025-11-15 00:00
# 下载 CHGT(云顶高度/光学深度) + CMSK(云掩膜/云概率) + CPHS(相态) 到 data/l2/
# 每帧约 1.4GB，不入库
```

数据源路径：
```
https://noaa-himawari8.s3.amazonaws.com/AHI-L2-FLDK-Clouds/YYYY/MM/DD/HHMM/AHI-CHGT_*.nc
```

## 单帧渲染（L1–L8 已验证）

```bash
python3 scripts/render-real-cloud.py
# 输出 out/real-cloud-raymarch.png（480×270 / 64 步 / CPU 16.7s）
```

## 文档

- `docs/volumetric-cloud-render-pipeline.md` — 论文与八步管线
- `docs/shader-learning-sources.md` — 具体 shader 从哪学（course notes / Shadertoy / 光影包 / 博客）
- `docs/weather-visualization-research.md` — 气象可视化项目调研
- `docs/himawari-3d-prototype.md` — 早期 Three.js 原型与数据源发现

## 当前进度（2026-12-04）

L1–L8 已验证（真实 L2 数据 → 体积 raymarching 出图），L9 球面投影已跑通，L10 地表/夜光已接入，`scripts/render_globe.py` 可出球面运镜帧（当前云层过糊，待修 L11 采样与 L13 质量）。

L1–L14 全部结构已搭好，逐步完善中。用户要求：不要停，全部做完。

## 当前状态（更新）

- L9 球面投影 ✅：`scripts/sphere_project.py`，NOAA L2 → 等经纬网格，清理无效值后云覆盖 30%、云顶均值 6.5km
- L10 地表/夜光 ✅：Blue Marble + Earth Lights 纹理，昼夜混合
- L11 云采样 ⚠️：双线性采样已修，当前是单层 alpha 混合（云量偏多），下一步与 L8 的 raymarching 层合成
- L12 相机 ✅：对准 Himawari 140°E 视野，从太空推近
- L13/L14 ⬜：高质量离线渲染与调色编码待做

已知问题：`render_globe.py` 的云是单层 alpha 混合，不是体积 raymarching；正确做法是把 `render-real-cloud.py` 的体积云层作为 overlay 合成到球面背景上（两层独立渲染再合成）。

## 关键发现：L9 投影数据不可靠（2026-12-04）

调试 ISS 视角时发现 `sphere_project.py` 的投影结果有严重错位：相邻网格点（lon 140.0 vs 140.7）云掩膜从 1.0 跳到 0.0，而原始 L2 数据中心确实是晴空。原因可能是 CFAC常数/扫描角公式与 h5py 数组索引方向的组合有误。

**结论**：不要继续在这条错误的投影数据上叠云。`render-real-cloud.py`（原始圆盘 L2 → 3D 密度场 → raymarching）是验证通过的管线。正确架构：
- 层 A：`render_iss.py` 渲染球面地球底图（地表 + 夜光 + 大气），不叠云
- 层 B：`render-real-cloud.py` 渲染体积云（透明背景）
- 合成：两层在屏幕空间合成，云层按视线方向投影到画面

下一步：实现这个两层合成，废弃 L9 投影路径（或修正后再用）。

## L1 原始数据下载成功（2026-12-04）

NSMC DataPortal API（cookie 登录态）可直接下载 HDF，**无需购物车/订单**：
```
POST https://data.nsmc.org.cn/DataPortal/v1/data/selection/file/download
Cookie: SHIRO-JSESSIONID=...; AUTH-SHIRO-JSESSIONID=...
form: downloadSource=&fileName=<文件名>&centerFlag=
```
已下载 2026-12-04 11:00 UTC 一帧：
- FDI 500M（363MB，仅 CH02 红）
- FDI 1000M（274MB，CH01/02/03，10992²）
- GEO 4000M（88MB，太阳/卫星天顶角方位角，2748²）

`scripts/synthesize_truecolor.py`：从 L1 原始 DN 用 `CALIBRATION_COEF(SCALE+OFFSET)` 线性定标 → 反射率 → 太阳天顶角校正 → 真彩色。输出 `out/truecolor_l1.png`（2199²），**带真实昼夜分界线**，比 NSMC 成品 JPG 更科学。

L2 JPG 历史直链也可用：
```
http://img.nsmc.org.cn/CLOUDIMAGE/FY4B/AGRI/GCLR/DISK/FY4B-_AGRI--_N_DISK_1050E_L2-_GCLR_MULT_NOM_{start}_{end}_1000M_V0001.JPG
```
15 分钟一帧，实测下载 9.8MB。72h 清单 `.../GCLR/SEC/xml/FY4B-china-72h.xml`。

GitHub 现成实现：
- `li589/WebGIS` → `nsmc_portal.py`：完整逆向 NSMC 登录/检索/下载 API（RSA 密码 + 验证码 + tokensync），直接 POST 下载无需订单
- `MartinYang75/FY4B_L1-L2/fy4b.py`：L1 HDF 读取 + 通道定标
- `JStone2934/SatelliteWallpaper`：FY4B GCLR/SWCI JPG URL 模板 + 15 分钟轮询
- `pytroll/satpy`、`ssec/polar2grid`：FY-4B AGRI reader（权威）

## 多景深/云层立体分离（用户想法，架构可行）

用户提出：云层与地球分离、前景/中景视差、类似泰拉瑞亚多层 / Depth Anything 景深。

架构天然支持：三层不同半径的球壳 → 相机运动时投影位移天然不同（视差）。
- 背景：纯无云地表（Blue Marble 或 L1 晴空合成），R=1.0
- 中景：云顶高度场（L2 CTH）贴在 R+16km 球壳，带真实高度起伏
- 前景：近地薄云 R+2km（可选）

云层不是「一朵朵云」而是连续高度场（类似地形图 DEM），用 raymarching 渲染出厚度与凹凸——这是科学（CTH 真实测量）+ 美观（Perlin-Worley 侵蚀细节）的结合。从太空到地面的坠落动画中，云层在上方先看到，穿过云层后才看到地表——符合物理。

## 多景深分层渲染已验证（2026-12-04）

`scripts/render_parallax.py`：云壳（R+12km）与地表（R）独立求交、独立采样，相机横移时两层产生视差。实测两帧间 21.8% 像素变化。构图为近地轨道掠地平线，云带浮在地表上方——用户要的「前景/中景分离」架构成立。

当前差距：地表纹理用 Blue Marble 在这一帧主要是海洋（纯蓝），下一步换用自己的 L1 真彩色合成图并调整相机对准陆地。云层厚度目前用亮度近似，下一步接 L2 CTH 云顶高度做真实高度场。

## 真实 CTH 反演成功（2026-12-04）

- 通过 Playwright + 用户识别验证码完成 NSMC 登录，新 cookie 存 `/tmp/nsmc-cookies.txt`
- 下载齐全 4 帧 HDF：FDI 500M/1000M/4000M（15 通道）+ GEO 4000M（708MB）
- `scripts/retrieve_cth.py`：**用 CALChannel13 LUT 把 DN→亮温**，再 `(288K−Tb)/6.5K/km` 反演云顶高度。结果均值 4.2km、云覆盖 42.5%，物理合理。之前用 `CALIBRATION_COEF` 线性定标是错的（那是辐射率不是亮温），LUT 才对。
- `scripts/render_volumetric_jpg.py`：把物理 CTH 接进云壳 raymarching（48 步 + 3 步自阴影），输出 `out/frames/vol_0000.png`（1280×720）。云有真实厚度和起伏、地表分离、大气边缘清晰——目前最接近目标的图。
- 云高来源优先级：`cth_physical.npy`（真实反演） > `cloud_height.npy`（亮度代理）

## L11 时间序列数据就绪（2026-12-04）

- 验证 NSMC 文件名规律可直接构造（无需检索 API）：`FY4B-_AGRI--_N_DISK_1050E_L1-_FDI-_MULT_NOM_{start}_{end}_1000M_V0001.HDF`，start 每 15 分钟递增
- 批量下载 4 帧（11:00/11:15/11:30/11:45 UTC），每帧 240-273MB，共 1GB。偶发 121 字节失败响应（频控），重试即可
- `scripts/make_sequence.py`：4 帧 L1 → 真彩色 RGB + 云 alpha（`textures/sequence/rgb_00..03.png`、`cloud_00..03.png`）
- 序列帧能看到真实台风涡旋、夜侧分界、云系演变——做「云层按天/按时变化」动画的数据基础已就绪

## L11 时间序列渲染：数据通了，质量待提升

- `scripts/make_sequence.py`：4 帧 L1 → RGB + 云 alpha，质量好（真实台风涡旋、夜侧分界）
- `scripts/render_timeseries.py`：快速版时间序列渲染，输出 4 帧 + `out/timeseries.mp4`。但地表用固定灰蓝、云采样映射有偏差，**画质差，不作为成果**
- 正确做法：逐帧把 `textures/sequence/rgb_XX.png` + `cloud_XX.png` 喂进已验证高质量的 `render_volumetric_jpg.py`（物理 CTH 驱动），再合成视频。下一步做这个。

## 时间序列渲染结论（2026-12-04）

- 高质量时间序列 4 帧已渲染（`out/frames/seq_vol_00..03.png` + `out/timeseries_hq.mp4`），但**画质不合格**：L1 自合成 RGB 的绿通道用近红外近似，在海洋上变成荧光青；云层呈白噪声。
- 修正方案：CTH 用 L1 红外反演（物理正确，已验证），颜色用 NSMC 成品真彩色 JPG（11K，视觉正确）。两层分离，不混用 L1 RGB。
- 之前 `render_volumetric_jpg.py` + `split_layers.py`（从 11K JPG 提云层）+ `cth_physical.npy`（L1 反演高度）是最佳组合，已出过一张合格图 `out/frames/vol_0000.png`。
