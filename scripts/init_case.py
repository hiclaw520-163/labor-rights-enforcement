#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
维权案卷初始化器
一键生成标准化维权案卷目录，包含后续维权所需的全部资料归档位。

两种布局，内容一致，只差外面套不套一层：

    # ① 多案库（默认）：一个目录装多个案子
    <输出目录>/维权案卷_<姓名>_<YYYYMMDD>/
    ├── README.md                # 本卷使用说明 + 行动清单
    ├── case.json                # 案件主档案（结构化，可回填给 AI）
    ├── 01_当事人信息/            # 申请人/被申请人信息表
    ├── 02_证据材料/              # 证据清单 + 待收集材料清单
    ├── 03_金额计算/              # 赔偿计算结果与推导
    ├── 04_文书草稿/              # 各阶段文书（按需从 assets 复制）
    ├── 05_费用台账/              # 律师费与官费台账
    └── 06_行动时间线/            # 维权行动日志

    # ② 单案扁平（--flat）：仓库本身就是一个案子，六个目录 + case.json 直接铺在 <输出目录> 下
    <输出目录>/
    ├── 案卷说明.md               # 说明文件（该目录已有 README.md 时用此名，不覆盖）
    ├── case.json
    └── 01_ … 06_ /              # 同上

用法示例：
    # 多案库：每案一个子目录 <out>/维权案卷_张三_YYYYMMDD/
    python3 scripts/init_case.py --name 张三 --company XX公司 --dispute wage --out ./cases
    # 单案仓库：直接铺在 <out> 根目录，不再套一层（仓库本身就是一个案子）
    python3 scripts/init_case.py --name 张三 --company XX公司 --dispute wage --out . --flat
    python3 scripts/init_case.py --interactive

说明：模板一律 XXX 占位；本脚本不构成法律意见。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# 模板按文件名全仓解析（assets/ 下分组子目录随意调整，不影响脚本）
ASSET_INDEX = {p.name: p for p in ASSETS.rglob("*.md")}


def asset(name: str) -> Path:
    """按文件名在 assets/ 子目录中解析模板路径。"""
    path = ASSET_INDEX.get(name)
    if path is None:
        raise FileNotFoundError(f"assets/ 下找不到模板 {name}")
    return path

# 争议类型 → 需要收集的证据与文书
DISPUTE_TYPES = {
    "wage": {
        "label": "欠薪追索",
        "main_card": "claims/wage-claim.md（欠薪全流程文件整理另见 claims/wage-full-journey.md）",
        "evidence": ["劳动合同", "工资银行流水", "考勤记录", "欠薪聊天记录/通知", "社保缴费记录"],
        "docs": ["inspection-complaint-template.md", "arbitration-application-template.md"],
        "stage_hint": "可并行：劳动监察投诉（快通道）+ 劳动仲裁",
    },
    "termination": {
        "label": "违法解除 2N",
        "main_card": "claims/wrongful-termination.md",
        "evidence": ["解除/辞退通知（书面）", "劳动合同", "工资流水（算基数）", "考勤记录", "工会相关记录"],
        "docs": ["arbitration-application-template.md", "evidence-checklist-template.md"],
        "stage_hint": "解除合法性由用人单位举证；先定性 N/2N/N+1",
    },
    "double-wage": {
        "label": "未签合同二倍工资",
        "main_card": "claims/double-wage.md",
        "evidence": ["未签合同反证（工牌/入职登记）", "工资流水", "考勤记录", "工作沟通记录"],
        "docs": ["arbitration-application-template.md"],
        "stage_hint": "注意 1 年仲裁时效（广东按月分段）",
    },
    "enforcement": {
        "label": "强制执行",
        "main_card": "process/enforcement.md",
        "evidence": ["生效裁决/判决书", "生效证明", "被执行人财产线索（银行/房/车/股权）", "送达地址信息"],
        "docs": ["enforcement-application-template.md"],
        "stage_hint": "申请执行时效 2 年；执行费不预收",
    },
    "criminal": {
        "label": "拒不支付劳动报酬（老板逃匿/转移财产）",
        "main_card": "process/criminal-route.md",
        "evidence": ["欠薪事实证据", "人社责令支付文书", "逃匿/转移财产线索", "员工名册与欠薪台账"],
        "docs": ["inspection-complaint-template.md"],
        "stage_hint": "行政责令前置：先向人社投诉，逾期不付才移送公安",
    },
    "lawyer": {
        "label": "请律师与费用",
        "main_card": "process/legal-representation-and-fees.md",
        "evidence": ["委托代理合同", "增值税发票", "对公转账凭证（三件套缺一不可）"],
        "docs": ["engagement-letter-checklist.md", "fee-ledger-template.md"],
        "stage_hint": "欠薪案禁止风险代理；律师费主张须在仲裁时一并提出",
    },
}

COPY_FROM_ASSETS = {
    "evidence-checklist-template.md": "02_证据材料/证据清单.md",
    "fee-ledger-template.md": "05_费用台账/费用台账.md",
}

# 模板文件名 → 中文名（任务规划里展示用）
DOC_CN_NAMES = {
    "inspection-complaint-template.md": "劳动监察投诉书",
    "arbitration-application-template.md": "仲裁申请书",
    "evidence-checklist-template.md": "证据清单",
    "enforcement-application-template.md": "强制执行申请书",
    "engagement-letter-checklist.md": "委托合同要点核对清单",
    "fee-ledger-template.md": "费用台账",
    "civil-complaint-template.md": "民事起诉状",
    "social-insurance-audit-template.md": "社保稽核申请书",
    "housing-fund-complaint-template.md": "公积金投诉书",
    "delivery-address-confirmation-template.md": "送达地址确认书",
    "investigation-application-template.md": "调查取证申请书",
}


