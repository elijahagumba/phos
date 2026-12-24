"""GDN at the SWaT row of Deng and Hooi, AAAI 2021.

Window 5, embedding 64, top-k 15, hidden width 64. Adam, learning rate 0.001,
betas 0.9 and 0.99, at most 50 epochs, early stopping patience 10. No
candidate-relation prior. The score is equation 13, the max robust-normalised
sensor error. The paper names a moving average and does not give its length,
so none is applied. The alert threshold is not the paper's validation maximum.
"""

from __future__ import annotations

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
    select,
    take_windows,
    window_batches,
)
from phos.evaluation.deep_runtime import prepare
from phos.evaluation.deep_score import CannotTrainError, FitNote

__all__ = ["scores"]

_WINDOW = 5
_EMBED = 64
_TOPK = 15
_HIDDEN = 64
_EPOCHS = 50
_PATIENCE = 10
_BATCH = 512
_Float = NDArray[numpy.float64]


class _GDN(nn.Module):
    """Sensor embeddings, a learned top-k graph, and one hidden forecasting layer."""

    def __init__(self, n_nodes: int) -> None:
        super().__init__()
        if n_nodes <= _TOPK:
            raise CannotTrainError(
                f"GDN's published top-k of {_TOPK} needs more than {_TOPK} live sensors, "
                f"and this fit has {n_nodes}."
            )
        self.embed = nn.Parameter(torch.empty(n_nodes, _EMBED))
        self.weight = nn.Linear(_WINDOW, _EMBED, bias=False)
        self.attention = nn.Parameter(torch.empty(4 * _EMBED))
        self.head = nn.Sequential(
            nn.Linear(n_nodes * _EMBED, _HIDDEN),
            nn.ReLU(),
            nn.Linear(_HIDDEN, n_nodes),
        )
        nn.init.xavier_uniform_(self.embed)
        nn.init.xavier_uniform_(self.attention.unsqueeze(0))

    def forward(self, history: torch.Tensor) -> torch.Tensor:
        """Forecast the next row from a window of shape ``(batch, window, sensors)``."""
        sensors = history.transpose(1, 2)
        transformed = self.weight(sensors)
        batch, n_nodes, _width = transformed.shape
        norm = self.embed.norm(dim=1, keepdim=True).clamp_min(1e-8)
        cosine = (self.embed / norm) @ (self.embed / norm).transpose(0, 1)
        eye = torch.eye(n_nodes, dtype=torch.bool, device=history.device)
        chosen = cosine.masked_fill(eye, float("-inf")).topk(_TOPK, dim=1).indices
        slots = torch.cat([torch.arange(n_nodes, device=history.device)[:, None], chosen], dim=1)
        flat = slots.reshape(-1)
        node = torch.cat([self.embed.unsqueeze(0).expand(batch, -1, -1), transformed], dim=-1)
        gathered = node.index_select(1, flat).reshape(batch, n_nodes, _TOPK + 1, -1)
        own = node.unsqueeze(2).expand_as(gathered)
        logits = torch.nn.functional.leaky_relu(torch.cat([own, gathered], dim=-1) @ self.attention)
        alpha = torch.softmax(logits, dim=2)
        neighbour = transformed.index_select(1, flat).reshape(batch, n_nodes, _TOPK + 1, _EMBED)
        fused = torch.nn.functional.relu((alpha.unsqueeze(-1) * neighbour).sum(dim=2))
        return self.head((self.embed * fused).reshape(batch, -1))


def _forecasts(model: _GDN, matrix: _Float, device: torch.device) -> _Float:
    """Return the absolute error on every row the window can forecast. Earlier rows are absent."""
    count = matrix.shape[0] - _WINDOW
    if count < 1:
        return numpy.zeros((0, matrix.shape[1]), dtype=numpy.float64)
    pieces: list[numpy.ndarray] = []
    model.eval()
    with torch.no_grad():
        for start in range(0, count, _BATCH):
            starts = numpy.arange(start, min(count, start + _BATCH), dtype=numpy.int64)
            history = take_windows(matrix, starts, _WINDOW)
            target = matrix[starts + _WINDOW]
            tensor = torch.from_numpy(numpy.ascontiguousarray(history, dtype=numpy.float32)).to(
                device
            )
            pred = model(tensor).detach().cpu().numpy()
            pieces.append(numpy.abs(target - pred))
    return numpy.concatenate(pieces).astype(numpy.float64)


def _scores_from_error(error: _Float, median: _Float, iqr: _Float, n_rows: int) -> _Float:
    """Equation 13. A sensor whose training error does not vary contributes nothing."""
    out = numpy.zeros(n_rows, dtype=numpy.float64)
    if error.size == 0:
        return out
    scaled = numpy.zeros_like(error)
    live = iqr > 0.0
    scaled[:, live] = (error[:, live] - median[live]) / iqr[live]
    out[_WINDOW : _WINDOW + error.shape[0]] = scaled.max(axis=1)
    return out


