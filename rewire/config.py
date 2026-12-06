"""Every constant in one place. Sweeps (Units 7 and 9) change values here, never inline.

Values marked (our guess) are starting points, not from a paper. See docs/BRIEF.md.
"""
from pathlib import Path

# ---------- paths ----------
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
CACHE_DIR = RESULTS_DIR / "cache"
AUDIO_DIR = RESULTS_DIR / "audio"
FIG_DIR = RESULTS_DIR / "figures"
PATIENT_DIR = RESULTS_DIR / "patients"

# ---------- randomness ----------
RNG_SEED = 0

# ---------- Unit 1: brain simulation ----------
N_REGIONS = 80                 # neurolib AAL2 datasets ("gw", "hcp")
CONNECTOME = "hcp"             # neurolib Dataset name
DT_MS = 0.2                    # integration step (ms). 0.1 took 3.1 s per sim; 0.2 keeps the peak (see 1g)
SIM_SECONDS = 10               # simulated activity per run
TRANSIENT_SECONDS = 2          # dropped before readouts
FS_OUT = 500                   # Hz, downsampled output (Alexandersen used 500 Hz)
ALPHA_TARGET_HZ = 10.0
ALPHA_SD_HZ = 1.0              # per-region intrinsic frequency spread (Alexandersen)
INTRINSIC_FREQ_HZ = 11.0       # mean intrinsic node frequency (our guess; paper 10). Coupling slows the network
                               # by ~1 Hz, so 11 puts the healthy whole-brain peak at ~10 Hz (1f sweep)
HOPF_A = 0.01                  # bifurcation parameter lam (our guess). Paper table says -0.01, but its text
                               # assumes lam > 0; only then do a/b scale the oscillation (sweep: FC ~0.05 at -0.01)
SIGNAL_V_M_PER_S = 1.3         # 130 cm/s conduction (Alexandersen) -> 1.3 mm/ms
K_GL_SWEEP = [0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]  # (our guess) range for 1f
K_GL = 0.02                    # 1f sweep (scripts/tune_healthy.py): peak 10.1 Hz, SC-FC r 0.33
SIGMA_OU = 0.002               # OU noise (our guess). 0.02 saturated the nodes and smeared the peak to ~5 Hz
COUPLING = "tanh"              # "diffusive" (neurolib) or "tanh" (Alexandersen Eq 2.6). tanh: their slowing mechanism
TAU_OU_MS = 5.0                # OU noise time constant (neurolib Hopf default)
T_SIM_SECONDS = 1.47           # 1g: measured, 10 s sim at dt 0.2 ms, one core

# ---------- Unit 2: disease engine ----------
YEARS = 30
YEAR_STEP = 3                  # brain sim snapshot every 3 years -> 11 snapshots
DISEASE_DT_YEARS = 0.01
# Spreading: heterodimer model, Alexandersen et al. 2023 Table 1 (u amyloid, v tau, T = toxic). Units: years.
HET_K0, HET_K1, HET_K1T, HET_K2 = 2.0, 2.0, 1.5, 2.0    # amyloid: production, clearance, toxic clearance, conversion
HET_K3, HET_K4, HET_K4T, HET_K5 = 2.0, 2.0, 2.66, 2.0   # tau: same roles. k5*v0 < k4T: tau can't go toxic alone
HET_K6 = 12.0                  # toxic amyloid speeds tau conversion (amyloid-first)
RHO = 0.1                      # spread speed over the graph Laplacian (our value; paper's units differ). Tuned in 2b
SEED_TOTAL = 1e-2              # total initial toxic protein per species, split over its seed regions (paper)
# Damage -> parameters (Alexandersen et al. 2023)
K_BETA_DAMAGE = 1.0            # dq_beta/dt = k * toxic amyloid * (1 - q_beta)   (paper)
K_TAU_DAMAGE = 1.0             # (paper)
C_BETA = 0.8
C_TAU = 1.8
C_BETA2 = 0.4
GAMMA_EDGE = 0.2               # edge loss rate. Paper: dw/dt = -gamma (q_i + q_j), additive in its own weight units;
                               # ours is multiplicative (dw/dt = -gamma (q_i + q_j) w) so it is scale-free (our choice)