def render_case_json(name: str, company: str, dtype: str, today: str) -> str:
    info = DISPUTE_TYPES[dtype]
    payload = {
        "_readme": "案件主档案：维权过程中随时回填；可直接把本文件交给 AI 继续分析。",
        "case_id": f"{today}-{name}",
        "status": "信息收集中",
        "region": "XX市（XX省）",
        "region_profile": "skill://data/regional-profile.json（按案件所在地替换后复制进 03_金额计算/）",
        "dispute_type": dtype,
        "dispute_label": info["label"],
        "stage_hint": info["stage_hint"],
        "created_at": today,
        "applicant": {"name": name, "id": "XXX", "phone": "XXX", "address": "XXX",
                      "hire_date": "YYYY-MM-DD", "leave_date": "YYYY-MM-DD",
                      "monthly_salary": 0, "has_contract": None, "has_iou": None},
        "respondent": {"name": company, "credit_code": "XXX", "legal_rep": "XXX",
                       "address": "XXX", "phone": "XXX"},
        "claims": [],
        "claims_total": 0,
        "claims_optional": [],
        "claims_variants": {},
        "_claims_hint": "claims_optional：单列不并入合计的可选请求（如加班、律师费）；claims_variants：条件触发的合计变体（由 recalc 变体产出后回填）",
        "calculation": {
            "source_of_truth": "03_金额计算/计算数据.json",
            "formulas": "03_金额计算/赔偿计算.md",
            "traceability": "03_金额计算/计算来源与口径.md",
            "verify": "python3 <skill>/scripts/recalc.py --case-dir . --check",
            "rule": "claims / claims_total 是本文件的输出，不得手改；改数先改 计算数据.json 再跑 recalc.py",
        },
        "materials": {
            "evidence_root": "02_证据材料/",
            "evidence_checklist": "02_证据材料/证据清单.md",
            "submission_index": "02_证据材料/05_递交材料/01-按业务取件索引.md",
            "lawyer_pack": "律师交接包/",
            "strategy_area": "07_过程与策略/（不进律师包）",
            "mainline": "06_行动时间线/办理主线.md",
            "task_plan": "任务规划.md",
        },
        "evidence_collected": [],
        "evidence_pending": info["evidence"],
        "key_dates": {"arbitration_deadline": "劳动关系终止后 1 年内（欠薪）",
                      "enforcement_deadline": "生效后 2 年内（如走执行）"},
        "deadlines": [],
        "_deadlines_hint": "填 [{\"label\": \"催告届满\", \"date\": \"YYYY-MM-DD\", \"hard\": true}]；check_case 用它核对 行动时间线.md",
        "submission": {
            "manifest": "02_证据材料/05_递交材料/00-清单.md",
            "by_scenario": "02_证据材料/05_递交材料/01-按业务取件索引.md",
            "expiry": "02_证据材料/05_递交材料/00-有效期.json",
            "build": "python3 <skill>/scripts/build_submission_pack.py --case-dir . --scenario A|B|C|D",
            "rule": "05 只存清单，不存证据副本；每次递件现取到 99_打印包/，用完即删",
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def render_readme(name: str, company: str, dtype: str, flat: bool = False) -> str:
    info = DISPUTE_TYPES[dtype]
    docs_list = "\n".join(f"   - [ ] {d}" for d in info["docs"])
    layout_line = (
        "> 布局：**单案扁平** — 仓库根目录即案卷，未套 `cases/<案卷名>/`；"
        "将来要装第二个案子时，再把 `00`–`06` 七个目录收进 `cases/` 并改相对路径。\n"
        if flat else
        "> 布局：**多案库** — 每案一个子目录 `cases/维权案卷_<姓名>_<日期>/`。\n"
    )
    return f"""# 维权案卷 · {name} 诉 {company}

> 案由：{info['label']}
> 建卷日期：{date.today().isoformat()}
> 本案卷由 `scripts/init_case.py` 生成，是维权前期准备的唯一归档处。
{layout_line}
## 本案状态（每次进度变化先改这里）

| 项 | 内容 |
|---|---|
| 现在在哪一步 | 阶段①：信息收集（任务级视图见 [任务规划.md](./任务规划.md)） |
| 主张金额 | 以 `case.json.claims_total` 为准（当前 0.00） |
| 递件窗口 | 待定（时效核查后回填） |
| 文书状态 | 未开始（见 `04_文书草稿/`） |
| 当事人待补 | 身份证号、地址、电话（填 `01_当事人信息/`，真实值只写提交版） |

> 跨会话接手三步：读 `case.json` → `06_行动时间线/行动时间线.md` → `任务规划.md` 状态列，三步恢复。
> 全案一条线见 `06_行动时间线/办理主线.md`。

## 目录用途与提交场景对照

> 没有法律强制规定电子归档格式；下表把「立案/举证时官方要求交什么」反推成「平时收集怎么放」，
> 到提交那天每个目录直接对号入座。

| 目录 | 对应提交场景 | 提交时的要求 |
|---|---|---|
| `00_待归类/` | **新到材料的第一站** | 先投这里、记台账，7 天内归类进 01–07；它不是归档处，收件箱空了才算处理完 |
| `01_当事人信息/` | **仲裁立案 / 法院立案** | 仲裁申请书必备要素（《劳动争议调解仲裁法》第二十八条）：载明双方基本信息；被申请人主体以国家企业信用信息公示系统（gsxt.gov.cn）登记为准，立案通常要求附查询截图 |
| `02_证据材料/` | **举证环节** | 仲裁立案交证据清单（编号/名称/证明目的）；法院交证据目录（来源/证明对象）；证据按请求项编号成册提交 |
| `03_金额计算/` | **仲裁请求项 + 时效抗辩** | 请求须分项列明金额并说明计算方式；时效（仲裁 1 年/执行 2 年）算清直接决定成败 |
| `04_文书草稿/` | **各阶段提交窗口** | 投诉书交劳动监察，申请书交仲裁委，起诉状/上诉状交法院，执行申请书交执行法院 |
| `05_费用台账/` | **律师费由公司承担的主张** | 须附委托合同 + 发票 + 转账凭证三件套，缺一不被采信（《深圳经济特区和谐劳动关系促进条例》第五十八条，其他地区以当地规定为准） |
| `06_行动时间线/` | **事实陈述 + 期限起算** | 事实与理由按时间顺序陈述；送达/回执决定期限起算（如「收到裁决书之日」起 15 日内起诉） |

> 参照系：律所内部按《律师业务档案立卷归档办法》分类立卷（诉讼文书/证据/费用凭证/往来函件），
> 本结构是该专业习惯的个人简化版。
> 扩展目录：`07_过程与策略/`（过程材料唯一去处，已自动生成）、`律师交接包/`（`--lawyer-pack` 生成）、`08_辅助工具/`（仅本案一次性脚本与映射，已生成）。

## 目录用途

| 目录 | 放什么 |
|---|---|
| `00_待归类/` | 建卷后新拿到的材料，待 AI 归类（规则见本夹 README） |
| `01_当事人信息/` | 双方身份/主体信息表（填 XXX 占位处） |
| `02_证据材料/` | 证据清单 + 原件/扫描件；只放证据，不放聊天记录正文截图之外的东西 |
| `03_金额计算/` | 请求项计算过程与结果（AI 可根据 case.json 回填） |
| `04_文书草稿/` | 各阶段文书草稿（仲裁申请书/投诉书等） |
| `05_费用台账/` | 律师费、官费每笔登记（主张由公司承担的凭证也在此） |
| `06_行动时间线/` | 每次投诉/提交/开庭/沟通的日期与结果 |

## 行动清单（按顺序做）

> 任务级拆解（T 编号、前置、闸门）见 [任务规划.md](./任务规划.md)；本清单是概览。

1. [ ] 填写 `01_当事人信息/` 两张表（对照身份证/营业执照）
2. [ ] 按 `02_证据材料/待收集材料清单.md` 逐项收集，收齐一项勾一项
3. [ ] 让 AI 根据 `case.json` 计算 N/2N/二倍工资，结果存入 `03_金额计算/`
4. [ ] 需要提交的文书从模板生成，放入 `04_文书草稿/`：
{docs_list}
5. [ ] 每笔费用记入 `05_费用台账/费用台账.md`
6. [ ] 每个行动记入 `06_行动时间线/行动时间线.md`

## 本案程序提示

{info['stage_hint']}

---

> 免责声明：本案卷模板不构成法律意见；法条与地方数字以最新官方文本为准（见 skill 内 data/regional-profile.json）。
"""


def render_applicant(name: str) -> str:
    return f"""# 申请人（劳动者）信息

| 项目 | 内容 |
|---|---|
| 姓名 | {name or 'XXX'} |
| 性别 | XXX |
| 身份证号 | XXX |
| 户籍地址 | XXX |
| 现居住地址 | XXX |
| 联系电话 | XXX |
| 入职日期 | YYYY-MM-DD |
| 离职日期 | YYYY-MM-DD（在职填「在职」） |
| 岗位 | XXX |
| 月工资（应发） | XXX 元 |
| 是否签订书面劳动合同 | 是 / 否 |
| 社保缴纳地 | XXX |

> 填写提示：金额用应发工资（税前），与工资流水一致。

## 📝 填写示例（通用占位模板，提交前删除本节）

| 项目 | 示例 |
|---|---|
| 姓名 | XXX |
| 性别 | X |
| 身份证号 | XXXXXX********XXXX（真实号码只写在提交版） |
| 现居住地址 | XX 市 XX 区 XX 路 XX 号 |
| 入职日期 | XXXX-XX-XX |
| 离职日期 | XXXX-XX-XX（在职填「在职」） |
| 岗位 | XXX |
| 月工资（应发） | XXX 元 |
| 是否签订书面劳动合同 | 是（XXXX-XX-XX 签，公司持有一份）/ 否 |
| 社保缴纳地 | XX 市 |
"""


def render_respondent(company: str) -> str:
    return f"""# 被申请人（用人单位）信息

> 主体信息以国家企业信用信息公示系统（gsxt.gov.cn）查询结果为准，截图存入本目录。

| 项目 | 内容 |
|---|---|
| 单位全称 | {company or 'XXX'}（以工商登记为准） |
| 统一社会信用代码 | XXX |
| 法定代表人 | XXX |
| 注册地址 | XXX |
| 实际经营地址 | XXX |
| 联系电话 | XXX |
| 企业状态 | 存续 / 注销 / 吊销 |
| 关联主体（如有） | XXX（关联公司/个体户/合伙人，影响责任主体选择） |

## 📝 填写示例（通用占位模板）

去 gsxt.gov.cn 搜单位全称，把结果页截图存到本目录，然后照抄：

| 项目 | 示例 |
|---|---|
| 单位全称 | XXX 有限公司（与营业执照一字不差） |
| 统一社会信用代码 | XXXXXXXXXXXXXXXXXXX（18 位） |
| 法定代表人 | XXX |
| 注册地址 | XX 市 XX 区 XXX |
| 实际经营地址 | 同注册地址（不同则两个都写，仲裁委按实际经营地送达） |
| 企业状态 | 存续 |
| 关联主体 | 无（若工资由 A 公司发但打卡在 B 工地，把两家都列被申请人） |
"""


def render_pending(dtype: str) -> str:
    info = DISPUTE_TYPES[dtype]
    rows = "\n".join(
        f"| {i} | {item} | XXX |  | 🔴/🟡/🟢 |  |"
        for i, item in enumerate(info["evidence"], 1)
    )
    return f"""# 待收集材料清单

> 三色标：🔴 未开始 / 🟡 收集中 / 🟢 已归档（收齐后把状态改为 🟢，并把扫描件放入本目录）

| 序号 | 材料 | 证明目的 | 状态 | 三色标 | 归档文件名 |
|---|---|---|---|---|---|
{rows}

## 通用补充材料（所有案件都要）

| 序号 | 材料 | 状态 |
|---|---|---|
| 1 | 身份证复印件 | 🔴 |
| 2 | 企业工商登记信息截图（gsxt.gov.cn） | 🔴 |
| 3 | 银行工资流水（入职至离职全部） | 🔴 |

> 归档命名规范：`YYYYMMDD_材料名_版本.pdf`，例如 `YYYYMMDD_劳动合同_原件扫描.pdf`
"""


def render_calc() -> str:
    return """# 金额计算

> 使用方法：让 AI 读取本卷 `../case.json` 中的入职/离职日期与月工资，
> 运行 `scripts/calculate_compensation.py` 并把输出粘贴到此处，保留完整推导过程。

## 计算记录

| 日期 | 请求项 | 公式 | 金额（元） | 法律依据 |
|---|---|---|---|---|
| XXXX-XX-XX | XXX | XXX | XXX | XXX |

## 汇总

- 主张总额：XXX 元
- 其中可由公司承担的律师费上限：见 `data/regional-profile.json` → `lawyer_fee.employer_pays_cap`

## 📝 填写示例（占位演示，提交前删除本节）

假设：XXXX-XX-XX 入职，XXXX-XX-XX 离职，月薪 XXX 元，欠 XXXX年X 月至 X 月共 N 个月：

| 请求项 | 公式与推导 | 金额 | 法律依据 |
|---|---|---|---|
| 拖欠工资 | XXX 元/月 × N 个月（XXXX-XX、XX、XX、XX，按工资条逐月核对） | XXX 元 | 《劳动合同法》第三十条 |
| 加付赔偿金 | XXX × 50%（人社 XXXX-XX-XX 责令后逾期未付，取下限 50%） | XXX 元 | 《劳动合同法》第八十五条 |
| **合计** | | **XXX 元** | |

> 推导纪律：每一行都要能说出「数字从哪张证据第几页来」；禁止只给合计数。

"""


def render_deadlines() -> str:
    return """# 时效核查（关键日期链）

> 使用方法：让 AI 依据 `../case.json` 的入职/离职/解除日期，按下列链路逐项填出**具体日期**，
> 并标注「距今日剩余天数」。每过一个月复核一次。

## 关键日期链

```
入职           YYYY-MM-DD
解除/终止      YYYY-MM-DD（在职填「在职」）
└→ 仲裁时效届满 = 终止日起 1 年            → 剩余 XXX 天（劳动关系存续期间欠薪不受此限）
└→ 若非终局裁决：收到裁决书 15 日内起诉    → 剩余 XXX 天
└→ 判决生效日     YYYY-MM-DD
└→ 履行期届满     YYYY-MM-DD
└→ 执行时效届满 = 履行期满起 2 年          → 剩余 XXX 天
```

## 其他时效/期限（按本案适用保留）

| 事项 | 期限 | 起算点 | 截止日 | 剩余天数 | 状态 |
|---|---|---|---|---|---|
| 劳动仲裁申请 | 1 年 | 劳动关系终止日 / 知道权益受损日 | XXX | XXX | 🟢/🟡/🔴 |
| 不服裁决起诉 | 15 日 | 收到裁决书之日 | XXX | XXX | — |
| 单位申请撤销裁决 | 30 日 | 收到裁决书之日（向中院） | XXX | XXX | — |
| 申请强制执行 | 2 年 | 履行期届满之日 | XXX | XXX | — |
| 劳动监察查处 | 2 年 | 违法行为终了之日 | XXX | XXX | — |

## 📝 填写示例（占位演示，提交前删除本节）

```
入职           XXXX-XX-XX
解除/终止      XXXX-XX-XX
└→ 仲裁时效届满 = XXXX-XX-XX（终止日 + 1 年）  → 剩余 XXX 天 🟢
```

| 事项 | 期限 | 起算点 | 截止日 | 剩余天数 | 状态 |
|---|---|---|---|---|---|
| 劳动仲裁申请 | 1 年 | XXXX-XX-XX（终止日） | XXXX-XX-XX | XXX | 🟢 |
| 不服裁决起诉 | 15 日 | 收到裁决书那天（尚未到该步骤） | — | — | — |

## 规则依据

- 一般时效 1 年：知道或应当知道权利被侵害之日起（《劳动争议调解仲裁法》第二十七条）
- 欠薪特别规则：劳动关系存续期间不受 1 年限制；终止后自终止日起 1 年
- 以上以最新官方文本为准。

"""


def render_timeline() -> str:
    return """# 行动时间线

> 每次维权行动记一行；日期用 YYYY-MM-DD。

| 日期 | 行动 | 对象/机构 | 方式 | 结果/回执 | 下一步 | 截止日 |
|---|---|---|---|---|---|---|
| XXXX-XX-XX | 建卷 | — | — | 本卷创建 | 收集证据 | — |

## 📝 填写示例（占位演示，提交前删除本节）

| 日期 | 行动 | 对象/机构 | 方式 | 结果/回执 | 下一步 | 截止日 |
|---|---|---|---|---|---|---|
| XXXX-XX-XX | 劳动监察投诉 | XX 区监察大队 | 窗口提交 | 回执编号 XXXX，已受理 | 等调查（60 工作日） | — |
| XXXX-XX-XX | 收到责令支付决定书 | 人社局 | 送达 | 公司逾期未付 | 加付赔偿金依据已固定 | — |
| XXXX-XX-XX | 提交仲裁申请 | XX 区仲裁委 | 窗口立案 | 收件回执 XXXX | 等受理通知 | — |
| XXXX-XX-XX | 收到受理通知 | 仲裁委 | 电话+短信 | 案号 X劳人仲案〔XXXX〕X号 | 准备开庭材料 | — |

"""


def render_task_plan(name: str, company: str, dtype: str) -> str:
    """任务规划.md：把五步 SOP 拆成可勾选的任务表（T 编号动态分配），跨会话接手看状态列续做。"""
    info = DISPUTE_TYPES[dtype]
    rows = []  # (phase, id, task, tool, output, deps)

    def add(phase, task, tool, output, deps, tid=None, status="⚪"):
        ids = [r[1] for r in rows]
        n = int(tid[1:]) if tid else max([int(i[1:]) for i in ids] or [0]) + 1
        rows.append((phase, f"T{n:02d}", task, tool, output, deps, status))

    add("A", "建标准案卷", "scripts/init_case.py --dispute " + dtype,
        "案卷目录 + case.json", "—", tid="T01", status="✅ 建卷即完成")
    add("A", "回填 case.json：当事人、被申请人四要素（gsxt.gov.cn 核）、关键日期、月薪口径（应发/实发分开记）",
        "—", "case.json + 01_当事人信息/", "T01")
    add("A", "事实节点倒入时间线（每条事实括注证据编号），并搭 办理主线.md 的主线总表",
        "本案主卡", "06_行动时间线/行动时间线.md、06_行动时间线/办理主线.md", "T01")
    add("B", "定性：本案请求项逐项定性＋并案候选（哪些一起主张、哪些封存备用）",
        "claims/" if dtype in ("wage", "termination", "double-wage") else "process/",
        "case.json.status ＋定性结论一段", "T02")
    add("B", "时效核查：各线起算日与硬截止，临近时效的请求项标红",
        "process/arbitration-process.md、process/labor-inspection.md",
        "03_金额计算/时效核查.md ＋ case.json.deadlines", "T04")
    add("B", "程序选择：监察/仲裁/诉讼/执行谁先谁后还是并行，拍板写一页",
        "主卡关联卡（见 SKILL.md 索引）", "路线一页写进 办理主线.md", "T05")
    add("C", "金额结构化＋复核：每项请求给完整推导，含条件触发的变体表",
        "norms/calculation.md、scripts/recalc.py --check",
        "03_金额计算/计算数据.json → 赔偿计算.md；同步 case.json.claims", "T04")
    add("C", "证据清单＋缺口列：请求项→法律依据→所需证据→已有/缺失",
        "scripts/fill_evidence.py、norms/evidence-burden.md、assets/checklists/collection-checklist.md",
        "02_证据材料/证据清单.md", "T07")
    add("C", "主体与送达资料：企业公示报告截图（注意有效期，登记进 00-有效期.json）",
        "—", "01_当事人信息/主体资格材料/", "T01")
    for _ in info["docs"]:
        cn = DOC_CN_NAMES.get(_, _.replace("-template.md", "").replace("-checklist.md", ""))
        add("D", f"文书草稿：{cn}（模板 assets/templates/{_}）",
            f"assets/templates/{_}",
            "04_文书草稿/（按阶段子夹放）", "T08")
    add("D", "递交与回执归档：递件前跑取件包脚本，回执扫描进 01_回执与通知/ 并记时间线",
        "scripts/build_submission_pack.py、assets/checklists/submission-day-checklist.md",
        "06_行动时间线/行动时间线.md ＋ 回执件", "文书全部成稿")
    add("E", "裁决后 15 日分岔：不服→起诉状；服→待 15 日届满生效（不适用的行直接删）",
        "process/litigation.md、assets/templates/civil-complaint-template.md",
        "04_文书草稿/03_诉讼/", "收到裁决书当天记时间线")
    add("E", "强制执行：2 年时效＋财产线索＋拒执罪威慑（不适用的行直接删）",
        "process/enforcement.md、process/criminal-route.md",
        "04_文书草稿/04_执行/", "生效后不履行")

    order = ["A", "B", "C", "D", "E"]
    titles = {"A": "建档（SOP ①）", "B": "定性与程序（SOP ②）", "C": "算钱与备证（SOP ③）",
              "D": "文书与递交（SOP ④⑤）", "E": "后续（按结果分岔）"}
    tables = []
    for ph in order:
        tables.append(f"### 阶段 {ph} · {titles[ph]}\n\n"
                      "| # | 任务 | 用哪个卡/脚本 | 产出 | 状态 | 前置 |\n|---|---|---|---|---|---|\n"
                      + "\n".join(f"| {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[6]} | {r[5]} |"
                                   for r in rows if r[0] == ph))
    mc = info['main_card'].split('（')[0]
    extra = ''
    if '（' in info['main_card']:
        extra = info['main_card'].split('（', 1)[1].rstrip('）')
    return f"""# 任务规划 · {name or 'XXX'} 诉 {company or 'XXX'}

> 本案类型：**{info['label']}** — {info['stage_hint']}
> 本案主卡：`references/{mc}`（Skill 本体内，按需加载）{f'；{extra}' if extra else ''}
> 一句话用法：Skill 管方法，本仓库管产物，本文件把方法拆成能勾选的任务。

---

## 0 · 三条纪律

1. **不混仓。** 法条、模板、脚本、区域数字只改 Skill 本体（labor-rights-enforcement）；本仓库只放案卷产物。真实信息不进 Skill、不作公开素材、不推公开远端。
2. **不编数字。** 所有金额必须能追到 `计算数据.json` → `赔偿计算.md` → 证据。地方数字一律从 Skill 的 `data/regional-profile.json` 解析，不在案卷另立口径。
3. **时间线即命根子。** 每个回执日、送达日、届满日当天写进 `06_行动时间线/行动时间线.md`，并同时写下它产生的下一个期限（15 日起诉 / 1 年仲裁 / 2 年执行）。

---

## 1 · 全流程任务表

图例：✅ 已完成｜🔵 进行中｜⚪ 未开始｜❌ 缺口

""" + "\n\n".join(tables) + f"""

---

## 2 · 闸门（过不去就别往下走）

| 闸门 | 判定条件 |
|---|---|
| G1 立案前 | `case.json` 请求项、金额、被申请人四要素齐全；证据清单每项能指到具体文件 |
| G2 递监察 | 书面催告已送达且期限届满未足额（本案期限写进 case.json.deadlines） |
| G3 递仲裁 | 请求明确、基本证据齐、副本份数够、时效未过 |
| G4 递执行 | 裁决生效 ＋ 履行期届满 ＋ 至少一条可执行财产线索 |

## 3 · 时效倒排（本案实际日期，从 `03_金额计算/时效核查.md` 汇总）

| 日期 | 事项 | 后果 |
|---|---|---|
| XXXX-XX-XX | （示例行，填完删）催告期限届满 | 到账足额→收线；未足额→启动监察 |

## 4 · 现在做（最多三件，别的都不做）

1. （待填：从任务表里挑当前该动的，写清「今天能做的一小步」）

## 5 · 维护规则

- 进度变化只改三处：`case.json.status`、`06_行动时间线/行动时间线.md`、本表「状态」列。
- 每次写完文书，同步 `case.json.claims`；改数先改 `计算数据.json` 再跑 `recalc.py --check`。
- 时效临近（仲裁 1 年 / 执行 2 年）必须主动提醒，不等你问。

> 免责声明：本规划不构成法律意见；法条与地方数字以最新官方文本为准。
"""


def render_console() -> str:
    """06_行动时间线/00-指挥台.md：只看这一页就知道"现在看哪、下一步做什么"。"""
    return """# 指挥台：现在看哪一页、下一步做什么

> 这一页只回答三件事：**现在走到哪、今天做什么、要递材料时按什么顺序取件**。
> 金额、日期、证据号仍以各自唯一源为准，本页不另立数字。

## 一、先记住一句话

**平时看 `行动时间线`；要递材料看 `05_递交材料/01-按业务取件索引.md`；全案看不懂看 `办理主线`。**

`02_证据材料/05_递交材料` 不是"项目第 5 步"，是**证据材料的第 5 组**，只做取件台。
真正的"第 5 步"是顶层 `05_费用台账`，两个 05 不同层，别混。

## 二、指挥线五步（按这个顺序看，不要跳）

| 顺序 | 想知道什么 | 打开哪一页 | 看完得到什么 |
|---|---|---|---|
| 1 | 案子现在到哪、总金额、递件窗口 | 根 `README.md` →「本案状态」 | 30 秒知道阶段与硬期限 |
| 2 | 有哪些任务、哪些没做、闸门在哪 | `任务规划.md` | 知道下一步属于哪个任务 |
| 3 | 今天／本周具体做什么、下一个截止日 | `06_行动时间线/行动时间线.md` | 按日期排的期限表＋行动记录 |
| 4 | 全案事实、证据、请求、动作怎么串 | `06_行动时间线/办理主线.md` | 看懂"为什么带这几号" |
| 5 | 真要出门递材料，带什么、怎么交、回执怎么记 | `05_递交材料/01-按业务取件索引.md` → `00-清单.md` → `A/B/C/D 要带什么.md` | 一份现场可执行的取件单 |

> 想看"给当事人／家属／律师看的整本" → `06_行动时间线/案件办理手册.md`。

## 三、05 到底是什么：取件台，不是装袋区

`02_证据材料/05_递交材料/` 只放五类东西：

- `00-清单.md`：编号→份数→形式→权威源→打印说明（唯一取件表）
- `01-按业务取件索引.md`：A 监察／B 仲裁／C 社保／D 公积金，各要哪几号
- `A/B/C/D 要带什么.md`：去哪、现场怎么说、缺件怎么办
- `00-待补与说明.md`、`00-有效期.json`、脱敏与 U 盘说明

它**不放**证据原件、不放证据副本、不放第二套材料矩阵。真正打印时按编号回
`02_证据材料/01–04/` 取一次；`06` 只放出发与回执，不复制材料表。

**一句话：05 是"点菜单"，不是"仓库"；06 是"行程表"，不是"仓库"。**

## 四、三条硬规矩（防止再次走乱）

1. **一个数只有一个源**：金额看 `03_金额计算/计算数据.json`；证据号看
   `02_证据材料/证据清单.md`；份数／取件看 `05/00-清单.md`；期限看
   `06_行动时间线/行动时间线.md`。
2. **一个文件只有一个家**：证据本体在 `02/01–04`；文书在 `04`；过程笔记在 `07`；
   05 只做索引，06 只做时间与回执。
3. **回执当天必记**：收到受理通知、责令书、裁决书，当天写进 `行动时间线`，
   并写清它产生的下一个期限（15 日／1 年／2 年）。

## 五、如果还是不知道看哪页

- 只想看**现在到哪** → `README.md`
- 只想看**今天做什么** → `行动时间线.md`
- 只想看**全案怎么串** → `办理主线.md`
- 只想看**整本讲给家人／律师** → `案件办理手册.md`
- 只想看**递材料带什么** → `05_递交材料/01-按业务取件索引.md`
- 只想看**给律师什么** → `律师交接包/00-先读这一页.md`
- 只想看**口径怎么说**（不含数字） → `07_过程与策略/03_依据件/口径卡-现行.md`
"""


def render_handbook_file(name: str, company: str) -> str:
    """06_行动时间线/案件办理手册.md：给当事人/家属/律师看的整本（九节）。"""
    who = name or "XXX"
    comp = company or "XXX"
    return f"""# 案件办理手册

> {who} 诉 {comp} ｜ 用途：当事人查阅、家属了解、代理律师交接
>
> 这本只回答四件事：**发生了什么、要多少钱、现在该做什么、现场递交带什么。**
> 所有金额以 `03_金额计算/计算数据.json` 为准；证据编号以 `02_证据材料/证据清单.md` 为准；
> 期限以 `06_行动时间线/行动时间线.md` 为准。
> 打印时按 `02_证据材料/05_递交材料/01-按业务取件索引.md` 选线、按 `00-清单.md` 现取；
> **本手册供查阅，不作为递交材料。**

---

## 一、一分钟看懂

- 何时入职、任什么岗位、合同签没签、文本在谁手上（各写一句）。
- 哪几期工资未发／未足额；公司是否已申报个税。
- 已收到哪笔、性质是什么、还欠多少（数值指向 03）。
- 已发催告的日期与期限；到期不付的下一步。
- 仲裁窗口与硬截止（日期指向 `06_行动时间线/行动时间线.md`）。
- 当前主张第几版、共几项（金额指向 03）；哪一版封存、不首报。

## 二、三笔钱（先记这三个数）

> 本节只列「钱从哪来」。具体数值一律打开 `03_金额计算/赔偿计算.md` 照抄，
> **不在本手册另立数字**。

| 项目 | 金额 | 怎么来的 | 主要证据 |
|---|---:|---|---|
| 1. 工资差额 | 见 03 | 各期应发 − 已付，按先到期先抵 | 流水、个税、口径、时间线 |
| 2. 未休年休假 | 见 03 | 日工资 × 200% × 天数 | 参保证明、社保、考勤 |
| 3. 停工停产差额 | 见 03 | 前后月到账均值 − 该期实收 | 放假通知、流水 |
| **合计** | 见 03 | 1＋2＋3 | `03_金额计算/赔偿计算.md` |

> 还有哪些「可选」项、条件触发后哪一项会变，写在这里；到那天再改，**不提前写**。

## 三、时间轴（只看红字）

| 日期 | 要做什么 | 结果／下一个期限 |
|---|---|---|
| YYYY-MM-DD | 催告期限届满；看是否足额、是否给书面日期 | 未足额 → 转劳动监察 |
| YYYY-MM-DD | 到 XX 窗口递交劳动监察 | 拿受理回执；不影响仲裁 |
| YYYY-MM-DD 起 | 每日查工资到账 | 到期仍未发 → 按变体重算 |
| YYYY-MM-DD ～ YYYY-MM-DD | 到 XX 仲裁委立案 | 硬截止前必须立 |
| YYYY-MM-DD | 时效硬截止（写明是哪一项） | 过了就不能再主张 |
| YYYY-MM-DD | 企业公示报告到期 | 到期前重导，只留最新版 |

## 四、四条线，各走各的

| 线 | 去哪 | 什么时候 | 目标 |
|---|---|---|---|
| A 劳动监察 | XX 区人力资源局窗口 | 催告期满未足额 | 责令限期支付工资 |
| B 劳动仲裁 | XX 区劳动人事争议仲裁委 | 时效内 | 裁决各项请求 |
| C 社保稽核 | 社保局 XX 分局稽核窗口 | 随时（2 年内） | 补缴社保基数差 |
| D 公积金 | 公积金管理中心 XX 管理部 | 随时 | 补缴／核定比例 |

> **各线要哪几号、每号几份，不在本手册重复**：选线看 `01-按业务取件索引.md`，
> 份数看 `00-清单.md`。
> A 线只谈工资，不要提年假、年终、公积金；C、D 是行政线，**不并入仲裁请求**。

## 五、证据链（用大白话串）

写法：每链先写「要证明什么」，再把证据编号按顺序排成箭头，最后一句「还缺什么」。

### 1. 怎么证明我在这家公司、干了多久

身份证 → 企业公示报告 → 劳动合同 → 续签流程件／工卡 → 社保参保记录

> 缺口：（占位）

### 2. 怎么证明公司欠我钱

银行流水（各发放日）→ 个税申报明细 → 工资口径表 → 欠薪时间线 → 催告函与送达记录

> 核心一句话：（占位。例：个税是公司自己报的，钱没进我卡）

### 3. 怎么证明年假没休

参保证明（累计缴费月数 → 工龄档 → 年假天数）→ 社保明细 → 考勤 → 请假记录

> （占位）

### 4. 怎么证明停工是公司安排的

放假通知（文号）→ 当年与前后月流水 → 停工年度核对表

> （占位）

### 5. 程序链（决定时效）

催告函 → 催告邮件 → 沟通台账 → 送达凭证 → 监察回执 → 仲裁回执 → 裁决书

> 每拿到一张回执，当天扫描进 `06_行动时间线/01_回执与通知/`，
> 并在 `行动时间线.md` 记一行；下一个期限从回执日算。

## 六、现在还缺什么

| 缺什么 | 急不急 | 怎么办 |
|---|---|---|
| （占位：证件类） | 急 | 本人自印 |
| （占位：单位掌握的材料） | 不急 | 立案后申请调查取证调取 |
| （占位：会过期的） | 到期日填此 | 到期前重取 |

## 七、现场递交前后

**出发前**

1. 先看 `05_递交材料/01-按业务取件索引.md` 选线，再按 `00-清单.md` 的权威源现取；
   不要四线混装。
2. 原件放单独透明袋，只出示、不交。
3. 证据按编号升序，回形针别订书钉；每套最上面放《证据清单》／《要带什么》。
4. 自己留一套同序副本。

**到受理窗口**

1. 先递《证据清单》，再按编号递材料。
2. 只回答被问到的；不主动展开其他请求项。
3. 拿到回执／登记编号再走；拿不到就当场问清缺什么。

**递交当天返回后**

1. 回执扫描进 `06_行动时间线/01_回执与通知/`。
2. 在 `06_行动时间线/行动时间线.md` 记一行：日期｜去哪｜交了什么｜拿到什么｜下一个期限。
3. 金额／证据有变化，先改 03 和 02，再改文书。

## 八、红线（记住就不吃亏）

- 不签「结清」「无异议」「放弃」「个人原因辞职」类文件。
- 不交原件。
- 不对外报没有书面出处的数字；不预告具体请求项与程序。
- 不在公司群、朋友圈说维权进度；只跟窗口和律师说事实。
- 不拿旧打印件；每次打印前核对公示报告、金额、证据清单。

## 九、想再细看

- 现在看哪一页：`06_行动时间线/00-指挥台.md`
- 全案一条线：`06_行动时间线/办理主线.md`
- 场景怎么应：`references/scenes/`（Skill 本体）＋ `07_过程与策略/02_场景推演/`
- 金额怎么算：`03_金额计算/赔偿计算.md`
- 证据编号：`02_证据材料/证据清单.md`
- 不含数字的口径：`07_过程与策略/03_依据件/口径卡-现行.md`

---

> 本手册不构成法律意见；法条与地方标准以最新官方文本为准。
"""


def render_mainline() -> str:
    """06_行动时间线/办理主线.md：全案一条线导航页，只做索引不另立数字。"""
    return """# 办理主线：事实 → 证据 → 请求 → 动作

> 用途：任何时候只看这一页，就能把「发生了什么、证据在哪、对应哪项请求、下一步做什么」串起来。
> **三条唯一源**：金额看 `03_金额计算/计算数据.json`；证据编号看 `02_证据材料/证据清单.md`；期限看 `06_行动时间线/行动时间线.md`。本页只做索引，不另立数字。

## 一、一句话案情

（占位：XXXX-XX-XX 入职，XXXX-XX-XX 起发生 XXX；当前按第 X 版 X 项请求共 XXX 元准备：先 XXX、后 XXX；硬截止 XXXX-XX-XX。案情推进后随时改写这一段，保持三句以内。）

## 二、主线总表（从入职到执行）

| 阶段／日期 | 发生了什么（事实） | 证据（编号＋权威源） | 对应请求／金额 | 文书／动作 | 状态 |
|---|---|---|---|---|---|
| XXXX-XX-XX | （示例行，填完删）入职、签订劳动合同 | 01 身份证｜XX 劳动合同 | 基础关系 | — | 已固定 |
| XXXX-XX-XX | （示例行）权利被侵害节点（欠薪首期/解除日） | XX 流水｜XX 通知 | 请求 X | 催告→监察→仲裁 | 已固定 |
| XXXX-XX-XX | （示例行）己方行动（催告/投诉/递件） | XX 催告函｜XX 回执 | 时效中断；全部请求 | 04_文书草稿/… | 等待/已送达 |

> 表中金额只作导航摘要；一切以 `03_金额计算/计算数据.json` 和 `赔偿计算.md` 为准。数字一变，先改 03，再跑 `recalc.py --check`。

## 三、证据链（把散件串成事实）

> 每条链：证据编号用 → 串起来，写「证明什么」和「还缺什么」。缺口写清补法（自己补 / 立案后申请调查取证调取）。

### 1. 主体与劳动关系链
`XX 身份证` → `XX 企业公示报告` → `XX 劳动合同`
- 证明：（占位）
- 缺口：（占位）

### 2. （按本案请求项续写：欠薪链／解除链／加班链……）
（占位）

"""


def init_case(name: str, company: str, dtype: str, out: Path, flat: bool = False,
              lawyer_pack: bool = False) -> Path:
    """建卷。flat=True 时不套 <out>/维权案卷_xxx/ 这层，直接铺在 out 下（单案仓库）。

    lawyer_pack=True 时额外生成 `律师交接包/`（00–03 四件，见 references/norms/case-file-standard.md）。
    """
    today = date.today().strftime("%Y%m%d")
    if flat:
        case_dir = out
        readme_name = "案卷说明.md"   # 避免覆盖仓库自己的 README.md
        if (case_dir / "case.json").exists():
            print(f"错误：{case_dir} 下已有 case.json，这里已经是一个案卷；"
                  f"再建请换目录，或用默认的多案布局（去掉 --flat）", file=sys.stderr)
            raise SystemExit(1)
    else:
        case_dir = out / f"维权案卷_{name or '未命名'}_{today}"
        readme_name = "README.md"
        if case_dir.exists():
            print(f"错误：案卷目录已存在：{case_dir}", file=sys.stderr)
            raise SystemExit(1)

    dirs = ["00_待归类", "01_当事人信息", "02_证据材料", "03_金额计算", "04_文书草稿",
            "05_费用台账", "06_行动时间线", "07_过程与策略"]
    for d in dirs:
        (case_dir / d).mkdir(parents=True, exist_ok=True)

    (case_dir / readme_name).write_text(render_readme(name, company, dtype, flat), encoding="utf-8")
    (case_dir / "case.json").write_text(render_case_json(name, company, dtype, today), encoding="utf-8")
    (case_dir / "任务规划.md").write_text(render_task_plan(name, company, dtype), encoding="utf-8")
    (case_dir / "00_待归类/README.md").write_text(render_inbox_readme(), encoding="utf-8")
    (case_dir / "00_待归类/00-归类台账.md").write_text(render_intake_ledger(), encoding="utf-8")
    (case_dir / "07_过程与策略/README.md").write_text(render_process_readme(), encoding="utf-8")
    (case_dir / "01_当事人信息/申请人信息.md").write_text(render_applicant(name), encoding="utf-8")
    (case_dir / "01_当事人信息/被申请人信息.md").write_text(render_respondent(company), encoding="utf-8")
    for sub, text in render_dir_readmes().items():
        (case_dir / sub).write_text(text, encoding="utf-8")
    # 分类子目录骨架：每个子目录都带 README，显性定义放什么
    for sub, text in render_sub_skeleton().items():
        p = case_dir / sub
        p.mkdir(parents=True, exist_ok=True)
        (p / "README.md").write_text(text, encoding="utf-8")
    (case_dir / "02_证据材料/待收集材料清单.md").write_text(render_pending(dtype), encoding="utf-8")
    (case_dir / "03_金额计算/赔偿计算.md").write_text(render_calc(), encoding="utf-8")
    (case_dir / "03_金额计算/时效核查.md").write_text(render_deadlines(), encoding="utf-8")
    (case_dir / "03_金额计算/计算数据.json").write_text(render_calc_data(name, today), encoding="utf-8")
    (case_dir / "03_金额计算/计算来源与口径.md").write_text(render_calc_sources(), encoding="utf-8")
    (case_dir / "02_证据材料/05_递交材料/00-清单.md").write_text(
        render_submission_manifest(), encoding="utf-8")
    (case_dir / "02_证据材料/05_递交材料/01-按业务取件索引.md").write_text(
        render_submission_index(), encoding="utf-8")
    (case_dir / "02_证据材料/05_递交材料/00-有效期.json").write_text(
        render_expiry(), encoding="utf-8")
    for dept, full, window, when in SUBMISSION_DEPTS:
        d = case_dir / "02_证据材料/05_递交材料" / dept
        d.mkdir(parents=True, exist_ok=True)
        (d / "要带什么.md").write_text(render_dept_brief(dept, full, window, when), encoding="utf-8")
    (case_dir / "06_行动时间线/行动时间线.md").write_text(render_timeline(), encoding="utf-8")
    (case_dir / "06_行动时间线/办理主线.md").write_text(render_mainline(), encoding="utf-8")
    (case_dir / "06_行动时间线/00-指挥台.md").write_text(render_console(), encoding="utf-8")
    (case_dir / "06_行动时间线/案件办理手册.md").write_text(render_handbook_file(name, company), encoding="utf-8")

    # 从 assets 复制通用模板
    for src, dst in COPY_FROM_ASSETS.items():
        src_path = asset(src)
        if src_path.exists():
            (case_dir / dst).write_text(src_path.read_text(encoding="utf-8"), encoding="utf-8")

    # 文书草稿目录说明（含仲裁申请书核心段通用模板）
    (case_dir / "04_文书草稿/README.md").write_text(
        "# 文书草稿\n\n> 按案件阶段，让 AI 依据 assets/templates/ 模板生成草稿后放入本目录。\n"
        "> 本案建议优先准备：\n"
        + "\n".join(f"- {d}" for d in DISPUTE_TYPES[dtype]["docs"])
        + "\n\n## 📝 仲裁申请书核心段通用模板（XXX/XXXX 处替换为真实信息）\n\n"
        "**仲裁请求（金额分项，别只写总数）：**\n\n"
        "```\n"
        "1. 请求裁决被申请人支付拖欠工资 XXX 元（XXXX 年 X 月至 X 月，每月 XXX 元）；\n"
        "2. 请求裁决被申请人支付加付赔偿金 XXX 元（按拖欠金额 50%–100%，依据人社\n"
        "   部门 XXXX 年 X 月 X 日《责令支付决定书》，逾期仍未支付）；〔有责令文书才写〕\n"
        "3. 请求裁决被申请人承担律师代理费 XXX 元（委托合同、发票、转账凭证见证据\n"
        "   清单）。〔已实际委托才写，且必须在本次一并主张〕\n"
        "```\n\n"
        "**事实与理由（按时间顺序，一句一个事实，每个事实后括注证据编号）：**\n\n"
        "```\n"
        "申请人于 XXXX 年 X 月 X 日入职被申请人处，任 XXX，月工资 XXX 元，双方\n"
        "【签订/未签订】书面劳动合同（证据 1）。自 XXXX 年 X 月起，被申请人以 XXX\n"
        "为由【停发/未足额支付】工资（证据 4），至 XXXX 年 X 月 X 日劳动关系【解除/\n"
        "仍存续】（证据 6），共拖欠 X 个月工资计 XXX 元（证据 2）。申请人于 XXXX 年\n"
        "X 月 X 日向 XXX 劳动保障监察大队投诉（证据 7），人社部门于 XXXX 年 X 月 X 日\n"
        "责令被申请人限期支付（证据 8），被申请人逾期仍未支付。〔无监察程序则删去〕\n"
        "```\n\n"
        "> 写法纪律：金额分项与 `03_金额计算/赔偿计算.md` 完全一致；证据编号以\n"
        "> `02_证据材料/证据清单.md` 为唯一来源；全文不得出现无证据支撑的事实。\n"
    )
    (case_dir / "08_辅助工具").mkdir(exist_ok=True)
    (case_dir / "08_辅助工具/README.md").write_text(render_tools_readme(), encoding="utf-8")

    if lawyer_pack:
        render_lawyer_pack(case_dir, name, company, today)

    return case_dir


def render_inbox_readme() -> str:
    return """# 00_待归类（收件箱）

> 用途：骨架建好之后，新拿到的材料先丢这里，再让 AI 归类进 01–07。
> **这不是归档处**，是唯一收件口；处理完应当只剩本文件与 `00-归类台账.md`。

## 怎么投

1. 文件名尽量带日期与主题：`YYYYMMDD-来源-主题.ext`（如 `YYYYMMDD-银行-11月流水.pdf`）。
2. 一次投一批就够，不用自己分类——分类是下一步的事。
3. 投完在 `00-归类台账.md` 记一行：收到日、文件名、从哪来。
4. 含第三人姓名/电话的材料，先看 Skill 的 `references/norms/desensitization.md`，内部可存，外发必须脱敏。

## AI 怎么处理（五步）

1. **列清单**：`python3 <Skill 目录>/scripts/triage_inbox.py --case-dir .`
2. **读内容**：文本直接读；PDF/图片先 OCR 或看首页；不确定就问一句。
3. **定去向**：
   - 证据 → `02_证据材料/<对应材料组>/`，并在 `证据清单.md` 补编号（**只往后补，不插号**）
   - 金额/时效 → `03_金额计算/`
   - 文书/陈述 → `04_文书草稿/`
   - 票据/律师费 → `05_费用台账/`
   - 行动记录/回执 → `06_行动时间线/`
   - 方案、笔记、模板、旧版 → `07_过程与策略/`
4. **执行**：移动、按标准改名、更新清单/索引，同时在台账写"归类去向 + 处理日"。
5. **复核**：`check_case.py`；收件箱应为空（只剩 README 与台账）。

## 四条纪律

1. 收件箱**7 天内清空**；长期不动的，转 `07_过程与策略/` 标"依据件"。
2. 同一材料多版本：只留一份权威，其余标 `-旧版` 进 07，不并列。
3. 原件唯一副本不要只放这里；先备份再投。
4. 不把已归档文件再复制进来——那会让"哪个是权威"重新变模糊。
"""


def render_intake_ledger() -> str:
    return """# 归类台账

> 每投一批记一行；AI 处理后在"去向/处理日"补上。收件箱清空时，这张表就是"东西去哪了"的答案。

| 收到日 | 文件名 | 来源 | 一句话内容 | 归类去向 | 处理日 | 状态 |
|---|---|---|---|---|---|---|
| YYYY-MM-DD |  |  |  |  |  | 待归类 |
"""


def render_sub_skeleton() -> dict:
    """分类子目录骨架：rel_dir → README 文本。每个子目录都显性定义放什么，不让使用者猜。"""
    return {
        # —— 01 当事人信息 ——
        "01_当事人信息/主体资格材料": """# 主体资格材料（立案要件）

| 放什么 | 要求 |
|---|---|
| 身份证复印件 | **2 张**，立案窗口要收；电子件脱敏存档 |
| 企业公示报告 | gsxt.gov.cn 导出 PDF/截图，**有效期 1 个月**，立案前重导 |
| 其他 | 组织架构/分公司信息（涉及共同被申请人时） |
""",
        # —— 02 证据材料（按性质五组） ——
        "02_证据材料/01_合同与关系": """# 劳动合同与劳动关系

放：劳动合同、入职登记表、工牌工卡、社保参保证明、个税申报记录。
证明目的：劳动关系存在 + 工资约定标准。没有合同的用「事实劳动关系三要素」凭证替代。
""",
        "02_证据材料/02_工资与欠薪": """# 工资与欠薪事实

放：银行流水（柜台打印并**盖章**，覆盖入职至今）、工资条、催告函、欠薪聊天记录/通话录音。
证明目的：工资标准、拖欠金额与期间。流水按自然年整年取，断档会被砍。
""",
        "02_证据材料/03_到岗与履职": """# 到岗与履职记录

放：考勤打卡截图、排班表、工作群/邮件沟通、OA 审批、年假申请记录。
注意：考勤常只存 3 个月，**当天先固定**；单位掌握的原始数据写进调查取证申请调取。
""",
        "02_证据材料/04_书面确认": """# 对方书面确认类

放：欠条、还款承诺书、解除/辞退通知、处分决定、离职交接单。
价值最高的一组：有欠条可跳过仲裁直诉法院（见 process/litigation.md 直诉通道）。
""",
        "02_证据材料/05_递交材料": """# 递交材料（取件台，不存副本）

**本夹不存证据副本。** 只放五类文件：

| 放什么 | 说明 |
|---|---|
| `00-清单.md` | 编号 → 名称 → 份数 → **权威源路径**（唯一文件），递件按它取件 |
| `01-按业务取件索引.md` | 哪条业务线（监察/仲裁/社保/公积金）要哪几号 |
| `A/B/C/D 各夹的 要带什么.md` | 份数、形式、现场话术 |
| `00-待补与说明.md` | 缺件、送达口径等说明 |
| `00-有效期.json` | 哪几号是"会过期"的（编号→天数），递件前据此重取 |
| 脱敏说明 / U盘说明 | 怎么遮、电子件怎么分夹 |

规矩：

1. 证据本体在 `02_证据材料/01–04/`，主体资格在 `01_当事人信息/主体资格材料/`，**这里只写路径**；
2. 打印包用 `python3 scripts/build_submission_pack.py --case-dir . --scenario A|B|C|D` 现生成到 `99_打印包/`（生成物，可删可重建，进 `.gitignore`）；
3. 回执扫描进 `06_行动时间线/01_回执与通知/`，并在 `行动时间线.md` 记一行——**不放本夹**；
4. 不许保留"某日打印母本"作为递件依据，旧母本移 `07_过程与策略/99_过期页/` 并加 `-历史`。
""",
        # —— 04 文书草稿（按阶段＋行政线） ——
        "04_文书草稿/01_劳动监察": """# 劳动监察文书

放：劳动监察投诉书（模板 assets/templates/inspection-complaint-template.md）。
递交条件：书面催告期满未足额才递（本案闸门 G2）；回执进 06_行动时间线。
""",
        "04_文书草稿/02_劳动仲裁": """# 劳动仲裁文书

放：仲裁申请书、证据清单（fill_evidence.py 生成）、送达地址确认书、调查取证申请书。
副本按被申请人数 +1；律师费主张此时一并列入请求项，过期不补。
""",
        "04_文书草稿/03_诉讼": """# 诉讼文书

放：民事起诉状（收到裁决书 15 日内）、上诉状、调查取证申请书、管辖异议答复。
依据模板 assets/templates/civil-complaint-template.md。
""",
        "04_文书草稿/04_执行": """# 执行文书

放：强制执行申请书、财产线索清单、生效证明。
2 年时效自履行期届满起算；模板 assets/templates/enforcement-application-template.md。
""",
        "04_文书草稿/05_社保稽核": """# 社保稽核文书

放：社保稽核申请书（基数低报/漏缴），模板 assets/templates/social-insurance-audit-template.md。
行政线，与 01_劳动监察 并行，不进仲裁包；补缴请求不进仲裁请求项，避免重复主张。
""",
        "04_文书草稿/06_公积金": """# 公积金文书

放：公积金投诉书（基数与比例），模板 assets/templates/housing-fund-complaint-template.md。
行政线，随时可递；同样不进仲裁包。
""",
        # —— 05 费用台账 ——
        "05_费用台账/01_凭证": """# 费用凭证

放：委托代理合同、发票、对公转账凭证（律师费三件套**缺一不可**）。
命名：`YYYYMMDD-凭证类型-金额`；逐笔同步登记进 `费用台账.md`。
""",
        # —— 06 行动时间线 ——
        "06_行动时间线/01_回执与通知": """# 回执与通知

放：受理通知书、责令支付决定书、裁决书、法院传票等扫描件/照片。
收到当天两件事：扫描进这里 + 日期写进 `行动时间线.md` + 同步 `case.json` 的 deadlines。
""",
        # —— 07 过程与策略 ——
        "07_过程与策略/01_方案与清单": """# 方案与清单

放：维权路线图、请求项取舍方案、沟通脚本、材料准备清单。
命名 `YYYYMMDD-主题.md`；被新版本取代的移入 `99_过期页/`。
""",
        "07_过程与策略/02_场景推演": """# 场景推演

放：对方可能的抗辩与本方应对（如「停工算旷工」「已过时效」）、谈判让步底线。
只写推演结论，证据本身进 02_证据材料。
""",
        "07_过程与策略/03_依据件": """# 依据件

放：做出某个决定所依据的笔记、口径卡、判例卡、与本案相关的政策解读。
文头卡标「依据件」；结论已并入标准件的要在文头标注并入去向。

## 口径卡（本夹最重要的件）

`口径卡-现行.md`：全案唯一一张"事实与程序口径"，从
`assets/templates/standings-card-template.md` 复制。

**硬规矩：卡里不写任何金额、日工资、合计、期限金额或具体截止日。**
数字只在 `03_金额计算/` 四件里；本卡只写主体、劳动关系、程序与证据规则。
另放一张含数字的"总表"＝第二个数据源，`check_case.py` 第 11 项会报警。
""",
        "07_过程与策略/99_过期页": """# 过期页

被新版本取代的旧方案/旧口径移到这里，**不删除**（留痕），文件名保留原日期。
""",
    }


def render_dir_readmes() -> dict:
    """01/02/03/05/06 五个骨架目录各自的 README：放什么、怎么分类、命名与纪律。"""
    return {
        "01_当事人信息/README.md": """# 01_当事人信息（主体与送达资料）

| 文件/分类 | 放什么 |
|---|---|
| 申请人信息.md | 本人：姓名、身份证号、电话、现住址（送达地址）、入职/离职日期、月工资口径 |
| 被申请人信息.md | 单位**四要素**：全称（与营业执照一字不差）、统一社会信用代码、法定代表人、住所地 |
| 主体资格材料/ | 身份证复印件 **2 张**（立案要交）、企业公示报告截图（gsxt.gov.cn，**有效期 1 个月**） |

- 企业公示报告去 gsxt.gov.cn 导出，**有效期 1 个月**，立案前 1 个月内重导。
- 真实信息只进案卷；外发前按 Skill `norms/desensitization.md` 脱敏（身份证留前 6 后 4）。
""",
        "02_证据材料/README.md": """# 02_证据材料（证据仓）

## 编号纪律（先记住这条）

- 证据从 `01` 起连续编号，**一经确定永不改号**；新增只往后补（补号不插号）。
- 编号表以 `证据清单.md` 为唯一来源；跑 `check_case.py` 查缺号重号。

## 命名

`<两位编号>-<材料名>[-<期间>].<扩展名>`，例：`04-银行流水-2025年度.pdf`

## 只收什么（准入四问，先判类再落盘）

1. 对方/机关/银行/平台出具的原始载体，或能直接证明事实的截图、录音、回执？→ 本夹对应组，编号。
2. 把证据里的数字算成金额、期限的推导？→ 数值进 `03_金额计算/计算数据.json`，过程进 `07_过程与策略/`。
3. 给监察/仲裁/法院/律师看的成品文书？→ `04_文书草稿/` 或 `律师交接包/`。
4. 给自己看的方案、话术、路径、攻略、模板、复盘、研判？→ `07_过程与策略/`。
5. 拿不准 → `00_待归类/`，7 天内定；**不许"先放 02 放着"**。

## 按性质分组（子目录已建好，每个组内有 README）

| 组 | 放什么 |
|---|---|
| `01_合同与关系/` | 劳动合同、入职登记、工牌、社保参保证明 |
| `02_工资与欠薪/` | 银行流水（盖章）、个税记录、工资条、催告函/聊天记录 |
| `03_到岗与履职/` | 考勤截图、排班表、工作沟通记录、OA 记录 |
| `04_书面确认/` | 欠条、承诺书、解除通知、处罚单 |
| `05_递交材料/` | **取件台**：清单、按业务取件索引、各部门"要带什么"、有效期表；**不存证据副本** |

> 证据说明页必须带 `-证据说明`，文头写"仅解释第 NN 号证据、不产生新数字"；方案/话术/测算/对账/研判一律进 `07_过程与策略/`。`check_case.py` 第 13 项会扫。

## 三色标（写在证据清单里跟踪）

🔴 临近时效｜🟡 需补强｜🟢 齐备

## 红线

原件不出门（L0 只留本地）；先读 `norms/data-collection.md` 四条合法性红线再采证；缺什么用 `fill_evidence.py` 对缺口。
""",
        "03_金额计算/README.md": """# 03_金额计算（钱从这里算清楚）

四件必须齐，一层都不能少：

| 文件 | 层级 | 放什么 |
|---|---|---|
| `计算数据.json` | **唯一数值源** | 月应发/实发、已付款、停工年度实收、年假天数、折算参数 |
| `计算来源与口径.md` | 数据源层 | 每个数值 → 证据编号 → 原始文件名 → 重取方式 |
| `赔偿计算.md` | 公式层 | 每项请求的完整推导，**禁止只给结论** |
| `时效核查.md` | 期限层 | 起算点、截止日、剩余天数 |

调用链只有一条：

```
证据原件 → 计算数据.json → recalc.py → 赔偿计算.md → case.json.claims → 文书
```

- 改数只改 `计算数据.json`，然后 `python3 scripts/recalc.py --case-dir . --check`；对账不通过不许改文书。
- 公式以 Skill `norms/calculation.md` 为准；地方数字从 `data/regional-profile.json` 占位符取值，**不在案卷里另立口径**。
""",
        "05_费用台账/README.md": """# 05_费用台账（每笔钱都记账）

| 放什么 | 说明 |
|---|---|
| 费用台账.md | 日期/项目/金额/凭证编号/支付方式，逐笔登记 |
| 凭证 | 委托代理合同、发票、对公转账凭证（律师费主张三件套**缺一不可**） |

- 想让公司承担律师费（深圳上限见 regional-profile），必须在**提起仲裁时一并列入请求项**，过期不补。
- 官费参考：仲裁免费、诉讼每件 10 元、执行费不预收——细则见 Skill `process/legal-representation-and-fees.md` 第五节。
""",
        "06_行动时间线/README.md": """# 06_行动时间线（期限是命根子）

| 放什么 | 说明 |
|---|---|
| 行动时间线.md | 每个行动一行：日期｜做了什么｜拿到什么｜**产生的下一个期限** |
| 回执与通知 | 受理通知书、责令支付决定书、裁决书的扫描件/照片 |

## 期限链（收到什么当天就写进 timeline）

- 收到不予受理/裁决书 → **15 日**内起诉（终局裁决用人单位 30 日撤销）
- 仲裁时效 **1 年**；监察查处 **2 年**；执行申请 **2 年**
- 把关键期限同步填进 `case.json` 的 `deadlines`，`check_case.py` 第 7 项会核对 timeline 是否覆盖
""",
    }


def render_process_readme() -> str:
    """07_过程与策略/ 的说明：过程材料唯一去处，不混进证据仓。"""
    return """# 07_过程与策略（过程材料唯一去处）

> 计划、策略笔记、场景推演、依据件、过期页都放这里。**纪律：过程材料不进 01–06**，
> 证据仓里只放证据本体与清单——混进去会污染证据编号和律师包。

## 放什么

| 类型 | 例 |
|---|---|
| 方案与清单 | 维权路线图、请求项取舍方案、与对方沟通脚本 |
| 场景卡 | 单位可能提出的抗辩与应对 |
| 依据件 | 做出某个决定所依据的笔记、口径卡 |
| 测算底稿 | 金额/期限的推导过程（数值结论必须已并入 03） |
| 过期页 | 被新版本取代的旧方案 → 移入 `99_过期页/`，文件名保留原日期 |

**不收**：证据唯一原件（判例 PDF、政策打印件除外）、金额权威值（只在 03）。

## 命名

- 依据件/记录：`YYYYMMDD-<主题>[-第N版].md`（日期＝形成日）
- 身份后缀：`-方案`／`-话术`／`-指引`／`-测算底稿`／`-研判`／`-历史`，让文件名自己交代归哪类
- 文头卡：每个文本首行下标注 类型｜状态（现行/已并入/已过期/历史记录）｜形成日｜结论已并入哪份标准件

## 与律师包的关系

这里的内容**不进律师交接包**；要给律师的结论，并入 `04_文书草稿/` 的标准件后随包走。
"""


def render_tools_readme() -> str:
    """08_辅助工具/ 的说明：通用脚本不落案卷，只放本案一次性脚本与映射。"""
    return """# 08_辅助工具（本案自用，不进 Skill、不进律师包）

> 依据：Skill `references/norms/case-file-standard.md` 第九节。
> 一句话：**通用脚本留在 Skill，案卷只放"只对本案成立"的一次性脚本。**

| 工具 | 放哪 | 新案怎么用 |
|---|---|---|
| 建卷、体检、算钱、填证据、生成文书、导入旧库、加文件卡、查 Skill 污染 | Skill 的 `scripts/` | 直接调用，**不复制进案卷**：`python3 ../labor-rights-enforcement/scripts/xxx.py` |
| 旧库目录映射 `mapping.json` | 本目录或 `.migration/` | 每案重写，映射的是这个旧库的目录名 |
| 一次性修复脚本 | 本目录 | 文件头写「一次性」，修完留档，不进 Skill |
| 本案"结论已并入"映射 | 本目录 | 作为 `--absorb-map` 传给 `add_file_cards.py` |

三条纪律：

1. Skill 脚本里不许出现任何案卷的绝对路径、姓名、单位、金额；只接受 `--case-dir/--src/--dest` 参数。
2. 本目录允许写死本案信息，但不得提交到公开仓库，也不得被 Skill 引用。
3. 通用脚本升级后各案直接受益；一旦复制进案卷，就变成私有分支，越用越不一致。
"""


def render_lawyer_pack(case_dir: Path, name: str, company: str, today: str) -> None:
    """生成律师交接包四件套（00–03），全部来自 assets/ 模板。顺序不可调，见 references/process/lawyer-pack.md。"""
    pack = case_dir / "律师交接包"
    pack.mkdir(parents=True, exist_ok=True)
    mapping = {
        "00-先读这一页.md": "lawyer-one-pager.md",
        "01-委托须知与红线.md": "lawyer-engagement-checklist.md",
        "02-材料交付与保密清单.md": "lawyer-handover-checklist.md",
        "03-要律师回答的问题.md": "lawyer-question-list.md",
    }
    for dst, src in mapping.items():
        tpl = asset(src).read_text(encoding="utf-8")
        day = f"{today[:4]}-{today[4:6]}-{today[6:]}" if len(today) == 8 else today
        text = (tpl.replace("__DATE__", day).replace("（模板）", "")
                   .replace("__NAME__", name)
                   .replace("__COMPANY__", company))
        (pack / dst).write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="维权案卷初始化器（生成标准化案卷目录）")
    parser.add_argument("--name", default="", help="劳动者姓名（可后补）")
    parser.add_argument("--company", default="", help="用人单位名称（可后补）")
    parser.add_argument("--dispute", default="wage", choices=sorted(DISPUTE_TYPES), help="争议类型")
    parser.add_argument("--out", default=".", help="案卷输出目录（默认当前目录）")
    parser.add_argument("--flat", action="store_true",
                        help="单案扁平：直接铺在 --out 下，不套「维权案卷_姓名_日期」这层；说明文件写为 案卷说明.md")
    parser.add_argument("--lawyer-pack", action="store_true",
                        help="同时生成 律师交接包/（00 一页纸／01 委托须知／02 交付保密／03 问题清单）")
    parser.add_argument("--list-types", action="store_true", help="列出支持的争议类型")
    args = parser.parse_args()

    if args.list_types:
        for k, v in DISPUTE_TYPES.items():
            print(f"{k:12s} {v['label']}")
        return

    case_dir = init_case(args.name, args.company, args.dispute, Path(args.out),
                         flat=args.flat, lawyer_pack=args.lawyer_pack)
    rel = case_dir.resolve()
    print(f"案卷已创建：{rel}" + ("（扁平布局：本目录即案卷）" if args.flat else ""))
    if args.flat and (rel / "README.md").exists():
        print("  注意：该目录已有 README.md，未覆盖；本次说明写入 案卷说明.md，"
              "建议在 README 里加一行指向它。")
    print("下一步：")
    print("  1. 填写 01_当事人信息/ 两张表")
    print("  2. 按 02_证据材料/待收集材料清单.md 收集证据")
    print("  3. 把 case.json 交给 AI 计算金额并生成文书草稿")


def render_calc_data(name, today):
    """计算数据.json 骨架：全案金额的唯一输入源，建卷时为 0，录入证据后逐项填。"""
    import json as _json
    data = {
        "_readme": "本案全部金额的唯一输入源。赔偿计算.md 的公式只从本文件取值；"
                   "case.json.claims 是输出，由 scripts/recalc.py 校验。改数只改这里。",
        "case_id": f"{today.replace('-', '')}-{name or '未命名'}",
        "as_of": f"{today[:4]}-{today[4:6]}-{today[6:]}",
        "currency": "CNY",
        "params": {
            "monthly_days": 21.75,
            "monthly_days_note": "法定月计薪天数，与大小周无关",
            "annual_leave_pay_rate": 2.0,
            "annual_leave_days_per_year": 10,
            "annual_leave_days_source": "按累计工作年限定档（满1年不满10年5天／满10年不满20年10天／满20年15天）",
            "overtime_days": 0,
            "overtime_rate": 2.0
        },
        "wage_months": [
            {
                "month": "YYYY-MM",
                "payable": 0,
                "paid": 0,
                "due_date": "YYYY-MM-DD",
                "tax_paid": 0,
                "usable": True,
                "note": "示例行：应发取个税申报或工资条，实收取银行流水；填完删掉本行说明",
                "evidence": ["04", "06"]
            }
        ],
        "payments": [
            {"date": "YYYY-MM-DD", "amount": 0, "memo": "", "allocated_to": "YYYY-MM",
             "alloc_rule": "未指明抵哪期时按先到期先抵", "evidence": ["04"]}
        ],
        "spring_festival": [],
        "annual_leave": {
            "daily_wage_base": 0,
            "daily_wage_base_note": "取争议月申报应发，与请求 1 同口径",
            "years": [],
            "claimed_years": [],
            "excluded_years": []
        },
        "variant_rules": [],
        "_variant_rules_hint": "可选。形如 [{label,drop_months,add_months,note}]："
                              "某期补齐→drop_months；某期到期未发→add_months。脚本不写死月份。",
        "_claim_definitions_hint": "只主张其中几项时，删掉不主张的键（如只追欠薪就删 claim_2/claim_3）；"
                                   "recalc 只对留存的键出请求项并与 case.json.claims 对账，键留着而 case.json 没有对应条目会报「请求缺失」。",
        "claim_definitions": {
            "claim_1": {"item": "拖欠工资（差额）", "months": [], "deduct_payments": True,
                        "law": "《劳动合同法》第三十条"},
            "claim_2": {"item": "未休年休假工资", "law": "《职工带薪年休假条例》第五条"},
            "claim_3": {"item": "停工停产期间工资差额", "law": "《工资支付暂行规定》第十二条"}
        },
        "disclaimer": "本文件只记本案数字与来源，不含法条原文；法条与地方标准以最新官方文本为准。"
    }
    return _json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def render_calc_sources():
    """计算来源与口径.md：每个数字的证据出处与重取方式，建卷时给空表。"""
    return """# 计算来源与口径（数据源层）

> 作用：把 `计算数据.json` 里每一个数字，钉到「哪张证据、第几号、原始文件在哪、怎么重取」。
> 规矩：**本页查不到的数字，不许进请求书。**

## 一、数据源三层关系

```
证据原件（02_证据材料/…/xxx.pdf|jpg|png）
      ↓ 只抄一次，抄的时候记来源
计算数据.json（唯一输入值）  ←→  本页（每个值的出处）
      ↓ scripts/recalc.py 按公式算
赔偿计算.md（公式层）  →  case.json.claims（输出）  →  文书/清单里的金额
```

## 二、逐值出处

| 字段 | 值 | 证据号 | 原始文件名 | 重取方式 |
|---|---|---|---|---|
| `wage_months[YYYY-MM].payable` |  |  |  |  |
| `wage_months[YYYY-MM].paid` |  |  |  |  |
| `payments[].amount` |  |  |  |  |
| `annual_leave.daily_wage_base` |  |  |  |  |
| `annual_leave_days_per_year` |  |  |  |  |

## 三、哪些数字不进计算

| 数字 | 为什么不用 |
|---|---|
| 约定月薪（口头） | 无书面出处，对外主张改用个税申报或工资条 |
| 实发数 | 已扣个税/社保/公积金，属实发口径，请求按应发 |
| 代扣个税 | 已缴入国库，不在请求范围，只用于证明"记了账、扣了税、没给钱" |
| 社保/公积金个人部分 | 走行政稽核渠道，不进仲裁请求，避免重复主张 |

## 四、什么时候必须重取

| 触发 | 要重取什么 | 改哪里 |
|---|---|---|
| 发薪日后 | 当年银行流水整年重导 | `payments`、`paid` |
| 每月个税申报后 | 当月申报明细 | 新增 `wage_months` 行 |
| 单位公示报告将到期 | 重新下载 | 直接替换 01 目录原件 |
| 请求项变更 | — | 先改 `计算数据.json`，跑 `recalc.py`，再改文书 |

## 五、禁止事项

1. 不许在文书、清单、聊天记录里手写一个 `计算数据.json` 里没有的金额；
2. 不许用「大概」「约」修饰请求金额，请求项必须是分位精确数；
3. 不许把同一笔已付款在两个月份各扣一次；
4. 不许拿实发数当应发基数反推年假/经济补偿。
"""


SUBMISSION_DEPTS = [
    ("A_劳动监察", "劳动监察", "区人社局劳动保障监察大队／信访大厅", "书面催告期满未足额后"),
    ("B_劳动仲裁", "劳动仲裁", "劳动合同履行地或单位所在地劳动人事争议仲裁委员会", "时效内，越早越好"),
    ("C_社保稽核", "社保稽核", "社保局稽核窗口", "2 年内"),
    ("D_公积金", "公积金", "住房公积金管理中心", "随时"),
]


def render_dept_brief(dept, full, window, when):
    """05 下每个业务线一份「要带什么.md」：份数、形式、现场口径。"""
    return f"""# {full}：要带什么

> 窗口：{window}（**核实后改成本地实际地址与受理时间**）
> 时机：{when}
> 编号以 `../00-清单.md` 为唯一来源；业务线编号见 `../01-按业务取件索引.md`。

## 一、本次要交（按编号）

| 编号 | 材料 | 份数 | 形式 |
|---|---|---|---|
| 待填 |  |  |  |

## 二、备查（不带进窗口，但要能当场说出）

- 待填

## 三、份数与形式

- 申请书／投诉书：被申请人 1 人＝2 份（1 交 1 自留），多一个被申请人多一套；
- 证据：复印件，原件只出示、核对完带走；
- 身份证：原件出示＋复印件 2–3 张。

## 四、现场口径（三句话）

1. 我主张什么（一句话＋金额）；
2. 依据是什么（法条＋证据编号）；
3. 请贵单位做什么（责令限期支付／立案／责令补缴）。

## 五、缺件怎么办

- 当场能补的当场补；不能补的问清补交期限与方式，记进 `06_行动时间线/行动时间线.md`；
- 被退件的，退件理由原文抄进 `07_过程与策略/01_方案与清单/`，当天改形式不改口径。
"""


def render_expiry():
    """00-有效期.json：哪些编号会过期，脚本据此在递件前提醒。"""
    import json as _json
    data = {
        "_readme": "有效期类证据：编号 → 有效天数。build_submission_pack.py 据此在递件前提醒重取；"
                   "不在此表的编号不做过期判断。按本案实际增删。",
        "02": {"days": 31, "why": "企业信用信息公示报告通常 1 个月内有效"},
    }
    return _json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def render_submission_manifest():
    """05_递交材料/00-清单.md：取件表骨架（表头固定六列，脚本按列解析）。"""
    return """# 递交材料清单：唯一取件表

> **本页不是证据仓，是取件表。** 每一号的「权威源」就是该号唯一的那个文件；本夹不存副本，打印时按路径现取最新件。
> 编号一经确定**永不改号**，新增只往后补（补号不插号）；子号写 `04b`／`05b`／`07b`。
> 业务线怎么选看 `01-按业务取件索引.md`；份数与现场口径看 `A/B/C/D` 各夹的 `要带什么.md`。
> **表头六列不要改**：`build_submission_pack.py` 按「编号｜材料｜份数｜形式｜权威源（唯一）｜打印说明」解析，列一改就取不到件。

## 一、总表

| 编号 | 材料 | 份数 | 形式 | 权威源（唯一） | 打印说明 |
|---|---|---|---|---|---|

## 二、怎么填（照这个格式，一行一号）

```markdown
| 01 | 身份证（正反面） | 原件 1＋复印件 2–3 | 原件出示、复印件交 | `01_当事人信息/主体资格材料/01-身份证复印件（自备）.txt` | A4，正反面同页 |
| 02 | 企业信用信息公示报告 | 2–3 | 复印件 | `01_当事人信息/主体资格材料/02-企业信用信息公示报告.pdf` | 递件前 3 日内重导 |
```

规矩：

1. **权威源列只写反引号包住的相对路径**（从案卷根起算），不要写绝对路径、不要用 `…/` 省略；
2. 一个编号只挂一个权威文件；同一文件不要出现两次；
3. 指向目录也可以（取目录下全部文件），用于"整月打卡截图"这类成套材料；
4. 说明性表格一律放代码块，否则会被当成真件；
5. 登记完跑一次：`python3 scripts/build_submission_pack.py --case-dir . --list`，编号都应出现。
"""


def render_submission_index():
    """05_递交材料/01-按业务取件索引.md：A/B/C/D 四条业务线骨架。"""
    return """# 按业务取件索引

> **先选业务，再按编号取件。** 本页只回答"这条业务要哪几号"，不存证据副本。
> 编号以 `00-清单.md` 为唯一来源；打印用 `build_submission_pack.py --scenario A|B|C|D` 现取。
> **代号固定 A/B/C/D，第 4 列只写编号**（日期、部门名、金额里的数字会被误当编号）。

## 一、四条业务线

| 业务 | 去哪个部门 | 什么时候 | 要哪几号 | 目标 |
|---|---|---|---|---|
| **A 劳动监察** | 待填 | 书面催告期满未足额后 | 待填 | 责令限期支付 |
| **B 劳动仲裁** | 待填 | 时效内，越早越好 | 待填 | 裁决 |
| **C 社保稽核** | 待填 | 2 年内 | 待填 | 责令补缴 |
| **D 公积金** | 待填 | 随时 | 待填 | 单位补缴 |

> 「要哪几号」格子里**只写编号**，别写建议、日期或金额——脚本会把里面的数字全当编号。参考最小集写在这里，登记好编号再抄进表格：
> A 监察 01、02、04、05、06、07；B 仲裁 01–30 全套；C 社保 01、02、04、05、06、07、08；D 公积金 01、02、04、05、08。

## 二、填写与自检

1. 「要哪几号」只写编号，用「、」分隔；整套写 `01–30 全套`（脚本自动展开）；可加「交：」「备：」分组；
2. 填完跑：

```bash
python3 scripts/build_submission_pack.py --case-dir . --list
python3 scripts/build_submission_pack.py --case-dir . --scenario A --check-only
```

3. 报「清单里没有这个编号」＝编号还没登记进 `00-清单.md`；报「路径不存在」＝权威源写错或原件没归档。

## 三、各部门现场口径

- `A_劳动监察/要带什么.md`
- `B_劳动仲裁/要带什么.md`
- `C_社保稽核/要带什么.md`
- `D_公积金/要带什么.md`

（建卷只生成骨架，份数、窗口、话术按本案填。）
"""


if __name__ == "__main__":
    main()
