# 用例库索引（自动生成，勿手改）

共 14 个 case。检索：`python design_cases/case_record.py query --topology <词> --mechanism <机制>`。本文件由 `case_record.py index` 生成。

## 一、案例一览

| case | PDK | status | steps | 角数 | 拓扑 |
| --- | --- | --- | --- | --- | --- |
| bias-and-sc-cmfb | tsmc18rf | IN-PROGRESS | 5 | 1 | 电阻参考 + 二极管堆 + 镜像的完整偏置网络；对称开关共模反馈（SC-CMFB |
| diffamp-cs-load | tsmc18rf | PASS | 3 | 7 | NMOS 差分对 + PMOS 电流镜负载（电流源负载）+ NMOS 尾电流源  |
| diode-load-diffamp | tsmc18rf | PASS | 5 | 7 | MOS 二极管负载差分对（单级）+ 输出泄放电流源；NMOS 偏置镜，testb |
| fixture-fail-single-stage | fixture-pdk | FAIL | 2 | 2 | 五管 OTA（NMOS 差分对 + PMOS 镜像负载 + NMOS 尾电流源） |
| fixture-pass-two-stage | fixture-pdk | PASS | 3 | 7 | 两级米勒运放（NMOS 输入对 + PMOS 镜像负载 + NMOS 共源第二级 |
| full-real-sc-amp | tsmc18rf | PASS | 10 | 5 | 全真实器件翻转式 SC 采样保持：真实 CMOS 传输门 + 晶体管级全差分两级 |
| gmid-flow-two-stage | tsmc18rf | IN-PROGRESS | 5 | 1 | 两级运放（NMOS 差分对 + PMOS 镜负载 + NMOS 共源第二级 +  |
| opamp15-fc-rebuild | tsmc18rf | IN-PROGRESS | 7 | 7 | 15 管两级运放：NMOS 差分对 + PMOS 镜像负载 + NMOS 共源第 |
| ota5t-single-stage | tsmc18rf | FAIL | 5 | 7 | 五管 OTA：NMOS 差分输入对 + PMOS 电流镜负载 + NMOS 尾电 |
| sc-mos-integration | tsmc18rf | PASS | 5 | 7 | 翻转式全差分 SC 采样保持 + 真实 CMOS 传输门 + 全差分运放 + C |
| switch-ron-bootstrap | tsmc18rf | PASS | 5 | 7 | NMOS/PMOS 单管开关、CMOS 传输门、栅压自举开关 |
| two-stage-cascode-cmfb | tsmc18rf | IN-PROGRESS | 9 | 7 | NMOS 差分对 + PMOS 镜像负载 + NMOS 共源第二级（含 NMOS |
| two-stage-miller-nmos-input | tsmc18rf | PASS | 7 | 7 | NMOS diff pair + PMOS current-mirror loa |
| two-stage-miller-pmos-input | tsmc18rf | FAIL | 7 | 7 | PMOS 差分对 + NMOS 镜像负载 + NMOS 共源第二级 + PMOS |

## 二、失败机制 → 案例（反向索引）

| 机制 | 案例 | 出处 |
| --- | --- | --- |
| bias-starved | bias-and-sc-cmfb(keyword), gmid-flow-two-stage(keyword), sc-mos-integration(keyword), two-stage-cascode-cmfb(keyword) | 4 |
| cm-snap | bias-and-sc-cmfb(keyword), two-stage-cascode-cmfb(keyword) | 2 |
| rail-pinned | gmid-flow-two-stage(keyword), two-stage-cascode-cmfb(keyword) | 2 |
| headroom | diode-load-diffamp(keyword), fixture-fail-single-stage(explicit), fixture-pass-two-stage(explicit), full-real-sc-amp(keyword), gmid-flow-two-stage(keyword), opamp15-fc-rebuild(keyword), ota5t-single-stage(keyword), two-stage-cascode-cmfb(keyword) | 8 |
| polarity-flip | full-real-sc-amp(keyword), ota5t-single-stage(keyword), two-stage-miller-nmos-input(keyword), two-stage-miller-pmos-input(keyword) | 4 |
| startup | — | 0 |
| cmfb-authority | bias-and-sc-cmfb(keyword), diode-load-diffamp(keyword), fixture-pass-two-stage(explicit), full-real-sc-amp(keyword), opamp15-fc-rebuild(keyword), sc-mos-integration(keyword), two-stage-cascode-cmfb(keyword), two-stage-miller-pmos-input(keyword) | 8 |
| parasitic | bias-and-sc-cmfb(keyword), diffamp-cs-load(keyword), ota5t-single-stage(keyword) | 3 |
| corner-collapse | diffamp-cs-load(keyword), diode-load-diffamp(keyword), fixture-fail-single-stage(explicit), full-real-sc-amp(keyword), ota5t-single-stage(keyword), switch-ron-bootstrap(keyword), two-stage-cascode-cmfb(keyword), two-stage-miller-nmos-input(keyword), two-stage-miller-pmos-input(keyword) | 9 |
| startup-degenerate | — | 0 |

## 三、每个 case 的首条教训

- **bias-and-sc-cmfb**: 偏置网络定的是直流电流，定不住输出共模——后者要 CMFB
- **diffamp-cs-load**: GBW ≈ gm1/(2πCL)：CL 从 3 pF 加到 20 pF 后，要看 gm1 而不是镜负载的 ro
- **diode-load-diffamp**: 单端二极管负载没有 CMFB：输出直流点由 PMOS 输入对与 NMOS 负载的强度比决定，对 corner 天然敏感
- **fixture-fail-single-stage**: 单级 OTA 的增益短板在 Rout：加长镜像 L 会把工作点推出饱和，热角直接塌陷
- **fixture-pass-two-stage**: 相位裕度不足先看 Cc 与 Rz，不要先加宽输入对
- **full-real-sc-amp**: SC 虚地节点必须按环路实际产生的共模选输入对极性（NMOS 需 ≥0.87 V，SC 节点只有 0.6–0.9）
- **gmid-flow-two-stage**: Spectre 网表模式可直接 save 器件工作点参数（M1:gm 等），无需 Ocean 即可建 gm/Id 表
- **opamp15-fc-rebuild**: 网表缺 VDD 电压源时 Spectre 只报 'VDD is not a device instance'，所有节点为 0
- **ota5t-single-stage**: 5T OTA 是单级：增益 ≈ gm1·(ro2||ro4)，比两级低 30 dB 量级；PM 天然高（单极点，~88°）
- **sc-mos-integration**: 翻转式 SC 级的运放输入必须在 φ1 复位到共模，否则差分输出恒为 0（共模却正常）
- **switch-ron-bootstrap**: 测开关 Ron 不能用理想电流源串联（多解），也不能把输出钳到 0 V（偏置错）
- **two-stage-cascode-cmfb**: nmos2v/pmos2v 的栅极与体端在同一水平线上，从栅极向右走线会短到 bulk（网表会显示栅极是悬空内部网）
- **two-stage-miller-nmos-input**: 第二级镜比（M7/M0）决定输出直流点：18.7 倍直接把 vout 拉到 0.03 V，增益只剩 31 dB
- **two-stage-miller-pmos-input**: PMOS 偏置二极管要求参考电流从 IBIAS 抽到地；vdd->ibias 的 IREF 会让节点浮到 2.5 V
