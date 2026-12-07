# 地方口径数据卡（regional-profile）

> **这是本 Skill 全部地方性数据的唯一来源（Single Source of Truth）。**
> 当前地区：**{{region.name}} · {{region.province}}**，核实截止：{{region.verified_at}}。
> 切换城市/省份时，**只改 `data/regional-profile.json` 这一个文件**，并同步更新本说明卡的来源与日期。

## 一、为什么要有这个文件

references/ 与 assets/ 里出现的每一个地方数字（最低工资、社平工资、律师费上限等），都写成 `{{字段路径}}` 占位符，统一从 `data/regional-profile.json` 取值。这样换地区时不会漏改、不会前后矛盾。

**占位符规则**：形如 `{{minimum_wage.monthly}}` 的写法 = 读取 JSON 中 `minimum_wage.monthly` 的值。AI 生成文书或分析前必须先解析这些占位符。

## 二、字段清单（当前值）

### 1. 地区
| 字段 | 值 | 说明 |
|---|---|---|
| `region.name` | {{region.name}} | 城市 |
| `region.province` | {{region.province}} | 省份 |
| `region.verified_at` | {{region.verified_at}} | 数据核实年月 |

### 2. 最低工资
| 字段 | 值 | 来源 |
|---|---|---|
| `minimum_wage.monthly` | {{minimum_wage.monthly}} 元/月 | {{minimum_wage.source}} |
| `minimum_wage.hourly_part_time` | {{minimum_wage.hourly_part_time}} 元/小时 | 同上 |
| `minimum_wage.effective_from` | {{minimum_wage.effective_from}} | 施行日期 |

### 3. 社平工资（经济补偿 3 倍封顶用）
| 字段 | 值 | 来源 |
|---|---|---|
| `avg_monthly_wage.on_job_2025` | {{avg_monthly_wage.on_job_2025}} 元/月 | {{avg_monthly_wage.source}} |
| `avg_monthly_wage.triple_cap` | {{avg_monthly_wage.triple_cap}} 元/月 | 3 倍封顶值 |

### 4. 加班费
| 字段 | 值 |
|---|---|
| `overtime.weekday_rate` | {{overtime.weekday_rate}} 倍 |
| `overtime.restday_rate` | {{overtime.restday_rate}} 倍 |
| `overtime.holiday_rate` | {{overtime.holiday_rate}} 倍 |
| `overtime.daily_wage_divisor` | {{overtime.daily_wage_divisor}} |
| `overtime.base_rule` | {{overtime.base_rule}} |
| `overtime.local_article` | {{overtime.local_article}} |

### 5. 地方工资支付条例
| 字段 | 值 |
|---|---|
| `wage_payment_regulation.name` | {{wage_payment_regulation.name}} |
| `wage_payment_regulation.amended` | {{wage_payment_regulation.amended}} |
| `wage_payment_regulation.report_article` | {{wage_payment_regulation.report_article}}（举报） |
| `wage_payment_regulation.partner_joint_liability_article` | {{wage_payment_regulation.partner_joint_liability_article}}（合伙人连带） |
| `wage_payment_regulation.old_articles_note` | {{wage_payment_regulation.old_articles_note}} |

### 6. 未签合同二倍工资
| 字段 | 值 |
|---|---|
| `double_wage.local_limitation` | {{double_wage.local_limitation}} |
| `double_wage.statute_article` | {{double_wage.statute_article}} |

### 7. 律师费
| 字段 | 值 |
|---|---|
| `lawyer_fee.risk_fee_prohibited` | {{lawyer_fee.risk_fee_prohibited}} |
| `lawyer_fee.risk_fee_article` | {{lawyer_fee.risk_fee_article}} |
| `lawyer_fee.employer_pays_on_win` | {{lawyer_fee.employer_pays_on_win}} |
| `lawyer_fee.employer_pays_cap` | {{lawyer_fee.employer_pays_cap}} 元 |
| `lawyer_fee.employer_pays_article` | {{lawyer_fee.employer_pays_article}} |
| `lawyer_fee.claim_timing` | {{lawyer_fee.claim_timing}} |
| `lawyer_fee.evidence_required` | {{lawyer_fee.evidence_required}} |

### 8. 法律援助
| 字段 | 值 |
|---|---|
| `legal_aid.economic_threshold_multiplier` | {{legal_aid.economic_threshold_multiplier}} 倍 |
| `legal_aid.economic_threshold_rule` | {{legal_aid.economic_threshold_rule}} |
| `legal_aid.union_aid_note` | {{legal_aid.union_aid_note}} |
| `legal_aid.hotline_legal` | {{legal_aid.hotline_legal}} |
| `legal_aid.hotline_hr` | {{legal_aid.hotline_hr}} |

### 9. 官费
| 字段 | 值 |
|---|---|
| `court_fees.arbitration_fee` | {{court_fees.arbitration_fee}}（{{court_fees.arbitration_fee_note}}） |
| `court_fees.litigation_fee_per_case` | {{court_fees.litigation_fee_per_case}} 元/件 |
| `court_fees.preservation_fee_cap` | {{court_fees.preservation_fee_cap}} 元 |
| `court_fees.enforcement_fee_note` | {{court_fees.enforcement_fee_note}} |

### 10. 社保
| 字段 | 值 |
|---|---|
| `social_insurance.back_payment_in_arbitration` | {{social_insurance.back_payment_in_arbitration}} |
| `social_insurance.note` | {{social_insurance.note}} |

## 三、如何切换到其他地区（上海 / 北京 / 其他）

1. 打开 `data/regional-profile.json`；
2. 逐项把 `深圳/广东` 的值替换为目标地区的现行值（务必查官方最新公布，保留来源与日期）；
3. 改动 `region.name`、`region.province`、`region.verified_at`；
4. **如果目标地区没有某项本地规则**（例如律师费不由公司承担、没有专门的工资支付条例）：
   - 把 `lawyer_fee.employer_pays_on_win` 设为 `false`；
   - 把对应 `*_article` 字段改为 `"无（该地区无此规定）"`；
   - `wage_payment_regulation.name` 填该地条例名，或填 `"无专门条例"`；
5. 保存后，所有 references/ 与 assets/ 的 `{{...}}` 占位符会自动反映新值，无需逐个改文本。

> ⚠️ 本文件的值须以官方最新文本为准；`verified_at` 过期后请重新核对。

---

> 免责声明：本数据卡仅供流程参考，不构成法律意见。所有地方标准须以当地官方最新公布为准。