A_MAX, A_MIN = 1.95, 0.05      # 1 +/- 0.95
B_MIN = 0.05
ACTIVITY_DEPENDENT = False     # 2j stretch (de Haan)
ACTIVITY_ETA = 1.0

# ---------- Unit 3: readouts ----------
WELCH_NPERSEG = 1000           # 2 s windows at 500 Hz -> 0.5 Hz resolution
PEAK_SEARCH_HZ = (4.0, 14.0)
ALPHA_BAND_HZ = (8.0, 12.0)
D_WEIGHTS = (0.5, 0.5, 0.0)    # peak, power, FC. FC weight 0: 3i showed the alpha-envelope FC pattern is
                               # pure noise per 10 s run (healthy vs healthy 1-r = 0.96, above every disease stage)
D_TERM_FLOOR = (0.0421, 0.1345, 0.9586)  # 3i: raw-term noise, healthy vs healthy with a new seed (alpha CoG Hz,
                               # log power, 1-FC corr). Floors D's normalizers. scripts/noise_floor.py
NOISE_FLOOR_D = 0.017          # 3i: SD of untreated D over 5 new noise seeds (years 18/21/24). Effects < 2x are noise

# ---------- Unit 4: memory layer ----------
HOP_N = 200
HOP_P = 20
HOP_T = 0.2                    # 4c: measured, healthy recall 0.95 (T=0.3 gives 0.82)
HOP_LAMBDA = 0.8               # max fraction of synapses deleted at full damage (our guess)
HOP_KAPPA = 1.0                # compensation gain from stimulation (our guess)
HOP_CUE_FLIP = 0.2
HOP_SWEEPS = 20
HOP_SEEDS = 3
RECALL_DEFICIT_FLOOR = 0.05     # 6a: below this healthy-minus-untreated recall, J's recall term is 0. Recall wobbles
                                # up to 0.016 (SD 0.006) near d = 0 when c changes (10 patients); floor = 3x that
# Hippocampus/parahippocampal are not among neurolib's 80 cortical regions: ventral temporal proxies (our choice)
MEMORY_REGIONS = ["Fusiform_L", "Fusiform_R", "Temporal_Inf_L", "Temporal_Inf_R"]

# ---------- Unit 5: stimulation ----------
A_MAX_STIM = 1.0               # model units; amplitude range 0..1 for every waveform
STIM_LAM_GAIN = 0.025          # 5c: steady A=1 shifts lam by 0.025 -> target amplitude ~x1.5 / ~x0.6
STIM_OSC_GAIN = 0.04           # 5c: 40 Hz A=1 -> forcing 0.04 in dx/dt -> target amplitude ~x1.5
MAX_TARGETS = 2
WAVEFORMS = {"steady": 0.0, "10hz": 10.0, "40hz": 40.0}
DEVICE_MODES = ("tdcs_tms", "dbs")
STIM_SPREAD_MM = 20.0          # 5e field spread, Gaussian sigma between region centres (our guess; ~6 regions
                               # above 0.1 per target, about one tDCS pad). 0 = focal
STIM_SPREAD_MIN = 0.05         # drop weights below this

# ---------- Unit 6: optimizer ----------
LAMBDA_E = 0.04                # energy. Was 0.1 (brief's guess); lowered 8 PM Sat, see LAB_NOTEBOOK section 11
LAMBDA_S = 0.02                # target count. Was 0.05. One full-strength target now costs 0.04 + 0.01 = 0.05
                               # = 3x NOISE_FLOOR_D: a plan must beat noise clearly to be worth its dose
LAMBDA_R = 1.0                 # recall (our guess)
SCAN_AMPLITUDE_FRACTIONS = (0.25, 0.5, 1.0)
COHORT_SCAN_FRACTIONS = (0.25,)  # cohort runner's lighter 6b scan: ranks regions like the 3-level scan (top-15 overlap
                               # 12-15 of 15 on 7 E3 scans; best J is at 0.25 for 90% of regions). 177 runs/job vs 370