def _loss_on(
    model: _GDN, matrix: _Float, device: torch.device, rng: numpy.random.Generator
) -> float:
    """Mean squared forecast error, one pass, no weight update."""
    total = 0.0
    seen = 0
    model.eval()
    with torch.no_grad():
        for starts in window_batches(matrix.shape[0] - 1, _WINDOW, _BATCH, rng):
            # window_batches counts starts in ``n_rows - window + 1``. Forecasting needs
            # one row after the window, so the file length passed in is one shorter.
            history = take_windows(matrix, starts, _WINDOW)
            target = matrix[starts + _WINDOW]
            pred = model(
                torch.from_numpy(numpy.ascontiguousarray(history, dtype=numpy.float32)).to(device)
            )
            loss = torch.mean(
                (pred - torch.from_numpy(target.astype(numpy.float32)).to(device)) ** 2
            )
            total += float(loss.detach().cpu())
            seen += 1
    return total / max(seen, 1)


def _fit(
    fit_rows: Sequence[_Float], val_rows: Sequence[_Float], device: torch.device
) -> tuple[_GDN, int]:
    """Train until patience 10 or 50 epochs, and return the best weights."""
    model = _GDN(fit_rows[0].shape[1]).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=0.001, betas=(0.9, 0.99))
    rng = numpy.random.default_rng(SEED)
    best = float("inf")
    bad = 0
    kept = 0
    state: dict[str, torch.Tensor] = {}
    for epoch in range(1, _EPOCHS + 1):
        model.train()
        total = 0.0
        seen = 0
        for matrix in fit_rows:
            usable = matrix.shape[0] - 1
            for starts in window_batches(usable, _WINDOW, _BATCH, rng):
                history = take_windows(matrix, starts, _WINDOW)
                target = matrix[starts + _WINDOW]
                pred = model(
                    torch.from_numpy(numpy.ascontiguousarray(history, dtype=numpy.float32)).to(
                        device
                    )
                )
                loss = torch.mean(
                    (pred - torch.from_numpy(target.astype(numpy.float32)).to(device)) ** 2
                )
                opt.zero_grad(set_to_none=True)
                loss.backward()
                opt.step()
                total += float(loss.detach().cpu())
                seen += 1
        val = numpy.mean([_loss_on(model, matrix, device, rng) for matrix in val_rows])
        print(
            f"gdn epoch {epoch}/{_EPOCHS} loss {total / max(seen, 1):.5f} val {val:.5f}",
            flush=True,
        )
        if val < best:
            best = val
            bad = 0
            kept = epoch
            state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
        else:
            bad += 1
            if bad >= _PATIENCE:
                break
    if not state:
        raise CannotTrainError("GDN finished no epoch at the published size.")
    model.load_state_dict(state)
    return model, kept


def scores(train: Sequence[_Float], score_on: Sequence[_Float]) -> tuple[list[_Float], FitNote]:
    """Fit GDN on an 80/20 time split of each training file and score every series.

    Args:
        train: Attack-free matrices.
        score_on: Series to score.

    Returns:
        One score per row, and the note of what was run.

    Raises:
        CannotTrainError: When top-k 15 does not fit, or the scores are not finite.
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
        print(
            f"gdn device {device} sensors {columns.size} topk {_TOPK} embed {_EMBED}",
            flush=True,
        )
        model, kept = _fit(fit_rows, val_rows, device)
        errors = [_forecasts(model, matrix, device) for matrix in scaled]
        stacked = numpy.concatenate([error for error in errors if error.size])
        median = numpy.median(stacked, axis=0)
        q75, q25 = numpy.percentile(stacked, [75, 25], axis=0)
        iqr = (q75 - q25).astype(numpy.float64)
        scored = []
        for matrix in score_on:
            scaled_matrix = apply_scale(select(matrix, columns), scale)
            error = _forecasts(model, scaled_matrix, device)
            scored.append(_scores_from_error(error, median, iqr, scaled_matrix.shape[0]))
    except CannotTrainError:
        raise
    except RuntimeError as exc:
        raise CannotTrainError(
            f"GDN could not be trained at window 5, embedding 64, top-k 15 and hidden 64: {exc}"
        ) from exc
    for row in scored:
        if not numpy.all(numpy.isfinite(row)):
            raise CannotTrainError("GDN produced a non-finite score at the published size.")
    note = FitNote(
        name="gdn",
        epochs=kept,
        detail=(
            "SWaT row: window 5, embedding 64, top-k 15, hidden 64, Adam learning rate "
            "0.001, betas 0.9 and 0.99, patience 10, at most 50 epochs. "
            f"Kept epoch {kept}. No candidate prior. "
            "Score is the max robust-normalised error. The paper's moving average has no "
            "published length, so it is not applied. "
            f"Validation is the last 20 percent of each training file."
        ),
    )
    return scored, note
