# 具体 Shader 与渲染管线从哪学（2026-12-04）

用户核心质疑：论文讲的都是宽泛数学（"云怎么建模"），但真正要写 shader 时论文帮不上；实际技术来自游戏引擎 course notes、Shadertoy、游戏光影包、开发者博客。用户补充：外部渲染项目（如 WebGPU 雨）虽然方向不同，但效果优秀，值得学的是工程密度和管线组织。

## 一、为什么论文不够（用户判断成立）

论文分两层：
- **数学层**：辐射传输方程、相位函数、 Beer-Lambert、扩散——告诉你"物理是什么"；
- **工程层**：half-res RT、CheckerboardMinMax 深度下采样、reprojection、bilateral upsample、blue noise dithering、composite pass 顺序、各 pass 的 RGBA 通道打包——告诉你"怎么在 GPU 上跑出来"。

第二层几乎不写进论文，全在 SIGGRAPH 游戏 course notes、引擎源码、Shadertoy、光影包源码、个人博客里。用户贴的那段「各向同性扩散场 / 256×256×16 体素 / 迭代 2.5ms / Minecraft Photon 塑型 / 关 TAA 全分辨率 composite+aerial」就是典型第二层知识——它来自实践者调参，不是论文。

## 二、一手权威：SIGGRAPH 游戏渲染 course notes（先看这些）

### Nubis 系列（Decima / Horizon Zero Dawn）——体积云正统
| 资料 | 具体 pass / 参数 |
|---|---|
| *The Real-Time Volumetric Cloudscapes of Horizon Zero Dawn*, SIGGRAPH 2015 — `advances.realtimerendering.com/s2015/index.html`，资源页 `resources.proceduralpixels.com/resource/r068` | 3D Perlin-Worley 噪声（低频定形 + 高频 Worley 侵蚀）、weather map 2D 纹理控制覆盖率/云型、vertical profile 混合层云/积云/卷云/积雨云、**双叶 HG 相位 + silver lining**、自适应步长、半分辨率渲染 + 上采样，PS4 从 ~20ms 压到 ~2ms |
| *Nubis: Authoring Realtime Volumetric Cloudscapes*, SIGGRAPH 2017 — PDF `advances.realtimerendering.com/s2017/Nubis...Final.pdf`，官方页 `guerrilla-games.com/read/nubis-authoring-...` | **ray-march 优化三段**：剔除地平线以下 3.34→1.81ms、深度剔除（低 LOD max 深度）→1.2ms；**后处理 RGBA 打包**：R=Direct Light / G=Atmospheric Blend Factor / B=Ambient / A=Alpha；`atmospheric_blend_factor = GetAtmosphere(depth, angle)`，在 alpha=0.5 处记深度再采样大气散射，做云↔天空混合；god rays 引 Kenny Mitchell 后处理法；reprojection 复用历史帧；官方提供 **Nubis Noise Generator** |
| 后续 *Nubis Evolved* 2022（vertical profile + 双相位多散射）、*Nubis³* 2023（真体素 + 压缩 SDF 加速 + 稀疏体素上采样） | 想做离线高质量就看 2023 版体素化路线 |

### Frostbite（EA）——物理正确 + 时域积分
| 资料 | 具体 pass / 参数 |
|---|---|
| Sébastien Hillaire, *Physically Based Sky, Atmosphere and Cloud Rendering in Frostbite*, SIGGRAPH 2016 — `media.contentapi.ea.com/content/dam/eacom/frostbite/files/s2016_pbs_frostbite_sky_clouds.pdf` | σa/σs/σt/ρ/相位函数定义；**能量守恒散射积分 `Sint=(S−S·exp(−σe·dt))/σe`**；ambient 用 SH 仅取非方向项 + 高度线性渐变 + 饱和度调节；**sun shadow 每样本 4 次朝太阳指数递增步长**；**temporal scattering integration**：每帧随机偏移采样起点 + 历史帧 EMA 混合 + 按前/当前投影矩阵**重投影**；21 samples 拆五项光照（背景透射/ambient/未遮太阳光/自阴影太阳光/前向散射）；**aerial perspective 用 32×32×16 视锥 3D LUT** |
| 同文配套 Shadertoy  scattering 积分参考：`shadertoy.com/view/MdlyDs` | 直接能读的 GLSL 实现 |
| Chalmers 硕士论文复现 *Convincing Cloud Rendering* — `cse.chalmers.se/~uffe/xjobb/RurikHögfeldt.pdf` | 完整实现细节：相位函数、阴影、时域上采样、早退（transmittance<0.01 终止）、半分辨率、shape 纹理 y 轴用 1/4 分辨率 |
| Hillaire, *A Scalable and Production Ready Sky and Atmosphere Rendering Technique*, EGSR 2020（UE5 Sky Atmosphere 所用）— `diglib.eg.org/bitstream/handle/10.1111/cgf14050/v39i4pp013-022.pdf` | **Sky-View LUT**、**Aerial Perspective LUT**（RGB=内散射 / A=透射率，32×32×32）、**Multiple scattering LUT** |

