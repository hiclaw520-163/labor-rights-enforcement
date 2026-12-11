---
name: labor-rights-enforcement
description: 劳动者维权全链路技能。覆盖工资拖欠追索、违法解除赔偿金（2N/N+1）、经济补偿、未签劳动合同二倍工资、加班费、年休假工资等请求项的定性、金额计算、证据匹配与文书生成；串联劳动监察投诉、劳动仲裁、诉讼、强制执行四阶段，并含律师聘请与费用拆解、被约谈/被辞退的当场应对、被要求签字时的拒签话术、门禁或打卡权限被停的留痕方法、开庭质证与判例引用纪律。当用户提及欠薪、被辞退/开除、2N、N+1、仲裁申请、强制执行、拒不支付报酬罪、请律师、律师费、HR 约谈、让我签字、门禁刷不开、明天去劳动监察、下周开庭等场景时使用。广东深圳口径优先。
license: Apache-2.0
compatibility: 需联网核验法条现行有效性
---

# 劳动维权与执行全链路（labor-rights-enforcement）

面向**劳动者**维权：监察投诉 → 仲裁 → 诉讼 → 强制执行 + 请律师与费用。本文件只做**编排与索引**，实体内容放在 `references/` 的五个分组里（`claims/` 案型卡、`process/` 程序卡、`norms/` 规范卡、`scenes/` 现场场景卡、`precedents/` 判例要点卡），**按需加载，不要一次性全部读取**。

**全局规则**（细则见 `references/norms/role-and-boundaries.md`）：

1. 不编造法条：每条法条标「法律名称 + 条号」+「以最新官方文本为准」；信息不足不下确定性结论。
2. 不承诺胜诉；金额计算必须展示完整推导，禁止只给结论。
3. 不伪造/倒签证据；不接收真实案卷作为公开素材。
4. 不接收欠薪案「赢了再付费」风险代理。
5. 地方数字（最低工资/社平工资/律师费上限等）**一律从 `data/regional-profile.json` 解析占位符取值**（形如两对花括号包字段路径）；解析不到就说「该地区无此规定/待核实」，不得臆造。切换地区只改这一个 JSON。
6. **单一数据源**：同一份数据全库只有一个权威文件——主体资格在 `01_当事人信息/主体资格材料/`，证据本体在 `02_证据材料/01–04/`，金额只在 `03_金额计算/计算数据.json`。`05_递交材料/` 只存清单、四线现场卡与核对表（视图）、**不存证据副本**，递件时用 `scripts/build_submission_pack.py` 现取（见 `norms/case-file-standard.md` 第九节）。
7. **Skill 本体零个人信息**：姓名、单位名、统一社会信用代码、法定代表人、工号、手机／身份证／银行卡、住址、案号、金额、具体日期、案件截图、本机绝对路径，**一律只进案卷，不进 Skill**；示例统一用「张三／示例科技有限公司／YYYY-MM-DD」。改完 Skill 必跑 `scripts/check_skill_hygiene.py --forbidden-file <案卷>/.hygiene/forbidden.txt --history`，0 命中才算完（指纹文件放案卷、已 gitignore）。
8. **一个文件只有一个家**：先判"这是证据，还是对证据的说明／算计／打算"——证据原件进 `02_证据材料/01–04/`，数值只进 `03_金额计算/计算数据.json`，成品文书进 `04`，方案／话术／测算／研判进 `07_过程与策略/`；拿不准进 `00_待归类/`，**不许"先放 02"**。02 里的说明页必须带 `-证据说明`，且不产生新数字。`check_case.py` 第 13 项会扫 02 是否混入过程件；细则见 `norms/case-file-standard.md` 第十三节。

---

## 一、主决策树（先判阶段，再加载对应卡）

