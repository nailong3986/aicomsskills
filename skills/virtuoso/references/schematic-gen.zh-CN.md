---
name: schematic-gen
description: 用 vcli 生成 Cadence Virtuoso 原理图（运放、差分对、偏置）——紧凑布局、真实连线，最终形态必须是层次化（DUT + symbol + TB），并且必须走「仿真→改原理图→再仿真」的强制闭环，DC/AC/tran 与 7 个 PVT corner 全部达标才能交付。
---

# 原理图生成（vcli）

以下规则全部来自真实构建的踩坑（opamp2_miller、opamp3_diodeload、opamp3_tb），逐条照做，每一条背后都是一次调试事故。

## BOOT：环境自举（任何设计动作之前先做）

三个进程必须先活着，否则一条命令都跑不通。缺哪个就修哪个，不要先去怀疑电路。

1. **License 服务（5288 端口）** —— `ss -ltn | grep 5288` 必须有监听。缺了会报 `*ERROR* (DB-320001) Unable to obtain the 'Cadence(R) Design Framework II' license`。环境变量 `LM_LICENSE_FILE=5288@127.0.0.1`，服务本身要以 root 起 Cadence 的 lmgrd/cdslmd。
2. **Virtuoso 会话（GUI，DISPLAY=:0）**
   ```bash
   export DISPLAY=:0
   export PATH=/home/EDA_TOOLS/Cadence/IC617/bin:/home/EDA_TOOLS/Cadence/MMSIM15.10.548/tools/bin:$PATH
   export LD_LIBRARY_PATH=/home/EDA_TOOLS/Cadence/IC617/tools.lnx86/lib/64bit:/home/EDA_TOOLS/Cadence/IC617/tools.lnx86/lib:$LD_LIBRARY_PATH
   cd ~/opamp_work && nohup virtuoso > /tmp/v.log 2>&1 &
   ```
   - `virtuoso` **不在**非交互 shell 的 PATH 上；可用的入口是 `IC617/bin/virtuoso`。
   - 直接调 `IC617/tools/dfII/bin/64bit/virtuoso` 会报 `libadeStateXML_sh.so: cannot open` —— 就是上面那条 `LD_LIBRARY_PATH` 没给。
   - 工作目录必须是 `cds.lib` 里定义了库的那个目录。
3. **vcli 桥接守护进程（37145 端口）** —— `vcli session list` 的 `count` 必须 ≥ 1。
   - `~/.cdsinit` 里自动加载桥：`load("~/.local/share/virtuoso-cli/ramic_bridge.il")`。
   - 守护进程二进制：`~/.local/bin/virtuoso-daemon <host> <port>`。
   - 报 `connection_failed … Connection refused` 说明 Virtuoso 或守护进程不在。按顺序重启：license → virtuoso → daemon。

**重启过、或者有人在控制台注销过之后，必须逐条查这四件事**（每一条都各自吃掉过一整轮调试）

1. **虚拟机 IP 会变（DHCP）**。不要假设还是老地址，去读租约：
   `C:\ProgramData\VMware\vmnetdhcp.leases` → 找最新的 `client-hostname "cad01"` 那一段。
2. **X 会话必须是真用户会话，不能停在 gdm 登录界面**。虚拟机停在登录界面时，`DISPLAY=:0` 会报
   `No protocol specified` / `X Window Display Initialization failure`：此时 X 由 gdm 用
   `-auth /run/gdm/auth-for-gdm-*/database` 启动，用户的 `~/.Xauthority` 是过期 cookie，
   而 SSH 会话都是 `Type=tty, Remote=yes`（没有 seat）。用 `xdpyinfo -display :0` 判定；
   `xauth list` 只剩 `unix:10/11/12` 这类旧条目、连不上当前显示，也是同一个信号。
   **解决：在虚拟机控制台登录**（用 `xinit` 在 :1 上临时起 Virtuoso 只能救急，正常工作还是要用户登录）。
