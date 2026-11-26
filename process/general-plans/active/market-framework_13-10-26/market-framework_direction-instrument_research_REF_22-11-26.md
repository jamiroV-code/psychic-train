# Direction instrument — research and design recommendation

## 1. Decision boundary

**Recommend an ivory engraved astrolabe plate with one dominant CYCLE rule, one grouped three-track horizon assembly, and a separate lower PERP seal.** This is a design recommendation, not user approval or a production trading model. The parent owns the implementation plan and prototype evaluation.

The final owner-form clarification (`direction-instrument-final-layers.md`) takes precedence over earlier brief wording. The confirmed temporal structure is **CYCLE (broadest) → grouped HTF / MTF / LTF context → PERP (shortest trigger)**, not three dimensions HTF→MTF→LTF and not five independent lanes. These are three temporal layers containing five named readings—not three equal gauges, five peer cards, or a combined market score. Bullish CYCLE adds bullish context to all three horizons; it does not force all three to read Bullish. Horizon-specific inputs remain isolated. **Perp changes its own lowest band only; it never rewrites confirmed Cycle, HTF, MTF or LTF readings.** Earlier “Perp influences LTF” wording must not become an invented upward score adjustment. Numerical coupling, bearish symmetry, thresholds, Perp mappings and any automatic context gate remain unapproved.

**Evidence labels:** [SOURCE] describes inspected reference material; [CONTRACT] comes from the shared brief as superseded by the final layer clarification; [INFERENCE] is a proposed design consequence. Neither historical instruments nor accessibility guidance validates market behavior.

## 2. What the three images actually contribute

| Inspected local reference | Useful evidence | What not to borrow |
|---|---|---|
| image1 — `pasted-image-dd9e97526d8523bc.png` | [SOURCE] Nested astronomical rings, a readable circular boundary, radial divisions and repeated orbital motifs establish layered depth without cards. | Literal moon phases, zodiac glyphs and seasonal notation. These would suggest an astronomical/financial cycle correspondence the user has not supplied. The gold-on-dark photographic treatment is not the preferred rendering. |
| image2 — `pasted-image-5f70cb460a71f282.png` | [SOURCE] Pale physical barometer face, dark pivoted indicator and differently shaped hands demonstrate instrument identity and legible foreground/background separation. | Dense pressure graduations, tiny curved explanatory type, reflections, brass realism, and ambiguous multiple-hand roles. A historical measurement scale is not evidence for quantitative direction angles. |
| image3 — `pasted-image-3c9aa266863c4cba.png` | [SOURCE] Decisive monochrome engraving: concentric borders, alternating heavy/light strokes, open latticework, long tapered pointers and restrained ornamental geometry. This is the principal style reference. | Its full density, long circular inscription, Roman-numeral clock scale, zodiac belt and sun/moon narrative. Copying all of these would obscure categorical readings and falsely imply timekeeping or astrology. |

[INFERENCE] Preserve image3's **line hierarchy and negative space**, image2's **needle readability**, and image1's **layering**. Do not reproduce an antique object or use its artwork as a texture asset.

## 3. External evidence and its limits

