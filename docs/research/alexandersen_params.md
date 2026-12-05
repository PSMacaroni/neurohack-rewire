# Alexandersen et al. 2023 parameters (for rewire/disease.py)

Source for everything below unless noted: https://pmc.ncbi.nlm.nih.gov/articles/PMC9810432
(J R Soc Interface 2023). Extracted via page fetch; first ~100k of 118k chars read, rest was refs.
Thompson 2020 / Fornari 2019 NOT checked (not fetched); Table 1 of Alexandersen already gives the heterodimer values.
Connectome in paper: 83 nodes, 579 links, Budapest Reference Connectome v3.0 (DTI). Atlas name not stated in text.

## 1. Node model
Hopf normal form with Wilson-Cowan-style sigmoid coupling (NOT Wilson-Cowan). Complex state z = x + i y (x excitatory, y inhibitory).
- dz_i/dt = F(z_i) + kappa * tanh( sum_j w_ij * x_j(t - tau_ij) )          (Eq 2.6)
- F(z) = z (lambda - x^2/a^2 - y^2/b^2) - omega*y*(a/b) + i*omega*x*(b/a)
- a = excitatory semiaxis, b = inhibitory semiaxis. Quote: "The effect these parameters have on the dynamics occur through the sigmoidal coupling function."
- Quote: a, b "do not affect the intrinsic frequency or the location of the Hopf bifurcation".
- Table 2: lambda = -0.01 (text in Sec 4.4 assumes lambda > 0 for oscillation; inconsistent, flag), omega ~ Normal(mean 10 Hz, std 1 Hz) per node, kappa = 5, v_ax = 130 cm/s.
- Delay tau_ij = l_ij / v_ax, discretized into 40 distinct values.
- Noise: NOT FOUND (no additive noise term; randomness = random omega_i and random initial z uniform in unit disc).
- Integration step / DDE solver: NOT FOUND.
- FREQUENCY MECHANISM: intrinsic omega is fixed (10 Hz +/- 1). Slowing is a network effect through the tanh coupling: quote "decreases in the excitatory activity parameter a and increases in coupling strength kappa causes frequency slowing" (Sec 2.4). So lower a (and lower b effects on amplitude/sigmoid drive) shifts the collective peak below omega. Exact frequency-vs-(a,b) formula: NOT FOUND in fetched text.
- Radius-scaled amplitude: oscillation amplitude ~ a in x, b in y, so a drives x output (power/hyperactivity).

