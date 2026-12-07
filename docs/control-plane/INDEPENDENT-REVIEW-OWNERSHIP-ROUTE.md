# Independent Review Ownership Route

**Record:** ARK-GOV-INDEPENDENT-REVIEW-001  
**Status:** PROPOSED — requires independent human review and human merge before it becomes repository policy  
**Baseline:** `main` at `5d60092ab235e49fe59600d9c121b6f2a62c2eba`  
**Scope:** Ownership and routing of independent pull-request review only  
**Authority boundary:** GOV-03 remains unchanged and controlling

## 1. Purpose

Provide a named, auditable human ownership path for independent pull-request review. This route closes the gap between an agent preparing a change and a qualified person independently reviewing the exact proposed commit.

This record does not grant merge authority, alter deployment authority, approve any pull request, or make an agent a reviewer.

## 2. Ownership roles

### Review-route owner — repository administrator

The human GitHub repository administrator is accountable for maintaining the reviewer pool and ensuring that review requests reach an eligible person. The administrator must use GitHub's actual repository access list to identify eligible reviewers; names, teams, permissions, and availability must never be inferred from commit history or invented by automation.

The route owner must:
- maintain a small pool of human maintainers with repository write access;
- ensure at least one eligible reviewer is available for each active work period;
- assign a primary and a backup reviewer through GitHub's review-request mechanism;
- keep service accounts, bots, the PR author, and commit authors out of the independent-review role for that PR;
- escalate an unavailable or conflicted reviewer to another eligible human maintainer.

### Independent reviewer — human maintainer

An independent reviewer must:
- be a human account with repository write access at review time;
- be neither the PR author nor an author/committer of any commit in the proposed PR head;
- have no unresolved conflict of interest for the change;
- inspect the complete diff, changed-file ownership, relevant contracts, and exact-head CI evidence;
- submit a GitHub review on the exact current head SHA.

A review comment, requested-review notification, automated check, or agent-authored assessment is not an approval. The review must be a submitted GitHub review with state `APPROVED` or `CHANGES_REQUESTED`. A comment-only review does not satisfy the approval gate.

## 3. Routing procedure

1. **Prepare:** the PR author/agent publishes the PR and records the exact head SHA, base branch/SHA, changed files, test evidence, and known limitations.
2. **Select:** the repository administrator checks the live collaborator/access list and selects a human maintainer who satisfies the independence rules.
3. **Request:** the administrator requests that person as a reviewer on the PR. If unavailable, the administrator removes the request and selects the backup. Do not substitute a bot or the PR author.
4. **Review:** the reviewer examines the exact diff and evidence, then submits `APPROVED` or `CHANGES_REQUESTED` against the current head.
5. **Revalidate:** immediately before any human merge decision, re-fetch the PR, review submissions, review dismissal/staleness state, required checks, base/head SHAs, mergeability, and applicable branch rules. Any changed head invalidates the prior review for this route and requires a fresh review.
6. **Record:** retain the reviewer login, review state, reviewed head SHA, timestamp, and any requested changes in the PR timeline/evidence record.

## 4. Fail-closed conditions

Set review status to `HUMAN_AUTHORITY_REQUIRED` and stop if:
- no eligible human reviewer can be established from repository access data;
- the reviewer is the PR author or a commit author;
- reviewer identity or permission is uncertain;
- the review is pending, dismissed, stale, comment-only, or attached to a different head;
- required branch rules or approval requirements cannot be read and verified;
- the PR head, base, changed files, or required checks change after review;
- a human stop, conflict, or governance contradiction appears.

Do not self-approve, fabricate an approval, treat a review request as a completed review, or bypass a missing review.

## 5. GitHub enforcement prerequisites

The repository administrator must separately configure and verify repository-level enforcement:
- require at least one approving review before merge;
- dismiss stale approvals when new commits are pushed;
- require approval of the most recent reviewable push where supported;
- require CODEOWNERS review only after a real human-maintained team/owner mapping has been established;
- prohibit bypass of required review and required checks, including administrator bypass where GitHub supports that control.

A CODEOWNERS file or team slug must not be created with guessed identities. The administrator must first establish a real human maintainer group and its membership, then publish the mapping and verify the resulting rule against a test PR. If the repository cannot enforce these controls, report the limitation; this document alone is not enforcement.

## 6. GOV-03 preservation

GOV-03 remains intact:
- all merge execution remains human-only;
- Weaver may assess eligibility under M1–M13 and prepare evidence only;
- independent review is a prerequisite/evidence input, not merge permission;
- agents and automation do not merge, deploy, or accept work;
- deployment and acceptance remain separately human-controlled.

This route does not amend GOV-03, GOV-04, the worker contract, the merge adapter, or any reserved human decision.

## 7. Activation and acceptance

This is a governance proposal, not an active repository control. It becomes policy only after:
1. an independent human reviews this governance PR;
2. a human merges it under the existing human-only merge rule;
3. a repository administrator separately configures the reviewer pool and GitHub enforcement prerequisites;
4. the administrator records evidence that the configured route and rules are operational.

Until all four conditions are evidenced, the route is `PROPOSED`, and missing independent review remains a hard stop.

## 8. Initial measured gap

At authoring time, the repository tree contains no root `CODEOWNERS` or `.github/CODEOWNERS`. The observed `main` branch API response reports `protected: false`. The connected repository interface did not expose collaborator/team membership or branch-protection administration. Therefore no eligible individual or team is named here, and no enforcement change is claimed.

These are explicit activation prerequisites, not grounds to infer or appoint a reviewer.
