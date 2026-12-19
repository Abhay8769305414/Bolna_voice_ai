# Runbook: `agent-v24-disposition-schema-regression`

- **Error Code:** `V24_JSON_MODE_REGRESSION`
- **Sample Ticket:** `TKT-1005` (linked call: `call_0005`, also `TKT-1009`)
- **Severity:** `P0`
- **Failing Component:** Agent Configuration (`agent_v2.4` Tool Serializer)

## Symptoms
- Sudden spike in `failed` calls (`outcome = 'tool_error'`) across multiple enterprise clients and use cases (collections, support, sales), initially appearing to be a platform-wide outage.
- Agent Turn 3 invokes `update_crm_disposition` without the required `disposition_code` key, returning `SCHEMA_ERROR: required field 'disposition_code' omitted by agent_v2.4 tool serializer`.
- Other agent versions (`agent_v2.2`, `agent_v2.3`, `agent_v2.5`) continue operating at normal baseline health.

## Exact Diagnostic SQL Query
```sql
SELECT agent_version,
       COUNT(*) AS total_calls,
       SUM(CASE WHEN status IN ('failed', 'dropped') THEN 1 ELSE 0 END) AS failed_or_dropped,
       SUM(CASE WHEN error_code = 'V24_JSON_MODE_REGRESSION' THEN 1 ELSE 0 END) AS v24_schema_errors,
       ROUND(100.0 * SUM(CASE WHEN status IN ('failed', 'dropped') THEN 1 ELSE 0 END) / COUNT(*), 1) AS failure_pct
FROM calls
GROUP BY agent_version
ORDER BY failure_pct DESC;
```

## Root Cause
`agent_v2.4` shipped a shortened system prompt and updated tool serializer config that dropped the required `disposition_code` enum parameter from `update_crm_disposition` calls, causing 46 out of 55 `agent_v2.4` calls (`83.6%`) to fail tool execution.

## Verified Fix & Prevention
1. **Immediate Mitigation:** Roll back affected agents from `agent_v2.4` to `agent_v2.3` or `agent_v2.5` (or patch the `agent_v2.4` prompt/tool schema to require `disposition_code`, verified in Sandbox).
2. **Contract Enforcement:** Enforce strict JSON Schema / Pydantic validation on all tool definitions at agent build/deploy time.
3. **Canary Rollout:** Gate new agent versions behind a 5% canary with automated `GROUP BY agent_version` failure-rate alerts.
