# 原理图几何（symbol、放置、连线、引脚、参数）

> `schematic-gen` 技能的中文分册，与英文同名文件一一对应；入口见 `../SKILL.md`。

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

## 8. 删除/重建 cell 的前置条件

cell 可能开在某个编辑窗口里：先 `dbRevertCellView` 放弃未保存修改、`hiCloseWindow` 关窗，**再** `ddDeleteObj`。否则删除静默失败，新内容叠在旧内容上（会出现 `gnd!` 与 `d1` 短路之类的网络碰撞）。