```
用户输入 → 判断所处阶段：
  ├─ 首次咨询（任何类型）  → scripts/init_case.py 建卷 → 按 SOP 推进
  ├─ 在职欠薪/未签合同    → wage-claim + double-wage + labor-inspection
  ├─ 被辞退/开除          → wrongful-termination + evidence-burden + calculation
  ├─ 已拿到欠条           → 直接民事起诉（司法解释一第15条），跳过仲裁
  ├─ 已仲裁未生效         → arbitration-process（一裁终局 → 15日起诉/30日撤销）
  ├─ 胜诉裁决生效未履行   → enforcement（管辖 + 2年时效 + 财产线索 + 拒执罪）
  ├─ 老板逃匿/转移财产    → criminal-route + labor-inspection（行政责令前置）
  ├─ 请律师/费用          → legal-representation-and-fees（含七步流程与反坑清单）
  ├─ 放长假/停工停产/待岗 → shutdown-wage（第一周期全额 + 80% 生活费）
  ├─ 社保补缴             → 不属受案范围：社保稽核/公积金投诉模板走行政线（assets/templates/）
  └─ 正在现场（被约谈/被要求签字/门禁被停/要去递件/开庭）→ `references/scenes/` 对应那张卡
```

## 二、reference 卡片索引（按触发场景加载，每次只读本案需要的卡）

| 触发场景 | 加载 | 关联 |
|---|---|---|
| 「这算劳动纠纷吗」「个人老板/劳务」 | `norms/case-classification.md` | norms/role-and-boundaries.md |
| 「拖工资」「克扣」「欠条」 | `claims/wage-claim.md` | norms/calculation.md、process/labor-inspection.md；**全流程文件整理见 `claims/wage-full-journey.md`** |
| 「被开除」「被辞退」「赔多少」 | `claims/wrongful-termination.md` | norms/evidence-burden.md、norms/calculation.md |
| 「没签合同」「二倍工资」 | `claims/double-wage.md` | norms/calculation.md |
| 「加班没给钱」「年假没休」 | `claims/overtime-and-leave.md` | norms/calculation.md |
| 「放长假」「停工停产」「待岗生活费」 | `claims/shutdown-wage.md` | norms/calculation.md、process/labor-inspection.md |
| 「没证据」「谁举证」 | `norms/evidence-burden.md` | — |
| 「该收集什么」「什么不能采」「采到什么程度」 | `norms/data-collection.md` | norms/evidence-burden.md、`assets/checklists/collection-checklist.md`、调查取证申请/送达地址确认书模板（assets/templates/） |
| 「目录怎么排」「文件怎么命名」「谁在前」 | `norms/case-file-standard.md` | 第十四节：闭环导航件（README 仪表盘／任务规划／办理主线／可选的新会话启动卡） |
| 「怎么装订」「页码怎么标」「交几套」「附页算不算页」 | `norms/evidence-binding.md` | `norms/evidence-numbering.md`、case-file-standard.md 第六节 |
| 「编号怎么排」「两套号怎么并」「旧号要不要清」 | `norms/evidence-numbering.md` | norms/evidence-binding.md、norms/case-file-standard.md 第六节 |
| 「哪些能给别人看」「怎么遮」「给同事发什么」 | `norms/desensitization.md` | norms/data-collection.md、`assets/checklists/collection-checklist.md`、`assets/checklists/share-before-sending-checklist.md` |
| 「投诉」「劳动局」 | `process/labor-inspection.md` | — |
| 「仲裁时效」「一裁终局」 | `process/arbitration-process.md` | — |
| 「不服仲裁」「起诉」「上诉」 | `process/litigation.md` | — |
| 「胜诉不给钱」「申请执行」「判前先看公司有没有钱」 | `process/enforcement.md` | `process/asset-discovery.md`、process/criminal-route.md |
| 「老板跑路」「拒不支付罪」 | `process/criminal-route.md` | process/labor-inspection.md |
| 「请律师」「律师费」「法援」「怎么给律师交接」 | `process/legal-representation-and-fees.md` | **`process/lawyer-pack.md`**（四件套规范）、assets/lawyer 包四件、assets/checklists/engagement-letter-checklist、assets/templates/fee-ledger-template |
| 「能拿多少」「怎么算」「合同写了低工资怎么办」 | `norms/calculation.md` | scripts/calculate_compensation.py、`assets/templates/wage-base-card-template.md` |
| 地方标准/数字 | `norms/regional-rules.md` | data/regional-profile.json；条号速查见该卡六之二 |
| 「现在就在现场」「他让我签个字」「门禁刷不开」「明天去监察」「下周开庭」「社保公积金窗口」「律师费怎么谈」「他说我旷工」 | `scenes/` 九张现场卡（见下表） | norms/desensitization.md |
| 「有判例吗」「这个判例能不能用」「裁判指引怎么说」「引哪个案号」 | `precedents/` 五张卡 | norms/evidence-burden.md |
| 「开庭怎么打」「公司会怎么抗辩」 | `scenes/hearing-cross-exam.md` | `assets/templates/defense-script-template.md` |

