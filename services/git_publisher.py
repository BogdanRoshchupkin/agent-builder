from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from models import AgentSpec
from services.storage import export_agent_package


@dataclass
class GitPublishResult:
    success: bool
    committed: bool = False
    pushed: bool = False
    skipped: bool = False
    package_dir: str = ""
    commit_hash: str | None = None
    message: str = ""
    commands: list[str] = field(default_factory=list)


def publish_agent_to_git(agent: AgentSpec) -> GitPublishResult:
    load_dotenv()
    repo_path = Path(os.getenv("AGENT_CONFIG_REPO_PATH", ".")).expanduser().resolve()
    export_dir = os.getenv("AGENT_CONFIG_EXPORT_DIR", "agent_packages")
    push_enabled = os.getenv("AGENT_CONFIG_GIT_PUSH", "false").lower() in {"1", "true", "yes", "on"}

    if not agent.agent_id:
        return GitPublishResult(success=False, message="Agent must be saved before Git publish.")
    if not (repo_path / ".git").exists():
        return GitPublishResult(success=False, message=f"Not a Git repository: {repo_path}")

    package_dir = repo_path / export_dir / _agent_slug(agent)
    package_dir.mkdir(parents=True, exist_ok=True)
    for relative_path, content in export_agent_package(agent).items():
        target = package_dir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    result = GitPublishResult(success=True, package_dir=str(package_dir))
    try:
        _run_git(repo_path, ["add", str(package_dir.relative_to(repo_path))], result)
        status = _run_git(repo_path, ["status", "--porcelain", str(package_dir.relative_to(repo_path))], result)
        if not status.stdout.strip():
            result.skipped = True
            result.message = "Package is already up to date. Nothing to commit."
            return result

        commit_message = f"chore(agent-config): publish {_safe_commit_subject(agent)}"
        _run_git(repo_path, ["commit", "-m", commit_message, "--", str(package_dir.relative_to(repo_path))], result)
        result.committed = True
        head = _run_git(repo_path, ["rev-parse", "--short", "HEAD"], result)
        result.commit_hash = head.stdout.strip() or None

        if push_enabled:
            _run_git(repo_path, ["push", "origin", "HEAD"], result)
            result.pushed = True

        result.message = "Package committed" + (" and pushed." if result.pushed else ".")
        return result
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.strip() if exc.stderr else ""
        stdout = exc.stdout.strip() if exc.stdout else ""
        return GitPublishResult(
            success=False,
            package_dir=str(package_dir),
            message=stderr or stdout or str(exc),
            commands=result.commands,
        )


def _run_git(repo_path: Path, args: list[str], result: GitPublishResult) -> subprocess.CompletedProcess[str]:
    command = ["git", *args]
    result.commands.append(" ".join(command))
    return subprocess.run(
        command,
        cwd=repo_path,
        check=True,
        text=True,
        capture_output=True,
        timeout=120,
    )


def _agent_slug(agent: AgentSpec) -> str:
    raw = f"{agent.agent_name or 'agent'}-{agent.agent_id[:8]}"
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", raw.strip().lower()).strip("-")
    return slug or f"agent-{agent.agent_id[:8]}"


def _safe_commit_subject(agent: AgentSpec) -> str:
    name = re.sub(r"\s+", " ", agent.agent_name or "agent").strip()
    return f"{name} ({agent.agent_type}, {agent.agent_id[:8]})"
