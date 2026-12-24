"""TranAD at the hyperparameters in Tuli, Casale and Jennings, PVLDB 2022.

Window 10. One transformer encoder layer, two feed-forward layers, 64 hidden
units, dropout 0.1. AdamW at learning rate 0.01, meta learning rate 0.02, and
a step of 0.5 on the AdamW learning rate each epoch. Attention heads equal the
number of columns. Early stop when validation loss rises, on an 80/20 time
split of each attack-free file. The released code's 5 epochs and learning rate
0.0001 are not used. The score is equation 13. POT is not used.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy
import torch
from numpy.typing import NDArray
from torch import nn
from torch.func import functional_call

from phos.evaluation.deep_common import (
    SEED,
    apply_scale,
    fit_scale,
    live_columns,
    place_ends,
    select,
    take_windows,
    window_batches,
)
from phos.evaluation.deep_runtime import prepare
from phos.evaluation.deep_score import CannotTrainError, FitNote

__all__ = ["scores"]

_WINDOW = 10
_HIDDEN = 64
_EPOCHS = 40
_BATCH = 256
_META = 0.02
_Float = NDArray[numpy.float64]


class _Position(nn.Module):
    """Sinusoidal position encoding, as Vaswani et al. 2017, which the paper cites."""

    def __init__(self, d_model: int, length: int) -> None:
        super().__init__()
        position = torch.arange(length, dtype=torch.float32).unsqueeze(1)
        div = torch.exp(
            torch.arange(0, d_model, 2, dtype=torch.float32) * (-math.log(10000.0) / d_model)
        )
        encoded = torch.zeros(length, d_model)
        encoded[:, 0::2] = torch.sin(position * div)
        encoded[:, 1::2] = torch.cos(position * div[: encoded[:, 1::2].shape[1]])
        self.register_buffer("encoded", encoded)

    def forward(self, values: torch.Tensor) -> torch.Tensor:
        """Add the encoding of the first positions to a batch of windows."""
        return values + self.encoded[: values.shape[1]]


class _Decoder(nn.Module):
    """Two feed-forward layers of width 64, then a sigmoid onto the sensor range."""

    def __init__(self, d_model: int, n_features: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d_model, _HIDDEN),
            nn.ReLU(),
            nn.Linear(_HIDDEN, n_features),
            nn.Sigmoid(),
        )

    def forward(self, hidden: torch.Tensor) -> torch.Tensor:
        """Reconstruct the window."""
        return self.net(hidden)


class _TranAD(nn.Module):
    """Focus-conditioned encoder, causal window encoder, and two decoders."""

    def __init__(self, n_features: int) -> None:
        super().__init__()
        if n_features < 1:
            raise CannotTrainError("TranAD needs at least one live column.")
        d_model = 2 * n_features
        self.n_features = n_features
        self.lift = nn.Linear(n_features, d_model)
        self.position = _Position(d_model, _WINDOW)
        self.encoder = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=n_features,
            dim_feedforward=_HIDDEN,
            dropout=0.1,
            batch_first=True,
            activation="relu",
        )
        self.self_attn = nn.MultiheadAttention(d_model, n_features, dropout=0.1, batch_first=True)
        self.cross_attn = nn.MultiheadAttention(d_model, n_features, dropout=0.1, batch_first=True)
        self.norm_self = nn.LayerNorm(d_model)
        self.norm_cross = nn.LayerNorm(d_model)
        self.decoder1 = _Decoder(d_model, n_features)
        self.decoder2 = _Decoder(d_model, n_features)
        causal = torch.triu(torch.ones(_WINDOW, _WINDOW, dtype=torch.bool), diagonal=1)
        self.register_buffer("causal", causal)

    def _decode(
        self, window: torch.Tensor, focus: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor]:
        memory = self.encoder(self.position(torch.cat([window, focus], dim=-1)))
        lifted = self.position(self.lift(window))
        attended, _unused = self.self_attn(
            lifted, lifted, lifted, attn_mask=self.causal, need_weights=False
        )
        mixed = self.norm_self(lifted + attended)
        crossed, _unused = self.cross_attn(mixed, memory, memory, need_weights=False)
        hidden = self.norm_cross(mixed + crossed)
        return self.decoder1(hidden), self.decoder2(hidden)

    def forward(self, window: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Return phase-1 reconstructions and the focus-conditioned second decoder."""
        first, second = self._decode(window, torch.zeros_like(window))
        _again, refined = self._decode(window, (first - window).square())
        return first, second, refined