### Decima / UE5 的后处理与时域
| 资料 | 具体 pass / 参数 |
|---|---|
| *Decima Engine: Advances in Lighting and AA*, SIGGRAPH 2017 | 2-frame temporal AA、checkerboard 2160p + tangram resolve、解析高度雾 + 预计算大气散射 LUT 做 aerial perspective |
| UE5 官方文档 *Volumetric Cloud Component* — `docs.unrealengine.com/5.2/zh-CN/volumetric-cloud-component-in-unreal-engine` | `r.VolumetricRenderTarget.Mode` 0/1/2：**Mode 0 = 1/4 分辨率 trace → 1/2 重建 → 全分辨率上采样**（支持云与不透明物相交）；Mode 1 半分辨率 trace；Mode 2 全分辨率 1/16 像素 + 重投影；`r.VolumetricCloud.HighQualityAerialPerspective=1` 用高质量光线追踪替代低分辨率 LUT；电影级质量工作流 |
| UE 源码级中文拆解 *图形引擎实战：UE Hillside 体积云移植 URP* — `blog.csdn.net/qq_41166022/article/details/141465585` / B站专栏 `m.bilibili.com/opus/969769268651491381` | RenderDoc 抓帧：1/4 RT 绘制 → 2×2 中一个像素更新 → 其余 3 像素用速度矢量 + 深度差从历史帧重建 → 1/2 RT → 全分辨率；`ScreenPass.cpp` / `DownsampleDepthPixelShader.usf`（**CheckerboardMinMax 深度下采样**）/ `VolumetricCloud.usf` / `VolumetricRenderTarget.usf`；**双 HG lerp 作相位函数**、**N 次倍频叠加近似多重散射**、ambient 按海拔插值；**7×7 bilateral upsample** |
| UE 论坛 *Brick Pattern Artifact in Volumetric Clouds* — `forums.unrealengine.com/t/brick-pattern-artifact-in-volumetric-clouds/2835963` | `UpsamplingMode=4` 路径下 `MaxDepth4Diff > ThresholdToBilinear` 的缺陷与修法（加 `bMeshHiddenByCloud`）；UE-388559 |

## 三、Minecraft 光影包（用户亲自提到的方向）

| 项目 | 关键点 |
|---|---|
| **Photon Shaders**（sixthsurge）— `github.com/sixthsurge/photon`、`modrinth.com/shader/photon-shader` | 真正把 Nubis 式云做进光影包。目录 `shaders/include/sky/`（大气散射/云/星星）、`fog/`（analytic / raymarched 体积雾、LPV 雾）、`lighting/`（SSRT、PCSS、GTAO）；**自定义 3D Worley 纹理** `worley_bubbly.dat` / `worley_swirley.dat`（64³），`scattering.dat`（RGB16F 32×64×32 大气散射 3D LUT），16×16 blue noise；彩色光照用 Iris 的 `image.*` / SSBO 扩展；TAA、FXAA、CAS、时间上采样（默认关） |
| **Iris 加载器** — `irisshaders.dev` | 决定 pass 组织方式：gbuffers / composite / deferred / shadow / final |
| *Photon Shaders 深度解析* — `blog.gitcode.com/b9cdeefb7703ecdc47506f7103ab4dc2.html` | 安装、档位、设置体系与渲染管线全拆解 |
| *Iris shader 教程 9.4 实战：体积云天空* — `tt432.github.io/iris-shader-tutorial/09-advanced/04-project` | 唯一从**游戏管线 pass 顺序**讲云的入门材料：在 `composite.fsh` 里加体积云，先算 sky 底色 → 同方向 raymarch → 混合；含 FBM/Worley、覆盖率/高度/厚度宏、调试清单 |

