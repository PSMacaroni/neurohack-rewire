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
DT_MS = 0.1                    # integration step
SIM_SECONDS = 10               # simulated activity per run
TRANSIENT_SECONDS = 2          # dropped before readouts
FS_OUT = 500                   # Hz, downsampled output (Alexandersen used 500 Hz)
ALPHA_TARGET_HZ = 10.0
ALPHA_SD_HZ = 1.0              # per-region intrinsic frequency spread (Alexandersen)
HOPF_A = -0.02                 # bifurcation parameter (our guess): damped, noise-driven
SIGNAL_V_M_PER_S = 1.3         # 130 cm/s conduction (Alexandersen) -> 1.3 mm/ms
K_GL_SWEEP = [0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]  # (our guess) range for 1f
K_GL = None                    # fill in after the 1f sweep
SIGMA_OU = 0.02                # noise level (our guess), tune in 1d
T_SIM_SECONDS = None           # fill in after 1g timing: seconds per simulation

# ---------- Unit 2: disease engine ----------
YEARS = 30
YEAR_STEP = 3                  # brain sim snapshot every 3 years -> 11 snapshots
DISEASE_DT_YEARS = 0.01
# Spreading (heterodimer). Copy from Alexandersen/Goriely tables if available.
K0, K1, K1_TOXIC, K2, K3 = 1.0, 1.0, 0.5, 1.0, 1.0   # (our guess), needs K2*K0/K1 > K1_TOXIC
RHO = 0.1                      # spread speed (our guess) - tune so tau covers brain by ~yr 20-25
SEED_FRACTION = 0.01           # toxic seed as fraction of healthy level
# Damage -> parameters (Alexandersen et al. 2023)
C_BETA = 0.8
C_TAU = 1.8
C_BETA2 = 0.4
GAMMA_EDGE = 0.2
A_MAX, A_MIN = 1.95, 0.05      # 1 +/- 0.95
B_MIN = 0.05
K_BETA_DAMAGE = 1.0            # (our guess) tune: seed damage ~0.5 near year 10
K_TAU_DAMAGE = 1.0             # (our guess)
ACTIVITY_DEPENDENT = False     # 2j stretch (de Haan)
ACTIVITY_ETA = 1.0

# ---------- Unit 3: readouts ----------
WELCH_NPERSEG = 1000           # 2 s windows at 500 Hz -> 0.5 Hz resolution
PEAK_SEARCH_HZ = (4.0, 14.0)
ALPHA_BAND_HZ = (8.0, 12.0)
D_WEIGHTS = (1 / 3, 1 / 3, 1 / 3)  # peak, power, FC (our guess)
NOISE_FLOOR_D = None           # fill in after 3i

# ---------- Unit 4: memory layer ----------
HOP_N = 200
HOP_P = 20
HOP_T = 0.3                    # temperature (our guess) -> healthy recall ~0.95
HOP_LAMBDA = 0.8               # max fraction of synapses deleted at full damage (our guess)
HOP_KAPPA = 1.0                # compensation gain from stimulation (our guess)
HOP_CUE_FLIP = 0.2
HOP_SWEEPS = 20
HOP_SEEDS = 3
MEMORY_REGIONS = ["Hippocampus_L", "Hippocampus_R", "ParaHippocampal_L", "ParaHippocampal_R"]

# ---------- Unit 5: stimulation ----------
A_MAX_STIM = 1.0               # model units; calibrate in 5c
MAX_TARGETS = 2
WAVEFORMS = {"steady": 0.0, "10hz": 10.0, "40hz": 40.0}
DEVICE_MODES = ("tdcs_tms", "dbs")
SPILLOVER_FRACTION = 0.3       # 5e stretch (our guess)

# ---------- Unit 6: optimizer ----------
LAMBDA_E = 0.1                 # energy (our guess)
LAMBDA_S = 0.05                # target count (our guess)
LAMBDA_R = 1.0                 # recall (our guess)
SCAN_AMPLITUDE_FRACTIONS = (0.25, 0.5, 1.0)
TOP_K_REGIONS = 15
OPTUNA_TRIALS = 150
OPTUNA_TRIALS_LIGHT = 60       # cohort labeling
OPTUNA_STARTUP = 20
RECHECK_TOP_N = 3
RECHECK_SEEDS = 3

# ---------- Unit 7: cohort ----------
COHORT_SIZE = 200
COHORT_STAGES = (12, 18)
SPLIT = (0.70, 0.15, 0.15)
VARIATION = {                  # +/- fraction, all (our guess)
    "rho": 0.30,
    "c_beta": 0.20, "c_tau": 0.20, "gamma": 0.20,
    "k_beta": 0.20, "k_tau": 0.20,
}
CONN_NOISE_SIGMA = 0.2

# ---------- Unit 10: voice ----------
ELEVEN_MODEL_ID = "eleven_multilingual_v2"
ELEVEN_DEFAULT_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"  # change to any voice in your library
