"""Anomaly Transformer at the defaults in Xu et al., ICLR 2022.

Window 100, non-overlapping. 3 layers, d_model 512, 8 heads, lambda 3. Adam at
learning rate 0.0001, batch 32, early stop within 10 epochs. The score is
equation 6. The paper's anomaly-ratio threshold and its point-adjust rule are
not used. A window's score is the score of its last row, placed on that row.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy
import torch
from numpy.typing import NDArray
from torch import nn

from phos.evaluation.deep_common import (
    SEED,
    apply_scale,
    fit_scale,
    live_columns,
    nonoverlapping_batches,
    place_ends,
    select,
    take_windows,
)
from phos.evaluation.deep_runtime import prepare
from phos.evaluation.deep_score import CannotTrainError, FitNote

__all__ = ["scores"]

_WINDOW = 100
_D_MODEL = 512
_HEADS = 8
_LAYERS = 3
_LAMBDA = 3.0
_EPOCHS = 10
_BATCH = 32
_LR = 0.0001
_Float = NDArray[numpy.float64]


def _kl(left: torch.Tensor, right: torch.Tensor) -> torch.Tensor:
    """KL along the last dimension. Rows are discrete distributions."""
    safe_left = left.clamp_min(1e-8)
    safe_right = right.clamp_min(1e-8)
    return (safe_left * (safe_left.log() - safe_right.log())).sum(dim=-1)


def _discrepancy(series: Sequence[torch.Tensor], prior: Sequence[torch.Tensor]) -> torch.Tensor:
    """Equation 3, averaged over heads and then over layers. Shape ``(batch, window)``."""
    layers = []
    for one_series, one_prior in zip(series, prior, strict=True):
        gap = _kl(one_prior, one_series) + _kl(one_series, one_prior)
        layers.append(gap.mean(dim=1))
    return torch.stack(layers, dim=0).mean(dim=0)


class _Attention(nn.Module):
    """Equation 2, in the multi-head form the paper states."""

    def __init__(self) -> None:
        super().__init__()
        self.head_dim = _D_MODEL // _HEADS
        self.query = nn.Linear(_D_MODEL, _D_MODEL)
        self.key = nn.Linear(_D_MODEL, _D_MODEL)
        self.value = nn.Linear(_D_MODEL, _D_MODEL)
        self.sigma = nn.Linear(_D_MODEL, _HEADS)

    def forward(self, hidden: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Return the reconstruction, the series association and the prior association."""
        batch, length, _width = hidden.shape
        query = self.query(hidden).view(batch, length, _HEADS, self.head_dim)
        key = self.key(hidden).view(batch, length, _HEADS, self.head_dim)
        value = self.value(hidden).view(batch, length, _HEADS, self.head_dim)
        logits = torch.einsum("blhd,bshd->bhls", query, key) / math.sqrt(self.head_dim)
        series = torch.softmax(logits, dim=-1)
        scale = torch.nn.functional.softplus(self.sigma(hidden)).permute(0, 2, 1) + 1e-4
        distance = torch.arange(length, device=hidden.device)
        gap = (distance[:, None] - distance[None, :]).abs().to(dtype=hidden.dtype)
        coeff = 1.0 / (math.sqrt(2.0 * math.pi) * scale)
        prior = coeff.unsqueeze(-1) * torch.exp(
            -gap.square() / (2.0 * scale.square().unsqueeze(-1))
        )
        prior = prior / prior.sum(dim=-1, keepdim=True).clamp_min(1e-8)
        mixed = torch.einsum("bhls,bshd->blhd", series, value).reshape(batch, length, _D_MODEL)
        return mixed, series, prior