用户贴的那段技术的对应：
- 「各向同性扩散场」→ 3D 体素空间的扩散滤波（diffusion smoothing），与屏幕空间 diffusion 不同，好处是与屏幕分辨率解耦、能响应阴影；
- 「256×256×16 ≈ 1M 体素，迭代法算，2.5ms」→ 一个 compute pass 做体素扩散；
- 「Minecraft Photon 光影塑型」→ 用 Worley/Perlin 3D 纹理塑造云形；
- 「关 TAA、全分辨率、composite + aerial，不优化」→ 正是 course notes 里那些优化 pass 的反面：关掉 half-res/TAA 后通透感和高光出来但性能崩，说明**画质主要来自光照模型和 composite/aerial，而不是优化 pass**。

## 四、Shadertoy（可直接跑、可抄结构）

| 标题 | URL | 内容 |
|---|---|---|
| Inigo Quilez, *Clouds* `XslGRr` | `shadertoy.com/view/XslGRr` | 单 fragment：256×256 噪声图偏移采样合成伪 3D、FBM、固定步长 march、沿太阳一次额外采样做光照、pow 前向散射 |
| Reinder Nijhoff, *Volumetric clouds: Himalays* `MdGfzh` | `reindernijhoff.net/2018/05/volumetric-clouds-himalays/` | 4 buffer：云形查找 / 32³ Worley 打包 2D / 地形 / raymarch；**Frostbite 改进积分**；云与地形各自独立 temporal reprojection |
| Frostbite 散射积分 `MdlyDs` | `shadertoy.com/view/MdlyDs` | 直接对应 course notes 公式 |
| robobo1221, *Real Time PBR Volumetric Clouds* `MstBWs` | `shadertoy.com/view/MstBWs` | PBR + 时域累积进阶版 |
| *Above the clouds* `ll2SWd` | `shadertoy.com/view/ll2SWd` | IQ 光照 + Shane raymarcher + otaviogood 噪声；`IQCOLOUR`/`IQLIGHT` 开关、`DITHERING` 防条带 |

## 五、中文实战（可核对的）

1. **《实时体积云渲染的光照细节》**（qiutang98）— `qiutang98.github.io/post/实时渲染开发/实时体积云渲染/`，代码 `github.com/qiutang98/flower`：中文里最贴 shader pass，逐段给 Beer → Frostbite 能量守恒积分（`sigmaE=max(1e-8, sigmaA+sigmaS)`）→ 双叶 HG `dualLobPhase(0.5, -0.5, 0.2, -VoL)` → 太阳方向二次 march → 用 transmittance 加权求 rayHitPos 做 aerial perspective → SH 环境光 → ambient trace → Frostbite 多重散射 → HZD Powder。
2. **网易雷火《体积云效果的实现，游戏世界的云合雾集》** — `leihuo.163.com/institution/news/20230719/38423_1099592.html`：Ray Marching 与 **TFM 体积阴影映射（傅里叶级数前 7 项）** 对比；**多重散射 = 叠加 N 次不同倍频单散射**（UE4/HDRP/RDR2 同款）；HZD Beer-Powder 补暗边；ambient 采样 SkyLightLut / 三阶 SH。
3. **《体积云与大气散射：Raymarching、Beer-Lambert 与相位函数》** — `plumephp.com/graphics-volumetric-clouds-atmosphere/`：公式最全：体积渲染方程 → Beer-Lambert → HG/Mie → 大气 LUT → Beer-Powder → 降采样 1/2·1/4 → 时间重投影 + 邻域钳制 → 棋盘更新 → 蓝噪声抖动；UE5 风格参数结构体。
4. **《体积云渲染实战：ray marching，体积云与体积云光照》** — `blog.csdn.net/weixin_44176696/article/details/113090350`：把起点平移到云底/顶、用深度比较遮挡、可变步长。
5. **知乎《虚幻4渲染编程（环境模拟篇）第三卷：体积云天空模拟（3）——高层云》** — `zhuanlan.zhihu.com/p/50535249`，镜像 `github.com/daozhangXDZ/DaoZhang_ProgramNote`：3D Value Noise + FBM、`curpos += rd*exp(0.01*i)*stepsize` 非等距步长、先与云层求交再从交点 march。
6. **GPU Gems 2 ch39《Volume Rendering Techniques》** — `developer.nvidia.com/gpugems/GPUGems/gpugems_ch39.html`：3D alpha 纹理、代理几何切片、**发射-吸收模型与前后向合成公式**、转换函数 LUT、**半角切片做体积阴影**（`ds = cos(θ/2)·dv`）。注意是切片法不是 ray marching，但是 composite 公式的原始出处。

