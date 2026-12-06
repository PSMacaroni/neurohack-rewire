"""Glue: everything needed to score one plan on one patient at one disease stage.

    ctx = build_context(patient, year)
    result = evaluate(ctx, plan)       # -> TreatmentResult (J, D, recall, percent restored)

This file wires the units together. It should NOT need changes when a unit's stub is replaced,
as long as the unit keeps its contract. If it does, update the contract in types.py as a team.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import brain, config, disease, memory, readouts, stim
from .types import PatientParams, Plan, Readouts, Snapshot, TreatmentResult

USE_STUB_INPUT = False  # brain.simulate takes the full (N, n_steps) input array at DT_MS (Unit 1 done)


@dataclass
class PatientContext:
    patient: PatientParams
    year: float
    Cmat: np.ndarray
    Dmat: np.ndarray
    healthy_params: dict
    healthy: Readouts
    healthy_amp: np.ndarray
    snapshot: Snapshot
    node_params: dict
    untreated: Readouts
    memory_d: float
    recall_untreated: float
    recall_healthy: float
    noise_seed: int
    D_untreated: float = 1.0                  # 1 at every cohort stage; < 1 if the patient is within noise of healthy
    untreated_by_seed: dict = field(default_factory=dict)   # fresh-seed rechecks: seed -> untreated Readouts


_HEALTHY_CACHE: dict = {}


def healthy_reference(Cmat, Dmat, params, seed, key=None) -> tuple[Readouts, np.ndarray]:
    """Brief 1h: average over noise seeds would be better; one seed for now.
    key identifies the patient's healthy brain (id(Cmat) was unsafe: new array per call, ids get reused)."""
    key = (key, seed)
    if key not in _HEALTHY_CACHE:
        _, x = brain.simulate(Cmat, Dmat, params, noise_seed=seed)
        r = readouts.compute_readouts(x)
        amp = readouts.drop_transient(x).std(axis=1)
        r.hyperactivity = np.ones_like(amp)
        _HEALTHY_CACHE[key] = (r, amp)
    return _HEALTHY_CACHE[key]


def build_context(patient: PatientParams, year: float, noise_seed: int | None = None) -> PatientContext:
    noise_seed = patient.seed if noise_seed is None else noise_seed
    C, D = brain.load_connectome(conn_noise_sigma=patient.conn_noise_sigma, seed=patient.seed)
    hp = brain.healthy_node_params(seed=patient.seed)
    healthy, amp = healthy_reference(C, D, hp, noise_seed, key=(patient.seed, patient.conn_noise_sigma))
    snaps = disease.progress(patient, C)
    snap = disease.snapshot_at(snaps, year)
    npar = disease.snapshot_to_node_params(snap, hp)
    _, x = brain.simulate(snap.W, D, npar, noise_seed=noise_seed)
    untreated = readouts.compute_readouts(x, healthy_amplitude=amp)
    d = memory.memory_damage(snap)
    mem = memory.HopfieldMemory(seed=patient.seed)
    return PatientContext(patient, year, C, D, hp, healthy, amp, snap, npar, untreated, d,
                          mem.recall_score(d, 1.0, patient.seed), mem.recall_score(0.0, 1.0, patient.seed),
                          noise_seed, readouts.distance_to_healthy(untreated, healthy, untreated))


def untreated_at(ctx: PatientContext, seed: int) -> Readouts:
    """Untreated readouts at a given noise seed, so a fresh-seed recheck compares treated vs untreated
    on the SAME noise (otherwise seed noise ~NOISE_FLOOR_D leaks into the treatment effect)."""
    if seed == ctx.noise_seed:
        return ctx.untreated
    if seed not in ctx.untreated_by_seed:
        _, x = brain.simulate(ctx.snapshot.W, ctx.Dmat, ctx.node_params, noise_seed=seed)
        ctx.untreated_by_seed[seed] = readouts.compute_readouts(x, healthy_amplitude=ctx.healthy_amp)
    return ctx.untreated_by_seed[seed]


def objective_J(D: float, plan: Plan, recall: float, ctx: PatientContext) -> float:
    """Brief 6a. Untreated patient -> J = 1."""
    energy = sum(t.amplitude ** 2 * t.duty for t in plan.targets)
    energy += config.N_REGIONS * plan.global_amplitude ** 2      # global plan = N_REGIONS targets at that amplitude
    energy /= config.A_MAX_STIM ** 2
    sparsity = plan.n_targets() / config.MAX_TARGETS
    deficit = ctx.recall_healthy - ctx.recall_untreated
    # No memory deficit beyond recall's own wobble -> nothing to restore. Dividing by a near-zero deficit
    # turned a 0.01 wobble into J = -165 at year 18 (memory damage ~0.003).
    recall_gain = (recall - ctx.recall_untreated) / deficit if deficit >= config.RECALL_DEFICIT_FLOOR else 0.0
    return D + config.LAMBDA_E * energy + config.LAMBDA_S * sparsity - config.LAMBDA_R * recall_gain


def evaluate(ctx: PatientContext, plan: Plan, noise_seed: int | None = None) -> TreatmentResult:
    seed = ctx.noise_seed if noise_seed is None else noise_seed
    plan = stim.enforce_dose_cap(plan)          # capped copy; used for scoring AND returned
    if USE_STUB_INPUT:
        u = stim.input_for_stub(plan, ctx.Cmat.shape[0])
    else:
        u = stim.plan_to_input(plan, ctx.Cmat.shape[0])
    npar = dict(ctx.node_params)
    if not USE_STUB_INPUT:
        npar["lam"] = ctx.node_params["lam"] + stim.plan_to_lam_shift(plan, ctx.Cmat.shape[0])
    _, x = brain.simulate(ctx.snapshot.W, ctx.Dmat, npar, ext_input=u, noise_seed=seed)
    r = readouts.compute_readouts(x, healthy_amplitude=ctx.healthy_amp)
    ref = untreated_at(ctx, seed)
    D = readouts.distance_to_healthy(r, ctx.healthy, ref)
    D_base = ctx.D_untreated if seed == ctx.noise_seed else readouts.distance_to_healthy(ref, ctx.healthy, ref)
    c = memory.compensation_from_plan(plan, ctx.snapshot.W, ctx.memory_d)
    rec = memory.HopfieldMemory(seed=ctx.patient.seed).recall_score(ctx.memory_d, c, ctx.patient.seed)
    J = objective_J(D, plan, rec, ctx)
    return TreatmentResult(plan=plan, J=J, D=D, recall=rec,
                           percent_restored=readouts.percent_restored(D_base, D), readouts=r)
