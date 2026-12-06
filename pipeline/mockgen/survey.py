"""Mock public-forum style consumer preference data (respondents, ratings, choice tasks)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C


def simulate_survey(cfg: C.Config, rng: np.random.Generator):
    """Return clean (truth-level) respondents, ratings and choices frames.

    Messiness is added later by `io.dirty_survey`.
    """
    n = cfg.n_respondents
    F = C.N_PRODUCTS

    young_draw = rng.random(n) < 0.5
    age = np.where(young_draw, rng.integers(16, 25, n), rng.integers(25, 56, n))
    young = (age < 25).astype(float)
    student = (rng.random(n) < np.where(young == 1, 0.70, 0.05)).astype(float)
    sporty = (rng.random(n) < 0.30).astype(float)
    health = (rng.random(n) < 0.25).astype(float)
    adventurous = (rng.random(n) < 0.35).astype(float)
    X = np.column_stack([young, student, sporty, health, adventurous])

    regions = list(C.REGION_WEIGHTS)
    region = rng.choice(regions, n, p=list(C.REGION_WEIGHTS.values()))
    source = rng.choice(["forum", "social_poll", "email_panel"], n, p=[0.45, 0.35, 0.20])
    survey_date = pd.to_datetime("2026-01-01") + pd.to_timedelta(rng.integers(0, 330, n), unit="D")

    respondents = pd.DataFrame(
        {
            "respondent_id": [f"R{i:05d}" for i in range(n)],
            "age": age,
            "student": student.astype(int),
            "sporty": sporty.astype(int),
            "health_conscious": health.astype(int),
            "adventurous": adventurous.astype(int),
            "region": region,
            "source": source,
            "survey_date": survey_date.strftime("%Y-%m-%d"),
        }
    )

    U = C.utility(X)  # (n, F)

    # Ratings 1-5, ~25% observed
    centred = U - U.mean(axis=1, keepdims=True)
    raw = 3.0 + 1.0 * centred + rng.normal(0, 0.8, U.shape)
    rating = np.clip(np.rint(raw), 1, 5).astype(int)
    observed = rng.random(U.shape) < 0.25
    ri, fi = np.nonzero(observed)
    ratings = pd.DataFrame(
        {
            "respondent_id": respondents["respondent_id"].values[ri],
            "product_id": [C.PRODUCTS[j]["product_id"] for j in fi],
            "rating": rating[ri, fi],
        }
    )

    # Choice tasks: 6 per respondent, 3 options shown, multinomial logit via Gumbel noise
    n_tasks, n_opt = 6, 3
    rows = []
    shown = np.stack([[rng.choice(F, n_opt, replace=False) for _ in range(n_tasks)] for _ in range(n)])
    gumbel = rng.gumbel(size=(n, n_tasks, n_opt))
    u_shown = np.take_along_axis(U[:, None, :].repeat(n_tasks, 1), shown, axis=2)
    pick = (u_shown + gumbel).argmax(axis=2)
    chosen = np.take_along_axis(shown, pick[..., None], axis=2)[..., 0]
    for i in range(n):
        for t in range(n_tasks):
            rows.append(
                (
                    respondents["respondent_id"].iat[i],
                    t + 1,
                    *[C.PRODUCTS[j]["product_id"] for j in shown[i, t]],
                    C.PRODUCTS[chosen[i, t]]["product_id"],
                )
            )
    choices = pd.DataFrame(
        rows, columns=["respondent_id", "task_id", "option_1", "option_2", "option_3", "chosen"]
    )
    return respondents, ratings, choices
