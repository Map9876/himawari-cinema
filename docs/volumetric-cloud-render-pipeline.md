# 从气象卫星云图到电影级三维云地球：论文与离线渲染管线（2026-12-04）

用户明确纠正：Three.js 实时渲染效果太差，不是要做的方向；目标是类似空间站实拍的球面地球、镜头缓慢移动、云层按天快速变化（1/2/3/4/5 天序列），必须经过**长时间离线渲染**，要用 Blender / Houdini / 渲染管线 / 计算摄影 / CVPR 层级的图形学方法。

## 零、为什么 Three.js 原型不够

已验证的 `site/himawari-demo/globe.html` 只是「多图层球面贴图 + 相机关键帧」：云是二维纹理贴在球上，光照是手写的 BRDF 近似，没有云顶高度体、没有多次散射、没有时间维度、没有电影级调色。它证明的是数据能下载，**不是**目标效果。用户判断正确，该方向废弃。

## 一、论文脉络：三条独立路线

### 路线 A：大气科学反演（拿几何与物理参数）

| 工作 | 出处 | 产出 | 关键点 |
|---|---|---|---|
| JMA HCAI（高分辨率云分析） | JMA MSC，2019-12 起业务化 | 云掩膜 / 云顶高度 / 云类型 / 沙尘，0.02°，10 分钟 | 云顶高度用 GOES-R ABI 最大似然算法；直接当体积场上边界 |
| Lee et al., *A Cloud Top-Height Retrieval Algorithm Using Simultaneous Observations from Himawari-8 and FY-2E* | Remote Sensing 12(12):1953, 2020, doi:10.3390/rs12121953 | 双静止卫星视差反演 CTH | 理论精度 ±0.93 km |
| Lee & Shin, *Algorithm for Improved Stereoscopic Cloud-Top Height... Himawari-8 and FY-4A* | Remote Sensing 13(24):4993, 2021, doi:10.3390/rs13244993 | VIS+IR 无缝克隆融合后立体匹配 | 解决薄卷云叠低云被低估 |
| Carr et al., GEO-GEO 立体 AMV | Remote Sensing, 2022 | 风与高度联合反演 | GOES-16/17 + Himawari-8 |
| NJIAS HCFD | Zhuge et al., ESSD 16:1747–1769, 2024 | 2016–2022 七年 30 个云变量 | 精度优于 JMA 业务产品，适合训练 |

**直接可下载**：
- HCAI 经 JMA JDDS（HTTPS，需注册）：`https://www.jma.go.jp/jma/jma-eng/satellite/jdds.html`
- JAXA P-Tree L2 CLP：`ftp://ftp.ptree.jaxa.jp/pub/himawari/L2/CLP/010/...`，netCDF 变量 `CLTH`
- Himawari Standard Data L1B：`HS_H08_YYYYMMDD_HHMM_B01..16_FLDK_R05/10/20_S....DAT`，NASA 镜像 `s3://noaa-himawari8` 公开
- 读取工具：`satpy` 的 `ahi_hsd` reader，直接重采样到 geos/经纬度网格

### 路线 B：图形学「卫星图 → 三维云造型」（无开源，但参数可复现）

| 论文 | 年份 | 方法 | 对本项目的价值 |
|---|---|---|---|
| Dobashi et al., *Modeling of Clouds from Satellite Images Using Metaballs* | Pacific Graphics 1998 | 元球拟合密度场，优化参数使合成图逼近卫星图；台风个例 9534 元球 | 元球 → VDB 的经典路径 |
| Dobashi et al., *Modeling of Clouds from a Single Photograph* | CGF 2010 | 卷云用 2D 纹理、高积云用元球、积云用体数据 | 按云型分策略 |
| Yuan, Liang, Hao, Yang, *Modeling Large Scale Clouds from Satellite Images* | Pacific Graphics 2013 | 光谱分无云/水云/冰云/薄卷云 → 反演顶高、几何厚度、消光体积 → 任意光照渲染 | **最对口**，PDF 开放：diglib.eg.org/items/b675b205-... |
| Zhang, Liang, Yuan, Li, *Modeling Cumulus Cloud Scenes from High-resolution Satellite Images* | CGF 36(7), 2017 | 温度递减率隐函数（湿绝热 5 K/km / 干绝热 9.8 K/km）+ 分形 + 粒子系统 | 云底/云顶建模公式可直接用 |
| Liang & Yuan, *Derivation of 3D Cloud Animation from Geostationary Satellite Images* | MTA 75(14), 2016 | 静止卫星序列 → 时变三维云动画 | **与「按天变化」最贴近的完整系统** |

