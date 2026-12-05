# design_cases —— 设计用例库

一次设计 = 一个用例。用例不是截图、不是最终网表，而是**可复现的指标 + 起始尺寸 + 迭代轨迹 + 判定**。

## 目录

```
design_cases/
├── README.md                       本文件
├── case_record.py                  记录器：从 PSF 算指标、追加迭代、判定 PASS/FAIL
└── <case_id>.json                  每个用例一份
```

## 用例 JSON 格式

| 字段 | 含义 |
|---|---|
| `case_id` | 唯一标识，同一设计换 PDK 用 `<id>_<pdk>`，用 `supersedes` 关联 |
| `pdk` / `vdd_v` / `cl_pf` / `vcm_v` | 环境上下文（缺了就不可比） |
| `topology_family` | 拓扑族一句话 |
| `ports` | 端口名与顺序（对照 symbol） |
| `targets` | 判据：`{"gain_db":{"min":70}, ..., "vout_v":{"min":0.4,"max":1.1}}` |
| `corners` | 要跑的 7 个 corner 标签 |
| `start_sizes` | 起始 W/L（从哪里出发） |
| `final_sizes` | 最终 W/L |
| `iterations[]` | 迭代轨迹：`step` / `change` / `note` / `worst` / `status` / `slew` |
| `corners_latest` | 最近一次逐 corner 指标（工具自动填） |
| `outcome` | 汇总：`status` + 极值 |
| `tran` | 瞬态：`sr_plus_vus` / `sr_minus_vus` / `step_mv` / `cl_pf` |
| `artifacts` | 交付物路径 |
| `lessons` | 可迁移的因果结论（不是流水账） |

## 工具

```bash
# 新建用例骨架
python design_cases/case_record.py new --case <id> --pdk tsmc18rf --vdd 1.8 --cl 10

# 从 PSF 目录重算全部 corner，追加一次迭代并判定
python design_cases/case_record.py record --case <id> --psf simdata/cn \
    --change "M1/M2 16u -> 22u" --note "UGF 不够，加宽输入对" \
    --tran simdata/tran/tran.tran.tran

# 看迭代轨迹 / 列全部用例
python design_cases/case_record.py show --case <id>
python design_cases/case_record.py list
```

PSF 目录约定：`<psf-root>/<prefix><process>_<temp>_<vdd>/` 下放 `*.ac` 与 `dcOp.dc`；
corner 名由目录名反解（例：`n_ss_125_1.62` → `ss/125/1.62`）。

## 为什么这样存

- **数值化**：`iterations[]` 必须有指标前后值，截图只是证据；
- **失败留痕**：只留最终尺寸的用例学不到东西；
- **可比**：同一 `pdk/vdd/cl` 下的用例才能横向比；
- **单调增值**：案例越多，`lessons` 里可迁移的因果结论越多。

## 已有用例

| 用例 | 状态 | 步数 | 说明 |
|---|---|---|---|
| `two-stage-miller-nmos-input` | PASS | 7 | NMOS 输入对 + PMOS 镜像负载两级 Miller，tsmc18rf / 1.8 V / 10 pF；极值：增益 75.32 dB、UGF 5.04 MHz、PM 64.0°、功耗 466 µW |
| `diode-load-diffamp` | PASS | 5 | MOS 二极管负载差分对（单级）+ 输出泄放电流源，tsmc18rf / 1.8 V / 10 pF；**整改前 3/7 失败**（最差 −0.09 dB），整改后极值：增益 9.86 dB、UGF 1.19 MHz、PM 105.3°、功耗 70 µW |

| `two-stage-miller-pmos-input` | FAIL | 7 | PMOS 输入镜像版（参考 Arcadia 骨架重构），tsmc18rf / 1.8 V / 10 pF；6/7 通过，ff/125 = 69.84 dB（差 0.16 dB）；判据不放宽，alternate_verdict 记录“若放宽到 69.5 dB 则 PASS”；已记录 L / 尾电流两次失败尝试 |
**跨拓扑对照**：两个用例同 PDK / VDD / CL，但拓扑族不同（两级 Miller vs 单级二极管负载），
判据也不同（70 dB/5 MHz vs 9.5 dB/1 MHz）——用例格式对两者都成立，说明它不是只为一种电路设计的。| ota5t-single-stage | FAIL | 4 | 五管 OTA 单级，tsmc18rf / 1.8 V / 10 pF；5/7 通过，热角 27.8 dB；记录单级增益/速度上限 |
