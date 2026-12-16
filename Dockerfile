# Build the one Arkadia application into the canonical Render image.
#
# The canonical shell is the Arkadia Console (web/arkadia_console). It builds ONE
# bundle that serves the product at the origin root *and* the operator surface at
# /operator and the external N-ATLaS tester at /n-atlas-lab — those are routes of
# this application, not mounts of a second one.
#
# Two frontends are deliberately NOT built:
#   * the retired Prism UI, archived under archive/frontend/arkadia-prism;
#   * the former standalone operator application (web/console), whose capabilities
#     were migrated into web/arkadia_console's route hierarchy. Its source is
#     retained for a reversible retirement, but it is no longer part of the image.
FROM node:24-bookworm-slim AS frontend-build

WORKDIR /build

# The one application: shell, Arkana, Solariun, Engineering Lab, SolSpire,
# Knowledge OS, Weaver, About, the Operator surface and the N-ATLaS tester.
#
# The retired Prism UI is archived under archive/frontend/arkadia-prism and is
# intentionally NOT built. See that directory's README for recovery.
COPY web/arkadia_console/ ./web/arkadia_console/
RUN npm install --global pnpm@10.26.1 \
 && cd web/arkadia_console \
 && pnpm install --frozen-lockfile \
 && pnpm run build


FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Baked source revision for the read-only GET /api/version endpoint (ADR-016).
#
# Empty by default, and NOT supplied by any repository build path: the only
# docker build in this repository (.github/workflows/n-atlas-developer-lab.yml,
# job "Build canonical Render image") runs `docker build --pull -t <tag> .`
# with no --build-arg. So this build argument is inert unless a build supplies
# it explicitly; at runtime on Render the reported revision comes from the
# provider-injected RENDER_GIT_COMMIT.
#
# The empty default is also load-bearing: an empty or absent value is classified
# as absent metadata and falls through to the provider commit instead of being
# mistaken for a revision. If a future build does bake a revision here and it
# disagrees with the provider commit, GET /api/version reports
# revision_conflict: true rather than silently preferring the baked value.
ARG ARKADIA_SOURCE_REVISION=""
ENV ARKADIA_SOURCE_REVISION=${ARKADIA_SOURCE_REVISION}

WORKDIR /app

# Render injects these non-secret deployment identifiers at Docker build time.
# They let the image reconstruct the exact source checkout metadata when the
# provider's Docker build context omits .git. The repository is public; no token
# or credential is needed. Non-Render/local builds remain unchanged.
ARG RENDER
ARG RENDER_GIT_COMMIT
ARG RENDER_GIT_BRANCH
ARG RENDER_GIT_REPO_SLUG

# Engineering Lab's read-only repository observer invokes the Git executable
# directly. python:3.11-slim does not include Git, so the production image
# otherwise returns an executable-not-found result for every GIT_STATUS read.
# Install the CLI explicitly; this does not add credentials or Git write access.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    git \
    wget \
    ca-certificates \
  && git --version \
  && rm -rf /var/lib/apt/lists/*

COPY . /app

# The production image must contain real Git metadata for the exact deployed
# source revision. If Render's build context already includes .git, verify it.
# Otherwise initialise metadata against the public canonical repository without
# changing the copied worktree. The resulting HEAD/branch are deployment facts;
# git status still reports any real filesystem differences as dirty.
RUN set -eu; \
    if [ "${RENDER:-}" = "true" ]; then \
      : "${RENDER_GIT_COMMIT:?Render did not provide RENDER_GIT_COMMIT}"; \
      : "${RENDER_GIT_BRANCH:?Render did not provide RENDER_GIT_BRANCH}"; \
      : "${RENDER_GIT_REPO_SLUG:?Render did not provide RENDER_GIT_REPO_SLUG}"; \
      test "${RENDER_GIT_REPO_SLUG}" = "Arkadia-Oversoul-Prism/Arkadia"; \
      test "${#RENDER_GIT_COMMIT}" -eq 40; \
      git check-ref-format --branch "${RENDER_GIT_BRANCH}" >/dev/null; \
      if ! git -C /app rev-parse --is-inside-work-tree >/dev/null 2>&1; then \
        git -C /app init --quiet; \
        git -C /app remote add origin "https://github.com/${RENDER_GIT_REPO_SLUG}.git"; \
        git -C /app fetch --quiet --no-tags --depth=1 origin "${RENDER_GIT_COMMIT}"; \
        git -C /app update-ref "refs/heads/${RENDER_GIT_BRANCH}" FETCH_HEAD; \
        git -C /app symbolic-ref HEAD "refs/heads/${RENDER_GIT_BRANCH}"; \
        git -C /app reset --mixed --quiet FETCH_HEAD; \
      fi; \
      test "$(git -C /app rev-parse HEAD)" = "${RENDER_GIT_COMMIT}"; \
      test "$(git -C /app branch --show-current)" = "${RENDER_GIT_BRANCH}"; \
      git -C /app status --short; \
    else \
      echo "Skipping Render Git metadata bootstrap outside Render."; \
    fi

# Replace source-tree output with the deterministic build from the frontend stage.
COPY --from=frontend-build /build/web/arkadia_console/dist /app/web/arkadia_console/dist

RUN mkdir -p /run
RUN pip install --no-cache-dir -r requirements.txt

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
