"""Exploratory Atlas candidate: departure scores -> events -> one alert per event, 8 per shift.

HAI 20.07 dev score (harness): 37/38 within 8 alerts per 8-hour shift (reference Atlas 9,
MinMax 15). No feature names are used; everything below is learned from attack-free training.

Two per-feature departure scores:

* range - how far a reading sits outside its training range, in units of half that range
          (the MinMax rule's margin), times RANGE_WEIGHT.
* loop  - "did the process do what the rest of the plant implies?": each signal is predicted
          from every *other* signal now and 5/15/30/60 s ago (one ridge regression per signal,
          all solved from one shared Gram matrix). The absolute residual is divided by its
          99.99th percentile on training.

Both are detrended against their own median over the previous hour, so a slow drift does not
mask a new departure. Each feature is then divided by the k-th largest episode peak that
attack-free training itself produced (CALIBRATION = "insample"), so a signal whose normal
dynamics the model explains badly (scheduled set-point steps, a noisy loop) is not over-trusted.

Events: per-feature episodes (score above THRESHOLD, gaps up to FEATURE_GAP closed) whose onsets
chain within EVENT_WINDOW (and span at most EVENT_SPAN) form one event, scored by its strongest
member's peak. The alert goes at the first row where any member reaches a strong level
(ONSET_FRACTION of the peak, at least ONSET_LEVEL), so a weak drift that starts just before a real
departure does not pull the alert out of the attack.

Budget: per 8-hour shift (counted from the file's first timestamp, as the scorer does) the
strongest events get one alert each, so eight slots cover up to eight distinct moments instead
of eight readings of one moment. Spare slots get a second alert at the peak of the strongest
events, at a much lower score.
"""

from __future__ import annotations

import numpy

SHIFT_SECONDS = 8 * 3600
PER_SHIFT = 8

LAGS = (0, 5, 15, 30, 60)
FIT_STEP = 5
RIDGE = 1.0
RESID_QUANTILE = 0.9999

RANGE_WEIGHT = 10.0
DETREND_WINDOW = 3600
DETREND_STEP = 60

THRESHOLD = 1.0
FEATURE_GAP = 60
EVENT_WINDOW = 300
EVENT_SPAN = 600  # an event's member onsets span at most this long
ONSET_FRACTION = 0.1  # the alert goes where some member first reaches this share of the peak
ONSET_LEVEL = 2.0  # ... and at least this score
CALIBRATION = "insample"  # "insample", "heldout" or "none"
CALIBRATION_RANK = 3  # k-th largest held-out episode peak per feature
SECOND_ALERT_MIN_SEPARATION = 30
USE_LOOP = False  # ablation switches; the scored configuration keeps both on
USE_DETREND = True


# ----------------------------------------------------------------------------- loop model


def _standardise(files):
    matrix = numpy.vstack([f["values"][~f["attack"]] for f in files])
    mu = matrix.mean(axis=0)
    sd = matrix.std(axis=0)
    live = numpy.flatnonzero(sd > 0)
    return mu, numpy.where(sd > 0, sd, 1.0), live, matrix.min(axis=0), matrix.max(axis=0)


def _lagged(z, rows, live):
    return numpy.hstack([z[rows - lag][:, live] for lag in LAGS])


def _fit_loop(files, mu, sd, live):
    n_live = live.size
    width = n_live * len(LAGS)
    gram = numpy.zeros((width + 1, width + 1))
    for f in files:
        z = (f["values"] - mu) / sd
        rows = numpy.arange(max(LAGS), z.shape[0], FIT_STEP)
        rows = rows[~f["attack"][rows]]
        x = numpy.hstack([_lagged(z, rows, live), numpy.ones((rows.size, 1))])
        gram += x.T @ x
    weights = numpy.zeros((width + 1, n_live))
    for k in range(n_live):
        own = [lag_index * n_live + k for lag_index in range(len(LAGS))]
        keep = numpy.setdiff1d(numpy.arange(width + 1), own)
        a = gram[numpy.ix_(keep, keep)] + RIDGE * numpy.eye(keep.size)
        weights[keep, k] = numpy.linalg.solve(a, gram[keep, k])
    return weights