所有卡片均位于 `references/` 的五个分组下：`claims/`（案型：欠薪/二倍工资/解除/加班年假/全流程）、`process/`（程序：监察/仲裁/诉讼/执行/资产摸底/刑事/律师）、`norms/`（规范：定性/举证/计算/文件/脱敏/采集/地方口径/边界）、`scenes/`（现场：谈话/解除/签字/门禁/递监察/开庭/社保公积金/律师费/系统留痕）、`precedents/`（判例：加班举证/年假记录/考勤表风险/裁判指引/引用纪律）。

**`scenes/` 九张卡的分工**（现场用，一张只解决一个处境）：

| 卡 | 什么时候翻 |
|---|---|
| `scenes/wage-talk.md` | 在职被欠薪，要谈要催告 |
| `scenes/termination-interview.md` | 被约谈、被辞退、被劝退 |
| `scenes/refuse-to-sign.md` | 任何人递纸让你签 |
| `scenes/posting-blocked.md` | 门禁／打卡权限被停、不让你进门 |
| `scenes/inspection-day.md` | 去劳动监察递件当天 |
| `scenes/hearing-cross-exam.md` | 开庭、质证、对方提异议 |
| `scenes/social-fund-window.md` | 社保低基数、公积金差额 |
| `scenes/lawyer-fee-talk.md` | 请律师、谈律师费 |
| `scenes/system-trail.md` | 被指旷工/怠工、打卡不全、远程或技术岗要证明在干活 |`norms/calculation.md` 内含全部公式（N/N+1/2N/加班费/年假/二倍工资），**优先引用，不要在对话中重复罗列公式**。

## 三、标准作业流程 SOP（每步固定加载物与产出物）

| 步骤 | 做什么 | 加载 | 产出（写入案卷） |
|---|---|---|---|
| ① 信息收集 | 建卷 + 追问关键事实 | `scripts/init_case.py`；按决策树选卡 | `case.json` 回填 + `01_当事人信息/`；建卷已生成 任务规划.md／办理主线.md 骨架 |
| ② 资料研判 | 定性 + 时效关键日期链 | 本案主卡 + `process/arbitration-process.md` + `norms/evidence-burden.md` | `case.json.status`；`03_金额计算/时效核查.md`；任务规划「状态」列同步 |
| ③ 资料整理 | 逐项计算 + 证据缺口匹配 + 登记取件表 | `norms/calculation.md` + calculate_compensation.py | `03_金额计算/赔偿计算.md`；证据清单按法定十列填（页数/形式/权威源），缺口进 `待收集材料清单.md`；`05_递交材料/00-清单.md` 逐号登记权威源、四张 `00-现场办理卡.md` 填本线编号与交/备 |
| ④ 生成文档（出完跑 `sync_nav.py` 刷导航件） | 文书草稿 | 对应 `assets/templates/` 模板 | `04_文书草稿/`；同步 `case.json.claims`；主线总表加行 |
| ⑤ 提交指引 | 去哪交、费用、后续期限 | 按阶段选仲裁/诉讼/执行/监察卡 | `06_行动时间线/行动时间线.md` + 下一步截止日 |

