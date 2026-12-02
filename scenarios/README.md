# 作品编号续期问答 · 场景演练

对应业务简报：档案专员凭作品编号检索期限与署名；新问不填合同号时，期限与署名必须引自**同一份已签合同**；只有一份证据齐全就直接答；地区/用途越权条款不得挤掉适用合同；追问在时限内且原引文有效则沿用原合同，超期或引文失效则拒绝承接；同一影像两份有效合同都有完整引文但旧附约署名与新主合同不同时，必须明确要求补合同号，不得照新约臆答。

## 一键演练（进程内完整序列 + 报告）

```sh
PYTHONPATH=src python3 scenarios/run_work_number_case.py
```

- 规则世界与各阶段构造：`tests/work_number_fixture.py`
- 可执行回归：`tests/test_work_number_contract.py`（`pytest -q` 全量 62 项）
- 产出：
  - `work_number_case_report.md`：人读演练报告（各阶段状态、裁决、引文、交接）
  - `work_number_case_result.json`：机器可读结果
  - `cli/`：可直接用仓库 CLI 重放的目录包与请求文件

## 用仓库 CLI 重放

```sh
export PYTHONPATH=src
DB=/tmp/wn-cli/catalog.json
rm -rf /tmp/wn-cli && mkdir -p /tmp/wn-cli

python3 -m image_licensing --db "$DB" seed --sample scenarios/cli/work_number_bundle.json
python3 -m image_licensing --db "$DB" request scenarios/cli/00_first_turn.json   # 首轮，存会话 cli-first
python3 -m image_licensing --db "$DB" request scenarios/cli/01_direct_no_contract.json
python3 -m image_licensing --db "$DB" request scenarios/cli/02_followup_inside_ttl.json  # +600s，沿用原合同
python3 -m image_licensing --db "$DB" publish scenarios/cli/state_b_amendment.json        # 旧附约补齐完整引文且署名不同
python3 -m image_licensing --db "$DB" request scenarios/cli/03_ambiguous_two_contracts.json  # → 补合同号
python3 -m image_licensing --db "$DB" request scenarios/cli/04_pin_new_master.json       # 补号 CT-NEW-MASTER
python3 -m image_licensing --db "$DB" request scenarios/cli/05_pin_old_annex.json           # 补号 CT-ANNEX-OLD
python3 -m image_licensing --db "$DB" request scenarios/cli/06_followup_expired.json       # +1200s，超 TTL 拒绝
```

## 裁决字段

答复新增 `contract_resolution`：

| `status` | 含义 | 顶层 `state` |
| --- | --- | --- |
| `direct-answer` | 仅有一份（或 `options.agreement` 指定的）合同集齐所需条款（默认 `duration`+`credit`），条目全部引自该合同 | `license-cited` |
| `contract-number-required` | 同一作品存在 ≥2 份证据齐全的合同；`conflicts` 给出各合同期限/署名引文与 `attribution_conflict` | `ask-rights-team`，原因码 `ambiguous-agreement`，附注 `ask-for-agreement-reference` |
| `contract-evidence-incomplete` | 没有任何一份合同同时集齐所需条款，禁止跨合同拼引文 | `ask-rights-team` |
| `agreement-not-found` | 指定的 `options.agreement` 没有可引条款 | `ask-rights-team` |
| `conversation-not-continued` | 追问超 `followup_ttl` 或原引文行版本/原文已失效 | `ask-rights-team`，附注 `expired-or-missing-context` |

所需条款族可由查询词推断（规则 `clause_family_terms`，内置中/英期限、署名等词），也可用 `options.required_clause_families` 显式指定；默认 `renewal_required_families = ["duration", "credit"]`。
