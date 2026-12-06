# 踩过的坑

> `schematic-gen` 技能的中文分册，与英文同名文件一一对应；入口见 `../SKILL.md`。

## 12. 改原理图时的坑（整改过程中踩到的）

- **走线横穿衬底引脚会把你的网短到 `gnd!`/`vdd!`。** 加 vbn 轨时正好穿过 M8 的 B 引脚，报
  `DB-270004 Illegal bus reference - Can't tap "<gnd!>" from net "vbn"` 以及
  `Net "vbn" shorted to net "gnd!"`。修法：先删掉该网全部图形
  （`dbFindNetByName` → 遍历 `net~>figs` 逐条 `dbDeleteObject`），再绕开引脚重画——要绕行，不能穿。
- **放新器件之前先留好位置。** 每种 master 的引脚偏移是固定的（见 §6），顺手往下堆很容易让
  漏/源的短线和自己或邻居的衬底引脚落在同一个 x 上。先纸上把引脚坐标标出来。
- **任何编辑之后顺序固定：`schematic check` → `(0 0)` → `save` → `netlist --recreate`。**
  在 check 干净之前保存，等于把短路存进库。
- **仿真前确认网表真的带上了改动**：`grep -E "^\s+M(8|9|10) \(" input.scs`。器件不在，
  说明 cellview 没改上（或者 netlist 的 cell/TB 指错了）。
- **`vss!` 不是本流程里的全局地，要用 `gnd!`。** 网表只声明 `global 0 vdd!`，叫 `vss!` 的网会变成悬空局部节点。
  症状：整个"地"在 2.5 V 附近、所有偏置节点离谱、vout 超过 VDD。规则：地 = `gnd!`（映射到 `0`），电源 = `vdd!`；
  若必须保留 `vss!` 这个名字，把它加进 `global`。
- **`analogLib/isource` 默认 `type=sine`。** 只设 `idc=10u` 时网表仍是 `type=sine`，DC 偏置电流消失（节点浮到 >VDD），
  `set-param type dc` 在这个 CDF 上经常失败——改用 `analogLib/idc`，它 netlist 成 `isource dc=10u type=dc`。
- **`vcli schematic conn` 只分配网名，不画线。** 引脚仍然是 `floating input/output`。
  要么按引脚中心实线连接，要么用 `label-term`（它会自动对准引脚中心）。
- **引脚中心：`label-term` 知道，SKILL 常常拿不到。** IC617 通过桥访问时 `instTerm~>bBox`、`instTerm~>pin~>figs`
  都返回 `nil`。实用配方：`label-term <inst> <term> probe`，再 dump 该网的 label bbox——中心即引脚；
  标签引出线画在距引脚 0.25 处（用远端当连线目标）。

## 16. 单级增益天花板——别拿 W 去对抗物理

五管 OTA 只有一级：`Av = gm1·(ro2 ∥ ro4)`。天花板由沟道长度和偏置点决定，**不由宽度决定**。
tsmc18rf / 1.8 V / CL=10 pF 实测（用例 `ota5t-single-stage`）：

| 版本 | 增益 | 说明 |
|---|---|---|
| 5T，输入 L=0.8µ、镜像 L=2µ、尾 20 µA | **44.1 dB**（tt） | 已在 5T 的长沟道上限一侧 |
| 同上，ss/125/1.62 | **27.8 dB** | 热角 gm、ro 同时掉，单级没东西兜底 |
| 5T + 尾 40 µA + 输入 24µ | 44.1 dB，UGF 5.8 MHz | 电流买速度，**买不到增益** |
| 5T，镜像 L 2µ→4µ | **崩**（out 0.19 V，−27 dB） | 镜像 L 不是自由旋钮 |

教科书区间：最小 L 时 20–28 dB，L≈0.5–1 µm 时 30–40 dB，长沟道 5T 可到 40–50 dB。要上 60 dB 必须
**cascode 或第二级**——这是结构变更，不是调尺寸。

**cascode 的规则（都是踩出来的）**
- **cascode 必须有独立偏置支路。** 把 cascode 栅接到镜像节点（自偏置，栅=自己漏）会把支路压死：
  我们的 7T 版本实测 **6.6 dB、out 0.377 V**。正确做法是用 PMOS 二极管 + 镜像电流生成 VCP
  （`VCP ≈ VDD − |Vgs|`），再拿 VCP 偏置 cascode 栅。
- **cascode 买增益，也会挪极点。** 公开的折叠共源共栅参考（`l4hu/cmos-folded-cascode-opamp`）
  做到 62 dB，但 **PM = −89.66°（不稳定）**。补偿（加大 Cc 或加调零电阻 Rz ≈ 1/gm）必须同一轮做掉，
  否则只是把"增益不够"换成"不稳定"。
- **5T 的极性**：非反相输入是接在**二极管侧**（M1）的那一路。把 INP 接到镜像输出侧会得到 DC 相位 180°——
  这是靠极性闸门抓出来的，不是靠看图看不出。
