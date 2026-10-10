# Judge provider alternatives for GLM-5.3-Flash (2026-10-10)

Research via web search/fetch only; no API calls. Prices come from provider pages and third-party trackers, which disagree, so verify them on the dashboard before switching.

## DeepInfra 429s
- DeepInfra documents a default of **200 concurrent requests per model per account**. The limit is concurrency, not RPM. Source: https://docs.deepinfra.com/account/rate-limits
- The same page says a 429 can occasionally appear *below* the limit "when a model is very busy", and that auto-scaling follows shortly. It also says to retry with a delay, slow down, or request a higher limit under Dashboard -> Account.
- Our 60 connections are well under 200. Today's 429s and the very slow requests therefore look like **per-model capacity pressure on GLM-5.3-Flash**, not an account cap. This is an inference; DeepInfra does not state it.
- Our 50%-off price ($0.075 / $0.25) may be drawing extra demand. That is a guess.

## Comparison (GLM-5.3-Flash)
| Provider | Model id | $/M in / out | Rate limits (paid) | Reasoning / effort | OpenAI-compat | Notes |
|---|---|---|---|---|---|---|
| DeepInfra (current) | zai-org/GLM-5.3-Flash | 0.075 / 0.25 (list 0.15 / 0.50) | 200 concurrent per model; raise by request | raw-completions path in repo | yes | 429s and slow today |
| OpenRouter | z-ai/glm-5.3-flash | 0.075 / 0.25 shown (50% promo via ZAI); a `:batch` variant is 0.15 / 0.50 | account-level credits; per-model limits not documented | accepts `reasoning` and `reasoning_effort` | yes | Page says one hosting provider (ZAI), so no routing diversity. The promo reportedly ended 2026-09-09, so the price is unconfirmed. |
| Z.ai direct | glm-5.3-flash | 0.15 / 0.50, cached in 0.03 (https://docs.z.ai/guides/overview/pricing) | **not found** (concurrency doc URL 404'd) | model card: `reasoning_effort` low / high / max, default max | yes (OpenAI-style endpoint; not verified) | Pricing page shows no promo, so it is the most expensive at list price. |
| Novita | zai-org/glm-5.3-flash | 0.075 / 0.25 per Novita blog (https://blogs.novita.ai/glm-5-3-flash-on-novita-ai/); one tracker says 0.15 / 0.50 | not documented in what I fetched | not stated on the blog page | yes | Cheapest candidate on paper. |
| Together AI | zai-org/GLM-5.3-Flash | 0.15 / 0.50, cache read 0.03 (trackers) | No numeric tiers. It may throttle with 429/503 in high demand (https://docs.together.ai/docs/rate-limits) | listed with reasoning support | yes | 2x our current price. |
| Fireworks | (id not confirmed) | 0.15 / 0.50 (one tracker); a "fast" tier at 0.70 / 2.20 (Vercel page) | Spend tiers: $50, $500, $5k credit unlock higher TPM. Cap of 6,000 RPM with a payment method; 10 RPM without (https://docs.fireworks.ai/guides/quotas_usage/rate-limits) | not verified | yes | Clearest documented scaling path. |
| SiliconFlow | (id not confirmed) | not retrieved | not retrieved | not retrieved | yes (generally) | A model page exists at siliconflow.com/zh/models/glm-5-3-flash. |
| Vercel AI Gateway | glm-5.3-flash | routes to Fireworks, Together, etc. | gateway-level | passthrough | yes | https://vercel.com/ai-gateway/models/glm-5.3-flash |
| Groq, Cerebras, Parasail, Chutes, Baseten | n/a | n/a | n/a | n/a | n/a | **Found nothing** serving GLM-5.3-Flash. Not checked in depth, so treat as unknown rather than absent. |

Reasoning control, from the upstream model card (https://hub.docker.com/r/ai/glm-5.3-flash): `reasoning_effort` accepts low / high / max and **defaults to max**. Thinking cannot be disabled. Our judge sets `high` explicitly, and any switch must check that the new provider forwards this parameter. A silent fallback to max would inflate output tokens and cost.

## Recommendation
**Keep DeepInfra as primary, but cut concurrency (about 10-20) and use retry with backoff. Add a fallback provider rather than a full switch.**
- The fixed 200-per-model cap is generous, and DeepInfra's price is the same as or lower than the rest. If the slowdown is capacity on one model, 60 connections may be making it worse. Go lower and check whether the 429s clear.
- Fallback choice: **Novita** if its $0.075 / $0.25 price is confirmed on its pricing page, since it is the same price with a different capacity pool. Otherwise **Fireworks** (6,000 RPM documented, but 2x price) or **Together** (2x price, limits undocumented). A full run costs about $16 on Track A, so even 2x pricing adds only about $15 and is fine for a deadline.
- Before committing: send 3-5 tiny requests (about $0.001) to the fallback and confirm that `reasoning_effort=high` is honoured, and that reasoning comes back in `reasoning_content`. I did not verify this for any non-DeepInfra provider.
- Z.ai direct is not recommended: no documented concurrency, and list price is 2x.
- Unverified: any claim of reliability problems on any provider. I found no incident reports, only DeepInfra's own 429 note.

## Repo changes to switch
- The judge here goes through Inspect's `deepinfra-raw/glm53flash` provider (src/earh/inspect_provider.py), and the base URL is the constant `DEEPINFRA_BASE_URL` in src/earh/models.py. A chat-completions fallback needs only a new provider entry or base URL plus key env var (e.g. `https://api.novita.ai/openai/v1`, unverified), and the model id changed to the provider's own (`zai-org/glm-5.3-flash` on Novita).
- The raw-completions path (`glm.build_glm`) is DeepInfra-specific. It renders the prompt itself, so another provider needs `/completions` support, or the judge must use the chat endpoint with `reasoning_effort=high`. Also update `usd_per_mtok_*` and docs/judge-cost-estimate.md if the price differs.

## Sources
- https://docs.deepinfra.com/account/rate-limits
- https://openrouter.ai/z-ai/glm-5.3-flash (and the `:batch` variant)
- https://docs.z.ai/guides/overview/pricing
- https://blogs.novita.ai/glm-5-3-flash-on-novita-ai/
- https://docs.together.ai/docs/rate-limits
- https://docs.fireworks.ai/guides/quotas_usage/rate-limits
- https://hub.docker.com/r/ai/glm-5.3-flash
- https://cloudprice.net/models/glm-5-3-flash, https://computeprices.com/providers/openrouter/models/glm-5-3-flash
