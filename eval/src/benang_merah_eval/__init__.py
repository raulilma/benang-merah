"""Evaluation of Benang Merah on the NusaX parallel corpus, on CPU."""

import os

# Off before anything imports ONNX Runtime, as in the engine package (#87).
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
