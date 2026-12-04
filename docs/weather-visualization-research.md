# 气象可视化 / 三维地球 / 地形渲染项目调研（2026-12-04）

用户要求：搜气象类网站（热力图、柱状图+折线）、有真实数据源的可视统计咨询站；以及三维可运镜的卫星云图（从宇宙到地球）、地形渲染（ArcGIS Pro+PS / Blender / Unity / Houdini）；「多搜几个，搜几十个项目，主要看项目介绍、有没有网站和图片、完成度，很多项目完成度非常低」。

调研方法：GitHub API 多轮关键词组合（`weather visualization` / `3d globe weather satellite` / `himawari satellite` / `weather radar 3d` / `volumetric cloud rendering` / `dem terrain visualization` / `arcgis pro` / `Relief terrain map` / `jma weather data api` / `noaa weather climate dashboard` 等），按 stars 排序，`sort=stars&per_page=8~12`，再逐个 API 核对创建/推送时间、语言、star、homepage、description。

## 一、完成度高、有在线站点（优先看）

| 项目 | star / 创建 / 最近推送 | 在线站点 | 看点 |
|---|---|---|---|
| **ringsaturn/xue** | ★43 / 2026-08-20 / **2026-12-04** | https://xue.ringsaturn.me/ | **最贴近你描述的「多帧云图回放」**：浏览器里播放 GFS / ECMWF / AIFS 天气模型、雷达和卫星，时间轴回放。今天还在推送 |
| **cwdaniel/RadrView** | ★17 / 2026-03-30 / 2026-10-04 | https://www.radrview.com | NEXRAD Level 2 实时雷达 250m + 风场可视化，开源且在线 |
| **greywen/web-weather** | ★53 / 2026-02-11 / 2026-03-31 | https://weather.anhejin.cn | 浏览器端气象可视化，中文作者，完成度较高 |
| **ayushcmd/air-atlas** | ★13 / 2026-11-04 / 2026-11-05 | https://air-atlas.pages.dev/ | 全球空气质量 + 气象 + 极端事件情报平台，近期项目 |
| **sanztheo/SeeYou** | ★20 / 2026-02-28 / 2026-08-26 | https://sanztheo.github.io/SeeYou/ | 实时地理情报 3D 地球：飞机、船舶、卫星等 live 图层 |
| **therichronicles/EarthCraft** | ★73 / 2026-10-12 / 2026-10-20 | —（无主页） | Rust 写的开源 3D 地球浏览器，卫星影像 + 实时飞机；star 近期最高 |
| **jakiestfu/himawari.js** | ★1857 / 2016 / 2021 | 有 demo 页 | 经典 Himawari-8 实时地球图，star 最高但老，可看「拿图→合成」的基本管线 |

## 二、柱状图 + 折线 / 热力图 / 统计咨询

| 项目 | star / 时间 | 类型 | 完成度判断 |
|---|---|---|---|
| **Ali-Marandi/ClimateDataAnalyzer** | ★108 / 2026-07-31 → 08-27 | 历史全球温度分析可视化，Python 专业工具 | 高 star、近期活跃，无在线站点，本地工具型 |
| **ClearloveLA/python-echarts-weather-visualization** | ★2 / 2026-06-17（单日） | Flask + Vue3 + ECharts；实时、历史、全国地图、AI 预警 | 中文、技术栈贴近你熟悉的 Flask/Vue；star 低，像课程/练手项目 |
| **deepakg/heatmap** | ★2 / 2017 | 阿姆斯特丹温度日历热力图 | 极简，但正是你说的「GitHub 贡献式热力图」气象版，思路可直接抄 |
| **datacarvel/lamespring** | ★2 / 2025-06 | 蒙特利尔春季天气日历热力图 | 同上，完成度低但概念清晰 |
| **PaigeBook/Tempest** | ★0 / 2026-02 | NASA / NOAA 开放数据的气候仪表盘 | star 0，需要点进去看是否完成 |
| **VincentXXXXX/myproject1** | ★8 / 2024-06 | 爬取中国气象局上海近 5 年数据做趋势分析 | 数据源明确（中国气象局），大学作业级 |
| **mrauhala/meteocore** | ★5 / 2026-03-25 → 2026-12-02 | Rust 天气数据服务器：雷达、NWP、卫星、观测、告警统一出口 | **今日仍在更新**，后端架构值得看（统一 ingest 层） |
| **b84330808/mcp-server-jma** | ★0 / 2026-10-27 | 日本气象厅（気象庁）数据 MCP server | 取 JMA 数据的现成入口，完成度未知 |
| **weatherbox/msm-api** | ★2 / 2016 | JMA MSM 数值预报 API | 老但数据源相关 |

## 三、三维气象 / 可运镜卫星云图（你最想要的方向）

| 项目 | star / 时间 | 技术 | 与你的构想的关系 |
|---|---|---|---|
| **ringsaturn/xue** | ★43 / 2026-08，今天推送 | 浏览器回放 GFS/ECMWF/AIFS + 雷达 + 卫星 | **最接近**：真实多帧数据 + 浏览器播放，缺的是球面映射 + 运镜 |
| **dandelany/animate-earth** | ★35 / 2015 | Himawari 卫星图运动插值 | 老项目但正好是「多帧动画」：原始云图帧间插值生成平滑动画 |
| **JordanSchlick/OpenStorm** | ★140 / 2022，2026-05 仍推送 | 开源 3D 雷达 viewer | 体渲染气象数据的成熟实现 |
| **danielway/nexrad-volumetric-renderer** | ★13 / 2023 | NEXRAD 3D 体渲染 | 体数据 → 3D 渲染的技术验证 |
| **evroon/bevy-volumetric-clouds** | ★60 / 2025-11 → 2026-11 | Bevy 引擎，Horizon Zero Dawn 风格体积云 | 近期活跃，云渲染质量高；不是真实数据但渲染技术可借鉴 |
| **kode80/kode80CloudsUnity3D** | ★377 / 2016 | Unity 实时体积云 | star 最高、老，但 Unity 体积云经典方案 |
| **PWhiddy/Fat-Clouds** | ★147 / 2018 | GPU 流体模拟 + 体积渲染 | 云的动态感参考 |
| **pspoerri/geotiff2pmtiles** | ★23 / 2026-02 → 2026-11 | Go CLI，把 GeoTIFF/COG/DEM/卫星图转 PMTiles | **关键管线工具**：你的地形/云图切片数据要喂给 Web 地图就靠这类转换 |