## 2. Heterodimer spreading (u,u~ = healthy/toxic amyloid; v,v~ = healthy/toxic tau)
- du/dt   = -rho*sum_j L_ij u_j  + k0 - k1*u - k2*u*u~
- du~/dt  = -rho*sum_j L_ij u~_j - k1~*u~ + k2*u*u~
- dv/dt   = -rho*sum_j L_ij v_j  + k3 - k4*v - k5*v*v~ - k6*u~*v*v~
- dv~/dt  = -rho*sum_j L_ij v~_j - k4~*v~ + k5*v*v~ + k6*u~*v*v~
- Cross term: k6 (toxic amyloid catalyses tau conversion).
- Laplacian (Eq 2.2): L_ij = -w_ij + delta_ij * sum_j w_ij (unnormalized, weighted by w_ij(t)); w_ij(0) = n_ij / l_ij (mean fibre count / mean length).
- Table 1: rho = 1e-3 cm/yr; k0 = 2 M/yr; k3 = 2 M/yr; k1 = 2 /yr; k4 = 2 /yr; k1~ = 1.5 /yr; k4~ = 2.66 /yr; k2 = 2 /(M yr); k5 = 2 /(M yr); k6 = 12 /(M^2 yr).
- Time unit: years; concentration unit "M" (arbitrary).
- Equation index naming (k4,k5,k6 vs the task's k1..k3) is from the paper's two-species table; amyloid = k0,k1,k1~,k2; tau = k3,k4,k4~,k5 (+k6 cross).
- Caution: my fetch restated equations; the tau equations' exact k-index placement should be checked against the PDF before coding.

## 3. Damage and edge decay
- dq_beta/dt = k_beta * u~ * (1 - q_beta);  dq_tau/dt = k_tau * v~ * (1 - q_tau)   (Eq 2.3). Driven directly by toxic concentration.
- k_beta = 1 /(M yr); k_tau = 1 /(M yr).
- Edge decay (Eq 2.4): dw_ij/dt = -gamma * (q_tau_i + q_tau_j). ADDITIVE; fetched text shows NO multiplication by w_ij (so w can in principle go negative; clamp at 0 in code). gamma = 0.2 cm/yr (Table 1).
- da/dt = [ c_beta * q_beta * (a_max - a) - c_tau * q_tau ] * (a - a_min)
- db/dt = - c_beta2 * q_beta * (b - b_min)
- c_beta = 0.8 /yr; c_tau = 1.8 /yr; c_beta2 = 0.4 /yr; delta = 0.95; a_max = 1 + delta; a_min = 1 - delta; b_min = 1 - delta. a(0) = b(0) = 1.
- Threshold noted: R_crit = (a_max - a_min)*c_beta/c_tau, R = q_tau/q_beta, chosen so R_crit <= 1 (check sign convention vs paper).
- Result: amyloid first raises a (hyperactivity, a up to 1.95); tau lowers a toward 0.05 (hypoactivity). Amyloid lowers b.

## 4. Seeding
- Tau: entorhinal cortex (2 tau-seeded nodes per Methods, i.e. presumably left+right).
- Amyloid: "precuneus, isthmus cingulate, insula, medial orbitofrontal and lateral orbitofrontal cortex" -> "12 amyloid-seeded nodes" (5 named regions x 2 hemispheres = 10; remaining 2 NOT FOUND, likely in Methods/supplement; list not given in fetched text).
- Initial: total toxic amyloid 1e-2 M split equally over the 12 nodes; total toxic tau 1e-2 M split over the 2 nodes; healthy u(0)=v(0)=1 M everywhere; q(0)=0.
- Desikan-Killiany naming: NOT FOUND (paper uses 83-node Budapest connectome).

## 5. Protocol
- 30 years integration, neural snapshot every 3 years (0,3,...,30).
- Per snapshot: simulate neural dynamics 20 s, discard first 10 s, use last 10 s of x_i = Re(z_i) sampled at 500 Hz (0.1 Hz resolution).
- Spectrum: scipy.signal.periodogram; alpha power = integral of PSD over 8-12 Hz; peak frequency = argmax PSD within 8-12 Hz. Averaged over 10 realizations.
- Disease ODE solver / dt: NOT FOUND. Neural DDE solver / dt: NOT FOUND.

## 6. Results to reproduce qualitatively
- Biphasic: early hyperactivity (all regions), later hypoactivity.
- Parietal lobe hyperactivates particularly early; occipital later than others; frontal lobe and limbic system hypoactivate earlier than others.
- Parietal and frontal show the most prominent slowing.
- Peak frequency: no numeric Hz drop in text (Fig 5 only). NOT FOUND.
- Gamma: with gamma = 0.2 peak frequency rises near-monotonically (no slowing); quote "oscillatory slowing is only apparent when the axonal degradation caused by tau is kept so low". Fig 5 compares three gamma values (0.2 and smaller, including 0). Slowing therefore needs small gamma; authors attribute slowing to local neurodegeneration (a drop) not connectivity loss. Exact smaller gamma values used for slowing: NOT FOUND beyond 0 and ~0.1.

## 7. Verification (follow-up; same source, PMC9810432 HTML; PDF and Europe PMC blocked: 403 / browser check)
Equations as the fetched text gives them (subscripts reconstructed by the fetcher, constants named exactly as in paper), Sec 2.1.1 eqs 2.1a-d:
- du_i/dt  = -rho sum_j L_ij u_j + k0 - k1 u_i - k2 u_i u~_i
- du~_i/dt = -rho sum_j L_ij u~_j - k~1 u~_i + k2 u_i u~_i
- dv_i/dt  = -rho sum_j L_ij v_j + k3 - k4 v_i - k5 v_i v~_i - k6 u~_i v_i v~_i
- dv~_i/dt = -rho sum_j L_ij v~_j - k~4 v~_i + k5 v_i v~_i + k6 u~_i v_i v~_i
Confirms section 2. Quote: "Here, rho is an effective diffusion constant, the parameters k0 and k3 are production rates."
Table 1 (all confirmed): k0=k3=2 M/yr; k1=k4=2 /yr; k~1=1.5; k~4=2.66; k2=k5=2 /(M yr); k6=12 /(M^2 yr); rho=1e-3 cm/yr; gamma=0.2; c_tau=1.8; c_beta=0.8; c_beta2=0.4; delta=0.95; k_beta=k_tau=1.
- Tau growth check: healthy v* = k3/k4 = 1. Toxic tau linear rate = k5*v - k~4 + k6*u~*v = 2 - 2.66 + 12*u~ = -0.66 + 12*u~. Negative with no toxic amyloid (u~ < 0.055 gives decay), so your reading is correct and consistent with the paper's parameters: tau cannot self-sustain without amyloid. Paper never states this explicitly; the text only has "The latter, synergistic effect induces a linear increase in tau production rate with respect to toxic Abeta" and "Studies also suggest that Abeta facilitates the propagation of pathological tauP". No mention of "autonomous"/"independent" tau growth.
- Where tau first rises: no Braak or temporal-lobe text found. Only: "we seed toxic tauP in the entorhinal cortex"; Fig 2 text "followed at a later stage by pathological tauP spreading from the entorhinal cortices"; initial tau "10^-2 M distributed between the two tau-seeded nodes". The paper does not show/say tau ignites first at amyloid seeds; Fig 2 narrative is amyloid first, tau later from entorhinal. With these parameters tau at the entorhinal seed decays unless local u~ > ~0.055, i.e. amyloid must diffuse in first; this is consistent with the "tau at a later stage" narrative. Final 18k chars (refs) unread.
- rho: one symbol, one Table 1 value, used in all four equations. Not stated explicitly as "same for both", but implied: same rho for amyloid and tau.
