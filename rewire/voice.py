"""Unit 10d: ElevenLabs spoken treatment briefing (Best Use of ElevenLabs prize).

Contract:
    briefing_text(patient_id, year, plan, region_names, percent_restored, recall_before, recall_after,
                  audience="clinician"|"patient") -> str          template only, no LLM (accurate + disclosable)
    briefing_from_bundle(bundle, year, audience) -> str           same, from a results/demo/p<id>.json bundle
    synthesize(text, voice_id=None, audience=None) -> Path to mp3    cached by hash of (text, voice, model)
    cached_audio(text, audience) -> Path | None                   the mp3 if it was made before (no network)
    pretty_region(name) -> str                                    "Frontal_Mid_2_L" -> "left middle frontal gyrus"

Two voices: "clinician" (technical, numbers) and "patient" (plain words, for patients and caregivers).
Key: put ELEVENLABS_API_KEY in .env (never commit it). Run scripts/check_elevenlabs.py once to test.
SDK note: written for the `elevenlabs` Python SDK v1+ (client.text_to_speech.convert). If the call
signature changed, check https://elevenlabs.io/docs and fix only this file.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

from . import config
from .types import Plan, Target

load_dotenv(config.ROOT / ".env")

AUDIENCES = ("clinician", "patient", "patient_es")   # patient_es: plain Spanish for patients and caregivers
DISCLAIMER = "This is a research hypothesis from a computer model, not medical advice."
INTRO = ("Welcome to Rewire. This is a simulated brain, eighty regions wired like a real human brain, that develops "
         "Alzheimer's disease over thirty years. For each simulated patient, our optimizer searches for where and how "
         "strongly to stimulate the brain to bring its rhythm and its memory back toward healthy. Start with the 3D "
         "brain, then pick a patient, press Recommend, and listen to the briefing. Everything here is a computer "
         "model and a research idea, not medical advice.")

_PARTS = {   # AAL2 name pieces -> words a listener understands
    "Precentral": "precentral gyrus", "Postcentral": "postcentral gyrus",
    "Frontal_Sup_2": "superior frontal gyrus", "Frontal_Mid_2": "middle frontal gyrus",
    "Frontal_Inf_Oper": "inferior frontal gyrus, opercular part",
    "Frontal_Inf_Tri": "inferior frontal gyrus, triangular part",
    "Frontal_Inf_Orb_2": "inferior frontal gyrus, orbital part", "Rolandic_Oper": "rolandic operculum",
    "Supp_Motor_Area": "supplementary motor area", "Olfactory": "olfactory cortex",
    "Frontal_Sup_Medial": "medial superior frontal gyrus", "Frontal_Med_Orb": "medial orbitofrontal gyrus",
    "Rectus": "gyrus rectus", "OFCmed": "medial orbitofrontal cortex", "OFCant": "anterior orbitofrontal cortex",
    "OFCpost": "posterior orbitofrontal cortex", "OFClat": "lateral orbitofrontal cortex",
    "Insula": "insula", "Cingulate_Ant": "anterior cingulate", "Cingulate_Mid": "middle cingulate",
    "Cingulate_Post": "posterior cingulate", "Calcarine": "calcarine cortex", "Cuneus": "cuneus",
    "Lingual": "lingual gyrus", "Occipital_Sup": "superior occipital gyrus",
    "Occipital_Mid": "middle occipital gyrus", "Occipital_Inf": "inferior occipital gyrus",
    "Fusiform": "fusiform gyrus", "Parietal_Sup": "superior parietal lobule",
    "Parietal_Inf": "inferior parietal lobule", "SupraMarginal": "supramarginal gyrus",
    "Angular": "angular gyrus", "Precuneus": "precuneus", "Paracentral_Lobule": "paracentral lobule",
    "Heschl": "Heschl's gyrus", "Temporal_Sup": "superior temporal gyrus",
    "Temporal_Pole_Sup": "superior temporal pole", "Temporal_Mid": "middle temporal gyrus",
    "Temporal_Pole_Mid": "middle temporal pole", "Temporal_Inf": "inferior temporal gyrus",
}
_METHOD_WORDS = {"global_40hz": "whole-brain 40 hertz stimulation", "precuneus": "precuneus stimulation",
                 "dlpfc": "left prefrontal (DLPFC) stimulation", "no_treatment": "no treatment"}


def pretty_region(name: str) -> str:
    base, side = (name[:-2], name[-1]) if name[-2:] in ("_L", "_R") else (name, "")
    words = _PARTS.get(base, base.replace("_", " ").lower())
    return f"{ {'L': 'left', 'R': 'right'}.get(side, '') } {words}".strip()


def _strength(a: float) -> str:
    return "gently" if a < 0.34 * config.A_MAX_STIM else "moderately" if a < 0.67 * config.A_MAX_STIM else "strongly"


def _spoken_target(t: Target, names: list[str]) -> str:
    verb = "exciting" if t.sign > 0 else "calming"
    wave = {"steady": "with steady stimulation", "10hz": "with a 10 hertz rhythm",
            "40hz": "with a 40 hertz rhythm"}[t.waveform]
    return f"{_strength(t.amplitude)} {verb} the {pretty_region(names[t.region])} {wave}"


def spoken_plan(plan: Plan, names: list[str]) -> str:
    if plan.global_amplitude > 0:
        return "whole-brain 40 hertz stimulation"
    return " and ".join(_spoken_target(t, names) for t in plan.targets)


def briefing_text(patient_id: int, year: float, plan: Plan, region_names: list[str] | None,
                  percent_restored: float, recall_before: float, recall_after: float,
                  audience: str = "clinician") -> str:
    plan_txt = plan.to_text(region_names)
    if audience == "patient":
        return (f"Here is what the model suggests for this simulated patient. {plan_txt} "
                f"In the simulation, this brought brain rhythms about {percent_restored:.0f} percent of the way "
                f"back to healthy, and memory recall improved from {recall_before:.0%} to {recall_after:.0%}. "
                f"This is a research idea tested only in a computer model, not medical advice.")
    return (f"Simulated patient {patient_id}, disease year {year:.0f}. Recommended plan: {plan_txt} "
            f"Simulated outcome: {percent_restored:.0f} percent of the healthy rhythm pattern restored; "
            f"recall overlap from {recall_before:.2f} to {recall_after:.2f}. "
            f"Model-generated hypothesis; doses are in model units, not milliamps.")


def _method_means(rows: list[dict]) -> dict[str, dict]:
    out = {}
    for m in dict.fromkeys(r["method"] for r in rows):
        rs = [r for r in rows if r["method"] == m]
        out[m] = {k: float(np.mean([r[k] for r in rs])) for k in ("J", "D", "recall", "percent_restored")}
    return out


# ---------- Spanish (patients and caregivers) ----------
_PARTS_ES = {   # AAL2 base name -> (article, Spanish name, gender for left/right)
    "Precentral": ("el", "giro precentral", "m"), "Postcentral": ("el", "giro poscentral", "m"),
    "Frontal_Sup_2": ("el", "giro frontal superior", "m"), "Frontal_Mid_2": ("el", "giro frontal medio", "m"),
    "Frontal_Inf_Oper": ("el", "giro frontal inferior, parte opercular", "m"),
    "Frontal_Inf_Tri": ("el", "giro frontal inferior, parte triangular", "m"),
    "Frontal_Inf_Orb_2": ("el", "giro frontal inferior, parte orbital", "m"),
    "Rolandic_Oper": ("el", "opérculo rolándico", "m"), "Supp_Motor_Area": ("el", "área motora suplementaria", "f"),
    "Olfactory": ("la", "corteza olfativa", "f"), "Frontal_Sup_Medial": ("el", "giro frontal superior medial", "m"),
    "Frontal_Med_Orb": ("el", "giro orbitofrontal medial", "m"), "Rectus": ("el", "giro recto", "m"),
    "OFCmed": ("la", "corteza orbitofrontal medial", "f"), "OFCant": ("la", "corteza orbitofrontal anterior", "f"),
    "OFCpost": ("la", "corteza orbitofrontal posterior", "f"), "OFClat": ("la", "corteza orbitofrontal lateral", "f"),
    "Insula": ("la", "ínsula", "f"), "Cingulate_Ant": ("el", "cíngulo anterior", "m"),
    "Cingulate_Mid": ("el", "cíngulo medio", "m"), "Cingulate_Post": ("el", "cíngulo posterior", "m"),
    "Calcarine": ("la", "corteza calcarina", "f"), "Cuneus": ("el", "cúneo", "m"), "Lingual": ("el", "giro lingual", "m"),
    "Occipital_Sup": ("el", "giro occipital superior", "m"), "Occipital_Mid": ("el", "giro occipital medio", "m"),
    "Occipital_Inf": ("el", "giro occipital inferior", "m"), "Fusiform": ("el", "giro fusiforme", "m"),
    "Parietal_Sup": ("el", "lobulillo parietal superior", "m"), "Parietal_Inf": ("el", "lobulillo parietal inferior", "m"),
    "SupraMarginal": ("el", "giro supramarginal", "m"), "Angular": ("el", "giro angular", "m"),
    "Precuneus": ("el", "precúneo", "m"), "Paracentral_Lobule": ("el", "lobulillo paracentral", "m"),
    "Heschl": ("el", "giro de Heschl", "m"), "Temporal_Sup": ("el", "giro temporal superior", "m"),
    "Temporal_Pole_Sup": ("el", "polo temporal superior", "m"), "Temporal_Mid": ("el", "giro temporal medio", "m"),
    "Temporal_Pole_Mid": ("el", "polo temporal medio", "m"), "Temporal_Inf": ("el", "giro temporal inferior", "m"),
}
DISCLAIMER_ES = "Esta es una hipótesis de investigación de un modelo por computadora, no un consejo médico."


def region_es(name: str) -> str:
    """'Temporal_Inf_L' -> 'el giro temporal inferior izquierdo' (article and adjective agree)."""
    base, side = (name[:-2], name[-1]) if name[-2:] in ("_L", "_R") else (name, "")
    art, words, g = _PARTS_ES.get(base, ("la", "región " + base.replace("_", " ").lower(), "f"))
    adj = {("L", "m"): "izquierdo", ("L", "f"): "izquierda", ("R", "m"): "derecho", ("R", "f"): "derecha"}.get((side, g), "")
    if adj:
        words = words.replace(",", f" {adj},", 1) if "," in words else f"{words} {adj}"
    return f"{art} {words}"


def _spoken_target_es(t: Target, names: list[str]) -> str:
    verb = "estimular" if t.sign > 0 else "calmar"
    how = ("suavemente" if t.amplitude < 0.34 * config.A_MAX_STIM else
           "moderadamente" if t.amplitude < 0.67 * config.A_MAX_STIM else "intensamente")
    wave = {"steady": "con estimulación continua", "10hz": "con un ritmo de 10 hercios",
            "40hz": "con un ritmo de 40 hercios"}[t.waveform]
    reg = region_es(names[t.region])
    return f"{verb} {how} {reg}{',' if ',' in reg else ''} {wave}"


def briefing_es(bundle: dict, year: int, names: list[str]) -> str:
    """Plain Spanish for patients and caregivers, same numbers as the English patient briefing."""
    st = bundle["stages"][str(year)]
    targets = [Target(**t) for t in st["plan"]["targets"]]
    if not targets:
        return (f"Para este paciente simulado, con {year} años de enfermedad, el modelo por computadora no encontró "
                f"ningún plan de estimulación mejor que no hacer nada. {DISCLAIMER_ES}")
    opt = _method_means(st["rows"])["optimized"]
    snap = min(bundle["years"], key=lambda y: abs(y["year"] - year))
    top_amy = region_es(names[int(np.argmax(snap["amyloid"]))])
    rec0, rec1 = st["recall_untreated"], opt["recall"]
    if st["recall_healthy"] - rec0 >= config.RECALL_DEFICIT_FLOOR:
        mem = f" En el modelo, la puntuación de memoria pasó de {rec0 * 100:.0f} a {rec1 * 100:.0f} sobre 100."
        mp = bundle.get("memory_picture") or {}
        tr = (mp.get("treated") or {}).get(str(year))
        if tr is not None and mp.get("years"):
            before = min(mp["years"], key=lambda y_: abs(y_["year"] - year))
            if len(before["wrong"]) > len(tr["wrong"]):
                mem += (" Dentro de la red de memoria del modelo, la mayoría de las neuronas que habían perdido un "
                        "recuerdo lo recuperaron.")
    else:
        mem = " En esta etapa, la memoria del modelo seguía casi normal."
    dev = st.get("device") or {}
    dev_txt = (f" En el modelo, unos pocos electrodos sobre el cuero cabelludo podrían aplicar "
               f"{'la mayor parte' if dev['fraction'] >= 0.6 else 'una parte'} de esto." if dev.get("montage") else "")
    plan_txt = " y ".join(_spoken_target_es(t, names) for t in targets)
    return (f"Este es un paciente simulado, con {year} años de enfermedad. La acumulación de proteínas es mayor en "
            f"{top_amy}. El modelo por computadora sugiere {plan_txt}. En la simulación, esto acercó el ritmo del "
            f"cerebro un {max(opt['percent_restored'], 0):.0f} por ciento hacia un patrón sano.{mem}{dev_txt} "
            f"{DISCLAIMER_ES}")


def briefing_from_bundle(bundle: dict, year: int, audience: str = "clinician",
                         region_names: list[str] | None = None) -> str:
    """Spoken briefing for one demo bundle stage. Numbers are means over judge seeds the optimizer never saw."""
    from . import regions
    if audience == "patient_es":
        return briefing_es(bundle, year, region_names or regions.names())
    names = region_names or regions.names()
    st = bundle["stages"][str(year)]
    from .types import Plan as _Plan  # local: keep the module import light
    plan = _Plan([Target(**t) for t in st["plan"]["targets"]], global_amplitude=st["plan"]["global_amplitude"])
    means = _method_means(st["rows"])
    opt = means["optimized"]
    snap = min(bundle["years"], key=lambda y: abs(y["year"] - year))
    top_amy = [pretty_region(names[i]) for i in np.argsort(snap["amyloid"])[::-1][:2]]
    top_tau = [pretty_region(names[i]) for i in np.argsort(snap["tau"])[::-1][:2]] if max(snap["tau"]) > 0.05 else []
    fixed = {m: v for m, v in means.items() if m not in ("optimized", "no_treatment")}
    best_fixed = max(fixed, key=lambda m: fixed[m]["percent_restored"]) if fixed else None
    pid = bundle["patient_id"]
    rec0, rec1 = st["recall_untreated"], opt["recall"]
    memory_matters = st["recall_healthy"] - rec0 >= config.RECALL_DEFICIT_FLOOR

    if not plan.targets and plan.global_amplitude == 0:
        core = "the model found no stimulation plan that beat doing nothing for this patient at this stage."
        if audience == "patient":
            return (f"For this simulated patient, {year} years into the disease, the computer model found no "
                    f"stimulation plan that did better than doing nothing. {DISCLAIMER}")
        return f"Simulated patient {pid}, disease year {year}. Amyloid is highest in the {' and '.join(top_amy)}. " \
               f"After the search, {core} {DISCLAIMER}"

    dev = st.get("device") or {}
    dev_txt = ""
    if dev.get("montage"):
        pos = [n for n, mA in dev["montage"] if mA > 0]
        neg = [n for n, mA in dev["montage"] if mA < 0]
        if audience == "patient":
            dev_txt = (" In the model, a few electrodes on the scalp could deliver"
                       f" {'most' if dev['fraction'] >= 0.6 else 'part'} of this.")
        else:
            dev_txt = (f" A scalp montage, anode over {', '.join(pos)}, return over {', '.join(neg)}, would reach "
                       f"{dev['fraction'] * 100:.0f} percent of the planned strength, as an illustrative mapping.")
    elif dev:
        dev_txt = ("" if audience == "patient" else
                   " No scalp montage reaches these targets in the model; they would need deep stimulation.")

    mp = bundle.get("memory_picture") or {}
    tr = (mp.get("treated") or {}).get(str(year))
    neuro = ""
    if tr is not None and memory_matters and mp.get("years"):
        before = min(mp["years"], key=lambda y_: abs(y_["year"] - year))
        nb, na, n = len(before["wrong"]), len(tr["wrong"]), mp.get("n", 200)
        if nb > na:
            neuro = (f" For one typical memory, the neurons recalling it wrongly fall from {nb} to {na} out of {n}."
                     if audience != "patient" else
                     f" Inside the model's memory network, most of the neurons that had lost one memory got it back.")

    if audience == "patient":
        mem = (f" In the model, the memory score went from {rec0 * 100:.0f} to {rec1 * 100:.0f} out of 100."
               if memory_matters else " Memory in the model was still close to normal at this stage.")
        return (f"This is a simulated patient, {year} years into the disease. Protein build-up is heaviest in the "
                f"{top_amy[0]}. The computer model suggests {spoken_plan(plan, names)}. "
                f"In the simulation, that moved the brain's rhythm about {max(opt['percent_restored'], 0):.0f} "
                f"percent of the way back to a healthy pattern.{mem}{neuro}{dev_txt} {DISCLAIMER}")

    tau = ""                                              # the app shows tau; keep the spoken briefing short
    mem = (f" Recall rises from {rec0:.2f} to {rec1:.2f}; healthy is {st['recall_healthy']:.2f}."
           if memory_matters else " Memory damage is negligible at this stage, so the plan targets rhythm only.")
    cmp_ = (f" The best fixed protocol, {_METHOD_WORDS.get(best_fixed, best_fixed)}, restores "
            f"{fixed[best_fixed]['percent_restored']:.0f} percent." if best_fixed else "")
    return (f"Simulated patient {pid}, disease year {year}. Amyloid is heaviest in the "
            f"{top_amy[0]}.{tau} The model recommends {spoken_plan(plan, names)}. "
            f"On noise the optimizer never saw, this restores {opt['percent_restored']:.0f} percent "
            f"of the healthy rhythm pattern.{mem}{neuro}{cmp_}{dev_txt} Doses are in model units, not milliamps. {DISCLAIMER}")


def voice_for(audience: str | None) -> str:
    if audience in ("patient", "patient_es"):            # eleven_multilingual_v2: the same voice speaks Spanish
        return os.getenv("ELEVENLABS_PATIENT_VOICE_ID") or config.ELEVEN_PATIENT_VOICE_ID
    return os.getenv("ELEVENLABS_VOICE_ID") or config.ELEVEN_DEFAULT_VOICE_ID


def _audio_path(text: str, voice_id: str, model_id: str) -> Path:
    key = hashlib.sha1(f"{voice_id}|{model_id}|{text}".encode()).hexdigest()[:16]
    return config.AUDIO_DIR / f"{key}.mp3"


def cached_audio(text: str, audience: str | None = None, model_id: str = config.ELEVEN_MODEL_ID) -> Path | None:
    p = _audio_path(text, voice_for(audience), model_id)
    return p if p.exists() else None


def has_key() -> bool:
    return bool(os.getenv("ELEVENLABS_API_KEY"))


def synthesize(text: str, voice_id: str | None = None, model_id: str = config.ELEVEN_MODEL_ID,
               audience: str | None = None) -> Path:
    voice_id = voice_id or voice_for(audience)
    out = _audio_path(text, voice_id, model_id)
    if out.exists():
        return out                                    # cached: costs no credits
    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY missing: copy .env.example to .env and paste your key")
    from elevenlabs.client import ElevenLabs
    client = ElevenLabs(api_key=api_key)
    audio = client.text_to_speech.convert(voice_id=voice_id, model_id=model_id, text=text,
                                          output_format="mp3_44100_128")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")                    # never leave a half-written mp3 in the cache
    with open(tmp, "wb") as f:
        if isinstance(audio, (bytes, bytearray)):
            f.write(audio)
        else:
            for chunk in audio:
                f.write(chunk)
    tmp.replace(out)
    return out
