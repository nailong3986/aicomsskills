# 0001 — 禁止“手改网表交付”，修改必须落回原理图

- **Status**: Accepted (2026-12-04)
- **Context**: 网表可以从 `.scs` 直接改到指标达标，但那只是文本。原理图与网表一旦分叉，签核报告
  就失去意义：别人拿到的 cellview 和你跑出结果的电路不是同一个东西。2026-12-03 的会话里，六类
  check 错误全部来自“图和网表不同步”（bulk 短路、`vss!` 浮地、isource 默认 sine、conn 不画线）。
- **Decision**: 任何修复必须通过 `set-param` / `place` / `wire` 改 cellview，然后
  `check → (0 0) → save → netlist --recreate → 仿真`。手改网表仅允许用于探索，且探索结果不得写入交付。
- **Consequences**:
  - 单轮迭代变长（多一次 netlist 与 check）；
  - 换来“交付物 = 仿真对象”的强一致，以及可复算的签核；
  - 代价是必须维护 cellview 的几何（引脚、连线），这部分工作不可跳过。
- **Alternatives**:
  - 只跑标称、不签核 —— 被否：掩盖 corner 失效；
  - 手改网表 + 事后补图 —— 被否：补图容易漏，且无法证明等价。

## 证据

- `design_cases/two-stage-miller-nmos-input.json`：5 次迭代全部经 cellview 修改完成，最终 7/7 PASS。
- `design_cases/diode-load-diffamp.json`：整改（加泄放电流源）先落图再重跑，前后数据可对照。
