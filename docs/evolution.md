# 变更链（Evolution）

> 本文件回答一个问题：**某个设计为什么存在、哪一版加的、加之前出了什么问题。**
>
> 三份文档分工，不要互相替代：
>
> | 文件 | 回答什么 | 读者 |
> |---|---|---|
> | `README.md` | **现在怎么用**（只写当前状态，不带任何「vX.Y 新增」） | 使用者 |
> | `docs/changelog.md` | **每一版做了什么**（版本流水，一行一版） | 维护者 |
> | `docs/evolution.md` | **为什么这么做、当初出的什么问题**（本文件，机制演进） | 改这个 Skill 的人 |
>
> 规矩：
> 1. README 与 `SKILL.md` 里**不出现版本标记**。要写历史，写进本文件的 EV。
> 2. 新增或改动机制时，先在本文件加一条 EV，再改正文；提交信息里可以只写 `EV-0xx`。
> 3. 改任何一节之前先查它的 EV——知道它当初解决什么问题，才不会把问题改回来。
> 4. **被否决的方向也要记**（第五节）。没记下来，三个月后会有人再提一遍。

## 一、机制演进总表

| EV | 版本 | 加了什么 | 加之前的问题 | 主要落点 |
|---|---|---|---|---|
| EV-001 | v1.0 | 全链路骨架：法条引用、区域配置、计算脚本、文书模板 | 无 | `references/`、`data/`、`scripts/`、`assets/` |
| EV-002 | — | `init_case --flat` 扁平单案布局 | 每案套一层「维权案卷_姓名_日期/」，路径长、脚本全要跟着改 | `scripts/init_case.py` |
| EV-003 | v1.1 | 采集边界卡＋采集清单＋`check_case.py` | 采集无上限，容易越界取第三人信息 | `norms/data-collection.md` |
| EV-004 | v1.2 | 案卷文件规范、脱敏规范、律师包四件、命名体检第 8 项 | 每案一套排版；外发件混入原件 | `norms/case-file-standard.md`、`norms/desensitization.md` |
| EV-005 | v1.3 | 通用工具上收（`import_legacy`／`add_file_cards`／`check_skill_hygiene`）＋工具归属规则 | 一次性脚本被复制进每个案卷，各自演化成私有分支 | `scripts/` |
| EV-006 | v1.3.1 | `check_timeline` 改读 `case.json.deadlines` | 脚本里写死本案日期，换案就错 | `scripts/check_case.py` |
| EV-007 | v1.4 | `00_待归类/` 收件箱＋`triage_inbox.py` | 建卷后新到的材料无处可放 | `00_待归类/` |
| EV-008 | v1.4.1 | 收件箱改名 `00_待归类` | 与旧库「补充资料」重名，迁移时互相覆盖 | 同上 |
| EV-009 | v1.4.2 | 建卷说明纳入收件箱、旧卷缺件提醒 | 建卷文档与实际骨架不一致 | `init_case.py` |
| EV-010 | v1.5 | Skill 自身目录／命名规范＋`check_skill_layout.py` | `docs/` 下混进中文文件名，Skill 自己先乱了 | `README.md` 五之四、`SKILL.md` 八 |
| EV-011 | v1.6.0 | 律师交接包全面接入（模板／规范卡／内容体检） | 律师包只有空壳，交付时临时拼 | `assets/lawyer/`、`check_case` 第 9 项 |
| EV-012 | v1.7.0 | references／assets 二级分组（claims·process·norms／templates·checklists·lawyer） | 21 张卡平铺，找卡靠记忆 | 同上 |
| EV-013 | v1.7.1 | 引用路径核查修复 | 搬家后链接断了一半没人发现 | `check_skill_layout.py` |
| EV-014 | v1.8.0 | 补齐规范文档缺口 | 有卡无细则，执行靠临场发挥 | `references/norms/` |
| EV-015 | v1.8.1 | 建卷自动生成 `07_过程与策略/` | 该目录原为手工建，实际办案根本不会建 | `init_case.py` |
| EV-016 | v1.8.2 | 全部骨架目录生成 README（01–06 分类说明） | 新卷打开一片空目录，不知道放什么 | `init_case.py` |
| EV-017 | v1.8.3 | `tools/` 改名 `08_辅助工具/` | 游离在编号体系外，排序永远在最后 | 案卷骨架 |
| EV-018 | v1.8.4 | 建卷生成分类子目录骨架 | 子目录靠临时手建，各案不统一 | `init_case.py` |
| EV-019 | v1.8.5 | docs 演练记录去日期化 | 文件名带日期，重跑一次就多一份 | `docs/` |
| EV-020 | v1.8.6 | 禁用词正则改整词匹配 | `new` 误伤 `drill-newcase`，体检报假错 | `check_skill_hygiene.py` |
| EV-021 | v1.8.7 | 标准件 `timeline.md` 改名 `行动时间线.md` | 中英混排，同一层里两种命名 | 案卷骨架 |
| EV-022 | v1.8.8 | `check_case` 第 10 项外发件脱敏扫描 | 脱敏全靠人眼，漏一次就外泄 | `check_case.py` |
| EV-023 | v1.8.9 | 建卷示例全部通用化＋首次使用提示语 | 示例里残留具体人名／单位 | `init_case.py` |
| EV-024 | v1.9.0 | 单一数据源：05 取件台不存副本＋03 金额四层 | 同一金额散在五份文件里，改一处漏四处 | `norms/case-file-standard.md` 第九节 |
| EV-025 | v1.10.0 | 单一数据源接进骨架、取件表列序写成硬契约 | 规范写了但骨架没落地，等于没写 | `init_case.py`、`build_submission_pack.py` |
| EV-026 | v1.10.1 | 修脚本残留旧目录名＋取件表列数检测 | 改名后脚本仍找旧路径 | `scripts/` |
| EV-027 | v1.10.2 | 有效期按案配置 | 只盯 `02_证据材料` 一处，其他易过期件没人管 | `00-有效期.json` |
| EV-028 | v1.10.3 | `check_case` 2b：文书「以上…合计」必须等于 `claims_total` | 文书里手改金额，与 `case.json` 悄悄不一致 | `check_case.py` |
| EV-029 | v1.10.4 | 新卷 `case.json` 带 `submission` 指针 | 清单、索引、有效期、命令四者位置靠猜 | `case.json` |
| EV-030 | v1.11.0 | 零个人信息硬闸门：hygiene 扫文件名／图片／git 历史；`recalc` 变体数据驱动 | 只扫文本内容，文件名和提交历史仍是漏口 | `check_skill_hygiene.py` |
| EV-031 | v1.11.1 | 证据命名分单件／成套 | 单件不带号，引用时无法定位 | 案卷规范 |
| EV-032 | v1.12.0 | 文件归位硬闸门：02 只收证据，第 13 项扫过程件 | 方案、话术、测算全塞进证据夹，越办越乱 | `check_case.py` 第 13 项 |
| EV-033 | v1.12.1 | `recalc` 健壮性：缺 `no`／`amount` 友好报错 | 数据有洞时报一堆栈，看不出哪一行错 | `recalc.py` |
| EV-034 | v1.13.0 | 新卷闭环包：建卷生成任务规划／办理主线／README 仪表盘 | 建完卷不知道从哪看起 | `init_case.py` |
| EV-035 | v1.13.1 | 取件索引支持多段编号与不带排除 | B 线被迫写 01–30 全套，实际只要 12 号 | `build_submission_pack.py` |
| EV-036 | v1.13.2 | 姓名写法核对、请求项删除规则 | 同一人三种写法；删项留划线，越改越乱 | `check_case.py` 2c、规范 9.1.2 |
| EV-037 | — | `recalc` 年假与加班分基数 | 年假用打包月薪，等于把加班费算进年假 | `recalc.py` |
| EV-038 | v1.13.4 | 目录命名统一：业务线 `A-` → `A_`，标准新增命名总则 | 全树三种形态（数字_／字母-／无前缀），排序错乱 | `norms/case-file-standard.md` 一节第 5 条 |
| EV-039 | v1.13.5 | `04_文书草稿` 子夹去「阶段」后缀，补社保稽核／公积金两条行政线 | 同一件事 04 叫「监察阶段」、05 叫「劳动监察」；行政线文书无处可放 | 案卷规范＋`init_case.py` |
| EV-040 | v1.14.0 | 现场层 8 张卡、判例层 4 张卡、建卷出指挥台与办理手册、`generate_docs` 读案卷直出、`md_to_pdf`、`make_amount_sheet`、口径卡模板 | 方法论全锁在个案目录里；生成器只产 `XXX` 骨架；Skill 只有规则没有「现场说什么」 | `references/scenes/`、`references/precedents/`、`scripts/` |
| EV-041 | v1.14.1 | README 去版本标记，历史集中到本文件；`check_case` 第 14 项兼容旧手册命名 | README 里「五之二（v1.1 新增）」这类补丁式标记越积越多，读者看到的是施工痕迹不是规则 | `README.md`、`docs/evolution.md` |
| EV-042 | v1.14.2 | 全历史扫描后**把 git 历史重置为单条提交**；清掉注释里的姓名示例、模板里的真实日期示例；`desensitization.md` 增「示例日期一律占位、注释也算正文」；`generate_docs` 示例日期改占位 | 42 条历史里躺着 1 处真实姓名、4 个真实日期示例、3 组真实量级金额——当前文件早已改干净，但 `git log -p` 一拉就全在；「改了文件」不等于「清了历史」 | `scripts/check_skill_hygiene.py`、`references/norms/case-file-standard.md`、`references/norms/desensitization.md` |
| EV-043 | v1.14.3 | 新增 `sync_nav.py`：把 `case.json` 的阶段／金额／窗口／文书状态刷进`案卷说明.md` 仪表盘与律师包首页「五个数字」 | 走查卷实测：金额已重算（三万余元），仪表盘仍显示「当前 0.00」、律师包仍 25 处待填，`check_case` 第 9 项判失败——「算得对」和「写对了地方」是两件事 | `scripts/sync_nav.py` |
| EV-044 | v1.15.0 | 证据按出具方做二级分组；`03_到岗与履职` 拆八个流程夹；新增 `06_系统记录`（代码/构建/工单/数据库）与现场卡 `scenes/system-trail.md`；`02_场景推演` 八夹、`03_依据件` 四夹落卷 | 一份完整案卷（数百份材料、七十余个目录）对比新建骨架卷：平铺编号在 20 份以上就失效；技术岗「在干活」的证据（提交/构建/工单）在技能里完全没有位置；场景卡只在技能里，案卷里没有对应工作区 | `scripts/init_case.py`（+31 个二级夹）、`references/norms/case-file-standard.md` 子目录表与命名总则、`references/scenes/system-trail.md` |
| EV-045 | v1.15.1 | 增加分发构建：`dist/` 输出目录、体检放行、全仓去溯源（案卷目录名／规模指纹／本机路径示例） | 直接打包会带出 `.git` 里的 remote 与提交者、命令示例里的本机路径，以及「几百份文件的完整案卷」这类能反推出使用者经历的描述——技术内容干净，不等于分发安全 | `dist/`、`check_skill_layout.py`、`check_skill_hygiene.py`、`docs/` |
| EV-046 | v1.15.2 | 修 `fill_evidence` 缺口统计：漏算「缺，需补强」，改为缺失/需补强两段并存 | v1.14.0 前就报告过但一直没修的缺陷：统计口径（只认「无」）窄于登记口径（还有「缺，需补强」），看板会低估缺口 | `scripts/fill_evidence.py` |
| EV-047 | v1.16.0 | 系统留痕从「程序员四夹」改「按实际系统建夹」；新增 `draft_facts.py`（问答出事实初稿）、`recalc --write`、`make_amount_sheet --xlsx`、多地区预设 `regional-profiles.json`＋`switch_region.py` | Skill 是公开的：预设 代码托管/构建发布/数据库 四夹，等于假定使用者是程序员，八成用户对着空夹发懵；事实段整段手写、claims 手抄、换城市手抠十几个字段——门槛都卡在非技术用户身上 | `scripts/init_case.py`、`references/scenes/system-trail.md`、`scripts/draft_facts.py`、`scripts/recalc.py`、`scripts/make_amount_sheet.py`、`scripts/switch_region.py`、`data/regional-profiles.json` |
| EV-048 | v1.17.0 | 计算规范拆出「按请求项分基数」（欠薪/年假/停工/加班/N 各用各的）＋「合同低工资条款三件套」，配一页《工资基数锁定卡》 | 真实卷里合同只写一个低工资，使用者容易一锅端：年假、经济补偿被算低；公司拿合同数字抗辩时，又只会解释「我实际拿多少」，不知道要它拿「按低基数实发＋工资表＋签名」三件 | `references/norms/calculation.md`、`assets/templates/wage-base-card-template.md` |
| EV-049 | v1.17.0 | 新增判例卡《考勤汇总表的反噬》：三要素对照＋反打四句＋A/B 两条请求路径 | 公司自制的月度考勤表写着「应出勤 24 天」，本可证明超时工作，却也可能被公司反过来主张「24 天月薪已含周六那 1 倍」；全额 2 倍路径要先赢前置争点，输了可能归零。此前的加班卡只讲举证责任，没有这张风险卡 | `references/precedents/attendance-summary-risk.md` |
| EV-050 | v1.17.0 | `recalc.py` 增 `fixed_check=overtime`：固定项按 params 复算，不一致 `--check` 失败、`--write` 拒绝写入 | 改了 `overtime_days` 但忘改 `fixed_amount`，`--check` 仍会通过——因为它两边都读 `fixed_amount`，参数变化被静默吞掉；这种错误到庭上才会爆 | `scripts/recalc.py`、`references/norms/calculation.md` |
| EV-051 | v1.17.0 | 新增 `list_blank_fields.py` 生成《手填一页纸》，递件清单第 7 项改为先跑脚本 | `check_case` 只报「某文书几处空白」，到窗口才发现漏签、身份证号抄错、地址四份不一致；散在多份文书里的手填项需要一次收齐 | `scripts/list_blank_fields.py`、`assets/checklists/submission-day-checklist.md` |
| EV-052 | v1.17.0 | 新增《被申请人抗辩剧本》模板：五层出手、逐项三句、硬度与让步顺序、调解桌三条 | 开庭准备常变成背法条；真正要准备的是公司按什么顺序出招（拖—拆—打—反）、每项它能拿什么证据、我方哪一环最软、能让到哪 | `assets/templates/defense-script-template.md` |
| EV-053 | v1.17.0 | 新增《新会话启动卡》模板：一页装案情/进度/钱/日历/导航/待拍板/硬规矩，放 `06_行动时间线/` | 跨会话接手只有三步文字，每次新会话仍要复述案情；根目录又有白名单，启动卡不能放根目录。做成模板放 06，新会话第一句读它 | `assets/templates/session-start-card-template.md`、`references/norms/case-file-standard.md` |
| EV-054 | v1.17.0 | 新增《对外分享前检查表》：方法可共享、证据不共享；四查＋只发单文件 | 给同事、群里发方法材料时，容易顺手把姓名、单位、金额、流程编号甚至证据截图带出去；此前的脱敏规范只管案卷外发，没有「分享方法」这一场景 | `assets/checklists/share-before-sending-checklist.md`、`references/norms/desensitization.md` |
| EV-055 | v1.17.0 | 新增《资产摸底》程序卡：六个官方入口、逐项读法、记录表、三条红线 | 请律师付全款前不知道公司是否已被执行、终本、质押、破产，赢了也可能拿不到钱；公开查询入口散落各处，且容易把第三方平台当权威 | `references/process/asset-discovery.md`、`references/process/enforcement.md` |
| EV-056 | v1.21.0 | `05_递交材料` 取消 `01-按业务取件索引.md`：业务线要哪几号回到四张现场卡的编号表（末列「交/备」）；`build_submission_pack.py` 改读卡、兼容七列清单（组在前） | 索引与现场卡是同一件事的两份表，案卷侧实际按卡决策，索引成了「改一处漏一处」的第二套；同时清单早已是七列（`组｜编号｜…`），脚本按六列解析，对真案卷直接读到 0 个编号——纸面规则跑不动实物 | `scripts/build_submission_pack.py`、`scripts/init_case.py`、`scripts/check_case.py`、`norms/case-file-standard.md` |
| EV-057 | v1.22.0 | 清单改双表：申请材料（不占号，六列）＋证据材料总表（七列，组在前）；脚本按编号判位、六列兼容；现场卡的非编号行进打印包「另备」 | 六列平铺把「身份证」「公示报告」按 01／02 编成证据，违背人社部办事指南「申请材料不写入证据清单」；实案卷早就用 `组｜编号｜…` 七列并单列申请材料表，技能却只按六列解析——蒸馏方向反了，脚本连真案卷都读不出件 | `scripts/build_submission_pack.py`、`scripts/init_case.py`、`scripts/check_case.py`、`norms/case-file-standard.md` |

