# 计算：N / N+1 / 2N / 加班费 / 年假 / 二倍工资 / 停工停产（calculation）

> 目标：完整公式与推导。所有金额计算必须展示推导过程，禁止只给结论。深圳/广东封顶标准须核实现行规定。

## 一、月工资基数（monthly wage）

- 基数 = 劳动者离职前 12 个月的平均应发工资（含奖金、津贴、加班费等，以当地口径为准）。
- 本地封顶口径：月工资高于本地区上年度职工月平均工资 3 倍的，按 3 倍封顶；本地上年度职工月均工资 {{avg_monthly_wage.on_job_2025}} 元、3 倍封顶 {{avg_monthly_wage.triple_cap}} 元（取自 `data/regional-profile.json`）。

## 二、经济补偿 N

依据《劳动合同法》第四十七条：

```
工作年限 n（年）
  - 每满 1 年 → 1 个月工资
  - 6 个月以上不满 1 年 → 按 1 年
  - 不满 6 个月 → 0.5 个月
N = n_折算 × 月工资
```

封顶规则（需核实现行标准）：

```
若 月工资 > 本地区上年度职工月均工资 × 3：
  月工资基数 = 上年度职工月均工资 × 3
  支付年限最高不超过 12 年
```

## 三、赔偿金 2N

依据《劳动合同法》第八十七条：

```
2N = 2 × 经济补偿 N
```

## 四、代通知金 N+1

仅《劳动合同法》第四十条情形且未提前 30 日书面通知：

```
N+1 = N（经济补偿） + 1 个月工资（代通知金）
```

## 五、二倍工资差额

依据《劳动合同法》第八十二条：

```
期间 = 用工满 1 个月次日起 至 满 1 年前一日（最长 11 个月）
二倍工资差额 = 月工资 × 期间月数
```

## 六、加班费

```
工作日延时 = 小时工资 × 1.5 × 延时小时数
休息日     = 日工资 × 2 × 休息日加班天数（或对应小时）
法定节假日 = 日工资 × 3 × 节假日加班天数
日工资 = 月工资 ÷ 21.75
小时工资 = 月工资 ÷ 21.75 ÷ 8
```

## 七、未休年休假

```
未休年休假工资 = 日工资 × 应休未休天数 × 300%
（含已支付的正常工资 100%，可主张差额 200%）
```

## 八、停工停产差额

依据《工资支付暂行规定》第十二条、《广东省工资支付条例》第三十九条（广东 80% 口径，细则见 `shutdown-wage.md`）：

```
第一周期差额     = 正常工作时间工资 − 该周期实发
未安排工作生活费 = 最低工资 × 80% × 未安排工作月数
```

## 九、脚本

- `scripts/calculate_compensation.py` 实现 N/N+1/2N/二倍工资；加 `--overtime-*` 与 `--annual-leave-days` 参数后同一次调用可算加班费与未休年假。
- 使用示例：

```bash
python3 scripts/calculate_compensation.py \
  --hire 2020-01-01 --leave 2022-12-31 --salary 8000 \
  --overtime-weekday-hours 20 --overtime-restday-hours 16 \
  --overtime-holiday-hours 8 --annual-leave-days 5
```

## 十、落卷：03_金额计算 的四层结构（防"无头案"）

金额只在案卷里算一次，且必须可复算。`03_金额计算/` 固定四个文件，各管一层，**不许合并、不许只留一张结论表**：

| 文件 | 层级 | 写什么 | 硬要求 |
|---|---|---|---|
| `计算数据.json` | **输入层＝唯一数值源** | 月应发/实发、已付款、停工年度实收、年假天数、折算参数 | 全案金额只此一处；文书里不许出现第二个数字源 |
| `计算来源与口径.md` | **数据源层** | 每个数值 → 证据编号 → 原始文件名 → 重取方式；另列"哪些数不进计算" | 查不到出处的数字不许进请求书 |
| `赔偿计算.md` | **公式层** | 每项请求的完整推导，引用 JSON 字段名而非硬写数 | 禁止只给结论 |
| `时效核查.md` | **期限层** | 起算点、截止日、剩余天数 | 每月复核一次 |

调用链只有一条，出现第二条即为错：

```
证据原件 → 计算数据.json → recalc.py → 赔偿计算.md → case.json.claims → 文书/清单
```

`case.json.claims` 是**输出**，不得手改；改数先改 `计算数据.json`，再跑脚本回写。

### 计算数据.json 最小结构

```json
{
  "case_id": "…", "as_of": "YYYY-MM-DD",
  "params": { "monthly_days": 21.75, "annual_leave_pay_rate": 2.0,
              "annual_leave_days_per_year": 10, "overtime_days": 0, "overtime_rate": 2.0 },
  "wage_months": [ { "month": "YYYY-MM", "payable": 0, "paid": 0, "due_date": "YYYY-MM-DD",
                     "usable": true, "evidence": ["06"] } ],
  "payments":   [ { "date": "YYYY-MM-DD", "amount": 0, "allocated_to": "YYYY-MM" } ],
  "spring_festival": [ { "year": 2024, "prev_paid": 0, "next_paid": 0, "actual_paid": [0], "evidence": ["04c"] } ],
  "annual_leave": { "daily_wage_base": 0, "years": [ { "year": 2024, "days": 10 } ],
                    "claimed_years": [2024] },
  "variant_rules": [
    { "label": "某期补齐后", "drop_months": ["YYYY-MM"],
      "note": "该期已发：请求 1 改余下月份，已付款改抵余下月份" },
    { "label": "下期未发", "add_months": ["YYYY-MM"],
      "note": "该期到期未发：并入请求 1" }
  ],
  "claim_definitions": {
    "claim_1": { "item": "工资差额", "months": ["YYYY-MM"], "deduct_payments": true },
    "claim_2": { "item": "未休年假" }, "claim_3": { "item": "停工差额" }
  }
}
```

字段说明：

- `spring_festival[].actual_paid` 是**数组**：春节跨月（如放假从 1/22 开始）时放两个月实收，脚本按 `len(actual_paid)` 放大应得；只放一个月就会少算一半。
- `payments[].allocated_to` 必须写清算抵哪个月（未注明的按"先到期先抵"并在案卷里写明规则），否则同一笔款会被重复扣减或漏扣。
- `usable: false` 用于"已发锚点月"与"尚未到期月"；条件成就（如 12-20 未发）时改 true 并加入 `claim_definitions.claim_1.months`。

### 校验命令

```bash
python3 scripts/recalc.py --case-dir .            # 看推导
python3 scripts/recalc.py --case-dir . --check     # 与 case.json 对账，不一致退出码 1
```

**对账不通过 = 不许改文书、不许递件。** 递件前 `check_case.py` 与 `recalc.py --check` 两个都要过。

---

> 免责声明：本文件不构成法律意见，封顶标准与地区数字以最新官方文本为准，须核实现行规定。