跨会话接手三步：读案卷 `case.json` → `行动时间线.md` → `任务规划.md` 状态列，从卡住的步骤继续；进度变化先改 README「本案状态」仪表盘。时效临近（仲裁 1 年/执行 2 年）必须主动提醒。

## 四、案件建档（核心交付）

接案必须产出标准化案卷目录（模板含行动清单、证据三色标、时效链、费用台账）。**先定布局，再建卷**：

| 布局 | 什么时候用 | 命令 |
|---|---|---|
| **单案扁平**（默认推荐） | 一个仓库/目录只装一个案子 | `python3 scripts/init_case.py --name 张三 --company XX公司 --dispute wage --out . --flat` |
| **多案库** | 同一目录要装两个以上案子（如帮家人朋友） | `python3 scripts/init_case.py --name 张三 --company XX公司 --dispute wage --out ./cases` |

- 扁平布局：`00_…`～`06_…` 与 `case.json` 直接铺在 `--out` 下，**不套 `维权案卷_姓名_日期/` 这层**；说明文件写为 `案卷说明.md`，不覆盖已有的 `README.md`。
- 多案布局：每案一个子目录，便于共存与检索。
- 判断口径：**单案不要套目录**，多一层只会让路径变长、引用容易断；确有第二个案子时再迁进 `cases/`，六个目录整体移动即可。
- 跨布局迁移：把六个目录 + `case.json` 整体移入/移出 `cases/`，然后修 `case.json.region_profile` 与证据索引里的相对路径（每深一层少一个 `../`）。
- **证据编号纪律**：全卷只有一套编号——`组号-组内号`（如 `1-1`、`3-5`）；组号按证明对象连续排，组内按装订顺序连续排；**编号冻结后只补不插**。旧 `01–27` 连续号、`P/G/A/B/C/D/E` 组字母只允许留在“旧号→新号映射表”和历史归档页。编号表以 `02_证据材料/证据清单.md` 为唯一来源，建卷后跑 `scripts/check_case.py` 查混用、缺组、组内缺号与重号；细则见 `norms/evidence-numbering.md`。

**收件箱**：`00_待归类/` 是骨架的一部分，专门接"建卷之后才拿到的材料"，建卷时自动生成 `README.md` 与 `00-归类台账.md`。规矩：只作中转（7 天内归类完毕），分类由 AI 做，收件箱空了才算处理完。

**落盘前先判类（四问，命中即停）**：① 是原始载体/直接证明事实的截图录音回执？→ 02 编号；② 是把证据数字算成金额/期限？→ 数值进 03、过程进 07；③ 是给机关/法院/律师的成品？→ 04 或律师包；④ 是给自己看的方案/话术/路径/攻略/模板/复盘/研判？→ 07；⑤ 拿不准 → 00。**02 只收证据本体、回执、清单与带 `-证据说明` 的逐项说明页**；方案、测算、对账、研判一律不进 02。

**可选扩展目录**（骨架之外只允许这三个，位置固定）：

| 目录 | 放什么 | 命令/说明 |
|---|---|---|
| `07_过程与策略/` | 计划、场景卡、依据件、过期页；**不进律师包**，过程材料不混进 01–06 | 建卷时自动生成 README |
| `律师交接包/` | 递律师的四件 `00-先读这一页` / `01-委托须知与红线` / `02-材料交付与保密清单` / `03-要律师回答的问题`，**顺序不可调**；内容与同步规则见 `references/process/lawyer-pack.md` | `init_case.py --lawyer-pack` 自动生成 |
| `08_辅助工具/` | **只放本案一次性脚本与映射**；通用脚本留在 Skill | 建卷时自动生成 `08_辅助工具/README.md` |

- 目录顺序、文件命名（标准件不带日期、依据件带 `YYYYMMDD`）、同一夹内排序、状态标记、**各夹准入清单与串夹防线**，全部见 `references/norms/case-file-standard.md`（第十三节为文件归位硬规矩）；不按它来，案卷一多就乱。**分类子目录骨架（证据五组/文书四阶段等）由建卷脚本一并生成，每个子目录自带 README**。
- 外发与脱敏逐字段规则见 `references/norms/desensitization.md`：**单位名称与信用代码不脱敏，签名不遮，其余按表处理**。

