# 深圳 / 广东口径（regional-rules）

> 目标：深圳优先的地方口径。**本文件所有地方数字均以 `data/regional-profile.json` 为准**，文中 `{{...}}` 占位符从该文件取值。当前地区：{{region.name}} · {{region.province}}。
> 切换地区请只改 `data/regional-profile.json`（说明见 `data/regional-profile.md`）。

## 一、最低工资标准

- 现行：**{{minimum_wage.monthly}} 元/月**（非全日制 {{minimum_wage.hourly_part_time}} 元/小时），自 {{minimum_wage.effective_from}} 起施行。
- 用于：一裁终局金额门槛、加班费基数下限、法律援助经济困难标准等。

## 二、加班费倍数

- 工作日 {{overtime.weekday_rate}} 倍、休息日 {{overtime.restday_rate}} 倍、法定节假日 {{overtime.holiday_rate}} 倍（与全国一致，见 overtime-and-leave.md）。
- 本地基数口径：{{overtime.base_rule}}（{{overtime.local_article}}）。

## 三、地方工资支付条例

依据 {{wage_payment_regulation.name}}（{{wage_payment_regulation.amended}} 修改施行，以现行文本为准）：
- 举报情形：{{wage_payment_regulation.report_article}}；
- 合伙人连带责任：{{wage_payment_regulation.partner_joint_liability_article}}。

> {{wage_payment_regulation.old_articles_note}}。

## 四、二倍工资时效（本地口径）

- {{double_wage.local_limitation}}（见 double-wage.md）。

## 五、社保补缴

- 社保补缴本身**不属于劳动争议仲裁/法院受案范围**（{{social_insurance.note}}）。
- 路径：先通过仲裁/诉讼确认劳动关系，再持生效文书向社保征收机构申请补缴。

## 六、律师费由用人单位承担（本地特例）

- {{lawyer_fee.employer_pays_article}}：劳动者胜诉，律师代理费可由用人单位承担，最高不超过 **{{lawyer_fee.employer_pays_cap}} 元**，须在{{lawyer_fee.claim_timing}}（见 legal-representation-and-fees.md）。

## 六之二、深圳关键条文：条号与要点（引用表，不是数字表）

> 本节只解决「被问到时能报出条号」；具体数额仍取 `data/regional-profile.json`。
> 版本提示：{{wage_payment_regulation.name}} 于 {{wage_payment_regulation.amended}} 修正施行，
> 该次修正主要涉及年休假等假期与最低工资条款，**未改变**工资支付表保存年限、
> 加班工资倍数与停工停产规则。

| 条 | 要点 | 用来顶什么抗辩 |
|---|---|---|
| 第五条 | 用人单位应按时、足额支付工资 | 「经营困难所以缓发」 |
| 第八条 | 工资支付制度须经集体协商或其他民主方式制定，并向全体员工公布 | 「按公司制度扣的」 |
| 第十二条 | 因故不能按期支付可延期 5 日；因经营困难需超 5 日的，须经工会或本人**书面同意**，最长不超过 15 日 | 「行业惯例就是晚发」 |
| 第十三条 | 解除或终止时，支付周期不超过 1 个月的工资，应在 3 个工作日内一次付清 | 「下个月一起发」 |
| 第十五条 | 须制作工资支付表，载明正常工作时间、加班时间、正常工资、加班工资；**至少保存 3 年**；须向员工提供工资清单 | 「考勤只存 3 个月」「没有工资表」 |
| 第十八条 | 加班工资：工作日 150%、休息日 200%、法定节假日 300% | 「工资里已经包含加班费」 |
| 第二十二条 | 年休假、婚丧假、产假等假期视为正常劳动并支付工资 | 「休假期间不发工资」 |
| 第二十八条 | 非因员工原因停工停产：一个工资支付周期（最长 30 日）内按正常工资；超过的按不低于当地最低工资 80% 支付生活费 | 「放假就没工资」 |

**怎么用**：对方每提一个抗辩，先找它想绕开的是哪一条，再把条号写在你的书面材料里。
条号比形容词有用——「不符合《深圳市员工工资支付条例》第十二条」比「你们违法拖薪」硬得多。

## 六之三、深圳中院 2015 年裁判指引（引用纪律）

- 性质：**法院内部裁判指引，不是法规、不是司法解释**。仲裁阶段只作参考意见提出，
  不能写成「法律规定」。
- 常用条：第 25 条第（6）项（加班举证）、第 61 条（加班工资基数）、
  第 62 条（「工资已含加班费」怎么破）、第 100 条（每周六天但不超 40 小时属标准工时）、
  第 112 条（律师费三件套）。
- 要点与打法：`references/precedents/shenzhen-court-guidelines-2015.md`。
- 引用格式：写全「《深圳市中级人民法院关于审理劳动争议案件的裁判指引》第 X 条」，
  并核现行版本；指引可能修订。

## 七、数据核对清单

- [x] 月最低工资：{{minimum_wage.monthly}} 元/月（{{minimum_wage.effective_from}}）
- [x] 上年度在岗职工月平均工资：{{avg_monthly_wage.on_job_2025}} 元/月（3 倍封顶 {{avg_monthly_wage.triple_cap}}）
- [x] 地方工资支付条例：{{wage_payment_regulation.name}}（{{wage_payment_regulation.amended}}）
- [ ] 工会法律援助现行办法（需进一步核实）
- [ ] 律师费市场实际报价（以律所书面报价为准）
- [x] 数据核实月份：{{region.verified_at}}

---

> 免责声明：本文件不构成法律意见，所有地方数字须核实现行规定，并以 `data/regional-profile.json` 为准。