TOP_K_REGIONS = 15
OPTUNA_TRIALS = 150
OPTUNA_TRIALS_LIGHT = 60       # cohort labeling
OPTUNA_STARTUP = 20
RECHECK_TOP_N = 3
RECHECK_SEEDS = 3
RECHECK_SEED_OFFSET = 500        # 6d: optimizer's fresh seeds = noise_seed + 500 + k
EVAL_SEED_OFFSET = 1000          # experiments judge plans on noise_seed + 1000 + k (never seen by the optimizer)

# ---------- Unit 7: cohort ----------
COHORT_SIZE = 200
COHORT_STAGES = (18, 24)       # 18: amyloid, hyperactive, no tau yet. 24: tau, quieting, alpha slowed
SPLIT = (0.70, 0.15, 0.15)
VARIATION = {                  # +/- fraction, all (our guess)
    "rho": 0.30,
    "c_beta": 0.20, "c_tau": 0.20, "gamma": 0.20,
    "k_beta": 0.20, "k_tau": 0.20,
}
CONN_NOISE_SIGMA = 0.2
SANITY_MIN_D_UNTREATED = 0.5   # 7c: drop a patient-stage whose untreated D is below this, i.e. most of
                               # D's terms are within noise of healthy (our guess)

# ---------- Unit 8: policy (surrogate MLP, brief 8c; all our guess unless noted) ----------
POLICY_HIDDEN = 256
POLICY_DROPOUT = 0.1
POLICY_LR = 1e-3
POLICY_BATCH = 256
POLICY_MAX_EPOCHS = 300
POLICY_PATIENCE = 20             # early stopping on val MSE
POLICY_THREADS = 2               # leave the other cores to the cohort batch
POLICY_TARGETS_BY_YEAR = {18: 1, 24: 2}  # policy plan size per stage; chosen on 20 val stages (E8 --split val), our choice

# ---------- Unit 10: voice ----------
ELEVEN_MODEL_ID = "eleven_multilingual_v2"
ELEVEN_DEFAULT_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"  # change to any voice in your library
DEMO_DEFAULT_PATIENT = 46     # app sidebar opens on this patient if it has a demo bundle (clear two-target plan; our pick)
ELEVEN_PATIENT_VOICE_ID = "EXAVITQu4vr4xnAxKTSf"  # plain-language "patient" briefing voice (premade "Sarah"; our pick)

# ---------- 3D brain explorer ----------
EDGE_WORKING_RATIO = 0.8       # pathway now/healthy >= this -> "working" (our guess)
EDGE_LOST_RATIO = 0.4          # < this -> "lost"; between -> "weakened" (our guess)
NODE_DAMAGE_WEIGHTS = (0.5, 0.5)  # node damage = w_beta * q_beta + w_tau * q_tau (our guess)
HYPERACTIVE_RATIO = 1.2        # region amplitude / healthy >= this -> "hyperactive" (our guess)
QUIET_RATIO = 0.8              # <= this -> "quiet" (our guess)
BRAIN3D_DETAIL_EDGES = {"low": 300, "medium": 700, "high": 1500}   # pathways drawn per detail level (our guess)
BRAIN3D_DETAIL_SUBFIBRES = {"low": 1, "medium": 3, "high": 5}     # fibres per bundle for the strongest pathways (our guess)
BRAIN3D_DETAIL_NEURONS = {"low": 12, "medium": 25, "high": 40}    # decorative "neuron" points per region (our guess)
BRAIN3D_DEFAULT_DETAIL = "medium"
BRAIN3D_SEED = 7               # seed for fibre jitter and neuron clouds (visual only)
BRAIN3D_CURVE_POINTS = 12      # points per Bezier fibre
BRAIN3D_FIBRE_BOW = 0.35       # control point pulled this fraction of the way from the midpoint to the brain centre (our guess)
BRAIN3D_FIBRE_JITTER = 4.0     # SD of a sub-fibre's control-point offset, region-coordinate units (~mm) (our guess)
BRAIN3D_ENDPOINT_JITTER = 2.0  # SD of a sub-fibre's end offsets, so bundles fan into the region (our guess)
BRAIN3D_EDGE_WIDTHS = (1.0, 2.0, 3.5)       # line width for the weakest / middle / strongest third (our guess)
BRAIN3D_EDGE_OPACITY = (0.25, 0.45, 0.75)   # opacity for the same thirds (our guess)
BRAIN3D_NEURON_RADIUS = 4.0    # SD of the neuron cloud around a region centre (~mm) (our guess)
BRAIN3D_DAMAGED = 0.5          # node damage >= this -> neurons drawn as "damaged" (our guess)
BRAIN3D_SURFACE_OPACITY = 0.12 # glass cortex (our guess)
BRAIN3D_MESH_FIT = (1.266, 1.401, 1.135)  # fsaverage5 pial (MNI mm) -> region-table units, per-axis scale fitted
                               # by minimising region-to-surface distance (median 3 units); centred on the regions' bbox
