# Register duplication carried inside #880 (pulse 64), not produced by the union

Measured on the composed tree of #863-#883 (kept worktree).

- headings naming pulse 47 in the composed register: 2
- pulses whose heading appears twice in the composed register: 17 -> 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63
- `main` register lines: 1228; `pr/880` register lines: 2414
- occurrences of the pulse-47 block heading in `pr/879` register blob: 0
- occurrences of the pulse-47 block heading in `pr/880` register blob: 1

`git log -S` on the composed tree attributes the second pulse-47 heading to commit
`c5eb6717` (pulse 64, #880). The head is the source: its 1,186-line register append
reproduces earlier pulses' authoritative-state blocks. The append-union resolver applied
that content faithfully; it did not create the duplication. Merging the queue as it stands
therefore yields a register that states pulses 47-63 twice, which is a defect of #880 that
is only observable in the composition.
