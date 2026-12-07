# 请律师与费用（legal-representation-and-fees）

> 目标：律师收费机制、红线（禁止风险代理）、律师费承担、官费、法援与工会法援路径、市场参考。每条法条以最新官方文本为准。
> 本文件含 `{{...}}` 占位符，地方数字取自 `data/regional-profile.json`。

## 一、定价机制

依据《律师服务收费管理办法》第四条、第五条：律师服务收费实行政府指导价和市场调节价相结合。

## 二、收费方式

依据《律师服务收费管理办法》第十条，收费方式包括：计件收费、按标的额比例收费、计时收费。

广东律协《广东省律师事务所律师服务费标准制定指引（试行）》第十七、十八条对服务费标准制定作出指引。

## 三、红线：劳动报酬禁止风险代理

以下规范均明确禁止对劳动报酬类案件实行风险代理：

- 《律师服务收费管理办法》第十一条；
- 司法部等三部门《进一步规范律师服务收费的意见》（司发通〔2021〕87号）第四条；
- 广东律协指引第十七条；
- {{lawyer_fee.risk_fee_article}}：律师不得采用风险代理的方式代理劳动者劳动争议案件。

**结论：凡以「赢了再付费 / 按回款抽成」招揽欠薪案 = 违规。**

## 四、律师费承担（地方特例）

- 全国一般原则：「谁委托谁承担」。
- **本地规则（是否有特例见 `lawyer_fee.employer_pays_on_win` = {{lawyer_fee.employer_pays_on_win}}）**：{{lawyer_fee.employer_pays_article}}——劳动者在劳动争议仲裁和诉讼案件中胜诉的，其支付的律师代理费可由用人单位承担，**最高不超过 {{lawyer_fee.employer_pays_cap}} 元**，超过部分由劳动者自行承担。该上限指「同一劳动争议处理全过程（含仲裁、诉讼、执行等阶段）」的总额。
- 关键：须在{{lawyer_fee.claim_timing}}，并附三件套——**{{lawyer_fee.evidence_required}}**，缺一，律师费主张不被采信。

## 五、官费一览

| 项目 | 标准 |
|---|---|
| 劳动仲裁受理费 | {{court_fees.arbitration_fee}} 元（{{court_fees.arbitration_fee_note}}） |
| 劳动争议案件受理费 | 每件 {{court_fees.litigation_fee_per_case}} 元（{{court_fees.litigation_fee_note}}） |
| 保全费 | 最高 {{court_fees.preservation_fee_cap}} 元（见 enforcement.md） |
| 执行费 | {{court_fees.enforcement_fee_note}}（见 enforcement.md） |

## 六、请不起律师的替代路径

### 1. 法律援助（司法局）

- 《法律援助法》第三十一条第（五）项：请求确认劳动关系或支付劳动报酬等事项，属于法律援助范围。
- 《法律援助法》第四十二条第（三）项：进城务工人员申请支付劳动报酬的，**免予经济困难核查**。
- 本地口径：{{legal_aid.economic_threshold_rule}}，追索劳动报酬或工伤赔偿的，应提供法律援助（须核实现行规定）。
- 入口：{{legal_aid.hotline_legal}} / 公共法律服务中心。

### 2. 工会法律援助

- {{legal_aid.union_aid_note}}。
- 申请后 **5 个工作日内**答复（以当地现行办法为准）。

### 3. 免费咨询

- {{legal_aid.hotline_legal}}（司法）、{{legal_aid.hotline_hr}}（人社）。

### 4. 小额自办

- 证据齐全可先做「证据评估型单次咨询」（市场 {{lawyer_fee.market_2026.consult_hourly}}）后自行仲裁。

## 七、律师费市场参考（{{region.verified_at}}，非标准）

> 以下为市场参考区间，**非官方定价，以律所书面报价为准**。

- 简易案：{{lawyer_fee.market_2026.simple_case}}；
- 常规案：{{lawyer_fee.market_2026.normal_case}}；
- 复杂案计时：{{lawyer_fee.market_2026.complex_hourly}}；
- 单次咨询：{{lawyer_fee.market_2026.consult_hourly}}；
- 按标的额比例：10 万以下 {{lawyer_fee.market_2026.ratio_under_10w}}；10 万–100 万 {{lawyer_fee.market_2026.ratio_10w_to_100w}}；100 万–500 万 {{lawyer_fee.market_2026.ratio_100w_to_500w}}。
- 预算建议：{{lawyer_fee.market_2026.budget_ratio}}。

## 八、请律师标准流程（七步）

```
Step1 自查：金额<1万 + 证据齐全 → 优先自办/法援/工会法援
Step2 筛选：3家律所横向比价，查律师执业证
Step3 面谈：案件定性 / 收费方式 / 服务范围(是否含一二审执行) /
           律师费承担主张是否列请求项(上限 {{lawyer_fee.employer_pays_cap}} 元) / 红线检测(是否变相风险代理)
Step4 签约：书面《委托代理合同》明确收费项目金额支付节点发票、服务范围、额外费用、解约退费
Step5 付款：只对公转账到律所账户，索取增值税发票
Step6 台账：每笔费用记入 fee-ledger，附合同/发票/凭证扫描件
Step7 主张：仲裁申请时把"律师代理费XX元由被申请人承担"列为独立请求项
```

## 九、律师聘请反坑清单

- 不接受欠薪案"赢了再付费、按回款 X% 收费"（违规）。
- 不向律师个人微信/支付宝转账；应转律所对公账户。
- 不签口头委托；合同须写具体金额和支付节点。
- 合同不得出现"以案件结果为付款条件"的变相风险代理条款。
- 别忘了在仲裁请求里列"律师费由公司承担"（上限 {{lawyer_fee.employer_pays_cap}} 元，仅在地方有此规定时）。
- 发票 + 转账记录 + 委托合同三件套缺一，律师费主张不被采信。

---

> 免责声明：本文件不构成法律意见，律师费标准与地方数字以最新官方文本及律所书面报价为准，须核实现行规定。
