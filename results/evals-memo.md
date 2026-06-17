# Evals Memo

At the frontier, GPT and Claude are both broadly capable enough that either can often be a reasonable default. But they are not identical. One may be better at long-horizon agentic work, another at structured extraction, another at tool use, coding, latency, instruction following, or cost. So evals at the frontier are often about choosing between strong defaults and finding edge-case differences.

Below the frontier, evals become even more important because capability is less smooth. A model may look excellent in one area and brittle in another. It may be good at coding but bad at spreadsheet-like joins. It may reason well but fail to produce an artifact. It may be strong in benchmarks but unstable inside an agent scaffold.

After last week's AI discourse, I found myself more curious about open-source and open-weight models, especially with the recent releases of GLM-5.2 from Zhipu/Z.ai and MiniMax-M3. Both come from Chinese AI labs, and both are marketed as highly capable models. I wanted to see how they actually fared across finance workflows. Chinese models, in particular, can be impressive but uneven: strong in some capability areas, less predictable in others. So I decided to run a small eval on a set of problems that felt representative of the work I have seen come up repeatedly in finance operations.
