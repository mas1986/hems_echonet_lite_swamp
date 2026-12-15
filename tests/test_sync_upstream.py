"""Exercise the upstream sync step with local Git repositories."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.skipif(
    shutil.which("bash") is None or shutil.which("git") is None,
    reason="requires bash and git",
)

WORKFLOW = Path(__file__).parents[1] / ".github" / "workflows" / "sync-upstream.yml"


def git(*args: str, cwd: Path, env: dict[str, str]) -> str:
    """Run Git and return its output."""
    return subprocess.run(
        ["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.mark.parametrize(
    "conflict,existing_pr,gh_failure",
    [
        (False, False, False),
        (True, False, False),
        (True, True, False),
        (True, False, True),
    ],
)
def test_sync_upstream(
    tmp_path: Path, conflict: bool, existing_pr: bool, gh_failure: bool
) -> None:
    """Push clean merges, or create/reuse a PR and stop on conflicts."""
    env = os.environ | {
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig"),
        "GITHUB_REPOSITORY": "fork/project",
        "GITHUB_RUN_ID": "123",
        "GITHUB_RUN_ATTEMPT": "1",
        "UPSTREAM": "sayurin/hems_echonet_lite",
        "GH_CALLS": str(tmp_path / "gh_calls"),
        "EXISTING_PR": "https://example.test/pr/1" if existing_pr else "",
        "GH_FAILURE": "1" if gh_failure else "0",
    }
    upstream = tmp_path / "upstream"
    fork = tmp_path / "fork"
    bin_dir = tmp_path / "bin"
    upstream.mkdir()
    bin_dir.mkdir()
    git("init", "-b", "master", cwd=upstream, env=env)
    git("config", "user.name", "Test", cwd=upstream, env=env)
    git("config", "user.email", "test@example.test", cwd=upstream, env=env)
    (upstream / "shared.txt").write_text("base\n")
    git("add", ".", cwd=upstream, env=env)
    git("commit", "-m", "base", cwd=upstream, env=env)
    git(
        "clone",
        "--bare",
        str(upstream),
        str(tmp_path / "origin.git"),
        cwd=tmp_path,
        env=env,
    )
    git("clone", str(tmp_path / "origin.git"), str(fork), cwd=tmp_path, env=env)
    git("config", "user.name", "Test", cwd=fork, env=env)
    git("config", "user.email", "test@example.test", cwd=fork, env=env)
    git(
        "config",
        "--global",
        f"url.{upstream.as_uri()}.insteadOf",
        "https://github.com/sayurin/hems_echonet_lite.git",
        cwd=fork,
        env=env,
    )
    (upstream / "shared.txt").write_text("upstream\n")
    git("commit", "-am", "upstream", cwd=upstream, env=env)
    if conflict:
        (fork / "shared.txt").write_text("fork\n")
    else:
        (fork / "fork.txt").write_text("fork\n")
        git("add", "fork.txt", cwd=fork, env=env)
    git("commit", "-am", "fork", cwd=fork, env=env)
    git("push", "origin", "master", cwd=fork, env=env)
    original = git("rev-parse", "HEAD", cwd=fork, env=env)

    gh = bin_dir / "gh"
    gh.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >> "$GH_CALLS"\n'
        '[ "$GH_FAILURE" = 1 ] && exit 1\n'
        'case "$*" in *"--method POST"*) echo https://example.test/pr/1;; '
        '*) printf "%s\\n" "$EXISTING_PR";; esac\n'
    )
    gh.chmod(0o755)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["sync"][
        "steps"
    ]
    script = next(
        step["run"] for step in steps if step["name"] == "Sync upstream master"
    )
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", script],
        cwd=fork,
        env=env,
        capture_output=True,
        text=True,
    )
    remote = git("rev-parse", "refs/heads/master", cwd=tmp_path / "origin.git", env=env)
    if conflict:
        assert result.returncode != 0
        assert remote == original
        calls = (tmp_path / "gh_calls").read_text().splitlines()
        assert "state=open&base=master" in calls[0]
        assert len(calls) == (1 if existing_pr or gh_failure else 2)
        if not existing_pr and not gh_failure:
            assert "--method POST" in calls[1]
            assert "head=upstream-sync-conflict-123-1" in calls[1]
            assert git(
                "rev-parse",
                "refs/heads/upstream-sync-conflict-123-1",
                cwd=tmp_path / "origin.git",
                env=env,
            ) == git("rev-parse", "HEAD", cwd=upstream, env=env)
    else:
        assert result.returncode == 0, result.stderr
        assert remote == git("rev-parse", "HEAD", cwd=fork, env=env)
        assert remote != original
        assert not (tmp_path / "gh_calls").exists()
