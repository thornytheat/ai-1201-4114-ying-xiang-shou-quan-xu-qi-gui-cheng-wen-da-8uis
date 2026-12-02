# 作品编号续期问答 · 场景演练结果

判定时钟 T0=1796100000（followup_ttl=900 秒）。场景数据与执行脚本见 `tests/work_number_fixture.py` 与 `scenarios/run_work_number_case.py`。

## 结论速览

| 阶段 | 系统状态 | 合同裁决 | 结论 |
| --- | --- | --- | --- |
| A 单一完整合同 | `license-cited` | `direct-answer` | 期限与署名均引自 CT-NEW-MASTER，直接答 |
| B 时限内追问 | `license-cited` | `direct-answer` | 原引文有效，沿用 CT-NEW-MASTER |
| C 超期追问 | `ask-rights-team` | `conversation-not-continued` | 超过 900s TTL，拒绝承接并引导重新查询 |
| D 引文失效追问 | `ask-rights-team` | `conversation-not-continued` | 原行版本/引文已换版，拒绝承接 |
| E 两份完整合同 | `ask-rights-team` | `contract-number-required` | 旧附约署名与新主合同冲突，必须补合同号 |
| F 补号-新主合同 | `license-cited` | `direct-answer` | 按 CT-NEW-MASTER 署名（林岚）作答并提示冲突 |
| F 补号-旧附约 | `license-cited` | `direct-answer` | 按 CT-ANNEX-OLD 署名（周启明）作答 |

---

## A 单一证据齐全合同 → 直接答

- state: `license-cited`；release: 1；at: 1796100000
- contract_resolution.status: `direct-answer`；contract_number_required: `False`
- reasons: `{"territory-excluded": 1}`
- notes: `single-licence-scope`
- attribution_conflict: `False`

**答复引文（同一份合同）：**

```
作品编号 WP-2026-007（asset-wp-007）续期期限：自书面批准之日起十二个月。
作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。
作品编号 WP-2026-007（asset-wp-007）续期地区：仅限中国境内纸质复制发行。
```

**条目：**

- `wn-new-duration` duration @ CT-NEW-MASTER rv1：作品编号 WP-2026-007（asset-wp-007）续期期限：自书面批准之日起十二个月。
- `wn-new-credit` credit @ CT-NEW-MASTER rv1：作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。
- `wn-new-territory` territory @ CT-NEW-MASTER rv1：作品编号 WP-2026-007（asset-wp-007）续期地区：仅限中国境内纸质复制发行。

---

## B 时限内追问且引文有效 → 沿用原合同

- state: `license-cited`；release: 1；at: 1796100600
- contract_resolution.status: `direct-answer`；contract_number_required: `False`
- reasons: `{"territory-excluded": 1}`
- notes: `single-licence-scope`
- attribution_conflict: `False`

**答复引文（同一份合同）：**

```
作品编号 WP-2026-007（asset-wp-007）续期期限：自书面批准之日起十二个月。
作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。
作品编号 WP-2026-007（asset-wp-007）续期地区：仅限中国境内纸质复制发行。
```

**条目：**

- `wn-new-duration` duration @ CT-NEW-MASTER rv1：作品编号 WP-2026-007（asset-wp-007）续期期限：自书面批准之日起十二个月。
- `wn-new-credit` credit @ CT-NEW-MASTER rv1：作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。
- `wn-new-territory` territory @ CT-NEW-MASTER rv1：作品编号 WP-2026-007（asset-wp-007）续期地区：仅限中国境内纸质复制发行。
- 追问引文与首轮逐字一致：`True`

---

## C 超过 followup_ttl(900s) → 拒绝承接

- state: `ask-rights-team`；release: 1；at: 1796101200
- contract_resolution.status: `conversation-not-continued`；contract_number_required: `False`
- reasons: `{}`
- notes: `no-eligible-candidates, expired-or-missing-context`
- handoff: **授权组会话岗** — 追问已超出时限或原引文失效，请按作品编号重新发起查询。

---

## D 原引文换版失效 → 拒绝承接

- state: `ask-rights-team`；release: 2；at: 1796100300
- contract_resolution.status: `conversation-not-continued`；contract_number_required: `False`
- reasons: `{}`
- notes: `no-eligible-candidates, expired-or-missing-context`
- handoff: **授权组会话岗** — 追问已超出时限或原引文失效，请按作品编号重新发起查询。
- 失效修订发布版本：2

---

## E 两份完整合同署名冲突 → 要求补合同号

- state: `ask-rights-team`；release: 2；at: 1796100000
- contract_resolution.status: `contract-number-required`；contract_number_required: `True`
- reasons: `{"ambiguous-agreement": 2, "territory-excluded": 1}`
- notes: `ask-for-agreement-reference`
- attribution_conflict: `True`
- handoff: **授权组合同管理岗** — 同一作品存在两份证据齐全但署名不一致的合同，请补填合同编号后再答复，系统不自行择新。

**候选合同与署名冲突：**

- CT-ANNEX-OLD complete=True 署名 rv2：作品编号 WP-2026-007（asset-wp-007）旧附约署名：每版须标注「© 2018 市档案馆 · 摄影师 周启明」。
- CT-NEW-MASTER complete=True 署名 rv1：作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。

---

## F 补填合同号后按指定合同作答（并保留署名冲突提示）

### new_master

- state: `license-cited`；status: `direct-answer`；resolved: `CT-NEW-MASTER`
- attribution_conflict: `True`

```
作品编号 WP-2026-007（asset-wp-007）续期期限：自书面批准之日起十二个月。
作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。
作品编号 WP-2026-007（asset-wp-007）续期地区：仅限中国境内纸质复制发行。
```
- `wn-new-duration` duration @ CT-NEW-MASTER：作品编号 WP-2026-007（asset-wp-007）续期期限：自书面批准之日起十二个月。
- `wn-new-credit` credit @ CT-NEW-MASTER：作品编号 WP-2026-007（asset-wp-007）署名要求：每版印件须标注「© 2024 市档案馆 · 摄影师 林岚」。
- `wn-new-territory` territory @ CT-NEW-MASTER：作品编号 WP-2026-007（asset-wp-007）续期地区：仅限中国境内纸质复制发行。
### old_annex

- state: `license-cited`；status: `direct-answer`；resolved: `CT-ANNEX-OLD`
- attribution_conflict: `True`

```
作品编号 WP-2026-007（asset-wp-007）旧附约期限：续期六个月，自书面批准之日起算。
作品编号 WP-2026-007（asset-wp-007）旧附约署名：每版须标注「© 2018 市档案馆 · 摄影师 周启明」。
```
- `wn-old-duration` duration @ CT-ANNEX-OLD：作品编号 WP-2026-007（asset-wp-007）旧附约期限：续期六个月，自书面批准之日起算。
- `wn-old-credit` credit @ CT-ANNEX-OLD：作品编号 WP-2026-007（asset-wp-007）旧附约署名：每版须标注「© 2018 市档案馆 · 摄影师 周启明」。

