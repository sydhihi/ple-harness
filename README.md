# Sentinel-Verify — PLE Agent Harness

Entry for Google's **Agent Harness on Physical-Engineering's Last Exam**
(Kaggle, $400,000). A plan-work-verify harness hardened for the failure modes
that actually sink engineering agents:

- **Deliverable manifest as contract.** The planner must emit a machine-readable
  MANIFEST (path, format, must-contain items, numeric checks). The verifier
  grades against it item by item; the harness itself runs deterministic
  file checks (existence + parse) between worker and verifier.
- **Unit-checked computation.** `engkit.py` is injected into the task
  container: dimensional quantities (`Q`), independent-recomputation gates
  (`check_close`), and deliverable parse validation (`validate_file`).
- **Verbatim grounding.** Every input number must trace to a task file quoted
  by name; standards or clauses not in the provided documents may not be
  invented — assumptions must be stated.
- **Second-path recomputation.** The worker saves `recompute.py`; the harness
  runs it and feeds the output to the verifier, which recomputes headline
  numbers itself.

Base: Google's `plan-verify` sample harness (Apache-2.0), extended with the
manifest contract, the engkit verification layer, and deterministic checks.
Model: `google-cloud/claude-opus-5-5` for Stage 2 evaluation.