3. **license 有两份，只有一份匹配本机**。`IC617/License/License.dat` 里是
   `SERVER Top f0761c13a509 5288`（hostname 和 MAC 都不对）——用它启动时 lmgrd 会打印完 banner 就卡住，
   **5288 不监听、也没有 cdslmd 子进程**。要用 `/home/EDA_TOOLS/license/license.dat`
   （`SERVER cad01 000c294666ab 5288`，`DAEMON cdslmd .../IC617/tools/bin/cdslmd`）：
   ```bash
   su - root -c 'setsid nohup /home/EDA_TOOLS/Cadence/MMSIM15.10.548/bin/lmgrd \
     -c /home/EDA_TOOLS/license/license.dat -l /tmp/lic.log </dev/null >/dev/null 2>&1 &'
   lmstat -c 5288@127.0.0.1   # 期望看到 license server UP (MASTER) + cdslmd UP
   ```
   `-nograph` 模式不需要 X，但 `.cdsinit` 里的桥需要真实显示，所以它在 nograph 下不会加载。
4. **桥的端口是系统分配的，不要拿 37145 当健康检查**。桥会起
   `virtuoso-daemon <host> 0`，端口由系统给，CLI 自己去发现：`vcli session list` 形如
   `localhost-qstsking-36614`。健康标准是 `session list` 的 count ≥ 1，**不是** `ss | grep 37145`。

**路径与栈的事实**
- PDK：`~/opamp_work/cds.lib` → `tsmc18rfpdk` → `tsmc18rf` 位于 `/home/qstsking/TSMC18/mylib/TSMC18_1P6M_MM_RF/tsmc18rf`；模型 `models/spectre/rf018.scs`；器件 `nmos2v`/`pmos2v`（1.8 V）。换 PDK 时先读 `cds.lib`。
- 裸 Spectre：
  ```bash
  export MMSIM_HOME=/home/EDA_TOOLS/Cadence/MMSIM15.10.548
  export LM_LICENSE_FILE=5288@127.0.0.1
  $MMSIM_HOME/tools/bin/spectre -format psfascii -raw ./sim_dir tb.scs
  ```
  PSF 默认是二进制；加 `-format psfascii` 后 `acRun.ac` / `dcOp.dc` 才能 grep 和解析。

**截图与窗口（IC617 的坑）**
- `vcli window screenshot` 在 IC617 **不可用** → 用 `DISPLAY=:0 gnome-screenshot -f /tmp/x.png`；加 `-w` 只截当前聚焦窗口。
- 窗口控制：`wmctrl -l`、`wmctrl -i -a <id>`、`wmctrl -i -r <id> -b add,hidden`、`xwininfo -root -tree`（首次用 `yum install -y wmctrl`）。
- 模态对话框 **「Select Waveform Database」** 会挡住之后所有 `plot()`，并静默把波形删掉。先 `wmctrl -c` 关掉它；而且 `plot()` 之前一定先 `openResults(<psf 目录>)`。
- 最大化的图形窗口会挡住原理图截图：先聚焦目标窗口，再用 `-w` 单独截。

**没有 matplotlib 怎么画图** —— 本机 Python 只带 Pillow。解析 PSF-ASCII（`"freq"` 行 + `"vout" (re im)`）自己画对数横轴；TrueType 用 `C:\Windows\Fonts\arial.ttf`。

## 0. 最终形态（强制）：层次化设计 DUT + symbol + TB

任何放大器/模块都交付**三个 cellview**，绝不交付平铺 MOS 拷贝的 TB：

1. **DUT 原理图** `<cell>` —— 电路本体（MOS、偏置），**不放负载电容、不放激励源**，只留输入输出引脚。
2. **symbol 视图** `<cell>/symbol` —— 三角形/方块符号，引脚与 DUT 端子同名。
3. **testbench** `<cell>_tb` —— 只含：`I0`（DUT 符号实例）、vdc/idc 激励源、analogLib `vdd`/`gnd` 符号、输出端负载电容 `CL`。

- 负载电容挂 **TB 层**，DUT 内部不放。
- 全局网络：DUT 内部用 `vdd!`/`gnd!` 标签；TB 里用一个 PLUS 线标 `vdd!` 的 vdc 源供电，analogLib `gnd` 符号的引脚本身就是 gnd! 全局。
- AC 激励：被驱动输入的 vdc 设 **`acm=1`**。vdc 的正确 CDF 参数是 **`vdc`**（直流电压）、**`acm`**（AC 幅度）、**`acp`**（AC 相位）——`dc`/`dcv`/`acmag` 都不存在。
- 每次 AC 仿真后做**极性检查**：`value(phase(VF("/vout")) 1)` 应 ≈ 0°（驱动同相端）。若是 180°，说明 vip/vin 接反——改连线，不要在报告里掰符号。

