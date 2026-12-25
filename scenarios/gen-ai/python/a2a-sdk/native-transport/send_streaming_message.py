# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

import sys
from pathlib import Path

# The shared programs, which sit beside the implementation directories rather
# than in any one of them. Found from this file rather than from `PYTHONPATH`,
# which a machine that already exports one would replace.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from a2a import plugins
from a2a.plugins.otel import OpenTelemetryPlugin

from opentelemetry.instrumentation.starlette import StarletteInstrumentor
from opentelemetry.metrics import NoOpMeterProvider

# The HTTP server whose span the plugin enriches. The instrumentation
# replaces `Starlette`, so it runs before the scenarios import it. Its HTTP
# metrics are not in the GenAI registry, and the HTTP scenarios measure them.
StarletteInstrumentor().instrument(meter_provider=NoOpMeterProvider())

from scenarios import send_streaming_message  # noqa: E402

# The SDK's OpenTelemetry plugin, registered for every client and server in
# the process. It reports through the global tracer provider, which
# `otel-conformance-python` installs.
plugins.set_global(plugins.sequential(OpenTelemetryPlugin()))

send_streaming_message.run()