## 四、地形渲染 / ArcGIS Pro / Blender / Unity / Houdini

| 项目 | star / 时间 | 技术 | 评价 |
|---|---|---|---|
| **Knight60/ArcGIS-Pro-MCP** | ★89 / 2026-07 → 2026-11-20 | ArcGIS Pro 插件说 MCP，让 AI 驱动 ArcGIS | 近期 + agent 相关，最值得看 |
| **Sangwxx/ArcGIS-Pro-Bridge-MCP-Server** | ★109 / 2026-04 → 06 | AI 客户端连本机 ArcGIS Pro 的 MCP Server | star 更高，同类 |
| **SpDDoggy/DEMStudio** | ★5 / 2026-11 → 11-26 | Rust + Tauri + OpenGL 原生 Windows 地形可视化，高度图转带光照地形 | 近期、完成度看起来不错 |
| **mymelina/Topographic-Relief-of-the-USA** | ★3 / 2026-11 → 12-02 | 中文交互式 3D 美国地形浮雕图，有 release | 最近还在更新，中文项目 |
| **limi124/shanshui-mingtang-fengshui-gis** | ★69 / 2026-05 | AI 辅助 WebGIS + 传统山水/风水地形 | 完成度较高，地形 + AI 结合 |
| **aistairc/gsj_numerical_png_terrain_provider** | ★7 / 2023 | 日本 GSJ 标高瓦片数据 provider | **日本地形数据源**，正好对应你说的「日本的」开放数据 |
| **ropensci/terrainr** | ★78 / 2020 | R 包：USGS DEM + 正射影像，georeference 后 3D 地形 | 老牌、可看数据源与地形生成流程 |
| **USGS-CMG/dem-dashboard** | ★7 / 2020 | Panel 可视化 USGS 数字地形 | 数据源明确 |
| **EricHu33/UnityGrassIndirectRenderingExample** | ★255 / 2024 | Unity GPU instancing 草 + 地形 | Unity 地形渲染高质量参考 |
| **zhli-hub/TerrainRenderExample-Unity** | ★0 / 2025-08 | virtual texturing / surface blend | 完成度低但技术点明确 |
| **2JacT/Marching-Cubes-Terrain** | ★2 / 2025-08 | Unity Marching Cubes 体素地形 | 可看体素化地形 |
| **skatoot/hoi4-globe-prototype** | ★14 / 2026-10 | 3D 地球 + 地形浮雕（钢铁雄心 4 风格） | 近期，风格化地形 |
| **TheAndreyZakharov/Cartopia** | ★23 / 2025-06 | 把真实地点变成 Minecraft 可玩地形 | 地形数据→体素的有趣路径 |
| **TheAndreyZakharov / Kotaimen** | ★2 / 2012 | High Quality Terrain Shaded Relief | 老，仅作算法参考 |

## 五、让你那个「宇宙运镜到地球 + 高精度云图」落地的技术路径（我的判断）

你描述的 UP 主效果 = **卫星多帧云图 + 球面纹理 + 相机轨迹动画**，不需要真的实时体渲染云。分三层：

1. **数据层**：Himawari-8/9（日本葵花，10 分钟一张全圆盘）、GOES-16/18（美洲）、中国 FY-4B。取图现成：`jakiestfu/himawari.js`（拉实时图）、`ringsaturn/xue`（模型/雷达/卫星回放）、`mrauhala/meteocore`（统一数据服务器）。
2. **合成层**：不做纯插值伪造——真实卫星本来就是 10 分钟一帧，做帧间光流插值（dandelany/animate-earth 的思路）可到 30/60fps；再叠地形/夜光/海温底图（geotiff2pmtiles → PMTiles 喂给地图）。
3. **渲染层**：Three.js / Cesium / Bevy 把地球做成球体，把云图当球面纹理按时间推进；相机从太空拉到区域上空做关键帧运镜；云层可用半透明+高度偏移做视差，体积云方案（bevy-volumetric-clouds / kode80CloudsUnity3D）是进阶可选项，不是起步必需。

这个方向网页端完全可行，比 Blender/Houdini 离线渲染更容易交互，但要接受云是「贴图贴在球上」而不是真体积——你看到的很多 UP 主作品也是这个路子。

## 六、完成度总评（按用户关注点）

- **有在线站点 + 图片 + 近期更新**：xue、RadrView、web-weather、air-atlas、SeeYou、EarthCraft（无主页但近期）、ArcGIS-Pro-MCP。
- **完成度高但无在线站**：ClimateDataAnalyzer、OpenStorm、himawari.js、kode80CloudsUnity3D、terrainr。
- **概念好但完成度低/像脚本**：ClearloveLA 的 Flask+Vue+ECharts（★2 单日）、mcp-server-jma（★0）、Tempest（★0）、juyoon 股票 RAG 等——用户说的「很多项目感觉就是纯粹脚本」判断成立，看项目介绍时要结合 star、最近推送和 homepage 三件事过滤。