```bash
# --dispute: wage | termination | double-wage | enforcement | criminal | lawyer
```

案卷结构与各目录用途由脚本内置 README 自动生成，向用户指路即可。**纪律：真实信息只进案卷，不回写 skill 本体，不作为公开素材。**

## 五、脚本速查

- `scripts/init_case.py` — 建卷（见上）；`--lawyer-pack` 同时生成律师交接包四件；建卷即写 `06_行动时间线/00-指挥台.md`（五步指挥线）与 `06_行动时间线/案件办理手册.md`（九节整本）
- `scripts/fill_evidence.py` — 证据清单**草稿**生成：按争议类型映射「请求项→法律依据→所需证据」，登记已有/缺失后生成两份产物——`02_证据材料/证据清单.md`（法定十列候选表）与 `02_证据材料/待收集材料清单.md`（内部匹配与缺口，不递交），并回写 case.json。**草稿的连续号不是最终编号**；定稿前必须按 `norms/evidence-numbering.md` 重编为 `组号-组内号`，再跑 `check_case.py`。
- `scripts/calculate_compensation.py` — N/2N/N+1/二倍工资计算（读 regional-profile.json，`--profile` 可换地区）
- `scripts/generate_docs.py` — 案卷 → 仲裁申请书 + 证据清单：`--case-dir .` 直接读 `case.json` 与 `03_金额计算/计算数据.json`，金额自动格式化、公式与法律依据自动带入，事实段只出结构不编事实（旧用法 `--input/--out-dir` 保留）
- `scripts/check_profile.py` — 数据源一致性校验（改 JSON 或切地区后必须运行）
- `scripts/check_case.py` — 案卷体检：case.json 结构、请求项求和、**证据编号分组连续性（混用两套号直接判失败）**、文书引用、占位符、断链、时效节点、命名与律师包、收件箱积压、**外发件脱敏扫描**、**单一数据源与金额复算**、**取件表权威源可达**（递件/交律师前必跑）
- `scripts/triage_inbox.py` — 扫 `00_待归类/`，按关键词/扩展名给归类建议（只建议不搬，证据类还要定组补号）
- `scripts/import_legacy.py` — 旧资料库 → 标准案卷：`--init-mapping` 生成映射草稿，`--dry-run/--apply` 复制并重写路径引用，不覆盖、不动旧库
- `scripts/add_file_cards.py` — 给过程文本批量加「案卷文件卡」：幂等，标准件/律师包/打印母本跳过，可选 `--absorb-map` 标注结论去向
- `scripts/check_skill_hygiene.py` — 查 Skill 是否被某案污染：身份证/手机/银行卡/绝对路径 + `--forbidden-file` 案件指纹（指纹文件放案卷，不放 Skill）
- `scripts/check_skill_layout.py` — 查 Skill 自身：顶层白名单、二级分组白名单、命名规则、data 成对、README 数量、内部断链
- `scripts/md_to_pdf.py` — **Markdown → A4 可打印 PDF**：自动找本机 Chrome/Edge 无头打印，中文与宽表友好；支持单文件与目录批量。递件要打印时用它，不要在案卷里另写一份
- `scripts/sync_nav.py` — **导航件同步**：把 `case.json` 的最新数字刷进 `案卷说明.md` 的「本案状态」（阶段／主张金额／递件窗口／文书状态）与 `律师交接包/00-先读这一页.md` 的「五个数字」；只改锚点、幂等，金额或期限一变就跑一次
- `scripts/make_amount_sheet.py` — **生成《请求金额与计算说明》打印件**：从 `计算数据.json` 经 `recalc` 出逐项公式表，`--pdf` 直接出 A4、`--xlsx` 出 Excel 台账（两表：请求金额台账＋逐项拆解，给律师勾稽用）；产物落在 `05_递交材料/99_打印包/00-说明件/`（生成物，可删可重建）
- `scripts/recalc.py` — **金额重算与对账**：读 `03_金额计算/计算数据.json`，按公式重算各请求（含固定金额项）并与 `case.json.claims` 比对，不一致退出码 1。固定项可声明 `"fixed_check": "overtime"`，脚本按 `params` 复算，与 `fixed_amount` 不一致时 `--check` 失败、`--write` 拒绝写入。`--check` 不过就不许改文书、不许递件（用例见 `norms/calculation.md` 第十二节）；**`--write` 把重算结果直接写回 `case.json`**（claims/claims_total），写完跑 `sync_nav.py` 刷新导航件
- `scripts/list_blank_fields.py` — **生成《手填一页纸》**：扫 `04_文书草稿/` 里的 `（提交版手填）`／`XXX`／空线下划线／`（待填）`，按文书、行号、字段名列出，附“写什么”与一致性规矩；只输出字段不输出案件数值。`--out` 落 `07_过程与策略/01_方案与清单/05-底稿与打印/手填一页纸.md`，`--strict` 有空即退出码 1
- `scripts/build_submission_pack.py` — **按业务线生成打印包**：解析 `05_递交材料/00-清单.md`（编号→权威源）与各线 `00-现场办理卡.md` 的编号表（交/备），只把「交」的现取到 `99_打印包/`（`--with-backup` 另出备用件），自动报缺件与过期件；`--check-only` 只体检
- `scripts/draft_facts.py` — **问答式采集「事实与理由」**：15 个问题（入职/合同/岗位/工资/考勤/欠薪经过/催讨/离职/社保/加班/年假/书面材料…），拼成六段式初稿落在 `04_文书草稿/02_劳动仲裁/事实与理由-初稿.md`；支持 `--answers JSON` 非交互、`--demo` 演示；初稿**不写死金额**，只引「见请求 N」
- `scripts/switch_region.py` — **切换地区口径**：`--list` 看预设（深圳/北京/上海/广州/空模板），`--city 北京` 把 `data/regional-profiles.json` 的预设写进 `regional-profile.json`；数据字段（最低工资/社平/封顶）带来源切换，**地方性法规字段一律置占位「须按本地规定核实」**，切完必须人工核实；`--case-dir` 可同步改案卷 region
- `scripts/check_lawyer_pack.py` — 律师包内容体检：四件章节、版本头、金额/期限与 case.json 同步（已并入 `check_case.py` 第 9 项）
- `assets/` — 25 件，分三组：`templates/`（投诉书/仲裁申请书/起诉状/执行申请书/调查取证申请书/送达地址确认书/社保稽核申请书/公积金投诉书/证据清单/费用台账 **10 份**＋**口径卡 `standings-card-template`**／**案件办理手册 `case-handbook-template`**／**处境取用卡 `situation-card-template`**／**案情陈述 `case-statement-template`**／**工资基数锁定卡 `wage-base-card-template`**／**抗辩剧本 `defense-script-template`**／**新会话启动卡 `session-start-card-template`** **7 份**，共 17 份）、`checklists/`（采集清单、委托合同清单、递件当天检查表、**对外分享前检查表** 4 份）、`lawyer/`（律师包四件：一页纸/委托须知/交付保密/问题清单），生成文书时按需读取