BRAIN3D_PULSE_FRAMES = 24      # animation frames for the stimulation pulse (our guess)
BRAIN3D_PULSE_WEAK_SPEED = 0.5 # pulse along weakened pathways moves at this fraction of the speed (our guess)
BRAIN3D_PULSE_MAX_EDGES = 40   # strongest pathways from the target that carry a pulse (our guess)
BRAIN3D_MIN_WEIGHT = 0.0       # default minimum healthy weight (max weight is 1)
BRAIN3D_HULL_SCALE = 1.15      # fallback shell (no mesh file) pushed out from the centroid (our guess)
BRAIN3D_FOCUS_ZOOM = 0.6       # camera distance when focused on a region (default view ~1.4) (our guess)
BRAIN3D_TRACT_FIBRES = {"low": 10, "medium": 18, "high": 28}   # drawn fibres per named tract bundle (our guess)
BRAIN3D_TRACT_POINTS = 40      # spline samples per tract fibre
BRAIN3D_TRACT_RADIUS = 2.5     # SD of a tract fibre's waypoint jitter, region units (~mm) (our guess)
BRAIN3D_TRACT_CORE_WIDTH = 2.5 # tract fibre line width
BRAIN3D_TRACT_HALO_WIDTH = 16  # wide faint line under each tract for the glow (our guess)
BRAIN3D_TRACT_OPACITY = {"working": 0.8, "weakened": 0.6, "lost": 0.3}   # (our guess)
BRAIN3D_BACKGROUND_DIM = 0.35  # generic region-to-region fibres are dimmed by this when tracts are shown (our guess)
BRAIN3D_DIM_OTHERS = 0.12      # opacity factor for everything else when one tract is highlighted (our guess)
BRAIN3D_STIM_TRACT_REACH = 0.3 # a tract "carries" a stimulation if an end region gets >= this field weight (our guess)
BRAIN3D_GLOW_OPACITY = 0.55    # stimulation field glow on the cortex (our guess)
BRAIN3D_VIEWS = {              # camera eye per preset view (scene units; brain cube ~[-0.5, 0.5])
    "three_quarter": (-1.25, 0.65, 0.55), "lateral": (-1.9, 0.0, 0.15), "medial": (1.9, 0.0, 0.15),
    "top": (0.0, -0.01, 2.0), "front": (0.0, 1.9, 0.25), "memory": (1.1, -0.35, -0.2)}
BRAIN3D_COLOR_HEALTHY = "#d6f3ff"  # region colour with no disease
BRAIN3D_COLOR_AMYLOID = "#ffa630"  # blended in by amyloid damage
BRAIN3D_COLOR_TAU = "#c23cff"      # then by tau damage
BRAIN3D_REACTIVATE_MIN = 0.05  # a region is "reactivated" if stimulation moves its amplitude this much closer to
                               # healthy (|untreated - 1| - |treated - 1|, same noise seed) (our guess)
BRAIN3D_COLOR_REACTIVATED = "#39ff7a"  # bright green
BRAIN3D_DEVICE_MAX_MA = 2.0    # scalp device current slider limit, mA (usual tDCS ceiling)