## 1. 手工造 symbol（vcli 无此命令，直接驱动 SKILL）

```lisp
cv = dbOpenCellViewByType("lib" "cell" "symbol" "schematicSymbol" "w")
; 引脚：net -> term -> rect fig -> pin（IC617 实测签名）
net = dbCreateNet(cv "vip")
tm  = dbCreateTerm(net "vip" "input")            ; 第一个参数是 NET
fig = dbCreateRect(cv list("pin" "drawing") list(x1:y1 x2:y2))  ; 引脚点处 0.05 方块
pn  = dbCreatePin(net fig)                        ; (net, fig)
; 外形
dbCreateLine(cv list("device" "drawing") list(0:0.3 0.6:0))
dbCreateLabel(cv list("annotate" "drawing") x:y "+" "lowerLeft" "R0" "stick" 0.15) ; 8 参数，字体 "stick"
; 名称标签：创建后必须标 NLP，否则按字面打印
lbl = dbCreateLabel(cv list("annotate" "drawing") 0.3:0.42 "[@instanceName]" "centerCenter" "R0" "stick" 0.1)
lbl~>labelType = "NLPLabel"
; 选择框
dbCreateRect(cv list("instance" "drawing") list(0:-0.3 0.6:0.3))
dbSave(cv)
```

坑：
- `dbCreateRect` 的 bbox 是**两个点** `list(x1:y1 x2:y2)`，不是扁平 4 数列表。
- `dbCreateLabel` 要 **8 个参数**（高度前要有字体 `"stick"`）。
- `cdsTerm("vip")` 标签在手工 symbol 上**不会求值**——别放；TB 走线标签已能显示引脚名。
- `[@instanceName]` / `[@cellName]` 必须设 `~>labelType = "NLPLabel"`。
- 标准运放三角：左边 x=0（y ±0.3），顶点 (0.6,0)；引脚 vip (0,0.15)、vin (0,-0.15)、vout (0.6,0)；vip 旁画 "+"、vin 旁画 "−"。

## 2. 实例化自建 symbol

`vcli schematic place --master opamplib/<cell>/symbol` **会失败**（vcli 走 `dbCreateInst`，对手工 symbol 报错）。用 skill exec 绕过：

```lisp
master = dbOpenCellViewByType("opamplib" "<cell>" "symbol" "schematicSymbol" "r")
schCreateInst(cv master "I0" x:y "R0")
```

analogLib 的 `vdc`/`vdd`/`gnd`/`cap`/`idc` 用 vcli place 正常。

## 3. TB 布线模板（opamp3_tb 实测坐标）

- I0 @ (3.0,0.25) → vip@(3.0,0.4)、vin@(3.0,0.1)、vout@(3.6,0.25)。
- VIP vdc @ (0,0.4) → 直线进 vip；VIN vdc @ (0,−0.9) → L 形到 vin；VDD0 @ (0,2.0) + vdd 符号 @ (0,2.5)；每个源 MINUS 下挂 gnd 符号；CL @ (4.75,0) 从 vout 线垂下，gnd @ (4.75,−0.7)。
- 连线按精确坐标接到 symbol 引脚——放完用 `it~>net~>name` 验证（`FLOAT` = 没接上）。

## 4. 连线规则（DUT 内部仍然适用）

- 所有局部网络用**真实 `vcli schematic wire`**；stub+label 只允许用于全局 `vdd!`/`gnd!`；禁止用接口/引脚代替连线。
- **紧凑间距**：器件列间距 1.0–1.5，不留大空隙。
- 一个节点一个网名：`vout` 标签线搭上 `n1` 标签线会触发 `DB-270004 Illegal bus reference`；合并节点必须整段用同一个网名（二极管负载输出整列都是 `vout`）。
- clap 连字符 bug：负坐标用等号式 `--x=-1.0`，线点前加 `--` 分隔符：`vcli schematic wire --net N -- -0.75,2.1875 -0.75,2.4375`。
- 残留网：错误网名的线删不干净会挡同路径重画（schCreateWire 返回 nil）——先按 bbox 删该网的 figs 再重画。

## 5. CDF 参数名（IC617 + tsmc18rf + analogLib）

