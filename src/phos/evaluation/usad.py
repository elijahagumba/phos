"""USAD at the SWaT row of Audibert et al., KDD 2020.

Window 12, latent dimension 40, 70 epochs, Adam at learning rate 0.001. No
downsampling. The encoder and both decoders follow appendix A.4. The loss is
Algorithm 1, with the epoch weight 1/n from equations 7 and 8. HAI is not in
the paper. The anomaly score uses alpha 0.5, the midpoint of equation 9, and
it is not chosen on the test labels.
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
    place_ends,
    select,
    take_windows,
    window_batches,
)
from phos.evaluation.deep_runtime import prepare
from phos.evaluation.deep_score import CannotTrainError, FitNote

__all__ = ["scores"]

_WINDOW = 12
_LATENT = 40
_EPOCHS = 70
_BATCH = 1024
_Float = NDArray[numpy.float64]


class _Encoder(nn.Module):
    """Appendix A.4.1: input, input/2, input/4, latent, with a ReLU on each."""

    def __init__(self, in_size: int) -> None:
        super().__init__()
        half = in_size // 2
        quarter = in_size // 4
        self.net = nn.Sequential(
            nn.Linear(in_size, half),
            nn.ReLU(),
            nn.Linear(half, quarter),
            nn.ReLU(),
            nn.Linear(quarter, _LATENT),
            nn.ReLU(),
        )

    def forward(self, window: torch.Tensor) -> torch.Tensor:
        """Return the latent vector of a flattened window."""
        return self.net(window)


class _Decoder(nn.Module):
    """The reverse of the encoder, ending in a sigmoid as appendix A.4.2 states.

    The printed third linear repeats ``input/4``. That width cannot follow a
    layer that emits ``input/2``, so this is the reverse of A.4.1.
    """

    def __init__(self, in_size: int) -> None:
        super().__init__()
        half = in_size // 2
        quarter = in_size // 4
        self.net = nn.Sequential(
            nn.Linear(_LATENT, quarter),
            nn.ReLU(),
            nn.Linear(quarter, half),
            nn.ReLU(),
            nn.Linear(half, in_size),
            nn.Sigmoid(),
        )

    def forward(self, latent: torch.Tensor) -> torch.Tensor:
        """Return the reconstructed flattened window."""
        return self.net(latent)


class _USAD(nn.Module):
    """One shared encoder and two decoders."""

    def __init__(self, in_size: int) -> None:
        super().__init__()
        self.encoder = _Encoder(in_size)
        self.decoder1 = _Decoder(in_size)
        self.decoder2 = _Decoder(in_size)

    def losses(self, flat: torch.Tensor, epoch: int) -> tuple[torch.Tensor, torch.Tensor]:
        """Return the two Algorithm 1 losses for this 1-indexed epoch."""
        weight = 1.0 / float(epoch)
        latent = self.encoder(flat)
        first = self.decoder1(latent)
        second = self.decoder2(latent)
        again = self.decoder2(self.encoder(first))
        recon_1 = torch.linalg.vector_norm(flat - first, ord=2, dim=1).mean()
        recon_2 = torch.linalg.vector_norm(flat - second, ord=2, dim=1).mean()
        adversarial = torch.linalg.vector_norm(flat - again, ord=2, dim=1).mean()
        loss_1 = weight * recon_1 + (1.0 - weight) * adversarial
        loss_2 = weight * recon_2 - (1.0 - weight) * adversarial
        return loss_1, loss_2

    def anomaly(self, flat: torch.Tensor) -> torch.Tensor:
        """Equation 9 at alpha = 0.5. One score per window."""
        latent = self.encoder(flat)
        first = self.decoder1(latent)
        again = self.decoder2(self.encoder(first))
        left = torch.linalg.vector_norm(flat - first, ord=2, dim=1)
        right = torch.linalg.vector_norm(flat - again, ord=2, dim=1)
        return 0.5 * left + 0.5 * right


def _score_matrix(model: _USAD, matrix: _Float, device: torch.device) -> _Float:
    """Score every sliding window and place it on the row the window ends on."""
    count = matrix.shape[0] - _WINDOW + 1
    if count < 1:
        return numpy.zeros(matrix.shape[0], dtype=numpy.float64)
    pieces: list[numpy.ndarray] = []
    model.eval()
    with torch.no_grad():
        for start in range(0, count, _BATCH):
            stops = numpy.arange(start, min(count, start + _BATCH), dtype=numpy.int64)
            flat = take_windows(matrix, stops, _WINDOW).reshape(stops.shape[0], -1)
            tensor = torch.from_numpy(numpy.ascontiguousarray(flat, dtype=numpy.float32)).to(device)
            pieces.append(model.anomaly(tensor).detach().cpu().numpy())
    values = numpy.concatenate(pieces).astype(numpy.float64)
    return place_ends(matrix.shape[0], _WINDOW, values, step=1)


def _fit(files: Sequence[_Float], device: torch.device) -> _USAD:
    """Train for 70 epochs on every full window. Nothing is held out and nothing is dropped."""
    width = _WINDOW * files[0].shape[1]
    model = _USAD(width).to(device)
    decoder_2 = {id(param) for param in model.decoder2.parameters()}
    group_1 = [param for param in model.parameters() if id(param) not in decoder_2]
    group_2 = list(model.decoder2.parameters()) + list(model.encoder.parameters())
    opt_1 = torch.optim.Adam(group_1, lr=0.001)
    opt_2 = torch.optim.Adam(group_2, lr=0.001)
    rng = numpy.random.default_rng(SEED)
    for epoch in range(1, _EPOCHS + 1):
        model.train()
        total = 0.0
        seen = 0
        for matrix in files:
            for starts in window_batches(matrix.shape[0], _WINDOW, _BATCH, rng):
                flat = take_windows(matrix, starts, _WINDOW).reshape(starts.shape[0], -1)
                batch = torch.from_numpy(numpy.ascontiguousarray(flat, dtype=numpy.float32)).to(
                    device
                )
                # Two forwards. One graph cannot survive the first optimizer step:
                # that step rewrites the shared encoder, which the second loss still reads.
                opt_1.zero_grad(set_to_none=True)
                loss_1, _loss_2 = model.losses(batch, epoch)
                loss_1.backward()
                opt_1.step()
                opt_2.zero_grad(set_to_none=True)
                _loss_1, loss_2 = model.losses(batch, epoch)
                loss_2.backward()
                opt_2.step()
                total += float(loss_1.detach().cpu()) + float(loss_2.detach().cpu())
                seen += 1
        print(f"usad epoch {epoch}/{_EPOCHS} loss {total / max(seen, 1):.5f}", flush=True)
    return model


def scores(train: Sequence[_Float], score_on: Sequence[_Float]) -> tuple[list[_Float], FitNote]:
    """Fit USAD on the training files and score every series.

    Args:
        train: Attack-free matrices, one per file, already the champion's columns.
        score_on: Series to score, each with those same columns.

    Returns:
        One score per row of each series, and the note of what was run.

    Raises:
        CannotTrainError: When the published width cannot be built or the scores are not finite.
    """
    try:
        device = prepare()
        columns = live_columns(train)
        fit_rows = [select(matrix, columns) for matrix in train]
        scale = fit_scale(fit_rows)
        scaled_fit = [apply_scale(matrix, scale) for matrix in fit_rows]
        print(
            f"usad device {device} live {columns.size} window {_WINDOW} latent {_LATENT}",
            flush=True,
        )
        model = _fit(scaled_fit, device)
        scored = [
            _score_matrix(model, apply_scale(select(matrix, columns), scale), device)
            for matrix in score_on
        ]
    except RuntimeError as exc:
        raise CannotTrainError(
            f"USAD could not be trained at window 12, latent 40 and 70 epochs: {exc}"
        ) from exc
    for row in scored:
        if not numpy.all(numpy.isfinite(row)):
            raise CannotTrainError("USAD produced a non-finite score at the published size.")
    note = FitNote(
        name="usad",
        epochs=_EPOCHS,
        detail=(
            "SWaT row: window 12, latent 40, 70 epochs, Adam learning rate 0.001. "
            "No downsampling. Alpha 0.5, not chosen on test labels. "
            "Decoder widths are the reverse of appendix A.4.1."
        ),
    )
    return scored, note