class _Block(nn.Module):
    """Equation 1: anomaly attention, then a feed-forward layer, both with a residual."""

    def __init__(self) -> None:
        super().__init__()
        self.attention = _Attention()
        self.feed = nn.Sequential(
            nn.Linear(_D_MODEL, _D_MODEL),
            nn.ReLU(),
            nn.Linear(_D_MODEL, _D_MODEL),
        )
        self.norm_attention = nn.LayerNorm(_D_MODEL)
        self.norm_feed = nn.LayerNorm(_D_MODEL)

    def forward(self, hidden: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Return the block output and its two associations."""
        attended, series, prior = self.attention(hidden)
        hidden = self.norm_attention(attended + hidden)
        hidden = self.norm_feed(self.feed(hidden) + hidden)
        return hidden, series, prior


class _Model(nn.Module):
    """Three anomaly-attention layers and a projection back to the sensors."""

    def __init__(self, n_features: int) -> None:
        super().__init__()
        self.embed = nn.Linear(n_features, _D_MODEL)
        self.blocks = nn.ModuleList([_Block() for _ in range(_LAYERS)])
        self.project = nn.Linear(_D_MODEL, n_features)

    def forward(
        self, window: torch.Tensor
    ) -> tuple[torch.Tensor, list[torch.Tensor], list[torch.Tensor]]:
        """Reconstruct the window and keep each layer's associations."""
        hidden = self.embed(window)
        series: list[torch.Tensor] = []
        prior: list[torch.Tensor] = []
        for block in self.blocks:
            hidden, one_series, one_prior = block(hidden)
            series.append(one_series)
            prior.append(one_prior)
        return self.project(hidden), series, prior


def _minimax(model: _Model, batch: torch.Tensor, opt: torch.optim.Optimizer) -> torch.Tensor:
    """The two phases of equation 5. Both terms are batch means, so lambda stays 3."""
    opt.zero_grad(set_to_none=True)
    recon, series, prior = model(batch)
    loss_min = (
        torch.mean((recon - batch) ** 2)
        + _LAMBDA * _discrepancy([item.detach() for item in series], prior).mean()
    )
    loss_min.backward()
    opt.step()
    opt.zero_grad(set_to_none=True)
    recon, series, prior = model(batch)
    loss_max = (
        torch.mean((recon - batch) ** 2)
        - _LAMBDA * _discrepancy(series, [item.detach() for item in prior]).mean()
    )
    loss_max.backward()
    opt.step()
    return loss_max.detach()


def _criterion(model: _Model, batch: torch.Tensor) -> torch.Tensor:
    """Equation 6. One score per timestamp inside the window."""
    recon, series, prior = model(batch)
    weights = torch.softmax(-_discrepancy(series, prior), dim=-1)
    point = torch.sum((recon - batch) ** 2, dim=-1)
    return weights * point


def _val_loss(model: _Model, files: Sequence[_Float], device: torch.device) -> float:
    total = 0.0
    seen = 0
    model.eval()
    with torch.no_grad():
        for matrix in files:
            count = matrix.shape[0] // _WINDOW
            for start in range(0, count, _BATCH):
                starts = (numpy.arange(start, min(count, start + _BATCH)) * _WINDOW).astype(
                    numpy.int64
                )
                if starts.size == 0:
                    continue
                batch = torch.from_numpy(
                    numpy.ascontiguousarray(
                        take_windows(matrix, starts, _WINDOW), dtype=numpy.float32
                    )
                ).to(device)
                recon, _series, _prior = model(batch)
                total += float(torch.mean((recon - batch) ** 2).detach().cpu())
                seen += 1
    return total / max(seen, 1)


def _fit(
    fit_rows: Sequence[_Float], val_rows: Sequence[_Float], device: torch.device
) -> tuple[_Model, int]:
    model = _Model(fit_rows[0].shape[1]).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=_LR)
    rng = numpy.random.default_rng(SEED)
    previous: float | None = None
    kept = 0
    state: dict[str, torch.Tensor] = {}
    for epoch in range(1, _EPOCHS + 1):
        model.train()
        total = 0.0
        seen = 0
        for matrix in fit_rows:
            for starts in nonoverlapping_batches(matrix.shape[0], _WINDOW, _BATCH, rng):
                batch = torch.from_numpy(
                    numpy.ascontiguousarray(
                        take_windows(matrix, starts, _WINDOW), dtype=numpy.float32
                    )
                ).to(device)
                total += float(_minimax(model, batch, opt).cpu())
                seen += 1
        val = _val_loss(model, val_rows, device)
        message = (
            f"anomaly-transformer epoch {epoch}/{_EPOCHS} "
            f"loss {total / max(seen, 1):.5f} val {val:.5f}"
        )
        print(message, flush=True)
        if previous is not None and val > previous:
            break
        previous = val
        kept = epoch
        state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
    if not state:
        raise CannotTrainError("Anomaly Transformer kept no epoch within the 10-epoch budget.")
    model.load_state_dict(state)
    return model, kept


def _score_matrix(model: _Model, matrix: _Float, device: torch.device) -> _Float:
    count = matrix.shape[0] // _WINDOW
    if count < 1:
        return numpy.zeros(matrix.shape[0], dtype=numpy.float64)
    ends: list[numpy.ndarray] = []
    model.eval()
    with torch.no_grad():
        for start in range(0, count, _BATCH):
            starts = (numpy.arange(start, min(count, start + _BATCH)) * _WINDOW).astype(numpy.int64)
            batch = torch.from_numpy(
                numpy.ascontiguousarray(take_windows(matrix, starts, _WINDOW), dtype=numpy.float32)
            ).to(device)
            ends.append(_criterion(model, batch)[:, -1].detach().cpu().numpy())
    values = numpy.concatenate(ends).astype(numpy.float64)
    return place_ends(matrix.shape[0], _WINDOW, values, step=_WINDOW)


def scores(train: Sequence[_Float], score_on: Sequence[_Float]) -> tuple[list[_Float], FitNote]:
    """Fit the Anomaly Transformer and score every series.

    Raises:
        CannotTrainError: When the published model cannot be trained or a score is not finite.
    """
    try:
        device = prepare()
        columns = live_columns(train)
        raw = [select(matrix, columns) for matrix in train]
        scale = fit_scale(raw)
        scaled = [apply_scale(matrix, scale) for matrix in raw]
        fit_rows = []
        val_rows = []
        for matrix in scaled:
            cut = int(matrix.shape[0] * 0.8)
            fit_rows.append(matrix[:cut])
            val_rows.append(matrix[cut:])
        print(f"anomaly-transformer device {device} columns {columns.size}", flush=True)
        model, kept = _fit(fit_rows, val_rows, device)
        scored = [
            _score_matrix(model, apply_scale(select(matrix, columns), scale), device)
            for matrix in score_on
        ]
    except CannotTrainError:
        raise
    except RuntimeError as exc:
        raise CannotTrainError(
            "Anomaly Transformer could not be trained at window 100, d_model 512, "
            f"8 heads and 3 layers: {exc}"
        ) from exc
    for row in scored:
        if not numpy.all(numpy.isfinite(row)):
            raise CannotTrainError(
                "Anomaly Transformer produced a non-finite score at the published size."
            )
    note = FitNote(
        name="anomaly-transformer",
        epochs=kept,
        detail=(
            "Window 100, non-overlapping, 3 layers, d_model 512, 8 heads, lambda 3, "
            f"Adam learning rate 0.0001, batch 32. Early stop kept epoch {kept} within 10. "
            "The window score is the last timestamp's equation-6 score, placed on that row. "
            "No point-adjust and no anomaly-ratio threshold."
        ),
    )
    return scored, note