## 二、按主题看演进逻辑

### 1. 结构：先有骨架，才有纪律

v1.0 只有知识卡和模板，没有「案卷」概念。EV-002 定下扁平布局，EV-015～EV-018 把
`07_过程与策略`、各夹 README、分类子目录全部改为**建卷即生成**——因为手工建的目录，
真实办案时根本不会建。EV-034 再补三件导航件（任务规划／办理主线／仪表盘），
EV-040 补第四、五件（指挥台／办理手册）。

**这条线的教训**：凡是「要求用户自己建」的结构，最后一定不存在。规范要么进 `init_case`，
要么进 `check_case`，否则只是纸面规则。

### 2. 命名：两套规范，不要互相套用

案卷一套（`01_` 前缀、标准件不带日期、依据件带 `YYYYMMDD`），Skill 仓库一套
（小写连字符、`.py` 用 snake_case）。EV-010 之前只有案卷规范，结果 Skill 自己的
`docs/` 混进中文文件名。

**这条线的教训**：命名规则一旦写进文档，就要有检查脚本兜底（`check_skill_layout.py`、
`check_case` 第 8 项），否则下一次改动立刻破例。EV-038／EV-039 两次统一命名，
都是「先有破例、再补总则」的补救。

### 3. 安全：三道闸门，逐层收紧

