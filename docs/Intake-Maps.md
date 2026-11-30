# Intake maps

**Maps → Intake** shows two independent, side-by-side maps with RPM rows and
estimated TPS-travel columns. Negative values are displayed explicitly in kPa.
Colors use the existing smooth dynamic palette, legends and update inversion.
This model is enabled only for the validated vehicle context A179 / PROM 5861.
Unsupported contexts remain empty rather than applying 5.7L assumptions to
another engine. `ALDLai.exe --intake` opens this page after normal setup.

- **Intake Depression** = measured MAP − stable engine-off reference pressure.
  Partial-throttle vacuum is intentional. Near verified full opening this
  reflects total inlet-path depression; it cannot locate a particular component.
- **Model Residual** = measured MAP − modeled pressure for TPS/RPM/reference.
  More negative means more vacuum than the declared model predicts. It is an
  estimate, with no established factory fault threshold or healthy baseline.

## Reference and settling

Each live connection session and each imported recording starts without a
pressure reference. Require three consecutive engine-off frames spanning at
least 2.4 seconds: battery 10.5–16V, pressure 80–110kPa with span ≤0.74kPa,
TPS 0.2–1.2V with span ≤0.03V, and consecutive time gaps >0 and ≤3 seconds.
Use median pressure/TPS. Cranking samples do not overwrite a valid reference.
References expire after 30 minutes; reconnect or ECU/PROM change clears them.
No sea-level assumption, observed-WOT maximum, or another file's reference is
substituted. Thus recordings without engine-off data may produce no intake cells.

Admit running samples only with RPM >1000 and <5000, coolant ≥150°F, valid power
and cadence, and estimated TPS travel ≥20%. After a gap or significant transition,
require at least 2.6 seconds of quiet input, with each interval's TPS rate ≤0.15V/s
and RPM rate ≤400RPM/s. Near-full samples (≥85% estimated travel) additionally
require 2.6 seconds in that opening region. These conservative two-interval rules
avoid treating an immediate opening/shift response as steady restriction data.
The coolant threshold is a data filter, not a thermostat specification.

Physical manifold filling is modeled by dP/dt=RT/Vm*(mass_in−mass_out).
For assumed volumes 2–6L and VE 65–90%, a pumping-only 95% settling bound at
3000RPM is approximately 0.05–0.19s. Actual sensor/hose/ECU filtering is unmeasured;
the ≥2.6s gate is conservative relative to the roughly 1.36s ALDL cadence.
The brief November 30 pull does not provide a clean post-shift pair under this
rule. Its absence from a high-throttle cell is expected, not missing log data.

## Reference model v1 (assumptions, not measured hardware)

5.7L four-stroke; VE 0.80 relative to manifold gas density; two 43mm bores;
effective discharge coefficient 0.60; closed shaft angle 8° and full angle 90°;
full TPS voltage 4.60V; effective bypass 40mm²; upstream/manifold temperature 300K.
Closed TPS is measured from that recording's qualifying reference frames.

Let f=clamp((TPS−closed)/(4.60−closed),0,1), θ=8°+82°f.
Effective throttle area is 0.60*[2π(0.043m)²/4]*(1−cosθ/cos8°)+40e−6m².
Engine mass flow is 0.80*0.0057*RPM/120*P/(287.05*300).
The model solves equal engine and compressible-orifice throttle mass flow by
bisection (air γ=1.4, choking ratio about0.5283). It assumes no extra filter loss,
EGR inflow, ram pressure, or pressure-wave tuning. No MAF is measured here.

Worked example: RPM3025, TPS4.411765V, closed0.666667V, reference99.653137kPa
predicts96.95555kPa. Measured94.48708kPa gives −5.16606kPa depression and
−2.46847kPa model residual. Other plausible VE/Cd/temperature/angle assumptions
span the measured pressure, so this is not proof of an abnormally restrictive part.

Reference equations: [MathWorks intake model](https://www.mathworks.com/help/sdl/ref/airintake.html)
and [NASA compressible flow](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/mass-flow-rate-equations/).

## Saved maps and backfill

One atomic JSON file per metric lives beside the EXE, named
`map-a179-5861-intake_depression.json` and `map-a179-5861-intake_residual.json`.
Files carry the model version, assumptions and last reference details. Existing
map types/files are preserved. Values use the same 15-second finite window,
3-second exponential half-life, and fresh-visit replacement after a >10s gap.
Untouched saved cells remain visible before live data arrives. Cell n is the
current visit/window's count, not the total imported-frame count.

Explicit intake-only import:
`python -m g2500_aldl.intake_import --file-list inputs.txt --output fresh-staging`.
The staging directory must not already contain intake maps. Files are processed
chronologically, duplicate file contents are skipped, and raw23-byte values are
redecoded as A179. Every file resets the tracker. Incomplete/other-family logs
are reported without borrowing a reference. Validate staged files and close the
live application before replacing just the intake map files. Raw captures and
the import report stay local and are not committed.

Three inherited full-label UI tests simulate a wide work area so their label
assertions do not depend on the current portrait monitor. The new Intake tab
also has a real narrow-window test for both panels and wrapped, reachable buttons.