## 六、数据采集边界（开箱即用）

完整清单见 `references/norms/data-collection.md`，打印版见 `assets/checklists/collection-checklist.md`。三条先记住：

**四条合法性红线**（越线证据可能被排除，甚至反被索赔）：

1. 只用**本人有权访问**的账号/设备/系统，不破解、不借号、不装监控；
2. **不采集第三人信息**（同事姓名、身份证、工资、通讯录），必要时写「同事 A」；
3. **不复制商业秘密**（客户、报价、源码整体、未公开财务），只取与本人交付相关的最小片段并遮内网地址；
4. 录音不剪辑、不偷录私密场合、不胁迫签字。

**三档深度**，按阶段升级，不要一上来全采：

| 档 | 用在哪 | 采什么 |
|---|---|---|
| D1 立案最小集 | 立案/投诉当天 | 身份证、单位登记信息、劳动关系、流水、个税、催告 —— 六件 |
| D2 举证完整集 | 立案后到开庭 | ＋考勤履职、年假、加班、停工通知、社保、制度相关页 |
| D3 备而不用 | 预判抗辩才采 | 制度公示、奖惩单、绩效、调岗、交接单；不主动提交 |

**按请求项采什么**（细则见卡片，这里只列必采）：

| 请求项 | 必采 |
|---|---|
| 拖欠工资 | 按**自然年整年**的银行流水、带章个税记录＋争议月申报明细、工资条款、发薪日制度页 |
| 未休年假 | 参保证明（工龄档）、在职证明、工资基数 |
| 加班费 | 带时间的考勤、**能证明"单位安排"**的排班/群公告/派工/提交记录 |
| 停工停产差额 | 放假通知（文号）、当月与前后月流水（缺少年度对比会被砍） |
| 二倍工资 | 证明"无书面合同"的间接材料（工卡、入职登记、流水、社保） |
| 解除补偿/赔偿 | 解除通知或辞退沟通、前 12 个月工资、工作年限 |
| 律师费 | 委托合同＋发票＋对公转账凭证，仲裁时一并提出 |