1. **内容**（EV-004 脱敏规范、EV-022 外发件扫描）——防真实信息外流；
2. **文件与历史**（EV-030 扫文件名／图片／git 历史）——防信息藏在元数据里；
3. **结构**（EV-032 文件归位）——防过程材料混进可外发目录。

**这条线的教训**：只扫正文会漏文件名和历史提交；只靠人眼会漏一次。

### 4. 数据：一个数只有一个源

EV-024 定规则（05 只做取件、03 金额四层），EV-025 把它写进骨架和列序契约，
EV-028 用「文书合计＝`claims_total`」兜底，EV-033／EV-037 修计算层。

**这条线的教训**：规范不进骨架＝没落地；骨架不进体检＝下次一定破。

### 5. 知识层：从「规则」补到「现场」

v1.0～v1.13 全是「规则与程序」：法条、计算、文书、证据。缺的是**人站在 HR 面前那一刻说什么**。
EV-040 补了 `references/scenes/` 八张现场卡与 `references/precedents/` 判例卡，
并把这个认知固化：**规则解决「能不能赢」，现场解决「会不会自己先失手」。**

### 6. 工具：一次性脚本是负债

EV-005 把通用工具上收；EV-040 把「打印」这件事从案卷里的一次性脚本
（`md_to_pdf`／`make_print_pack`）收成 `scripts/` 的通用件。

