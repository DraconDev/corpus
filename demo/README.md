# Demo corpus

This tiny corpus intentionally contains a configuration mismatch for a scan demonstration.

The README says the service listens on port `8080`, while `config.yaml` and `src/service.py` use `8081`. A live Savant scan should connect those files and cite each path in its report.
