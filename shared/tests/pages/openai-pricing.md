# Pricing

For models and service tiers with **Long** rates, use **Short** for requests with up to 272,000 input tokens, including cached input.

### Standard pricing data

| Model | Short context input | Short context output | Short context cached input | Short context 30m write | Short context 12h write | Long context input | Long context output | Long context cached input | Long context 30m write | Long context 12h write |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-6.3-astra | $8.00 | $40.00 | $0.40 | $10.00 | $20.00 | $16.00 | $60.00 | $0.80 | $20.00 | $40.00 |
| gpt-6.2-sol | $2.00 | $10.00 | $0.10 | $2.50 | $5.00 | $4.00 | $15.00 | $0.20 | $5.00 | $10.00 |
| gpt-6-luna | $0.10 | $0.50 | $0.01 | $0.125 | $0.25 | $0.20 | $0.75 | $0.02 | $0.25 | $0.50 |
| gpt-5.6-terra | $2.00 | $12.00 | $0.20 | - | - | - | - | - | - | - |
| gpt-5.5 (<272K context length) | $5.00 | $30.00 | $0.50 | - | - | $10.00 | $45.00 | $1.00 | - | - |

| Model | Input | Output | Cached input |
| --- | --- | --- | --- |
| gpt-5.4-mini | $0.75 | $4.50 | $0.075 |
| gpt-5-vega | $0.75 | $4.50 | $0.075 |

### Fast pricing data

| Model | Short context input | Short context output |
| --- | --- | --- |
| gpt-6.2-sol | $4.00 | $20.00 |

| Model | Use case | Audio input | Text input | Text output | Estimated cost |
| --- | --- | --- | --- | --- | --- |
| gpt-live-transcribe | Live transcription | - | - | - | $0.017 / minute |
| gpt-transcribe | Transcription | - | - | - | $0.0045 / minute |

| Tool | Details | Pricing |
| --- | --- | --- |
| Web search | Web search (incl. images) | $10.00 / 1k calls + Search content tokens billed at model rates. |
| Web search | Web search preview (other models) | $25.00 / 1k calls + Search content tokens are free. |
