"""Benang Merah: find the common threads in what young people write, across languages."""

import os

# ONNX Runtime starts Microsoft's telemetry as soon as it is imported: version
# 1.32 on macOS writes a device id and queues an event with the device model
# for Microsoft's collector, then logs the sessions it creates. The runtime
# reads its switch only at import, so it is set here, before any part of the
# engine can import the runtime. A value someone has set already is kept (#87).
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

__version__ = "0.2.0"