# ---------- Electrodes (device model) ----------
# mA and V/m only map a real device onto the model; the model itself runs in model units (A_MAX_STIM).
DEVICE_MAX_MA = 2.0            # total injected current cap for scalp tDCS/tACS, mA (usual 2 mA ceiling)
ELECTRODE_SIGMA = 0.33         # effective tissue conductivity, S/m (our guess; grey matter ~0.27-0.33)
ELECTRODE_SOFTENING_MM = 10.0  # point source softened as (d^2 + s^2)^1.5: stands in for pad size and skull
                               # smearing (our guess). 0 = bare point source (peak 1.3 V/m on the pial surface)
ELECTRODE_CAL_PRESET = "dlpfc_f3_fp2"  # montage used to set the field's global scale
ELECTRODE_CAL_V_PER_M = 0.4    # its 99th-percentile |E| on the pial surface at 2 mA, V/m. Middle of 0.2-0.55
                               # (Caulfield et al. 2022, 2 mA); one global scale (our choice)
ELECTRODE_E_REF = 0.5          # field that gives full model amplitude A_MAX_STIM, V/m (our guess)
ELECTRODE_FOCUS_FRACTION = 0.6 # region counts as stimulated at >= this fraction of the peak field (Luppi et al. 2026)
ELECTRODE_MAX_TARGETS = MAX_TARGETS  # device plans keep at most this many regions (same cap as the optimizer)
ELECTRODE_SEARCH_MA = (0.5, 1.0, 1.5, 2.0)  # currents tried by plan_to_montage (our choice)
ELECTRODE_SPILL_WEIGHT = 0.25  # plan_to_montage score = fraction achieved - this * off-target amplitude (our guess)
ELECTRODE_RING_SIZE = 4        # HD 4x1: centre electrode + its 4 nearest neighbours as returns
ELECTRODE_PIN_OFFSET = 8.0     # pins drawn this far outside their cortex point, region-table units (visual)
DBS_MAX_MA = 3.0               # single-lead current cap, mA (our guess; ADvance used ~3-3.5 V, ~1 kOhm)
DBS_FALLOFF_MM = 10.0          # DBS field ~ exp(-d / this) between region centres, mm (our guess)
ELECTRODE_FC_REACTIVATE_MIN = 0.02  # pathway "reactivated" if its FC moves this much closer to healthy, same noise
                               # seed (our guess; a 2 mA preset moves its own pathways by at most ~0.05)
ELECTRODE_AMP_REACTIVATE_MIN = 0.05  # region "reactivated" if amplitude moves this much closer to healthy (our
                               # guess; same as BRAIN3D_REACTIVATE_MIN)
BRAIN3D_COLOR_MODE = "ramp"    # "ramp": continuous colour by now/healthy; "bins": the three status colours
BRAIN3D_RAMP = ((0.0, "#ff4040"), (0.4, "#ff5a30"), (0.8, "#ffb020"), (0.9, "#e8e070"), (1.0, "#2ee6d6"))
                               # now/healthy -> colour. Stretched near 1 so the early 1-5% losses show (our guess)
BRAIN3D_DEVICE_GLOW_MIN = 0.4  # device field glow drawn where |E| >= this fraction of its peak (our guess)
BRAIN3D_REACTIVATED_MAX_EDGES = 80  # at most this many reactivated pathways drawn (strongest first) (our guess)