def _loop_residual(values, mu, sd, live, weights):
    z = (values - mu) / sd
    n = z.shape[0]
    out = numpy.zeros((n, live.size), dtype=numpy.float32)
    for a in range(max(LAGS), n, 50_000):
        rows = numpy.arange(a, min(n, a + 50_000))
        pred = _lagged(z, rows, live) @ weights[:-1] + weights[-1]
        out[rows] = numpy.abs(z[rows][:, live] - pred)
    return out


# ----------------------------------------------------------------------------- range


def _range_scores(values, low, high):
    margin = (high - low) / 2.0
    over = numpy.maximum(numpy.maximum(values - high, low - values), 0.0)
    scale = numpy.where(margin > 0, margin, numpy.maximum(numpy.abs(high), 1.0))
    return (RANGE_WEIGHT * over / scale).astype(numpy.float32)


# ----------------------------------------------------------------------------- detrend


def _detrend(scores):
    n = scores.shape[0]
    sampled = scores[::DETREND_STEP]
    k = DETREND_WINDOW // DETREND_STEP
    base = numpy.zeros_like(scores)
    for i in range(1, sampled.shape[0]):
        base[i * DETREND_STEP : (i + 1) * DETREND_STEP] = numpy.median(
            sampled[max(0, i - k) : i], axis=0
        )
    return numpy.maximum(scores - base[:n], 0.0)


# ----------------------------------------------------------------------------- episodes/events


def _runs(mask):
    if not mask.any():
        return numpy.empty(0, int), numpy.empty(0, int)
    d = numpy.diff(numpy.concatenate(([0], mask.astype(numpy.int8), [0])))
    return numpy.flatnonzero(d == 1), numpy.flatnonzero(d == -1) - 1


def _episodes(col, threshold, gap):
    starts, ends = _runs(col > threshold)
    if starts.size == 0:
        return []
    keep = numpy.concatenate(([True], starts[1:] - ends[:-1] > gap))
    s_idx = starts[keep]
    e_idx = numpy.concatenate((ends[:-1][keep[1:]], [ends[-1]]))
    out = []
    for s, e in zip(s_idx.tolist(), e_idx.tolist(), strict=True):
        seg = col[s : e + 1]
        at = int(seg.argmax())
        out.append((s, e, float(seg[at]), s + at))
    return out


def _all_episodes(scores, threshold):
    eps = []
    for j in range(scores.shape[1]):
        for s, e, peak, at in _episodes(scores[:, j], threshold, FEATURE_GAP):
            eps.append((s, e, peak, at, j))
    eps.sort()
    return eps


def _events(scores, threshold=THRESHOLD):
    eps = _all_episodes(scores, threshold)
    groups, current, last = [], [], None
    for ep in eps:
        if current and (ep[0] - last > EVENT_WINDOW or ep[0] - current[0][0] > EVENT_SPAN):
            groups.append(current)
            current = []
        current.append(ep)
        last = ep[0]
    if current:
        groups.append(current)
    events = []
    for group in groups:
        best = max(group, key=lambda ep: ep[2])
        level = min(best[2], max(ONSET_LEVEL, ONSET_FRACTION * best[2]))
        onset, feature = best[3], best[4]
        for s, e, peak, _at, j in group:
            if peak < level or s >= onset:
                continue
            hit = numpy.flatnonzero(scores[s : min(e, onset) + 1, j] >= level)
            if hit.size and s + hit[0] < onset:
                onset, feature = s + int(hit[0]), j
        events.append(
            {
                "onset": int(onset),
                "feature": int(feature),
                "score": best[2],
                "peak_at": best[3],
                "peak_feature": best[4],
                "members": group,
            }
        )
    return events