def _pair(left: torch.Tensor, right: torch.Tensor) -> torch.Tensor:
    """Mean, over the batch, of the L2 norm of a window residual."""
    return torch.linalg.vector_norm(left - right, ord=2, dim=(1, 2)).mean()


def _objective(
    first: torch.Tensor,
    second: torch.Tensor,
    refined: torch.Tensor,
    window: torch.Tensor,
    epoch: int,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Equation 10. The reconstruction weight is 1/n, which starts at 1 and falls.

    The paper writes epsilon to the minus n and says epsilon is close to one,
    but it does not publish the value. 1/n is the schedule the prose describes:
    reconstruction dominates the first epoch, then the adversarial term grows.
    """
    weight = 1.0 / float(epoch)
    loss_1 = weight * _pair(first, window) + (1.0 - weight) * _pair(refined, window)
    loss_2 = weight * _pair(second, window) + (weight - 1.0) * _pair(refined, window)
    return loss_1, loss_2


def _meta(model: _TranAD, batch: torch.Tensor, alpha: float, beta: float, epoch: int) -> None:
    """One meta step, equation 12, on a single batch. The inner step is not kept."""
    params = [param for param in model.parameters() if param.requires_grad]
    first, second, refined = model(batch)
    loss_1, _loss_2 = _objective(first, second, refined, batch, epoch)
    grads = torch.autograd.grad(loss_1, params, create_graph=True)
    names = [name for name, param in model.named_parameters() if param.requires_grad]
    updated = {
        name: param - alpha * grad for name, param, grad in zip(names, params, grads, strict=True)
    }
    replay = functional_call(model, {**updated, **dict(model.named_buffers())}, (batch,))
    meta_loss, _unused = _objective(replay[0], replay[1], replay[2], batch, epoch)
    meta = torch.autograd.grad(meta_loss, params)
    # Drop the graph before the write. The write is the parameter itself.
    steps = [(param, grad.detach()) for param, grad in zip(params, meta, strict=True)]
    del meta, meta_loss, replay, grads, updated
    with torch.no_grad():
        for param, grad in steps:
            param.add_(-beta * grad)
            param.grad = None


def _batches(
    files: Sequence[_Float], rng: numpy.random.Generator
) -> list[tuple[_Float, NDArray[numpy.int64]]]:
    """One epoch of within-file windows, as ``(matrix, starts)`` pairs."""
    found: list[tuple[_Float, NDArray[numpy.int64]]] = []
    for matrix in files:
        for starts in window_batches(matrix.shape[0], _WINDOW, _BATCH, rng):
            found.append((matrix, starts))
    return found


def _tensor(matrix: _Float, starts: NDArray[numpy.int64], device: torch.device) -> torch.Tensor:
    window = take_windows(matrix, starts, _WINDOW)
    return torch.from_numpy(numpy.ascontiguousarray(window, dtype=numpy.float32)).to(device)


def _run_epoch(
    model: _TranAD,
    files: Sequence[_Float],
    opt_1: torch.optim.Optimizer,
    opt_2: torch.optim.Optimizer,
    rng: numpy.random.Generator,
    device: torch.device,
    epoch: int,
) -> float:
    """One epoch of the two losses, then one meta step. Returns the mean of loss 1."""
    model.train()
    total = 0.0
    seen = 0
    last: torch.Tensor | None = None
    for matrix, starts in _batches(files, rng):
        batch = _tensor(matrix, starts, device)
        # Two forwards. The first optimizer step rewrites weights the second loss
        # still needs, so the two losses do not share a graph.
        opt_1.zero_grad(set_to_none=True)
        first, second, refined = model(batch)
        loss_1, _loss_2 = _objective(first, second, refined, batch, epoch)
        loss_1.backward()
        opt_1.step()
        opt_2.zero_grad(set_to_none=True)
        first, second, refined = model(batch)
        _loss_1, loss_2 = _objective(first, second, refined, batch, epoch)
        loss_2.backward()
        opt_2.step()
        total += float(loss_1.detach().cpu())
        seen += 1
        last = batch.detach()
    if last is not None:
        alpha = float(opt_1.param_groups[0]["lr"])
        _meta(model, last, alpha, _META, epoch)
    return total / max(seen, 1)


def _val_loss(model: _TranAD, files: Sequence[_Float], device: torch.device) -> float:
    """Mean equation-13 score on the validation windows. Lower is a closer reconstruction."""
    total = 0.0
    seen = 0
    model.eval()
    with torch.no_grad():
        for matrix in files:
            count = matrix.shape[0] - _WINDOW + 1
            for start in range(0, max(count, 0), _BATCH):
                starts = numpy.arange(start, min(count, start + _BATCH), dtype=numpy.int64)
                if starts.size == 0:
                    continue
                batch = _tensor(matrix, starts, device)
                first, _second, refined = model(batch)
                score = 0.5 * _pair(first, batch) + 0.5 * _pair(refined, batch)
                total += float(score.detach().cpu())
                seen += 1
    return total / max(seen, 1)


def _fit(
    fit_rows: Sequence[_Float], val_rows: Sequence[_Float], device: torch.device
) -> tuple[_TranAD, int, bool]:
    """Stop when validation loss rises. The cap is a guard, not the paper's budget."""
    model = _TranAD(fit_rows[0].shape[1]).to(device)
    decoder_1 = {id(param) for param in model.decoder1.parameters()}
    decoder_2 = {id(param) for param in model.decoder2.parameters()}
    group_1 = [param for param in model.parameters() if id(param) not in decoder_2]
    group_2 = [param for param in model.parameters() if id(param) not in decoder_1]
    opt_1 = torch.optim.AdamW(group_1, lr=0.01)
    opt_2 = torch.optim.AdamW(group_2, lr=0.01)
    rng = numpy.random.default_rng(SEED)
    previous: float | None = None
    kept = 0
    state: dict[str, torch.Tensor] = {}
    capped = True
    for epoch in range(1, _EPOCHS + 1):
        loss = _run_epoch(model, fit_rows, opt_1, opt_2, rng, device, epoch)
        val = _val_loss(model, val_rows, device)
        print(f"tranad epoch {epoch} loss {loss:.5f} val {val:.5f}", flush=True)
        if previous is not None and val > previous:
            capped = False
            break
        previous = val
        kept = epoch
        state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
        for opt in (opt_1, opt_2):
            for group in opt.param_groups:
                group["lr"] *= 0.5
    if not state:
        raise CannotTrainError("TranAD's validation loss rose before a single epoch could be kept.")
    model.load_state_dict(state)
    return model, kept, capped


def _score_matrix(model: _TranAD, matrix: _Float, device: torch.device) -> _Float:
    count = matrix.shape[0] - _WINDOW + 1
    if count < 1:
        return numpy.zeros(matrix.shape[0], dtype=numpy.float64)
    pieces: list[numpy.ndarray] = []
    model.eval()
    with torch.no_grad():
        for start in range(0, count, _BATCH):
            starts = numpy.arange(start, min(count, start + _BATCH), dtype=numpy.int64)
            batch = _tensor(matrix, starts, device)
            first, _second, refined = model(batch)
            left = torch.linalg.vector_norm(first - batch, ord=2, dim=(1, 2))
            right = torch.linalg.vector_norm(refined - batch, ord=2, dim=(1, 2))
            pieces.append((0.5 * left + 0.5 * right).detach().cpu().numpy())
    return place_ends(matrix.shape[0], _WINDOW, numpy.concatenate(pieces).astype(numpy.float64))


def scores(train: Sequence[_Float], score_on: Sequence[_Float]) -> tuple[list[_Float], FitNote]:
    """Fit TranAD and score every series.

    Raises:
        CannotTrainError: When the published model cannot be trained, or the safety cap binds
            while validation loss is still falling.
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
        print(f"tranad device {device} columns {columns.size} heads {columns.size}", flush=True)
        model, kept, capped = _fit(fit_rows, val_rows, device)
        if capped:
            raise CannotTrainError(
                "TranAD validation loss was still falling when the safety cap of "
                f"{_EPOCHS} epochs bound, so the paper's early stop did not decide the fit."
            )
        scored = [
            _score_matrix(model, apply_scale(select(matrix, columns), scale), device)
            for matrix in score_on
        ]
    except CannotTrainError:
        raise
    except RuntimeError as exc:
        raise CannotTrainError(
            "TranAD could not be trained at window 10, 64 hidden units and one encoder layer: "
            f"{exc}"
        ) from exc
    for row in scored:
        if not numpy.all(numpy.isfinite(row)):
            raise CannotTrainError("TranAD produced a non-finite score at the published size.")
    note = FitNote(
        name="tranad",
        epochs=kept,
        detail=(
            "Window 10, one encoder layer, feed-forward width 64, dropout 0.1, "
            f"heads equal to the {columns.size} columns. AdamW learning rate 0.01, "
            "meta learning rate 0.02, AdamW learning rate halved each epoch. "
            f"Early stop kept epoch {kept} on an 80/20 time split. "
            "Reconstruction weight is 1/n because the paper does not publish epsilon. "
            "Not the released code's 5 epochs or learning rate 0.0001."
        ),
    )
    return scored, note