# ---------- 3D brain explorer: visual polish (phase 3; later values override the ones above) ----------
BRAIN3D_DETAIL_EDGES = {"low": 250, "medium": 400, "high": 600}   # background pathways per detail level (our guess)
BRAIN3D_DETAIL_SUBFIBRES = {"low": 1, "medium": 2, "high": 3}     # fewer sub-fibres: background stays subtle (our guess)
BRAIN3D_EDGE_WIDTHS = (0.8, 1.3, 2.0)       # background line widths, weakest / middle / strongest third (our guess)
BRAIN3D_EDGE_OPACITY = (0.08, 0.11, 0.15)   # background opacity when named tracts are shown (our guess)
BRAIN3D_BACKGROUND_DIM = 1.0   # (the opacities above are already the dimmed ones)
BRAIN3D_BACKGROUND_SOLO = 2.6  # background opacity multiplier when no named tracts are drawn (our guess)
BRAIN3D_RAMP = ((0.0, "#ff2a2a"), (0.4, "#ff5a1f"), (0.7, "#ff9a1a"), (0.88, "#ffd700"), (0.96, "#a8f06a"),
                (1.0, "#2ee6d6"))      # % of healthy: red 0 -> orange -> yellow -> green -> cyan 100, stretched near 1
BRAIN3D_RAMP_DESAT = 0.35      # background pathways: ramp colours blended this far toward grey (our guess)
BRAIN3D_CORTEX_HEALTHY = "#5d7391"  # glass cortex colour with no disease (cool grey-blue); warms along the ramp
BRAIN3D_TRACT_CORE_WIDTH = 4.0 # named tract fibre width (our guess)
BRAIN3D_TRACT_HALO_WIDTH = 22  # wide faint line under each tract for the glow (our guess)
BRAIN3D_TRACT_HALO_OPACITY = 0.22  # glow opacity for a working tract (our guess)
BRAIN3D_TRACT_OPACITY = {"working": 0.95, "weakened": 0.9, "lost": 0.6}   # (our guess)
BRAIN3D_TRACT_LABEL_OFFSET = 7.0   # tract name drawn this far outward from the tract midpoint, region units (our guess)
BRAIN3D_NODE_GLOW = (2.4, 0.16)    # region glow sphere: size multiplier and opacity (our guess)
BRAIN3D_VIEW_ZOOM = 0.62       # preset camera eyes scaled by this so the brain fills ~75-80% of the plot (our guess)
BRAIN3D_VIEW_ZOOM = 0.7        # (re-tuned after screenshots: ~80% fill with a margin for rotation)
BRAIN3D_CORTEX_TINT = 0.55     # disease tint on the glass cortex: ramp colour blended this far over the glass (our guess)
BRAIN3D_MEMORY_ZOOM = 1.05     # memory-circuit view: camera distance from its focus point (our guess)
BRAIN3D_GLOW_OPACITY = 0.42    # stimulation / device field glow, lighter so tracts show through (our guess)

# ---------- 3D brain explorer: demo features (phase 4) ----------
BRAIN3D_FLOW_PARTICLES = 6     # signal particles per drawn tract (our guess)
BRAIN3D_FLOW_STEP = 0.045      # fraction of a tract a particle travels per frame at 100% of healthy (our guess)
BRAIN3D_FLOW_SIZE = (1.5, 6.5) # particle size at 0% and 100% of healthy (our guess)
BRAIN3D_ORBIT_FRAMES = 36      # frames for one 360-degree camera orbit (10 degrees each)
BRAIN3D_ORBIT_MS = 110         # ms per orbit / signal-flow frame (our guess)
BRAIN3D_DECLINE_SUBFRAMES = 6  # decline animation frames per 3-year snapshot (particles move between snapshots)
BRAIN3D_FLOW_SIZE = (2.5, 9.0)  # particle size at 0% and 100% of healthy (re-tuned: must stand out from the bundle) (our guess)
BRAIN3D_FLOW_SIZE = (4.0, 13.0) # (re-tuned again after a screenshot: beads must read over the bundle) (our guess)
BRAIN3D_FLOW_SIZE = (5.0, 14.0) # (final after screenshots) (our guess)
BRAIN3D_COMPARE_ZOOM_OUT = 1.3   # compare view: camera distance x this, since each scene is half as wide (our guess)

# Treat tab, plan on a real head (rewire/device_view.py): camera eye (front-left) and how far out it sits.
# 1.3x fits the head and pins at 1280 px wide (Agent A checked; was cut at the edges at 1.0). (our guess)
DEVICE_VIEW_EYE = (-0.75, 1.05, 0.45)
DEVICE_VIEW_ZOOM_OUT = 1.3