| master | 参数 |
|---|---|
| tsmc18rf nmos2v/pmos2v | `w`、`l`、`fingers`、`m` |
| analogLib cap | `c` |
| analogLib res | `r` |
| analogLib idc | **`idc`**（不是 `dc`） |
| analogLib vdc | **`vdc`**（直流电压）、**`acm`**、**`acp`**（不是 `dc`/`dcv`/`acmag`） |

## 6. 引脚偏移（R0 朝向，相对原点，网格 0.0625）

- nmos2v bbox ((-0.425,-0.48125)(0.825,0.28125))：G@(0,0) B@(0.25,0) D@(0.25,0.1875) S@(0.25,-0.1875)
- pmos2v：G@(0,0) B@(0.25,0) D@(0.25,-0.1875) S@(0.25,0.1875)
- analogLib cap/res/idc/vdc：PLUS@(0,0) MINUS@(0,-0.375)；R90 时 MINUS→(+0.375,0)

## 7. 仿真验证（vcli Ocean 流程，跑在 Virtuoso 里）

```bash
V=~/.local/bin/vcli-admin
$V sim setup --lib <lib> --cell <cell>_tb
$V sim run --analysis ac --start 1 --stop 1e10 --dec 20
$V sim measure --expr 'ymax(dB20(mag(VF("/vout"))))' --analysis ac   # VF 是 AC 访问器（VS 是 tran）
$V sim measure --expr 'value(phase(VF("/vout")) 1)' --analysis ac   # 极性闸门：≈0°
```

在虚拟机屏幕开图：skill exec 里 `plot(dB20(mag(VF("/vout"))))` / `plot(phase(VF("/vout")))`，或独立 ViVA：
`/home/EDA_TOOLS/Cadence/IC617/bin/viva -datadir ~/simulation/<cell>_tb/spectre/schematic/psf &`

## 8. 删除/重建 cell 的前置条件

cell 可能开在某个编辑窗口里：先 `dbRevertCellView` 放弃未保存修改、`hiCloseWindow` 关窗，**再** `ddDeleteObj`。否则删除静默失败，新内容叠在旧内容上（会出现 `gnd!` 与 `d1` 短路之类的网络碰撞）。

## 9. 完工闸门

1. `vcli schematic check` → `(0 0)`（有错会阻断网表生成：OSSHNL-109/-514）。
2. `vcli schematic save`。
3. 重新生成的网表里确实包含你要的器件（`grep` 器件行确认）。

**仿真闸门**
4. 直流工作点健康（输出在中段、各管在饱和区）。
5. AC 仿真过极性闸门，增益量级符合拓扑预期（二极管负载 Av ≈ gm₁/(2·gm₃) 只有几倍；镜像负载 ≈ gm·ro 几十 dB）。
6. **7 个 PVT corner 全部达标**（见 §11 第 6 步）。没有 corner 表，就不算交付。

## 10. 指标驱动的参数优化（Spectre 在环）

当某个指标必须打到目标值（比如增益 6 dB → 10 dB），**不要靠手感试**。用有界一维/坐标搜索，把 Spectre 当目标函数。

**步骤**
1. **先写公式定边界。** 二极管负载增益 `Av = gm₁/(2·gm₃)`，`gm = 2·ID/Vov`，`Vov = sqrt(2·ID/(µCox·W/L))` → `Av ∝ sqrt((W/L)₁ / (W/L)₃)`。
   所以增益要 `W1↑`、`W3↓`；但 `W3↓` 会把负载过驱动压塌、毁了输出直流和线性度，必须设下界。
2. **一次评估 = 一次 Spectre 跑。** 写 `opt_eval.sh <变量...>`：开 DUT → `set-param` → check → save → `sim setup/run ac` → 打印 `value(mag(VF("/vout")) 1)`。搜索阶段用窄带（`stop=1e6 dec=5`），比全带宽快约一个数量级。
3. **搜索策略。** 先在最敏感变量上做黄金分割（Brent 一维），再做坐标下降换下一个变量。目标为最小化 `|Av - target|`，每个变量 8–12 次评估即收敛。
4. **两变量强耦合是常态**：W3 取第一步最优后，W1 一路饱和在边界只能到 9.74 dB——差的那点来自**偏置**（VCM 0.55 → 0.70 V），不是尺寸。搜索维度里一定要包含工作点。
5. **最优点复算 + 全带复验**（`start=1 stop=1e10 dec=20`）并重查直流工作点：搜索用窄带，交付要给全貌。