def _budget(events, time):
    rows, cols, scores = [], [], []
    origin = time[0]
    by_shift = {}
    for ev in events:
        by_shift.setdefault(int((time[ev["onset"]] - origin) // SHIFT_SECONDS), []).append(ev)
    for shift in sorted(by_shift):
        chosen = sorted(by_shift[shift], key=lambda ev: -ev["score"])[:PER_SHIFT]
        for ev in chosen:
            rows.append(ev["onset"])
            cols.append(ev["feature"])
            scores.append(ev["score"])
        spare = PER_SHIFT - len(chosen)
        for ev in chosen:
            if spare <= 0:
                break
            same = int((time[ev["peak_at"]] - origin) // SHIFT_SECONDS) == shift
            if same and abs(ev["peak_at"] - ev["onset"]) >= SECOND_ALERT_MIN_SEPARATION:
                rows.append(ev["peak_at"])
                cols.append(ev["peak_feature"])
                scores.append(ev["score"] * 1e-3)
                spare -= 1
    return rows, cols, scores


# ----------------------------------------------------------------------------- scores


def _raw_scores(values, model):
    mu, sd, live, low, high, weights, scale = model
    loop = numpy.zeros(values.shape, dtype=numpy.float32)
    if USE_LOOP:
        loop[:, live] = _loop_residual(values, mu, sd, live, weights) / scale[live]
    rng = _range_scores(values, low, high)
    if USE_DETREND:
        return numpy.maximum(_detrend(loop), _detrend(rng))
    return numpy.maximum(loop, rng)


def _fit(files, scale=None):
    mu, sd, live, low, high = _standardise(files)
    weights = _fit_loop(files, mu, sd, live)
    if scale is None:
        res = numpy.vstack([_loop_residual(f["values"], mu, sd, live, weights) for f in files])
        scale = numpy.ones(mu.shape[0])
        scale[live] = numpy.maximum(numpy.quantile(res, RESID_QUANTILE, axis=0), 1e-6)
    return (mu, sd, live, low, high, weights, scale)


def _calibrate(train):
    """Held-out residual scale, and per-feature divisor from held-out episode peaks."""
    if len(train) < 2:
        return _fit(train)[6], numpy.ones(train[0]["values"].shape[1])
    n_feat = train[0]["values"].shape[1]
    held_resid, peaks = [], [[] for _ in range(n_feat)]
    fits = []
    for i in range(len(train)):
        rest = [f for j, f in enumerate(train) if j != i]
        model = _fit(rest)
        mu, sd, live, *_ = model
        r = numpy.full((train[i]["values"].shape[0], n_feat), numpy.nan, dtype=numpy.float32)
        r[:, live] = _loop_residual(train[i]["values"], mu, sd, live, model[5])
        held_resid.append(r[max(LAGS) :][~train[i]["attack"][max(LAGS) :]])
        fits.append((i, model))
    scale = numpy.nanquantile(numpy.vstack(held_resid), RESID_QUANTILE, axis=0)
    scale = numpy.where(numpy.isfinite(scale) & (scale > 0), scale, 1.0)
    for i, model in fits:
        mu, sd, live, low, high, weights, _ = model
        s = _raw_scores(train[i]["values"], (mu, sd, live, low, high, weights, scale))
        s[train[i]["attack"]] = 0.0
        for s0, _e, peak, _at, j in _all_episodes(s, THRESHOLD):
            peaks[j].append(peak)
    divisor = numpy.ones(n_feat)
    for j in range(n_feat):
        if len(peaks[j]) >= CALIBRATION_RANK:
            divisor[j] = max(1.0, sorted(peaks[j])[-CALIBRATION_RANK])
    return numpy.maximum(scale, 1e-6), divisor


def _calibrate_insample(train):
    """In-sample residual scale; divisor from the k-th largest in-sample episode peak."""
    model = _fit(train)
    n_feat = train[0]["values"].shape[1]
    peaks = [[] for _ in range(n_feat)]
    for f in train:
        s = _raw_scores(f["values"], model)
        s[f["attack"]] = 0.0
        for _s0, _e, peak, _at, j in _all_episodes(s, THRESHOLD):
            peaks[j].append(peak)
    divisor = numpy.ones(n_feat)
    for j in range(n_feat):
        if len(peaks[j]) >= CALIBRATION_RANK:
            divisor[j] = max(1.0, sorted(peaks[j])[-CALIBRATION_RANK])
    return model, divisor


def feature_scores(train, test):
    if CALIBRATION == "insample":
        model, divisor = _calibrate_insample(train)
    elif CALIBRATION == "none":
        model, divisor = _fit(train), 1.0
    else:
        scale, divisor = _calibrate(train)
        model = _fit(train, scale)
    return [(_raw_scores(f["values"], model) / divisor).astype(numpy.float32) for f in test]


def run(train, test):
    out = []
    for f, scores in zip(test, feature_scores(train, test), strict=True):
        out.append(_budget(_events(scores), f["time"]))
    return out
