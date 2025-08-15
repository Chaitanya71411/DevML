import subprocess
import os
from pathlib import Path
from typing import Dict, Optional
import json


class GitIntegration:
    def __init__(self):
        self.repo_path = self._find_git_repo()
        self.is_git_repo = self.repo_path is not None

    def _find_git_repo(self) -> Optional[str]:
        """Find git repository root"""
        current_path = Path.cwd()

        while current_path != current_path.parent:
            if (current_path / '.git').exists():
                return str(current_path)
            current_path = current_path.parent
        return None

    def _run_git_command(self, command: list) -> Optional[str]:
        """Run git command safely"""
        if not self.is_git_repo:
            return None

        try:
            result = subprocess.run(
                ['git'] + command,
                cwd=self.repo_path,
                capture_output=True,
                text=True,
                check=True
            )
            return result.stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            return None

    def get_current_commit(self) -> Optional[str]:
        """Get current commit hash"""
        return self._run_git_command(['rev-parse', 'HEAD'])

    def get_current_branch(self) -> Optional[str]:
        """Get current branch name"""
        return self._run_git_command(['rev-parse', '--abbrev-ref', 'HEAD'])

    def get_commit_message(self, commit_hash: Optional[str] = None) -> Optional[str]:
        """Get commit message"""
        cmd = ['log', '-1', '--pretty=format:%s']
        if commit_hash:
            cmd.append(commit_hash)
        return self._run_git_command(cmd)

    def get_repo_url(self) -> Optional[str]:
        """Get remote repository URL"""
        url = self._run_git_command(['remote', 'get-url', 'origin'])
        if url and url.endswith('.git'):
            url = url[:-4]
        return url

    def get_diff_stats(self) -> Optional[str]:
        """Get diff stats for current changes"""
        return self._run_git_command(['diff', '--stat'])

    def is_clean(self) -> bool:
        """Check if working directory is clean"""
        status = self._run_git_command(['status', '--porcelain'])
        return status == '' if status is not None else False

    def get_git_info(self) -> Dict[str, Optional[str]]:
        """Get comprehensive git information"""
        if not self.is_git_repo:
            return {
                'commit': None,
                'branch': None,
                'message': None,
                'repo_url': None,
                'is_clean': True,
                'diff_stats': None
            }

        commit = self.get_current_commit()
        return {
            'commit': commit[:8] if commit else None,
            'branch': self.get_current_branch(),
            'message': self.get_commit_message(),
            'repo_url': self.get_repo_url(),
            'is_clean': self.is_clean(),
            'diff_stats': self.get_diff_stats()
        }

    def generate_experiment_name(self) -> str:
        """Generate experiment name based on git context"""
        from datetime import datetime

        if not self.is_git_repo:
            return f"exp_{datetime.now().strftime('%m%d_%H%M%S')}"

        branch = self.get_current_branch()
        timestamp = datetime.now().strftime('%m%d_%H%M')

        if branch and branch != 'main' and branch != 'master':
            return f"{branch}_{timestamp}"
        else:
            return f"exp_{timestamp}"