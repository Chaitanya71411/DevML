import sqlite3
from pathlib import Path


def migrate_database():
    """Add git information to existing database"""
    devml_dir = Path.cwd() / ".devml"
    db_path = str(devml_dir / "experiments.db")

    if not Path(db_path).exists():
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Check if git columns exist
    cursor.execute("PRAGMA table_info(experiments)")
    columns = [row[1] for row in cursor.fetchall()]

    # Add git columns if they don't exist
    if 'git_commit' not in columns:
        cursor.execute('ALTER TABLE experiments ADD COLUMN git_commit TEXT')
        cursor.execute('ALTER TABLE experiments ADD COLUMN git_branch TEXT')
        cursor.execute('ALTER TABLE experiments ADD COLUMN git_message TEXT')
        cursor.execute('ALTER TABLE experiments ADD COLUMN git_repo_url TEXT')
        cursor.execute('ALTER TABLE experiments ADD COLUMN git_is_clean BOOLEAN')

        conn.commit()
        print(" Database migrated with git support")

    conn.close()


if __name__ == '__main__':
    migrate_database()


def _start_experiment(self):
    """Record experiment start in database with git info"""

    from .database_migrations import migrate_database
    migrate_database()

    conn = sqlite3.connect(self.db_path)
    cursor = conn.cursor()

    cursor.execute('''
                   INSERT INTO experiments
                   (id, project_name, experiment_name, start_time, git_commit, git_branch, git_message, git_repo_url,
                    git_is_clean)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ''', (
                       self.experiment_id,
                       self.project_name,
                       self.experiment_name,
                       self.start_time,
                       self.git_info.get('commit'),
                       self.git_info.get('branch'),
                       self.git_info.get('message'),
                       self.git_info.get('repo_url'),
                       self.git_info.get('is_clean', True)
                   ))

    conn.commit()
    conn.close()

    # Enhanced startup message with git info
    git_msg = ""
    if self.git_info.get('branch'):
        git_msg = f" (branch: {self.git_info['branch']}"
        if self.git_info.get('commit'):
            git_msg += f", commit: {self.git_info['commit']}"
        if not self.git_info.get('is_clean', True):
            git_msg += ", ️  uncommitted changes"
        git_msg += ")"

    print(f" DevML: Started experiment '{self.experiment_name}'{git_msg}")
