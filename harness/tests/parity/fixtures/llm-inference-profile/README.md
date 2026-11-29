# LLM inference profile fixture

Synthetic Ollama-style service evidence for the Python-only inference profile.
It covers an explicit loopback bind, model storage outside the common web root,
systemd hardening directives, Nginx reverse-proxy authentication, UFW model API
port exposure, and log rotation.

GPU and driver runtime state are deliberately not probed. The report must retain
an INSUFFICIENT_EVIDENCE item for that boundary. No live service or firewall is
contacted.

Run from the harness root:

```sh
python3 tests/parity/run_parity.py --capture-python-goldens llm-inference-profile
python3 tests/parity/run_parity.py --compare-python-goldens llm-inference-profile
``

This fixture is synthetic and does not describe any live host.