**这条线的教训**：凡是第二个案子还会用到的脚本，都不该留在案卷里。

## 三、README / SKILL 章节 → EV 索引

| 位置 | 章节 | 对应 EV |
|---|---|---|
| README 一～四 | 是什么、适用范围、能做什么、怎么开始 | EV-001、EV-002、EV-023 |
| README 五 | 目录说明 | EV-012、EV-017、EV-018、EV-040 |
| README 五之二 | 采集边界 | EV-003 |
| README 五之三 | 文件规范与脱敏、律师包 | EV-004、EV-011 |
| README 五之四 | Skill 自身命名规范、零个人信息 | EV-010、EV-012、EV-030、EV-041 |
| README 六～十一 | 脚本、模板、数据、FAQ、换地区 | EV-001、EV-024、EV-027 |
| SKILL 二 | 卡片索引 | EV-012、EV-040 |
| SKILL 三 | 五阶段 SOP | EV-001、EV-024 |
| SKILL 四 | 案件建档 | EV-002、EV-015～EV-018、EV-034、EV-040 |
| SKILL 五 | 脚本速查 | EV-005、EV-040 |
| SKILL 七 | 文件规范与脱敏 | EV-004、EV-022、EV-032 |
| SKILL 八 | Skill 自身规范 | EV-010、EV-030、EV-041 |