这批论文本身没开源代码，但提供了把 2D 卫星图变成 3D 密度场的数学。

### 路线 C：CVPR / SIGGRAPH 级可微渲染与体积云（有代码）

| 工作 | 出处 | 代码 | 用途 |
|---|---|---|---|
| Leonard, Thuerey, Westermann, *Light Transport-aware Diffusion Posterior Sampling for Single-View Reconstruction of 3D Volumes* | **CVPR 2025** | `github.com/rendervous/cloudy_project`（MIT，需 Vulkan 1.3，含 pretrained + Colab） | 单张云图 → 三维体积云 SOTA；扩散先验 + 可微光传输 |
| *Learning 3D Volume Cloud from Single Image* | ACM 2025, doi:10.1145/3731715.3733371 | — | Stable Diffusion 造多视图 → 可微优化密度 → Perlin-Worley 侵蚀（电影感来源） |
| Brüning, Niebler, Tost, *AI-derived 3D cloud tomography from geostationary 2D satellite data* | EGUsphere 2023 | Zenodo 10.5281/zenodo.8238110 | Res-UNet 从 Himawari/MSG 单站 2D 直接预测三维云结构；**最匹配的数据驱动方案** |
| NASA AtmoNR | NASA | `github.com/nasa/atmospheric-neural-rendering` | NeRF/INGP 多角度云层析，含 VDB 导出 + vdb_render 出视频；需 ≥32GB VRAM |
| HybridCT (Forster & LaHaye, JPL) | — | `github.com/lforster/hybridCT`（Apache-2.0） | U-Net 反演光学厚度 + SART 重建消光体 |
| pyshdom | — | `github.com/CloudTomography/pyshdom` | SHDOM 辐射传输 + 非线性优化 |
| cloudyview (DeWitt) | — | `github.com/thomasdewitt/cloudyview`（MIT） | 光学厚度 → GPU raymarch → Mitsuba 3 路径追踪（Mie 相函数 + 物理天空） |
| *The Real-Time Volumetric Cloudscapes of Horizon Zero Dawn* (Nubis) | SIGGRAPH 2015 | 论文 PDF 开放 | 128³ Perlin-Worley + 32³ Worley 侵蚀 + Beer + HG + powder；体积云正统 |
| *Nubis / Nubis Evolved / Nubis³* | SIGGRAPH 2017/2022/2023 | 论文 + 复现 `Meteoros`(Vulkan) / `Cumulus`(DX12) | 区域化编创、多散射、真体素 |
| *Physically Based Sky, Atmosphere and Cloud Rendering in Frostbite* | SIGGRAPH 2016 | 课程材料 | 形状/侵蚀噪声分离，RGBA 打包省带宽 |
| Hillaire, *A Scalable and Production Ready Sky and Atmosphere Rendering Technique* | EGSR 2020（UE5 在用） | 论文 | 少量 2D LUT 代替 4D 预计算 |

## 二、目标管线（离线渲染，八步）

这是把上面三条路线拼成可出片流程的设计。每一步都对应论文或工程实现。

### Step 0 — 数据对齐
取同一时刻的 HSD L1B 多通道（B01 0.47µm、B03 0.64µm、B07 3.9µm、B13/14/15 窗区、B16 13.3µm）+ HCAI 云顶高度。用 `satpy` 读 HSD，重投影到经纬度网格（例如 60S–60N / 80E–160W 的 0.02° 网格）。记录每像素卫星天顶角/方位角、太阳天顶角/方位角（HSD 头里有）。

### Step 1 — 云掩膜与相态
直接用 HCAI 的 cloud mask + cloud type，省去自己做阈值。分出 clear / water / ice / thin cirrus / overlapping。**薄卷云单独处理**，否则体积会被压成平板。

### Step 2 — 顶高与底高
- 顶高：HCAI / P-Tree CLTH；要更高精度用 Himawari+FY-4A 双星视差（±0.93 km）。
- 底高：`H_base = H_top − ΔT / γ`，γ 取湿绝热 5 K/km；或云类型先验（积云 1–2 km、卷云 6–8 km）。来自 Zhang et al. 2017。

