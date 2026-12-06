# 0003 — 单级 OTA 的增益上限：到顶就换结构，不再调尺寸

- **Status**: Accepted (2026-12-05)
- **Context**: 五管 OTA 只有一级，`Av = gm1·(ro2 ∥ ro4)`。实测（tsmc18rf / 1.8 V / CL=10 pF）：
  44.1 dB（tt）、27.8 dB（ss/125）。把尾电流加倍、输入对 24 µm 后，UGF 从 3.06 拉到 5.84 MHz，
  但增益**一点没动**；把镜像 L 从 2 µm 加到 4 µm，输出直接崩到 0.19 V。
  另一条路（7T 自偏置 cascode：栅接镜像节点）实测 6.6 dB —— 支路被压死。
- **Decision**:
  1. 单级 5T 的增益目标定在 **40–50 dB**（长沟道上限），**不接受** “调 W 冲到 60 dB” 的要求；
  2. 需要 60 dB 以上时，必须做**结构升级**：独立偏置支路的 cascode（+20~30 dB）或两级；
  3. cascode 的栅偏置**不得**自偏置（栅接自身漏/镜像节点），必须由独立支路生成 VCP；
  4. 引入 cascode 时，补偿（Cc / Rz）必须在同一轮改完——公开参考里 62 dB 伴随 PM = −89.66°。
- **Consequences**:
  - 器件数增加（7T~9T），面积与偏置复杂度上升；
  - 换来热角不再塌陷，且 PM 可控；
  - 调尺寸的时间不再浪费在物理上限之外。
- **Alternatives**:
  - 继续调 W/L —— 被否：`gm·ro` 由沟道长度与偏置决定，宽度无效；
  - 接受热角 27.8 dB —— 被否：与标称差 16 dB，不可用；
  - 直接照搬参考的 18 管折叠共源共栅 —— 暂缓：其 PM 为负，需重做补偿。

## 证据

- `design_cases/ota5t-single-stage.json`（4 次尝试与全部 corner 数据）
- `design_cases/reference/folded-cascode-ota.md`（l4hu 参考：62 dB / PM −89.66°）
