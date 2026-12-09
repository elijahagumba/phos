"""The mathematics of each challenge family: one module per family.

Adding a family means adding a module here and registering it, and the module must satisfy the
three-part contract in :mod:`phos.evaluation.challenge`: a stated specification, a deterministic
generator, and a ground truth whose basis is recorded.

The list at the end of this docstring is generated from the package's own registry by
``scripts/agc002.py families``; it is not maintained by hand, because a hand-maintained index is an
index that drifts from the code it describes.
"""

from __future__ import annotations

from phos.evaluation.families.correlation_break import (
    CORRELATION_BREAK_NAME,
    CorrelationBreakFamily,
    equicorrelation_kl,
    equicorrelation_matrix,
    pooled_samples_needed,
    samples_needed,
)
from phos.evaluation.families.gradual_correlation import (
    GRADUAL_CORRELATION_NAME,
    GradualCorrelationFamily,
)

__all__ = [
    "CORRELATION_BREAK_NAME",
    "GRADUAL_CORRELATION_NAME",
    "CorrelationBreakFamily",
    "GradualCorrelationFamily",
    "equicorrelation_kl",
    "equicorrelation_matrix",
    "pooled_samples_needed",
    "samples_needed",
]