**采集时点**：发现欠薪当天先固定"会消失的"（考勤常只存 3 个月、聊天可撤回、权限可被关）；每个回执/送达当天入卷并记时间线；立案前 1 个月重导单位公示报告。

**验收不合格就当没有**：流水断档、截图裁掉时间、聊天只截一句、录音有剪辑、函件无签收——这五种等于白采。

## 七、文件规范与脱敏（防"每个案子一套排版"）

**文件规范**（细则 `references/norms/case-file-standard.md`）：

- 目录 `01–06` 固定，扩展只允许 `07`、`08_辅助工具`、`律师交接包`；
- **标准件不带日期**（`证据清单.md`），依据件带形成日（`YYYYMMDD-主题.md`）——这是排序手段，不是风格；
- 同一夹内：先编号 → 再日期 → 标准件在前；
- 每个文本首行下加「文头卡」：类型｜状态（现行/已并入/已过期/历史记录）｜形成日｜归类｜结论已并入；
- 证据编号用 `组号-组内号`（如 `3-2`），冻结后只补不插；旧连续号只留在历史映射；
- 律师交接包固定 00–03 四件、顺序不可调；
- **`05_递交材料` 是取件台不是装袋区**：只放 `00-清单.md`、四张 `01–04/00-现场办理卡.md`、`00-业务线核对表.md`、`00-有效期.json`、待补与脱敏说明，**不放证据副本**；三张表的列名与列序是脚本契约（细则见 `norms/case-file-standard.md` 第九节 9.2），只填内容不改结构；**`06_行动时间线` 只放出发与回执流程，不放第二套材料编号/份数表**；
- **`03_金额计算` 四件必须齐**：`计算数据.json`（唯一数值源）＋`计算来源与口径.md`（每个数→证据号→原件）＋`赔偿计算.md`（公式）＋`时效核查.md`（期限）。只放一张结论表＝无头案；
- **递件当天走 `assets/checklists/submission-day-checklist.md`**：出门前 8 项、窗口 4 项、回家 4 步，任何一项打不了勾就不出门；
- **`07_过程与策略/03_依据件/口径卡-现行.md` 是全案唯一的「事实与程序」卡**，模板 `assets/templates/standings-card-template.md`：**卡内不许出现任何金额、日工资、合计或具体截止日**，数字一律回 `03_金额计算/`；写进金额就变成第二个数据源，`check_case.py` 第 11 项会报错。

**脱敏与交付**（细则 `references/norms/desensitization.md`）：