**实测案例（opamp3_diodeload）**：6.11 dB（W1=64u、W3=1.5u、VCM=0.55）→ **10.00 dB**（W1=180u、W3=0.875u、VCM=0.70，vout=0.9906 V）；f-3dB 794 kHz → 562 kHz（负载 gm 下降），UGW 1.41 MHz。增益对偏置天然敏感（两个 gm 都随 Vov 变）——报数时必须带上工作点。

**参考的 GitHub 项目**（都是 agent 工作流，不是数值求解器——搜索器得自己写）：
- `Arcadia-1/analog-agents`：`analog-design`（每个尺寸都要有手算依据、按 effort 限迭代次数）、`analog-evolve`（把经验沉淀成 checklist/wiki）、`checklists/*.yml`（按拓扑给检查项）。
- `GuoJiacheng0402/analog-pilot`：Virtuoso 迁移 + 后仿验证工具链。
- `uos1231234/dsh-plugin-virtuoso-layout`：只涉及版图侧。

## 11. 强制闭环：设计 → 仿真 → 改原理图 → 再仿真

**原理图画完不等于设计做完了。** 设计"做完"的唯一判据是仿真达标，而且**每一处修改都必须落回原理图**。

闭环流程，不允许跳步：

```
1. 画图/定尺寸（DUT + symbol + TB）。
2. schematic check → (0 0)，save。
3. vcli sim netlist --recreate → 跑 Spectre（DC + AC + tran）。
4. 与 spec 比对。有指标不达标 → 走 5；全部达标 → 走 6。
5. 改原理图（vcli schematic set-param / place / wire）→ check → save
   → 回到第 3 步。绝对不允许拿"手改过的网表"当交付结果。
6. PVT 签核：7 个 corner（tt/ss/ff/sf/fs × −40/27/125 ℃ × VDD ±10%）。
   有 corner 不达标 → 回到 5，改尺寸或改拓扑，直到全绿。
7. 才允许报告：附 corner 表 + 迭代轨迹。
```

硬规则（每一条都是踩过之后补的）：

- **手改网表只能用于探索。** 如果某个改动在补过的 `input.scs` 里有效，它**还不算存在**——必须落到原理图、
  重新 netlist、重新验证。否则签核就是假的。
- **`vcli sim netlist --recreate` 不会带上分析语句。** 生成的网表只有器件、subckt 和源，
  没有 `dcOp`/`ac`/`tran`（这些属于 ADE 状态）。跑之前自己追加：
  `dcOp dc` + `ac ac start=1 stop=1e10 dec=20`。忘掉的症状：仿真报 `0 errors`，但没有 `*.ac` 文件。
- **保留迭代轨迹**（变量 → 旧值 → 新值 → 指标前后）。它是"为什么变成这样"的唯一答案来源，也是报告该引用的东西。
- **交付必须写清口径**（见 `spectre-netlist-gotchas` §9.3）：网表来源（vcli 生成 / 手写）、
  是否做过 C&S/check、产出的是 PSF 还是指标、每个进程的终态。

**实测案例（opamp3_diodeload 签核，2026-12-04）**：标称工况过了（10.00 dB），但 PVT 签核 3/7 不达标
（ss/125 ℃/1.62 V → **−0.09 dB**，vout 被顶在 1.15 V；ss/−40 ℃ → 9.33 dB；ff/−40 ℃ → 8.72 dB）。
纯靠调尺寸撞上**硬冲突**：热角要大的 W3 把输出从轨上拉下来，冷角要小的 W3 保持 Vov4 高；
W1/W3/W5/VCM 整个空间扫下来最优折中只有 min ≈ 8.4 dB。
最终达到 7/7 全绿的改动：**在输出端加泄放电流源**（M10 PMOS 镜像 5 µA → M9 二极管 → M8 NMOS
从 vout 泄放约 3.75 µA，M3/M4 加宽到 1 µm）。负载电流降低同时抬高 gm1/gm3、又把输出直流拉回来——
两个失效机理一次解决。结果：增益 9.86–11.62 dB、UGF 1.19–1.81 MHz、PM 105–109°、56–70 µW。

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

## 13. 设计用例记录——学习单位是"用例"，不是"图"

