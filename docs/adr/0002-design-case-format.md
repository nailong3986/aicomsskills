# 0002 — 设计用例记录“迭代轨迹”，不是“最终尺寸”

- **Status**: Accepted (2026-12-04)
- **Context**: 四个设计做下来，最终尺寸本身几乎没有迁移价值——它绑定 PDK、VDD、CL 和当时的目标。
  真正可复用的是**因果链**：改了哪个参数，哪个指标动了多少，为什么。截图不可比对（同一电路有无数种
  画法），最终网表不可解释（不知道从哪来）。
- **Decision**: 每个设计一份 JSON，字段固定：
  `targets / corners / start_sizes / iterations[] / outcome / lessons`。
  `iterations[]` 每条必须带改动前后指标与 verdict；**失败迭代保留**；判据不达标时写
  `outcome.alternate_verdict`，**不允许修改 `targets` 来迁就结果**。
- **Consequences**:
  - 每个设计多花约 20 分钟整理；
  - 换来可检索的历史：新设计可以问“上次同类问题是怎么解的”；
  - 失败样本（如 69.84 dB 差 0.16 dB）保留下来，暴露该拓扑的真实上限。
- **Alternatives**:
  - 只存最终网表 —— 被否：不可解释、不可迁移；
  - 只存截图 —— 被否：不可复算、不可比对；
  - 只存成功用例 —— 被否：失败才是信息量最大的部分。

## 证据

- `design_cases/ota5t-single-stage.json`：4 次尝试（含自偏置 cascode 6.6 dB 的失败）全部保留。
- `design_cases/two-stage-miller-pmos-input.json`：`status: FAIL` + `alternate_verdict: PASS if ≥69.5 dB`。