| 级别 | 给谁 | 关键处理 |
|---|---|---|
| L0 原件 | 只有本人 | 不出门 |
| L1 内部 | 本人＋助手 | 可含完整信息 |
| L2 外发 | 律师/仲裁/监察/法院 | 身份证留前 6 后 4、卡号后 4、工号与内网地址遮黑、第三人改「同事 A」 |
| L3 公开 | 模板/社交 | 化名、金额比例化 |

两个例外必须记住：**单位名称与统一社会信用代码不脱敏**（对方主体必须明确）；**签名与手印不遮**（遮了证据就废）。禁止用马赛克（可还原），禁止覆盖原文件，禁止用微信/QQ 传原件。

**格式转换三条底线**：原件不动、转换件加 `-转换版`、OCR 数字必须回看原图（细则见 `case-file-standard.md` 第十一节）。

**Skill 本体零个人信息（硬规则）**：模板、示例、脚本、文档里不许留任何真实案件的姓名、单位、信用代码、法定代表人、工号、手机号、身份证／银行卡号、住址、案号、金额、具体日期、截图。三条判断标准：

1. 把这段文字发给陌生人，能不能反推出是哪个案子？能，就是泄露；
2. 示例里的人名／单位／日期是不是「张三／示例科技有限公司／YYYY-MM-DD」？不是，就改成占位符；
3. 脚本里有没有写死某个月份、某个金额、某个文件名？有，就改成从 `计算数据.json` 读或做成参数。

改完 Skill 跑一次（不带指纹只能查通用特征，带指纹才查得出"像不像本案"）：

```bash
# 1) 通用特征（身份证/手机/卡号/邮箱/绝对路径/图片件/金额写法）
python3 scripts/check_skill_hygiene.py

# 2) 叠加本案指纹 + 扫 git 全历史（发布前必跑）
python3 scripts/check_skill_hygiene.py \
  --forbidden-file ./你的案卷/.hygiene/forbidden.txt --history

# 3) 结构与命名
python3 scripts/check_skill_layout.py
```

指纹文件（每行一个姓名／单位／信用代码／工号／金额…）只放案卷、已进 `.gitignore`；`--history` 用 `git grep` 扫全部提交，防"当前删干净、历史还留着"。两道都 0 命中，才算 Skill 干净。

---

## 八、Skill 自身的目录与命名

**只管这个 Skill 仓库，不管案卷**；案卷看 `references/norms/case-file-standard.md`。

| 位置 | 规则 |
|---|---|
| 顶层 | 只允许 `references/` `assets/` `scripts/` `data/` `docs/` 五个目录 + `SKILL.md` `README.md` |
| `references/` | 只允许五个二级分组：`claims/` 案型卡、`process/` 程序卡、`norms/` 规范卡、`scenes/` 现场场景卡、`precedents/` 判例要点卡；组内扁平，小写连字符 `.md`，一主题一卡，不带日期、版本、姓名 |
| `assets/` | 只允许三个二级分组：`templates/` 文书模板、`checklists/` 清单、`lawyer/` 律师包四件；组内扁平，小写连字符 `.md`，以 `-template` / `-checklist` / `-one-pager` / `-list` 结尾 |
| `scripts/` | **保持扁平**（超过 20 个再议 `lib/`）；小写 snake_case `.py`；`<动词>_<对象>`；校验类统一 `check_*` |
| `data/` | `<主题>-profile.json` 与 `.md` 同名成对，是地方数字的唯一来源 |
| `docs/` | 小写连字符 `.md`，**不带日期**（如 `drill-newcase.md`） |

禁止：中文文件名、空格、大写、`final/new/v2/副本`、references/assets/scripts 带日期、分组下再套目录（最多两层）。

改完跑：`python3 scripts/check_skill_layout.py`（查顶层、二级分组白名单、命名、成对、数量、断链）。

## 免责声明

本 Skill 不构成法律意见。所有法条与数字以最新官方文本为准，深圳/广东具体标准须核实现行规定。重大决定请咨询执业律师或拨打 12348（司法）/ 12333（人社）。