画完的原理图**不是**可迁移的知识。可迁移的是一个**用例**：可复现的指标、拓扑族、起始尺寸、仿真历史、判定。
每个设计存一份 JSON 到 `design_cases/<case_id>.json`，报告里引用它。

```json
{
  "case_id": "two-stage-miller-nmos-input",
  "date": "2026-12-04",
  "pdk": "tsmc18rf", "vdd_v": 1.8, "cl_pf": 10, "vcm_v": 0.9,
  "topology_family": "NMOS 差分对 + PMOS 电流镜负载 + PMOS 共源第二级 + Miller Cc",
  "ports": ["VINP", "VINN", "IBIAS", "VOUT"],
  "targets": {"gain_db": {"min": 70}, "ugf_mhz": {"min": 5}, "pm_deg": {"min": 60},
              "power_uw": {"max": 600}, "vout_v": {"min": 0.40, "max": 1.10}},
  "corners": ["tt/27/1.8", "ss/125/1.62", "ss/-40/1.62", "ff/-40/1.98",
              "ff/125/1.98", "sf/27/1.8", "fs/27/1.8"],
  "start_sizes": {"M1_M2": "16u/0.8u", "M6": "28u/0.8u", "M7": "75u/0.8u", "Cc_pf": 2},
  "iterations": [
    {"step": 1, "change": "M6/M7 28/75 -> 40/40", "gain_db": 79.69, "ugf_mhz": 10.59,
     "pm_deg": 32.8, "power_uw": 242, "vout_v": 0.713, "verdict": "PM 低于 60 -> 加 Cc"},
    {"step": 2, "change": "Cc 2p -> 4p", "pm_deg": 45.3, "verdict": "仍偏低 -> 抬第二极点"},
    {"step": 3, "change": "M6/M7 40/40 -> 80/80", "pm_deg": 62.2, "ugf_mhz": 7.07, "power_uw": 428},
    {"step": 4, "change": "Cc 4p -> 5p", "pm_deg": 66.1, "ugf_mhz": 4.83, "verdict": "UGF 低于 5 -> 加宽输入对"},
    {"step": 5, "change": "M1/M2 16u -> 22u", "gain_db": 79.76, "ugf_mhz": 6.00,
     "pm_deg": 64.9, "power_uw": 429, "vout_v": 0.735, "verdict": "7 corner 全 PASS"}
  ],
  "outcome": {"status": "PASS", "min_gain_db": 75.32, "min_ugf_mhz": 5.04,
              "min_pm_deg": 64.0, "max_power_uw": 466, "vout_range_v": [0.447, 1.015]},
  "artifacts": ["reports/两级Miller运放设计交付.md", "simdata/opamp_n_tb.scs"],
  "lessons": ["M7 镜比决定输出直流点：18.7 倍直接把 vout 拉到 0.03 V",
              "Cc 是 PM 的旋钮，但会吃掉 UGF；靠加宽输入对把 UGF 换回来"]
}
```

**规则**
- 一个用例一份 JSON。`iterations[]` 必须**数字化**（改动前后指标 + 判定 + 下一步动作）。截图是证据，不是记录。
- `verdict` 要引用真实判据（`PM 低于 60`），后人才能分清"真不达标"和"口味不同"。
- **失败的迭代要留着。** 只留下最终尺寸的用例，学不到任何东西。
- **不要把判据改成刚好通过。** 差得很小（例如 0.16 dB）时，保持 `targets` 不动，另加
  `outcome.alternate_verdict = {status, condition}`。改判据会抹掉这个拓扑的真实上限，
  而那恰恰是下一个设计最需要的信息。
- 同设计换工艺 → **新建用例**（`case_id` 加后缀），不要覆盖；用 `supersedes` 关联。
- §10 是搜索器，§13 是搜索结果的**记忆**。

## 14. 错误目录——要维护，不能只扛过去

每个 `schematic check` 报错、每次 Spectre 失败、每个"0 errors 却没有 `*.ac`"的悬案，都变成一条记录。分两层：

1. **`memory/error-catalog.jsonl`** —— 只追加，一次事故一行：
   ```json
   {"id": "DB-270004/vbn-bulk", "date": "2026-12-04", "phase": "check",
    "symptom_re": "Illegal bus reference.*vbn|Net \"vbn\" shorted to net \"gnd!\"",
    "cause": "走线穿过 M8 的衬底引脚(B)，把 vbn 接到了 gnd!",
    "fix": "删掉该网图形(dbFindNetByName -> net~>figs -> dbDeleteObject)，绕开引脚重画",
    "check_cmd": "vcli schematic check", "pdks": ["tsmc18rf"], "hits": 1}
   ```
