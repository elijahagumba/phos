"""Seed and device for the deep baselines. Not a model size."""

from __future__ import annotations

import numpy
import torch

from phos.evaluation.deep_common import SEED

__all__ = ["prepare"]


def prepare() -> torch.device:
    """Seed numpy and torch, then return the device the fit will use.

    Returns:
        CUDA, then MPS, then CPU. The model width does not change with the device.
    """
    numpy.random.seed(SEED)
    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")
