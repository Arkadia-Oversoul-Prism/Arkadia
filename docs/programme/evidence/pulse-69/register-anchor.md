# The mid-file register anchor composes with the whole queue

Claim under test: a pulse entry that is *not* an end-of-file append does not conflict with the
twenty-two open heads, because they all append and it does not.

Measured in a detached worktree at this pulse's commit (`73628647`): each head was merged into a
**fresh reset** of that commit, one at a time, so no earlier merge could contribute a conflict.

    clean=22 conflicted=0

A first attempt at this measurement was wrong and is recorded rather than discarded: it merged
`#863`–`#866` into the worktree first and then tested the siblings against the accumulated tree, which
reported `clean=4 conflicted=18`. Those conflicts were real but had nothing to do with the anchor —
they are the stack's appended block against each sibling's appended block, the very conflict class this
pulse exists to measure. The probe had to reset to the commit under test before every merge.
