# Limits

| Limit type | What it governs | Error on exceeding | Where to check |
| - | - | - | - |
| [Credit limits](#credit-limits) | How much you can spend (account balance, per-key credit caps, and the in-flight spending budget) | `402` | `GET /api/v1/credits` (account balance); `GET /api/v1/key` → `limit_remaining` (per-key cap); `error.metadata.limit_source` on the error response |
| [Budget limits](#budget-limits) | Spend caps an org admin configured: guardrail budgets, workspace budgets, and the key's own limit once it is spent | `403` | `GET /api/v1/key` → `budgets` and `effective_budget`; `error.metadata` on the error response |
| [Rate limits](#rate-limits) | How many requests or tokens you can send (org-configured [capacity limits](https://openrouter.ai/docs/guides/features/guardrails/capacity-limits.md), free-model request caps, key-management caps, per-IP burst limits, new-account limits, and DDoS protection) | `429` | `X-Ratelimit-*-Tokens` / `X-Ratelimit-*-Requests` headers when a capacity limit applies; `X-RateLimit-*` headers on free-model, key-management, per-IP, and new-account limit errors |

## Rate limits

| Credits purchased (all time) | Requests per minute | Requests per day |
| - | - | - |
| Less than 10 | 20 | 50 |
| At least 10 | 20 | 1000 |
