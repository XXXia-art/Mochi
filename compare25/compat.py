"""Import the pristine upstream predict.py without installing unused training samplers."""

import importlib.util
import sys
import types

if importlib.util.find_spec("fairseq") is None:

    class NoTraining:
        def __getattr__(self, key):
            raise RuntimeError("fairseq training is unavailable in inference-only mode")

    mod = types.ModuleType("fairseq.data")
    mod.data_utils = NoTraining()
    sys.modules["fairseq.data"] = mod

import predict as predict