### Step 3 — 光学厚度 → 消光
薄云用可见光反射率 LUT（DISORT/6S）；厚云用 IR 有效发射率 / CO₂ 切片。得 τ 后 `σ_ext(z) = τ / (H_top − H_base)`，水云 g≈0.85、冰云 0.8–0.9。**替代**：Brüning Res-UNet 直接吐三维消光场。

### Step 4 — 球面壳体积场
在半径 R+1km 到 R+16km 的球壳里，把顶/底高度图当上下边界，τ 沿高度做归一化剖面（积云 gamma 分布、层云矩形、卷云双峰）。写一个 3D 纹理 / VDB。全球可用 8192×4096×256 tiled 布局，或按经纬瓦片分块。

### Step 5 — 细节侵蚀（电影感分水岭）
叠加 3–5 个八度 Perlin-Worley，用 FBM 侵蚀边缘，让积云长花椰菜状边缘、卷云拉纤维。来自 Nubis 与 *Learning 3D Volume Cloud from Single Image* 的后处理。Houdini 对应 Cloud Billowy/Wispy Noise + Cloud Adjust Density Profile。

### Step 6 — 写 OpenVDB
Python `openvdb.createLinearTransform(voxelSize)` + `FloatGrid`，或 NanoVDB（GPU 友好）/ NeuralVDB（可压 100×）。每瓦片一个 `.vdb`，导出帧序列 `cloud_0001.vdb ...`。体素尺度：远景云海 1–5 m，近景 5–10 cm（Houdini 官方建议）。

### Step 7 — DCC 离线渲染
- **Houdini 20+ / Karma XPU**：`File SOP(VDB) → Cloud Adjust Density Profile → Karma Cloud Material`（多次散射）+ Physical Sky/Sun；Solaris Cloud Procedural 可渲染时生成；Volume Ambient Occlusion 近似多次散射提速。**Sky Field From Map SOP 可直接把图像当密度驱动**——接卫星数据的入口。
- **Blender / Cycles**：Import OpenVDB → Volume Object → Principled Volume（density/color/temperature）；Step Size 粗渲 0.5 / 终渲 0.01–0.05；OpenImageDenoise；体积阴影打开。注意 Blender 把稀疏 VDB 当稠密体渲染，**全球分辨率会爆内存，必须分瓦片渲染再合成**。
- **Mitsuba 3**：`gridvolume` + `heterogeneous` medium + `hg` 相函数 + 物理天空；可微模式可反向校准密度。

### Step 8 — 后期（出片级）
Beauty / depth / 云自阴影 / emission 分 pass 出 EXR；openEXR 深合成；AOV 出 density、direct、indirect。Karma 的 holdout/shadow matte 便于与地球底图混合。Filmlight Baselight 做的是这一层的色彩科学。

## 三、时间序列（按天变化）

用户要求「镜头缓慢移动，同时云层按天快速变化」：

1. 取连续 N 帧 HSD/HCAI（10 分钟间隔，可抽成小时/天关键帧）。
2. 每帧独立跑 Step 0–6，得到 `cloud_DD.vdb`。
3. 用户说的「一天两天三天…」是**跨帧插值/ Morph**：由于云是同一物理系统演变，可用光流（dandelany/animate-earth 的思路）在 CTH 高度场和云掩膜上做插值，再各自生成 VDB；或在 VDB 层面对齐后做 density blend。
4. 渲染时把时间作为帧号，相机轨迹独立于云序列——「镜头缓慢移动 + 云快速变化」就是两条独立参数曲线。

## 四、现成可跑的实现（按用途）

| 用途 | 项目 | 说明 |
|---|---|---|
| 单图 → 体积云（CVPR 2025） | `rendervous/cloudy_project` | 扩散 + 可微渲染，Vulkan 1.3，有 Colab |
| 静止卫星 2D → 3D（ML） | Zenodo 10.5281/zenodo.8238110 | Res-UNet，Himawari/MSG 输入 |
| 辐射传输 → 渲染 | `thomasdewitt/cloudyview` | 光学厚度 → GPU raymarch → Mitsuba 3 |
| 多角度层析 | `nasa/atmospheric-neural-rendering`、`lforster/hybridCT`、`CloudTomography/pyshdom` | 输出 netCDF 三维场 |
| 训练数据 | `source.coop/taco/3dclouds`（Cloud3DTACO） | GOES/Himawari/MSG + CloudSat 廓线，约 50 万样本 |
| VDB 工具 | OpenVDB / NanoVDB / NeuralVDB | 稀疏体存储与压缩 |
| 全圆盘 → 球面数学 | `AG6GR/LiveMarble` | GOES-R PUG §5.1.2.8 扫描角公式完整推导 |
| 电影感运镜参考 | `FinTechResearch/orbital-command-earth`、ISSview（闭源）、God's Eye View | 相机抽象、LVLH 四元数、时间轴 |

