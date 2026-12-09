# 新案开卷演练（通用说明）

> 目的：证明这套 Skill **换个人、换个案子也能直接用**，且不会把上一个案子的信息带进来。
> 全部使用假数据：张三／示例科技有限公司；真实案件指纹零命中。本文件为演练方法记录，不绑定任何执行日期。

## 一、演练步骤（可照抄复跑）

```bash
SK=/path/to/labor-rights-enforcement
mkdir -p /tmp/drill/case && cd /tmp/drill/case

# 1. 建卷（单案扁平 + 律师包）
python3 "$SK/scripts/init_case.py" --name 张三 --company 示例科技有限公司 \
  --dispute wage --out . --flat --lawyer-pack

# 2. 造一个"旧库"，生成映射草稿
python3 "$SK/scripts/import_legacy.py" --src ../old --init-mapping 08_辅助工具/mapping.json
#    （人工把 dirs/files 的空值补上）

# 3. 导入（不覆盖、不动旧库、重写路径）
python3 "$SK/scripts/import_legacy.py" --src ../old --dest . \
  --mapping 08_辅助工具/mapping.json --apply --short-refs

# 4. 加文件卡 + 对照表
python3 "$SK/scripts/add_file_cards.py" --case-dir . --apply --index \
  --absorb-map 08_辅助工具/absorb.json

# 5. 体检
python3 "$SK/scripts/check_case.py" --case-dir .
```

## 二、预期结果

| 步骤 | 预期 |
|---|---|
| 建卷 | 00–08 目录骨架、分类子目录、各夹 README、律师包 00–03、`05_递交材料/00-清单.md`、`00-业务线核对表.md` 与四张 `00-现场办理卡.md` 全部生成 |
| 映射草稿 | 各旧目录自动给出目标建议，无法识别的留空待人工填 |
| 导入 | 复制不覆盖、不动旧库；文本内引用路径同步重写 |
| 文件卡 | 每份过程文本加一卡；对照表生成 |
| 体检 | 13 项：失败 0；警告三处属正常起步——deadlines 未填、律师包待填、取件表还没登记编号 |
| 隔离 | 新案内真实案件指纹 **0**；Skill 内 **0** |

## 三、演练曾抓到的三个真 bug（已修，留作回归提醒）

1. **`case.json` 缺 `claims_total`**：任何新建案卷一跑体检就报"缺字段"。已补默认值 `0`。
2. **文书引用检查误判示例**：`04_文书草稿/README.md` 的代码块里写着"证据8"，被当成真实引用。已改为**先剔除代码块再查**。
3. **`check_timeline` 写死演练日期**（最严重）：脚本里硬编码了演练用例的三个具体日期——这是把个案数据抄进了 Skill。已改为从 `case.json` 的 `deadlines` 读取，Skill 内不出现任何案件日期。

## 四、结论

- 建卷 → 导入旧库 → 加卡 → 体检，全链路可在一个空目录里跑通；
- 换姓名、换公司、换旧库目录，不需要改任何脚本；
- 时效节点、金额、请求项都属于**案卷数据**，脚本只读不写；
- 复跑时若看到"case.json 未定义 deadlines""律师包待填""取件表还没有登记任何编号"，都不是错误：新卷本来就没有期限、没有律师信息、没有证据编号。
- 但出现任何 ❌（金额对不上、取件表路径不存在、05 里有证据副本）就是真问题，必须当场修。
