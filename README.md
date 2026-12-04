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