- **[S1: Whipple Museum — Parts of an Astrolabe](https://www.whipplemuseum.cam.ac.uk/explore-whipple-collections/astronomy/medieval-astrolabe/parts-astrolabe)** [SOURCE]: the mater is the body; the plate carries a projection; the cut-out rete carries labelled star pointers; a rotating rule relates positions to the limb. [INFERENCE]: borrow body/plate/open overlay/rule as a visual construction vocabulary. Do not claim this UI performs astronomical calculation, and do not call a front pointer an alidade: Whipple locates the sighting alidade on the back.
- **[S2: NN/G — Dashboards: Making Charts and Graphs Easier to Understand](https://www.nngroup.com/articles/dashboards-preattentive/)** [SOURCE]: length and 2D position support quantitative comparison better than angle/area; shape and proximity support categorical grouping; color should reinforce other cues. [INFERENCE]: use categorical named stops and exact text, not a continuous score dial. This recommendation deliberately limits, rather than ignores, the gauge metaphor.
- **[S3: Carbon — Motion](https://www.carbondesignsystem.com/building-blocks/foundations/motion/overview)** [SOURCE]: productive motion is subtle and task-focused; expressive motion is occasional; easing should not distract; equivalent static communication is necessary. [INFERENCE]: finite indicator changes, a short optional owl reveal, and immediate settled reduced-motion states—not an idle animated instrument.
- **[S4: W3C — Contrast Minimum](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)** [SOURCE]: normal text requires 4.5:1 at AA; thin/ornate strokes can look weaker despite nominal contrast. The brief's primary-text target of 7:1 is stricter than that AA minimum.
- **[S5: W3C — Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)** [SOURCE]: meaningful graphics and identifying control/state cues require 3:1 against adjacent colors; particularly thin lines are discouraged.
- **[S6: W3C — Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html)** [SOURCE]: equivalent functionality must be available without pointer input or timed keystrokes.
- **[S7: W3C — Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html)** [SOURCE]: non-excepted vertical content must reflow at a width equivalent to 320 CSS px. A diagram exception does not excuse surrounding text/control overflow. The explicit prototype checkpoint remains 375 px; meeting it alone is not a WCAG conformance claim.
- **[S8: W3C — Target Size Enhanced](https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html)** [SOURCE]: 44×44 CSS px is the enhanced AAA target criterion, subject to exceptions—not the WCAG 2.2 AA minimum. The brief independently requires at least 44 px native control targets.

## 4. Three concrete visual options

| Option | Actual composition | Strength | Trade-off / decision |
|---|---|---|---|
| **A. Layered engraved astrolabe — recommended** | Large ivory plate; broad outer CYCLE rule; three finer labelled HTF/MTF/LTF hands ending on separate concentric tracks; PERP cartouche below the pivot/plate. An adjacent engraved dependency key explains the graph. | Closest to image3; three temporal layers are spatially apparent; endpoints remain distinguishable when horizons agree. | Requires disciplined ornament and explicit dependency text. Shared circular geometry alone does not prove upstream influence. |
| **B. Barometer with a horizon inset** | Dominant CYCLE dial above; one smaller inset containing the grouped three horizon hands; lower PERP seal following the timeframe-context layer. | Strong broad-to-short hierarchy, fewer crossing lines; borrows image2's mechanical clarity. | Risks reading as two unrelated instruments and looking photographic/generic. Needs an explicit shared frame and context bridge; less faithful to image3's integrated engraving. |
| **C. Engraved sector triptych** | One broad CYCLE arch, a single bracket containing three small categorical horizon sectors, and a bottom PERP seal. | Clearest track separation and compact mobile layout; no common-pivot occlusion. | Most likely to regress into a dashboard of equal gauges. Less astrolabe-like; repeated sectors consume space for little information. Keep as a fallback only if A fails readability evaluation. |

[INFERENCE] Choose **A**, with an always-visible HTML ledger and dependency key. Do not choose A merely because it is decorative: it must pass same-state overlap and mobile scenarios below. No option encodes an approved numeric quantity.

## 5. Precise hierarchy and engraved grammar

**Layer 1 — CYCLE / broad regime.** Largest label, widest rule silhouette, longest reach to an outer categorical track. Stops are **Bear / Bull** only; no invented neutral Cycle. A nearby inscription says “Broad regime context for all three horizons.” Size and reach stay constant across states: **broadness denotes scope, not weight, confidence, duration remaining, or strength**.

**Layer 2 — HORIZONS / grouped HTF · MTF · LTF.** One title and enclosing track family; order broad-to-short consistently in the ledger. Each horizon has a fine but substantial hand, its own terminal track, a printed name and distinctive terminal geometry (for example HTF diamond, MTF fork, LTF open arrow). Each track uses the same categorical order **Bearish / Neutral / Bullish**. All three may share one category without merging into a single reading. Shape identifies the horizon; status words identify the reading. Selection adds an outline/underline and readable explanation, not color alone.

**Layer 3 — PERP / shortest trigger.** Separate inner or bottom seal, not another equal radial horizon. Recommended lower cartouche leaves the central pivot uncluttered and gives “No confirmed perp reading” enough space. It follows the timeframe-context layer and is associated with the shortest/near-term context; there is no upward arrow into LTF. A positive demo is labelled **“Fictional signal A — illustrative only”**, not a production state, order, or rule. No default neutral Perp.

[INFERENCE] Use a restrained mater-like double boundary, sparse open rete-like lattice, and small deterministic rosette/hatch accents outside reading paths. Reserve blank paper around endpoints, labels and the pivot. Avoid score-like evenly numbered ticks, degree readouts, progress fills and scale gradients. Use fixed named detents: intermediate animation positions are only travel, never intermediate market values.

Prefer paper `#f5f1e7`, ink `#17232e`, secondary `#37444d`, restrained navy `#32425a`, inside shell `#0c0f14` with text `#f2f4f8` and secondary `#c2cbd8` [CONTRACT]. These are candidate pairs, not measured compliance results. Parent must measure actual adjacent pairs, focus rings and pending marks: primary ≥7:1, secondary ≥4.5:1, essential silhouettes/controls ≥3:1. Use solid strokes for essential marks; low-contrast hatch is decoration only. No texture images, external fonts, neon or heavy libraries.

## 6. Make dependencies visible without fabricating mathematics

[INFERENCE] Keep a small directed key visible beside/below the plate: **“CYCLE regime/bias → HTF · MTF · LTF context → PERP shortest trigger.”** Label the second connection **“Context order only — model gating not defined.”** The first branches to all three horizons, reflecting the confirmed bullish-bias intent without quantifying it. The second shows the confirmed broad-to-short reading direction, not an implemented calculation or automatic gate. Equal connector widths carry no weight information. Spatial nesting is not a substitute for this key. No Perp→LTF adjustment arrow, reverse arrows, horizon-to-horizon arrows, or global average.

Selecting a horizon reveals three separate text rows: **own-input baseline**, **confirmed Cycle context**, **displayed categorical reading**. The Perp detail separately names **near-term timeframe context** and **Perp sample/status**, with “Context-to-trigger model rules not defined.” Do not insert Perp as an arithmetic contributor to confirmed LTF. Do not show a plus equation, percentages, “contribution bars,” or a decomposition that implies known arithmetic. Missing real logic is stated as **“Production mapping not defined.”**

A synthetic fixture may illustrate a bullish Cycle making horizon context more bullish while a horizon remains Bearish; caption both baseline and after-context labels as **authored examples, not computed outcomes**. A category need not move for the dependency to exist. Use pre-authored scenario states rather than a pretend weighting formula. A Perp-only fixture changes only its own lowest-band sample/status and explanation; confirmed Cycle, HTF, MTF and LTF readings and their provenance remain unchanged. A horizon-own-input-only fixture changes that horizon alone; do not automatically gate or regenerate a Perp signal. No feedback loop.

When Cycle is pending, only its proposed marker is pending; downstream confirmed readings/provenance remain unchanged. Do not stage a sweeping cascade that appears to accept a proposal automatically. After explicit **demo** acceptance, update affected fixture context coherently; unchanged horizon categories stay still.

## 7. State grammar: reading and validity are different

| State | Instrument behavior | Required HTML wording / provenance |
|---|---|---|
| Confirmed | Solid identified hand at a named stop. | Reading, confirmation/as-of time and input context. Synthetic labels remain prominent. |
| Pending, prior confirmed exists | Keep solid prior hand; add a dashed, full-contrast target marker labelled “Proposed.” A ghost is distinguished by stroke pattern/shape, not faint opacity. | “Confirmed: …; proposed: …; not accepted.” Separate “Accept sample” and “Keep confirmed” controls. No timeout acceptance. |
| Pending, no prior confirmed | No solid current hand; proposed marker only. | “No confirmed reading; proposed ….” Never display the proposal as the current value. |
| Missing | Suppress active hand or park it in a labelled non-scale dock; do not animate through Neutral to signify missingness. | “Missing — no confirmed reading.” For Perp cold start: **“No confirmed perp reading.”** |
| Conflict | Suppress/park the current unresolved indicator outside category stops. Do not average opposing inputs. | “Conflict — no resolved current reading”; identify conflicting evidence in the detail view. Any last historical reading is explicitly separate, not a live fallback. |
| Stale | Retain last confirmed position without a false refresh or pulse. | “Stale — last confirmed [reading], as of [date/time + zone].” Date and stale text stay visible. |

[CONTRACT] Missing/conflicted is never Neutral/zero; stale is not missing. [INFERENCE] Preserve dependency provenance: if a horizon's prior reading used an older Cycle, show that dated context rather than relabelling it as newly computed. Missing/conflicting upstream inputs do **not** authorize a made-up baseline-only production fallback. Whether downstream computation blocks or retains dated prior readings is an unresolved rule; a demo must name the situation instead of silently presenting a fresh result.

Perp feed approval and explicit Perp confirmation are separate ingestion/confirmation prerequisites [CONTRACT], **not** an approved automatic timeframe-to-Perp trading gate. Do not add a second framework confirmation, infer feed approval from a displayed sample, or imply that a demo acceptance authorizes production ingestion. The prototype can display an explicitly fictional eligible sample; it cannot decide actual feed eligibility or context-based signal gating.

## 8. Occlusion, precision and metaphor safeguards

- **Angle as fake precision:** no degrees, probabilities, smooth strength scale or values between categories. If future quantitative evidence is approved, use an appropriate exact/linear view rather than retrofitting it into ornamental angles [S2].
- **Arrow size as hidden weighting:** fixed Cycle silhouette plus scope explanation; never enlarge a bullish pointer, animate amplitude as strength, or sum hand lengths.
- **Occlusion:** terminal tracks separate co-directional endpoints; keep broad Cycle behind finer foreground hands and reserve paper separation around crossings. Direct labels/HTML ledger remain visible even when stems align. Do not randomly spread categories or jitter hands to make them legible.
- **Moon imagery as a market claim:** no moon-phase progression, zodiac calendar or sun orbit standing in for “Cycle.” A decorative rosette must not function as an unexplained countdown.
- **Color-only interpretation:** every category/status is written; every horizon is named and shaped; pending has dashes and text. Grayscale must preserve the graph, reading and validity state.
- **Antique density:** engraving is not permission for tiny type. Decorative ticks must not resemble an undisclosed measurement scale; circular micro-inscriptions carry no essential content.

## 9. Keyboard, mobile and motion behavior

[INFERENCE] Keep real HTML buttons/selects for scenario selection, selecting all five readings, accepting/keeping a pending sample and replaying motion. Buttons use native Enter/Space, selects their platform conventions; Tab order follows CYCLE → grouped HTF/MTF/LTF → PERP → details/actions. No needle dragging or Canvas hit-testing is required to operate the study. Focus remains visible and stable after changes; selecting a lane is not accepting it [S6].

Provide an always-visible semantic HTML ledger covering all five readings, their validity, dates, dependencies and proposals—not just Canvas fallback text or hover tooltips. Canvas may be redundant to that ledger; avoid duplicate screen-reader narration. Announce a concise completed user-triggered state change, not every animation frame. Clearly associate each selected lane's explanation with its control.

At **375 CSS px**, stack plate, dependency key, ledger and controls; allow vertical scrolling. Shrink decoration before data: any essential plate label rendered below 14 px must move to the HTML legend. Use at least 44×44 px control targets, with no overlapping hit regions. Do not scale an entire desktop panel and its text together. Parent should additionally evaluate 320-CSS-px-equivalent reflow and zoom before claiming accessibility compliance [S7–S8].

Motion clarifies an actual sample change; it does not simulate streaming markets. Proposed productive hand travel: roughly 240–400 ms with smooth deceleration, no oscillation or strength-signalling overshoot; these durations are design inference informed by Carbon, not a measured requirement [S3]. Keep exact categorical text authoritative during travel; do not announce intermediate bearings. Owl replay reuses the existing authored owl geometry, blink and finite 2-degree tilt/settle sequence [CONTRACT], without claiming this research inspected its implementation. Use Canvas/HTML transforms, not animated SVG. No random per-frame sketch jitter, spinning rings, idle animation loop or decorative ticking.

Reduced motion settles immediately to the same informational state with a static owl. Switching the preference during a run must cancel motion and settle; turning it off must not auto-replay. Replay never changes any reading, proposal or approval state. Rapid scenario changes must not let an earlier animation overwrite the latest selection.

## 10. Unresolved production-rule questions

These require explicit model/domain decisions; the prototype must not answer them implicitly:

1. Exact Cycle definition, source, confirmation lifecycle and Bull/Bear classification; whether bearish influence is symmetric is unknown.
2. Exact HTF/MTF/LTF durations, horizon baseline inputs and their independent update/confirmation rules.
3. How confirmed Cycle modifies each baseline: weights, mapping, thresholds, saturation, categorical boundaries and whether/how category changes occur. No default equal weighting.
4. Actual Perp output schema/ranges, meaning and expiry; whether/how timeframe context gates or informs a Perp model, and how a shortest-term trigger maps to a named state/action. No automatic gate or upward LTF rewrite is approved. “Fictional signal A” is not a schema decision.
5. Feed-approval authority versus Perp-confirmation authority, ordering and revocation behavior; no extra framework acceptance gate.
6. Staleness thresholds per input; timestamp/time-zone policy; mixed-age dependencies and whether stale/missing/conflicting upstream context blocks a new horizon result.
7. Conflict resolution, provenance requirements, concurrent updates and which dependency version a confirmed result binds to. No averaging by default.
8. History/audit persistence and refresh semantics. There is no approved backend implementation, feed integration or history migration in this design study.

None authorizes trading actions, sizing, leverage, confidence/edge claims or a combined score.

## 11. Acceptance scenarios for the parent's plan

These are proposed review/check scenarios, **not checks exercised by this research**.

| Scenario | Observable pass condition |
|---|---|
| Initial / cold-start Perp | Persistent “Illustrative / no live data / no approved weights”; Perp says “No confirmed perp reading,” with no neutral or positive default. Any other example reading is explicitly synthetic. |
| Hierarchy and dependency recognition | Viewer can identify broad Cycle, one grouped three-horizon context assembly and shortest Perp layer, in that broad-to-short order. Cycle bias branches to all three horizons; timeframe→Perp connection is explicitly context order, not an implemented gate. No Perp→LTF score arrow, overall score or feedback loop. |
| Bullish Cycle context | Authored example exposes own baseline and bullish Cycle context for each horizon; at least one example demonstrates that bullish context does not compel a Bullish result. No displayed weight/formula. |
| Influence isolation | Perp-only fixture changes no Cycle/HTF/MTF/LTF confirmation or provenance. A horizon-own-input fixture changes no sibling horizon and does not automatically gate/regenerate Perp. Perp's separate detail explains near-term context without claiming an approved numerical mapping. |
| Pending Cycle | Solid confirmed hand and downstream confirmed values stay unchanged while dashed proposal is visible. “Keep confirmed” leaves them unchanged; only explicit “Accept sample” adopts the authored fixture. No autoaccept or real approval implied. |
| Missing / conflict / stale | Missing/conflict parks or suppresses the applicable hand, never selects Neutral. Stale preserves dated prior reading. Upstream problems are named, not masked by a fresh invented result. |
| All horizons share one category | All three identities/endpoints and exact HTML readings remain distinguishable; broad Cycle does not hide them. No random offset or jitter changes categorical meaning. |
| Keyboard and nonvisual use | All controls work without Canvas/pointer input, visible focus is retained, and ledger/detail text exposes every reading, proposal, date and dependency. No tooltip-only evidence. |
| Mobile and contrast | At 375 px no horizontal overflow or essential sub-14-px labels; ≥44 px native control targets. Parent measures required contrast against actual adjacent surfaces, including ghosts/focus. Grayscale retains meaning. |
| Motion lifecycle | Replay is finite and does not mutate data; idle schedules no animation frames. Reduced motion before and during replay yields the same settled reading/static owl. Rapid changes end at the latest state. |
| Prototype safety boundary | No API/network calls, external assets/fonts, provider/media calls, storage/history writes or live integration. Sample acceptance remains local to the illustrative study. |

**Suggested verification observables, not an assertion of implemented hooks:** the brief requires `window.instrumentDemo.getState()` plus deterministic frame/render sampling or equivalent. Parent should require returned confirmed/proposed readings, validity/as-of provenance, selected scenario, dependency context, reduced-motion state and animation activity to be inspectable; sample start/mid/settled frames without changing the semantic reading. The prototype author must name its actual sampling/settling helpers. Compare isolated fixtures through these hooks and the HTML ledger; do not infer correctness from a screenshot alone.

**Research completed:** inspected the shared brief, the superseding final-layer clarification, all three local images, and linked source sections above. No prototype interaction, contrast measurement, builds, tests, repository edits, model validation or production-rule approval performed. Only this research artifact is authored.
