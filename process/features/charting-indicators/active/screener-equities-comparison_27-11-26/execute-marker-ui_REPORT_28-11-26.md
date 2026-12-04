# Task ID
ResumeMarkerUI — RFC-3 persistent marker UI and operation-owned temporary cleanup.

# Outcome
Assigned production source changes applied directly to the parent checkout as explicitly authorized. Review status; no runtime verification or full-feature completion claimed.

# Summary
Added one marker authority provider within each page's existing LiveProvider. Crypto provider encloses BTC and board; equities provider encloses actual board composition. A single always-mounted native modal/list sits outside Regroup and chart-data gates. Revalidation follows existing tick only, without timers, market dataVersion dependence, or per-chart requests. Confirmed authority advances monotonically; request identities reject superseded GETs, mutations invalidate outstanding GETs, and a synchronous busy lock serializes mutation submissions. Conflict authority is adopted only when newer; drafts remain for explicit resubmission. Errors and explicit load retry stay visible. Manual markers project stable ID/kind/exact timestamp through the optional chart read hook. Backend write failures clean only their uniquely created temporary; successful replace relinquishes temporary ownership without touching authoritative data or unrelated temporary files.

# Files changed
- web/components/chart/ChartMarkersProvider.tsx (new)
- web/components/chart/TimeMarkersControl.tsx (new)
- web/app/screener/page.tsx
- web/components/equities/EquitiesScreener.tsx
- web/app/globals.css (appended marker-only block)
- api/data/chart_markers.py (_replace only)
- api/tests/data/test_chart_markers.py (owned failure invariants)
- this report

# Commits
None. No Git/index/branch mutations, publication, providers, credentials, or production startup.

# Tests run
None, as required. Failure assertions were authored before the backend fix; no red/green execution claimed.

# Tests NOT run
Parent integration gates M, W, T, B1 and B2 remain unrun here. M includes api/tests/data/test_chart_markers.py. Added assertions cover replacement failure and fsync failure preserving authoritative bytes/revision, preserving an unrelated same-prefix temporary sentinel, and leaving no operation-owned temporary. Browser proof must exercise reversed GET/mutation/conflict responses, tick-only cross-browser convergence, folds/gaps/precision, 128-marker usability, and native dialog keyboard/focus behavior. Typecheck remains necessary after renderer contract integration.

# Deviations
No branch or draft PR created: the explicit assignment prohibits all Git mutations/publication and authorizes direct scoped parent integration. No provider/control test file was added outside declared ownership. Chart wrappers/Board/renderer were intentionally untouched and remain another slice's responsibility. Existing backend/client/main/ignore integrations were not reapplied. No process/context or registry changes.

# Blockers
None for assigned source implementation. Integrated runtime and independent review evidence remain outstanding, not waived.

# Follow-up
Exact public APIs for subsequent owners:
- ChartMarkersProvider({children: ReactNode}). Mount once inside LiveProvider.
- useChartMarkers(): ChartMarkersState. Requires provider; throws outside scope rather than supplying no-op mutations.
- State: collection: ChartMarkerCollection|null; loading/pending; loadError/mutationError: Error|null; open; contextTitle: string|undefined.
- Actions: openDialog(title?: string): void; closeDialog(): void; retry(): Promise<void>; create(input: Omit<ChartMarkerCreate, 'revision'>): Promise<boolean>; remove(id: string): Promise<boolean>. False means rejected/failed, with no automatic replay. Revision comes from confirmed provider authority; callers do not supply it.
- useUserTimeMarkers(): SimpleLineMarker[]. Optional outside-provider reads return []; inside, entries carry id, kind='manual', exact timestamp, and plain label (or 'Time marker'). Memoized by collection, not dialog/pending state.
- TimeMarkersControl(): mount exactly once per provider, already mounted on both compositions; contains list/dialog/load retry/form.
- AddTimeMarkerButton({symbol?: string,title?: string}): opens that shared dialog with source context; does not infer an instant or alter drafts. Following chart owners add explicit buttons and consume useUserTimeMarkers without fetching.
Form accepts Brussels or explicit UTC local date/time with millisecond precision, counts Unicode code points rather than UTF-16 units, and requires an explicit backend fold choice/resubmission. Full collections disable add but preserve delete access. Mutation failures preserve drafts and list authority. Equities source note now distinguishes perpetual, cash and reconstructed sources instead of claiming all prices are LSE.

# Context cost
Scoped contract/RFC-3/public-contract/source reads and surgical edits only; no broad repository scan, subagents, test/build/lint/formatter execution, or provider activity.
