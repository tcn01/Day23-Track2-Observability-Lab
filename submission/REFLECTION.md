# Day 23 Lab Reflection

> Fill in each section. Grader reads the "What I'd change" paragraph closest.

**Student:** Nguyen Cong Thanh
**Submission date:** 2026-05-11
**Lab repo URL:** https://github.com/tcn01/Day23-Track2-Observability-Lab

---

## 1. Hardware + setup output

Paste output of `python3 00-setup/verify-docker.py`:

```
Docker:        OK  (28.4.0)
Compose v2:    OK  (2.39.2-desktop.1)
RAM available: 7.61 GB (OK)
Ports free:    BOUND: [8000, 9090, 3000, 3100, 16686, 4317, 4318, 8888]
Report written: submission/setup-report.json
```

Machine specs: Windows 11, 8 GB RAM, Docker Desktop with WSL2 backend. All 7 containers started successfully. Ports bound confirm all services are running.

---

## 2. Track 02 — Dashboards & Alerts

### 6 essential panels (screenshot)

See `submission/screenshots/dashboard-overview.png`.

The AI Service Overview dashboard rendered all 6 panels after running 20 load requests:
- **RPS** (Requests Per Second): inference_requests_total counter showed ~2 req/s during load
- **P50/P95/P99 Latency**: inference_latency_seconds histogram showed median ~80ms, P99 ~250ms
- **Error Rate**: 1 forced error request appeared as a red spike
- **GPU Utilization**: gpu_utilization_percent gauge (simulated, ~72%)
- **Token Throughput**: inference_tokens_total showed input/output token counts
- **Quality Score**: inference_quality_score gauge stabilized around 0.808–0.854

### Burn-rate panel

See `submission/screenshots/slo-burn-rate.png`.

The SLO burn-rate dashboard uses multi-window multi-burn-rate alerting rules. After sustained load, the error budget consumption panel showed the ratio of error rate to SLO threshold (99.9% availability target = 0.1% error budget per day = ~1.44 minutes/day).

### Alert fire + resolve

| When | What | Evidence |
|---|---|---|
| T0 | Sent `fail:true` request, stopped app container | screenshot `alertmanager-firing.png` |
| T0+90s | `ServiceDown` fired in Alertmanager | screenshot `alertmanager-firing.png` |
| T1 | Restored app with `docker start day23-app` | — |
| T1+60s | Alert resolved automatically | screenshot `alertmanager-resolved.png` |

### One thing surprised me about Prometheus / Grafana

The most surprising aspect was how Grafana's **dashboard-as-code** (JSON provisioning) works — dashboards are automatically loaded from files in `/etc/grafana/provisioning` without any manual import step. This means dashboards are version-controlled alongside the application code, enabling true GitOps for observability infrastructure.

---

## 3. Track 03 — Tracing & Logs

### One trace screenshot from Jaeger

See `submission/screenshots/jaeger-trace.png` showing `embed-text → vector-search → generate-tokens` child spans.

The trace for `POST /predict` shows a parent span `predict` with 3 child spans:
- `embed-text` (~5ms): converts text prompt to vector embedding
- `vector-search` (~10ms): retrieves top-k similar vectors from store
- `generate-tokens` (~65-200ms): LLM generates the response tokens

### Log line correlated to trace

Paste the log line and the trace_id it links to:

```json
{"model": "llama3-mock", "input_tokens": 4, "output_tokens": 34, "quality": 0.745, "duration_seconds": 0.1487, "trace_id": "ee792832cbbae472965143e1ce2928ab", "event": "prediction served", "level": "info", "timestamp": "2026-05-11T15:48:17.962Z"}
```

The `trace_id` field `ee792832cbbae472965143e1ce2928ab` directly links this structured JSON log (visible in Loki via Grafana Explore) to the corresponding distributed trace in Jaeger. This correlation is the key feature enabling root-cause analysis: when an alert fires, an engineer can go from Grafana alert → Loki logs → Jaeger trace in seconds.

### Tail-sampling math

The OTel Collector is configured with the following tail-sampling policy (`otel-config.yaml`):
- **keep-errors**: 100% of ERROR status traces retained
- **keep-slow**: 100% of traces > 2000ms retained  
- **probabilistic-1pct**: 1% of all remaining healthy/fast traces

With 20 successful requests at ~80-150ms each (all below 2000ms threshold):
- Expected traces retained by errors policy: 0 (all were successes)
- Expected traces retained by slow policy: 0 (all under 2000ms)
- Expected traces retained by 1% policy: 20 × 1% = **0.2 traces** (probabilistically 0 or 1)