2. **本 skill §12** —— 晋升后的人类可读表。晋升规则：**命中 ≥2 次**，或该修法改变了工作流。

**排查回路**
```
check / 仿真失败
  -> 按报错信息在 error-catalog 里正则检索
       命中     -> 应用记录的修法，hits +1
       未命中   -> 先修好 -> 追加记录 -> 若超过一个迭代周期才修好，晋升到 §12
```
- 记录**永不删除**；因工具/PDK 变更失效时标 `"status": "obsolete"`，保留 id。
- 记下**能复现的命令**（`check_cmd`），不只是报错文字。
- 一定记 `phase`（`check` / `symbol` / `netlist` / `sim` / `plot`）——同一句报错在不同阶段成因不同。
- 这个目录是唯一**随设计数量单调增值**的资产。

## 15. 拓扑与初值——GitHub 上该拿什么、不该拿什么

用公开仓库拿**拓扑族、比例经验、起始尺寸**；绝不用来逐像素比对。抓下来的一律当数据看，在自己的 PDK 里重新验证。

| 来源 | 提供什么 | 注意 |
|---|---|---|
| `Arcadia-1/analog-circuit-skills` → `two_stage_opamp/scripts/opamp_common.py` | PMOS 输入两级 Miller 运放的整套起始尺寸（PTM 180 nm） | ngspice + PTM 模型，不是 Virtuoso |
| `simosilias/two-stage-nmos-opamp`（README） | NMOS 输入两级、**Virtuoso + gpdk045**、真实 PVT 表、失调条件 | 45 nm、VDD=1 V、CL 很小 |
| `Arcadia-1/analog-agents` → `checklists/amplifier.yml` | 余度 / Vcm / cascode 的可检查规则 | 估算，不是硅数据 |
| `AmpCopilot/Amplifier-Copilot` | 25 种拓扑族 + gm/Id 定尺寸方法（MATLAB） | MATLAB，只给设计空间 |

**可用的种子（抄比例，别抄绝对 µm）**

| 参数 | Arcadia（PMOS 输入，180 nm） | simosilias（NMOS 输入，45 nm） | 推出的比例 |
|---|---|---|---|
| 输入对 W/L | 160 µ / 0.5 µ | 2 µ×4 / 0.5 µ | — |
| 镜像负载 W/L | 60 µ / 0.5 µ | 2 µ×4 / 0.5 µ | 输入对的 0.375 倍 |
| 第二级 W/L | 720 µ / 0.5 µ | 6 µ×12 / 0.5 µ | **输入对的 4.5–5.5 倍** |
| 尾电流/偏置镜 | 120 µ / 0.5 µ | 3 µ×6 / 0.5 µ | 第二级的 0.75–0.9 倍 |
| 第二级负载 | 680 µ / 0.5 µ | — | 尾电流的约 5.7 倍 |
| IBIAS | 120 µA | 10 µA（外部） | — |
| Cc / CL | 12 pF / 1.2 pF | 2 pF / 小 | Cc ≈ CL 的 0.2–0.5（看拓扑） |

**两条能直接迁移的规则**
1. **系统性失调条件**：`S6/S4 = 2·S7/S5`（S = W/L）。simosilias 用它消失调（M7 倍增 4 → 6）。
   仿真前先算一遍：本项目 NMOS 版 `80/4 = 20`，`2·80/8 = 20` ✓。
2. **输入对类型 vs Vcm**：PMOS 输入要求 Vcm 偏低（0…0.3·VDD）；NMOS 输入要求 Vcm 偏高（0.7…1.0·VDD），
   否则尾管失去 Vdsat。本项目 1.8 V 供电用 0.9 V（0.5·VDD）仍然工作，但落在经验区间之外——
   要写进用例，不要默默照抄。

**不要做**：跨 PDK 抄绝对宽度（µCox 和 Vth 都不一样）；相信没有 `.scs` 和指标的仓库；
把"看起来像我的图"当验证。唯一有效的比对是**网表等价 + 同一套 corner 下的指标**。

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
