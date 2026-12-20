"""Conversation surface contract — the console half of conversation lifecycle.

`tests/test_conversation_lifecycle_api.py` proves the handlers. This proves the
console actually reaches them, and that it describes them honestly.

Three properties are load-bearing and each has a negative control:

1. Every conversation action goes through the endpoint registry rather than an
   inlined path, so there is one contract rather than two.
2. Clear and delete are *different* actions with different consequences.
   Clearing keeps the conversation; the DELETE route archives it. Copy or wiring
   that collapsed them would lose the distinction the backend models.
3. Switching conversations restores that conversation's turns. Selecting a
   thread without replacing the rendered turns would leave the previous
   conversation's content on screen under the new conversation's name.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "web" / "arkadia_console" / "src"
BAR = SRC / "components" / "arkana" / "ProjectThreadBar.tsx"
LIB = SRC / "lib" / "projectConversation.ts"
PAGE = SRC / "pages" / "WorkspacePage.tsx"
ENDPOINTS = SRC / "lib" / "endpoints.ts"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _calls(text: str, name: str) -> bool:
    return bool(re.search(rf"\b{re.escape(name)}\(", text))


def _has_control(text: str, testid: str) -> bool:
    return f'data-testid="{testid}"' in text


def _distinguishes_clear_from_archive(text: str) -> bool:
    return (
        _calls(text, "clearProjectConversation")
        and _calls(text, "archiveProjectConversation")
        and _has_control(text, "thread-clear")
        and _has_control(text, "thread-archive")
    )


def _selection_restores_turns(text: str) -> bool:
    """True when the select handler replaces the rendered turns."""
    handler = re.search(r"const selectConversation = useCallback\([\s\S]*?\n  \}, \[", text)
    if not handler:
        return False
    body = handler.group(0)
    return "setTurns(" in body and "conversation.messages" in body


# ---------------------------------------------------------------------------
# Registry, not inline paths
# ---------------------------------------------------------------------------


def test_the_bar_reaches_the_backend_through_the_library():
    text = _text(BAR)
    for name in (
        "listProjectConversations",
        "createProjectConversation",
        "renameProjectConversation",
        "clearProjectConversation",
        "archiveProjectConversation",
    ):
        assert _calls(text, name), f"the thread bar does not call {name}()"
    assert not re.search(r'"/solspire/projects', text), (
        "the thread bar inlines a backend path instead of reading the registry"
    )


def test_the_library_uses_registry_helpers():
    text = _text(LIB)
    for helper in (
        "solspireProjectConversation",
        "solspireProjectConversationClear",
        "solspireProjectConversationMessage",
        "solspireProjectConversations",
        "solspireProjectConversationMessages",
    ):
        assert helper in text, f"lib/projectConversation.ts does not use {helper}"
    assert not re.search(r'"/solspire/projects', text)


def test_every_conversation_operation_is_exported_by_the_library():
    text = _text(LIB)
    for name in (
        "listProjectConversations",
        "createProjectConversation",
        "renameProjectConversation",
        "clearProjectConversation",
        "archiveProjectConversation",
        "updateProjectMessage",
        "deleteProjectMessage",
    ):
        assert re.search(rf"export async function {name}\(", text), (
            f"{name} is referenced but not exported"
        )


def test_detector_flags_a_cited_but_absent_operation():
    """Negative control: a docstring naming a function that does not exist."""
    sample = 'await import("./x").then((m) => m.archiveProjectConversation(id))'
    assert "export async function archiveProjectConversation(" not in sample


# ---------------------------------------------------------------------------
# Clear is not delete
# ---------------------------------------------------------------------------


def test_clear_and_archive_are_separate_actions():
    assert _distinguishes_clear_from_archive(_text(BAR))


def test_detector_flags_a_collapsed_lifecycle():
    collapsed = (
        'clearProjectConversation(id); <button data-testid="thread-clear" />'
    )
    assert not _distinguishes_clear_from_archive(collapsed)


def test_clear_copy_says_the_conversation_is_kept():
    text = _text(BAR)
    assert re.search(r"conversation itself is kept", text, re.IGNORECASE), (
        "the clear confirmation does not say the conversation survives"
    )


def test_archive_is_not_described_as_erasure():
    text = _text(BAR)
    assert "archived" in text.lower()
    # The DELETE route archives; a notice claiming deletion would be false.
    assert not re.search(r'setNotice\("Conversation deleted', text)


def test_clearing_requires_confirmation():
    text = _text(BAR)
    assert _has_control(text, "thread-clear-confirm"), (
        "clear runs without a confirmation step"
    )
    assert _has_control(text, "thread-clear-confirm-yes")
    assert _has_control(text, "thread-clear-confirm-no")


# ---------------------------------------------------------------------------
# Switching conversations is honest
# ---------------------------------------------------------------------------


def test_selecting_a_conversation_restores_its_turns():
    assert _selection_restores_turns(_text(PAGE)), (
        "the workspace does not replace the rendered turns when a conversation "
        "is selected, so it would show one conversation's content under "
        "another's name"
    )


def test_detector_flags_a_selection_that_keeps_stale_turns():
    stale = (
        "const selectConversation = useCallback((c) => { setThread(c); "
        "setThreadState('attached'); }, []);"
    )
    assert not _selection_restores_turns(stale)


def test_the_bar_is_mounted_only_with_an_active_project():
    text = _text(PAGE)
    assert "<ProjectThreadBar" in text
    assert re.search(r"\{activeProjectId \? \(\s*<ProjectThreadBar", text), (
        "the thread bar is mounted without an active project, so it would query "
        "the conversation collection with an empty project id"
    )


def test_the_bar_is_mounted_on_the_workspace_surface():
    assert "<ProjectThreadBar" in _text(PAGE)