## 五、诚实结论

- **没有**「Himawari 图 → Blender VDB」的端到端开源工具。必须自己拼 Step 0–8。
- 论文 B 路线（1998–2017）无公开代码，但公式明确，可复现。
- 论文 C 路线的代码是近景小场景（云块），不是全球尺度，要做全球必须自己分瓦片 + 球壳映射。
- 电影级效果的成本主要在 Step 5（细节）和 Step 7–8（多次散射 + 后期），不在「把图贴到球上」。
- 对这个项目而言，现实的最小可验证目标是：**拿一帧 Himawari HSD + HCAI → 生成一块 3D VDB → 在 Blender Cycles 里渲染一张 4K 图**。先证明单帧质量，再谈按天序列和运镜。

## 六、最小验证已跑通：真实 L2 数据 → 体积 raymarching → 出图（2026-12-04）

用户说"继续别停"，于是推进 Step 0–7 的最小验证。

### 找到正确数据源（无需注册）

NOAA Open Data S3 `noaa-himawari8` 公开桶，路径：
```
AHI-L2-FLDK-Clouds/YYYY/MM/DD/HHMM/
  AHI-CHGT_v1r1_h08_...nc   云顶高度 CldTopHght(m)、光学深度 CldOptDpth、云顶温度 CldTopTemp
  AHI-CMSK_v1r1_h08_...nc   CloudMaskBinary、CloudProbability、IceCloudProbability
  AHI-CPHS_v1r1_h08_...nc   CloudPhase(1=clear/2=water/3=ice...)
```
每帧 5500×5500，10 分钟间隔；已下载 2025-11-15 00:00 UTC 三个文件共 1.4GB 到 `docs/assets/himawari/l2/`（CHGT 756MB / CMSK 339MB / CPHS 82MB）。数据到 2025-11 月，2026 年时段该桶未同步。用 `h5py` 读取（netCDF4 对 HDF5 报 -101）。
实测变量：`CldTopHght` 平均云顶 7.0km、`CldOptDpth` 平均 2.46、云覆盖 44.7%——这正是 Step 0–3 需要的全部输入，不用自己猜 URL、不用反演亮度温度。

### 离线渲染脚本与结果

- `scripts/offline-cloud-render.py`：用 NICT 已渲染的地球图当掩膜的**错误尝试**，输出 `docs/assets/offline-render/cloud-raymarch.png`——一团暗蓝轮廓，无体积感。验证了「错误数据源 → 错误结果」，废弃。
- `scripts/render-real-cloud.py`：正确管线。L2 网格 5500² 降采样到 700² → 云掩膜/概率/云顶高度/光学深度 → 3D 密度体（40 层，光学深度沿高度分布 + 4 阶 FBM 噪声侵蚀）→ CPU raymarching（Beer-Lambert 透射 + Frostbite 能量守恒散射积分 + 双叶 HG 相位 + 朝太阳 4 次指数步长自阴影 + powder + ambient）→ `docs/assets/offline-render/real-cloud-raymarch.png`。
- 实测：480×270、64 步、16.7 秒（纯 CPU，无 GPU）；运出的图有真实云带分布、明暗层次、边缘高光——**管线成立**。
- 与用户目标仍有明显差距：无球面投影（当前是平面圆盘局部展开）、无地表/夜光底图、分辨率低、无电影级调色、无时间序列。这些是 Step 4/7/8 的后续工作，不是管线本身的错误。

### 结论修正

此前"没有 Himawari→VDB 端到端工具，最小目标是拿通道自己反演"过于保守——**NOAA 公开的 AHI-L2 云产品已经把云顶高度和光学深度算好了**，直接喂体积场即可，省掉 Step 1–3 的物理反演。剩余难点在 Step 4（球壳映射）和 Step 7–8（离线渲染质量与调色）。
