import subprocess
from unittest import mock
from weaver import git_ops


class DummyCompleted:
    def __init__(self, stdout="", returncode=0):
        self.stdout = stdout
        self.returncode = returncode


def test_commit_and_push_no_staged(monkeypatch):
    calls = []

    def fake_run(cmd, capture_output=False, text=False, check=True, cwd=None):
        calls.append(cmd)
        if cmd[:3] == ["git", "diff", "--staged"] or cmd[:3] == ["git", "diff", "--staged", "--name-only"]:
            return DummyCompleted(stdout="")
        return DummyCompleted(stdout="", returncode=0)

    monkeypatch.setenv('REPO_ROOT', '.')
    monkeypatch.setattr(subprocess, 'run', fake_run)
    ok = git_ops.commit_and_push("msg")
    assert ok is False


def test_commit_and_push_success(monkeypatch):
    calls = []

    def fake_run(cmd, capture_output=False, text=False, check=True, cwd=None):
        calls.append(cmd)
        # simulate staged files, commit and push succeed
        if cmd[:4] == ["git", "diff", "--staged", "--name-only"]:
            return DummyCompleted(stdout="file.txt\n")
        return DummyCompleted(stdout="", returncode=0)

    monkeypatch.setenv('REPO_ROOT', '.')
    monkeypatch.setattr(subprocess, 'run', fake_run)
    ok = git_ops.commit_and_push("msg", paths=["."], meta={'engine_cycle': 5})
    assert ok is True
    # verify commit message contained metadata (ts and engine_cycle)
    commit_cmds = [c for c in calls if len(c) >= 3 and c[0] == 'git' and c[1] == 'commit']
    assert commit_cmds
    commit_cmd = commit_cmds[-1]
    # find -m value
    assert '-m' in commit_cmd
    mindex = commit_cmd.index('-m')
    full_msg = commit_cmd[mindex + 1]
    assert 'ts=' in full_msg
    assert 'engine_cycle=5' in full_msg


def test_commit_and_push_allowed_extensions_refused(monkeypatch, tmp_path):
    # Attempt to commit a .txt file when only .py is allowed should be refused
    def fake_run(cmd, capture_output=False, text=False, check=True, cwd=None):
        # if diff --staged, return our .txt file
        if cmd[:4] == ["git", "diff", "--staged", "--name-only"]:
            return DummyCompleted(stdout="evil.txt\n")
        return DummyCompleted(stdout="", returncode=0)

    monkeypatch.setenv('REPO_ROOT', str(tmp_path))
    monkeypatch.setenv('COMMIT_FILE_EXT_WHITELIST', '.py')
    # create file for size calculation
    file = tmp_path / "evil.txt"
    file.write_text("hello")
    monkeypatch.setattr(subprocess, 'run', fake_run)
    ok = git_ops.commit_and_push("msg", paths=[str(file)])
    assert ok is False


def test_commit_and_push_max_size_refused(monkeypatch, tmp_path):
    # create a big file and attempt to commit with low max size
    big_file = tmp_path / 'big.bin'
    big_file.write_bytes(b"0" * 200)

    def fake_run(cmd, capture_output=False, text=False, check=True, cwd=None):
        if cmd[:4] == ["git", "diff", "--staged", "--name-only"]:
            return DummyCompleted(stdout=f"{big_file.name}\n")
        return DummyCompleted(stdout="", returncode=0)

    monkeypatch.setenv('REPO_ROOT', str(tmp_path))
    monkeypatch.setenv('REPO_MAX_COMMIT_SIZE', '100')
    monkeypatch.setattr(subprocess, 'run', fake_run)
    ok = git_ops.commit_and_push("msg", paths=[str(big_file)])
    assert ok is False


def test_commit_targets_repo_root_not_the_process_cwd(monkeypatch, tmp_path):
    """D9: the commit step must act on the checkout it is given.

    `commit_and_push` resolves its target from REPO_ROOT, and git must be invoked
    with that directory as its working directory. Before this was fixed, git ran
    in the process CWD, so a project execution would have committed into the
    Arkadia tree instead of the project checkout.
    """
    repo = tmp_path / "checkout"
    repo.mkdir()
    (repo / "note.txt").write_text("x\n", encoding="utf-8")
    monkeypatch.setenv("REPO_ROOT", str(repo))

    seen = []

    def fake_run(cmd, capture_output=False, text=False, check=True, cwd=None):
        seen.append({"cmd": cmd, "cwd": cwd})
        if cmd[:2] == ["git", "diff"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="note.txt\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr("weaver.git_ops.subprocess.run", fake_run)

    assert git_ops.commit_and_push(msg="d9", paths=["note.txt"], push=False) is True

    git_calls = [c for c in seen if c["cmd"][:2] in (["git", "add"], ["git", "diff"], ["git", "commit"])]
    assert git_calls, seen
    assert all(c["cwd"] == str(repo) for c in git_calls), git_calls