## 六、neilsonnn/toy-rain-webgpu（用户点名的优秀外部渲染）

`github.com/neilsonnn/toy-rain-webgpu`，6 star，15 commits，中文/英文混合项目。

- **架构**：React + Three.js/WebGL 画温室场景（玻璃、程序化植物、调色），**WebGPU compute 单独算雨**；两种 GPU 技术混用——这正是「外部渲染做得好」的关键：不追求全 WebGPU，而是把最需要算力的部分（流体/粒子）放 WebGPU。
- **模块密度**（`src/glass/rain/`）：`storm/`（当前 live 场景：impact-led 暴雨、玻璃水珠、接触法线、反应式植物）、`fluid/`（GLSL + WGSL 双实现，webgl.ts / webgpu.ts）、`hydrology.ts`（旧版水文）、`curtain.ts`（雨幕）、`impact.ts`（撞击）、`branches.ts` / `squalls.ts`（阵风湍流）、`film.ts`（水膜）、`recordings.ts` + `audio.ts`（Freesound 环境音，点击时 90ms 内淡入玻璃音、180ms 淡出）、`settings.ts`（Deluge/Drizzle/Shower/Downpour 预设 + 几十个细调参数）。
- **工程细节**：23 个种植、989 片叶子、程序化摆动、8-bit 玻璃法线/高度图、256px broad-window HDR capture、0.76mm 嵌入式金属丝网、线性对比调色；相机 orbit ±.48 rad yaw / ±.26 rad pitch，指数减速 + 惯性 + 立即反向；所有设置可导出 JSON 精确恢复。
- **值得抄的不是雨本身**：是「每个物理现象一个模块 + 参数可控 + preset 可归档 + 音频与视觉同步 + 性能预算面板」这套组织方式。对应到我们的云项目：云形/光照/时间序列/大气/运镜/调色/音频也该各自成模块、各自有 preset 与 A/B 对比。

## 七、给「从太空一镜到底到地面山川」的检索思路（用户的方法论）

用户说：做动物物理不会只搜"游戏"，而会搜"动物行为的数学表示"。对应到这里：

| 目标现象 | 该搜的底层词（不是"云渲染"） |
|---|---|
| 从太空到地面的尺度跨越 | `planetary scale rendering LOD`、`continuous level of detail terrain globe`、`clipmap terrain rendering`、`horizon culling ellipsoid` |
| 云层按天变化 | `optical flow cloud motion field`、`temporal interpolation cloud density field`、`animated volume warp` |
| 山川风光实拍感 | `aerial perspective LUT`、`hypsometric tinting`、`physically based terrain shading`、`HDR landscape tone mapping` |
| 风光大片转程序化 | `3D Gaussian splatting large scene`、`photogrammetry terrain reconstruction`、`neural rendering relighting` |
| 通透和高光 | `dual lobe HG phase function`、`silver lining powder effect`、`multiple scattering octave approximation` |
| 各向同性扩散场 | `anisotropic diffusion filtering 3D volume`、`diffusion smoothing volumetric data`、`screen space diffusion blur` |

论文检索 API（OpenAlex / DBLP / arXiv / HF Daily Papers / Scopus）按这些底层词搜，比搜"weather rendering"有效得多。用户提供的 gpu-env 文档里已有可直接复制的命令与 Elsevier key。

## 八、诚实结论

- ** shader 不在论文里**：一手来源是 SIGGRAPH 游戏 course notes（Nubis/Frostbite/Decima）、引擎源码（UE `VolumetricRenderTarget.usf`）、Shadertoy、光影包（Photon/Iris）、个人博客（qiutang98/网易雷火/plumephp）。
- **论文的价值是数学**：CVPR 2025 cloudy_project 给「单图→3D 云」的重建方法，SIGGRAPH 2015/2022/2023 给体积云的光传输模型；具体某个 pass 怎么写要去上面的实操来源。
- **优秀外部渲染的共性是管线密度**：toy-rain-webgpu 不是靠一个神 shader，而是每个现象一个模块、每个参数可调、preset 可归档、视觉与音频同步。
- **下一步**：先把 Nubis 2015 + Frostbite 2016 两份 course notes 的 pass 顺序与 RGBA 打包读透，再决定离线渲染管线里哪些 pass 搬到 Blender/Houdini（composite、aerial、多次散射），哪些在 VDB 生成阶段做（噪声塑形、扩散平滑）。
