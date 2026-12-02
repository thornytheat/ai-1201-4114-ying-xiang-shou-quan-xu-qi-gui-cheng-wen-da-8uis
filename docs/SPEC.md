# 影像授权续期规程问答接口与数据

按正式合同段落和章节标题召回，过期、重叠冲突或多份合同不明确时交给授权组。

## 请求与回复

`POST /api/rights/answer` 传入 `query`、整数 Unix 秒 `at`、可选 `request_id`、`limit`、`revision`、`previous` 和 `options`。`collection` 选择查询区，示例用 `photographs`。`options.license_renewal_need` 可加边界条件。`affiliated_archive_filter` 只能选择发布配置登记的来源。完整可运行请求在 `sample_data/request.json`。

输出结果包含判定时刻、发布版、当前生效版、状态、候选脱落原因与结果凭据。每个 `license_section` 都指向明确的行版本。业务测量字段可随记录携带 `duration_months`、`allowed_copies`、`contract_use_pct`、`renewal_review_days`。额外计算值 `monthly_copy_allowance` 的单位是 `copies/month`，并注明规则版本和参与计算的观察批次。

作品编号问答按 `asset_reference` 限定同一影像后，`renewal_cites.package_resolution` 把通过召回、资格、证据闸门的条款按「作品 × 合同（`agreement`）」组成证据包：期限（`duration`）与署名（`credit`，可用 `options.required_clause_families` 或规则 `clause_family_terms` 调整所需族，默认二者）必须来自同一份已签合同。仅一份证据包齐全时 `contract_resolution.status=direct-answer` 且 `state=license-cited`；同一作品有两份及以上完整合同（即使署名冲突）时 fail-closed 为 `contract-number-required`（`state=ask-rights-team`，原因 `ambiguous-agreement`，附注 `ask-for-agreement-reference`，`conflicts` 列出各合同引文），请求带 `options.agreement` 可补号并只答该合同；无完整包为 `contract-evidence-incomplete`。追问在 `followup_ttl` 内且每条原引文行版本与原文仍核验通过时，自动锁定原回执的 `agreement` 沿用原合同；超期或引文失效返回 `conversation-not-continued` 并交回授权组。端到端演练见 `scenarios/`。

搜索尽量使用发布版与请求时刻确定的输入。相同请求标识携带不同内容或跨当前版本重放时返回 409。分页游标随目录版本失效。问答引用以 Unicode 字符位置切取原文。

## 发布与查询状态

持久化采用加锁、写入临时文件并同步后原子替换的 JSON。`base` 控制预期版本，`operation_id` 使写入可重试。`upsert` 写入完整行，`remove` 从目录中撤下，`ban` 是不可由回滚恢复的撤销。`settings` 是合并进版本配置的完整顶层字段集合。普通有效窗口统一使用左闭右开区间。`POST /api/rollbacks` 需要 `base`、`to` 与 `operation_id`，回滚生成新版本。

`GET /healthz` 返回就绪状态和版本。`GET /routes` 返回已启用接口。读取请求须用 `application/json`，变更通过环境变量配置的操作员凭据授权。成功为 200，校验错误包含 `error` 与 `message`，过期游标和状态冲突为 409。