## 四、版本号规则

- 第三位（`1.14.x`）：修错、补检查、改文档措辞，不改行为；
- 第二位（`1.x.0`）：新增知识卡、脚本、模板，或改案卷骨架；
- 第一位：不兼容改造（例如案卷目录整体重排）。

## 五、被否决的方向（同样重要）

| 想法 | 为什么不做 |
|---|---|
| ~~把业务线目录 `A/B/C/D` 改成 `01/02/03/04`~~ **（v1.20.0 已改判）** | 当初怕与证据分组 01–04 撞号。实测两层不同目录、路径上不会歧义；真正的问题是两套代号并存，每次生成打印包都要换算，案卷实操早已改 01–04，Skill 不跟上就天天对不上 |
| 给 `律师交接包` 编号 `09_` | 它是**对外交付物**，不在案卷 00–08 的编号体系里；放根目录更显眼，编号反而让它像内部文件夹 |
| 把 Skill 目录放进案卷里 | 会污染案卷布局体检（顶层白名单）；Skill 要跨案复用，放进案卷就变成私有分支 |
| 在 README 里写「（vX.Y 新增）」 | 读者要的是当前规则，不是施工痕迹。历史集中到本文件（EV-041） |
| 把「五之二／五之三／五之四」重排成六／七／八 | 会牵动大量交叉引用，收益只是好看；已在 EV 索引里保留对应关系，暂缓 |
| 每个案卷各写一份 `md_to_pdf` | 一次性脚本会各自演化，最后没人知道哪份是对的（EV-005、EV-040） |
| 用判例替代法条写作请求依据 | 判例无约束力，尤其基层判决；请求依据先写法条，判例只作辅助（见 `references/precedents/citation-pitfalls.md`） |

---

> 本文件只记录本 Skill 的设计演进，不含任何个案信息。
