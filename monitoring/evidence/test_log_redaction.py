import importlib.util
import io
from contextlib import redirect_stderr
from pathlib import Path
from flask import Flask

synthetic_id = "SYNTHETIC-PATIENT-987654"

services = [
    ("patient-service", "patient-service"),
    ("appointment-service", "appointment-service"),
    ("notification-service", "notification-service"),
]

for service, folder in services:
    captured = io.StringIO()

    with redirect_stderr(captured):
        path = Path(folder) / "observability.py"
        spec = importlib.util.spec_from_file_location(
            f"observability_{service}", path
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        app = Flask(service)
        module.configure_observability(app, service)

        @app.get("/__error_test__/<identifier>")
        def trigger_error(identifier):
            raise RuntimeError(f"Test failure for {identifier}")

        response = app.test_client().get(
            f"/__error_test__/{synthetic_id}"
        )

    logs = captured.getvalue()

    assert response.status_code == 500, f"{service}: expected HTTP 500"
    assert synthetic_id not in logs, f"{service}: synthetic ID leaked!"
    assert "Unhandled application exception" in logs
    assert "RuntimeError" in logs

    print(f"PASS: {service} - identifier hidden, exception type retained")

print("\nAll three services passed the redaction test.")