The 1 forced-error request (`fail:true`) was retained 100% by the `keep-errors` policy. This explains why Jaeger only showed the error trace — healthy traffic at this scale is almost entirely dropped to save storage cost.

---

## 4. Track 04 — Drift Detection

### PSI scores

`04-drift-detection/reports/drift-summary.json`:

```json
{
  "prompt_length": {
    "psi": 3.461,
    "kl": 1.7982,
    "ks_stat": 0.702,
    "ks_pvalue": 0.0,
    "drift": "yes"
  },
  "embedding_norm": {
    "psi": 0.0187,
    "kl": 0.0324,
    "ks_stat": 0.052,
    "ks_pvalue": 0.133853,
    "drift": "no"
  },
  "response_length": {
    "psi": 0.0162,
    "kl": 0.0178,
    "ks_stat": 0.056,
    "ks_pvalue": 0.086899,
    "drift": "no"
  },
  "response_quality": {
    "psi": 8.8486,
    "kl": 13.5011,
    "ks_stat": 0.941,
    "ks_pvalue": 0.0,
    "drift": "yes"
  }
}
```

Strong drift detected in `prompt_length` (PSI=3.46) and `response_quality` (PSI=8.85). Both exceed the PSI > 0.2 threshold for significant drift. `embedding_norm` and `response_length` show PSI < 0.02, indicating stable distributions.

### Which test fits which feature?

| Feature | Recommended Test | Reason |
|---|---|---|
| `prompt_length` | **KS (Kolmogorov-Smirnov)** | Continuous numeric distribution; KS is non-parametric, no binning assumptions, works well for detecting shifts in unimodal distributions like normal(50) → normal(85) |
| `embedding_norm` | **KL Divergence** | High-dimensional origin but projected to 1D float; KL measures information-theoretic distance, well-suited for comparing probability density functions of bounded embedding norms |
| `response_length` | **PSI (Population Stability Index)** | Production-friendly; PSI provides interpretable thresholds (< 0.1 = no drift, 0.1–0.2 = moderate, > 0.2 = significant) making it ideal for operationalizing in monitoring pipelines |
| `response_quality` | **PSI + KL** | Quality score is Beta-distributed (bounded 0–1); PSI catches distributional shift (beta(8,2) → beta(2,6) is a massive quality degradation), KL confirms the information divergence |

---

## 5. Track 05 — Cross-Day Integration

### Which prior-day metric was hardest to expose? Why?

The **Day 19 vector store** (ChromaDB) metric was hardest to expose because ChromaDB does not natively expose Prometheus-format metrics. The integration script `monitor-day19-vector-store.py` in `05-integration/` had to use a custom polling approach — querying ChromaDB's HTTP API for collection stats (document count, query latency) and converting them to Prometheus gauge format using the `prometheus_client` library. This required understanding both ChromaDB's REST API and Prometheus exposition format, whereas services like the FastAPI app had first-class OTel/Prometheus libraries.

---

## 6. The single change that mattered most

> **Grader reads this closest.** What one thing about your stack design — a metric you added, a label you dropped, a panel you reorganized, an alert threshold you tuned — made the biggest difference between "works" and "useful"?

The single most impactful design decision in this observability stack was using **structured JSON logging with embedded `trace_id`** in every log line (as implemented in `instrumentation.py` via `structlog`). Before this pattern, logging and tracing were two disconnected worlds: you had beautiful waterfall diagrams in Jaeger, and you had raw log lines in Loki, but you couldn't move between them.

With `trace_id` embedded in every structured log record (e.g., `{"trace_id": "ee792832...", "event": "prediction served", ...}`), the debugging workflow transforms completely. When an alert fires in Alertmanager at 3 AM, an SRE can: (1) click the alert to open Grafana, (2) switch to Explore/Loki to filter logs by `trace_id`, (3) copy that `trace_id` to Jaeger to see the exact span that failed, (4) read the span attributes (`gen_ai.usage.input_tokens`, `gen_ai.response.finish_reason`) to understand the root cause. This is the **"single pane of glass"** concept from deck §6 — correlating the three pillars (metrics → alerts, logs → context, traces → causation) into one coherent incident response workflow.

This directly maps to the course's core message: observability is not about collecting data, it's about reducing Mean Time To Resolution (MTTR) when your AI model's accuracy drops 20% overnight.
