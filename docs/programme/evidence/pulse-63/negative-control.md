# Pulse 63 — live negative control

The pre-repair shape was restored in the real module, not a fixture.

Planted in `src/lib/services/assets.ts` (`createAsset`):

```ts
const divisionId = data.divisionId;
if (data.divisionId) await assertDivisionAccess(actor, data.divisionId, "WRITE");
```

Replacing:

```ts
const divisionId = await resolveRecordDivision(actor, data.divisionId, "WRITE");
```

## Measured red

`node --import tsx --test --test-concurrency=1 tests/atomicity/record-ownership.test.ts`
-> **6 failed, 2 passed**. The two that reddened:

- `the operations manager cannot create an asset with no division`
- `the rule closes every ownerless write path, leaving no unowned row behind`

`node --import tsx --test tests/unit/record-ownership-paths.test.ts`
-> **4 passed, 1 failed**:

- `every creation site for a nullable-division model resolves its owner`

The seven other atomicity nodes and four other structural nodes stayed green, so
the detectors name the defect rather than the file.

## Restored

`src/lib/services/assets.ts` restored byte-identically —
`sha256 3c57854e241c69518092a5217efe0a708cbf572566b87a788f85113ff2668bb8`
before and after. Suites returned to `8 -> 7 passed / 0 failed` (atomicity) and
`5 passed / 0 failed` (structural), `10 passed / 0 failed` across both unit files.
