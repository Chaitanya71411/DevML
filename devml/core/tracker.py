import sqlite3
import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from devml.core.artifacts import ArtifactManager
from devml.core.hyperparameters import HyperparameterManager
from devml.integrations.framework_detector import FrameworkDetector
from devml.integrations.git_integration import GitIntegration


class DevMLTracker:
    def __init__(self, project_name: Optional[str] = None, experiment_name: Optional[str] = None):
        self.project_name = project_name or self._auto_detect_project()
        self.experiment_name = experiment_name or self._generate_experiment_name()
        self.experiment_id = str(uuid.uuid4())
        self.start_time = time.time()


        # Initialize storage
        self.db_path = self._get_db_path()
        #managers
        self.artifacts = ArtifactManager(self.experiment_id)
        self.hyperparams = HyperparameterManager(self.db_path)
        self.framework_detector = FrameworkDetector()

        self._init_database()

        # Git integration
        self.git_info = self._get_git_info()

        # Start experiment
        self._start_experiment()

    def _auto_detect_project(self) -> str:
        """Auto-detect project name from directory"""
        return os.path.basename(os.getcwd())


    def _generate_experiment_name(self) -> str:
        """Generate experiment name with git context"""
        git = GitIntegration()
        return git.generate_experiment_name()

    def _get_db_path(self) -> str:
        """Get database path in project root"""
        devml_dir = Path.cwd() / ".devml"
        devml_dir.mkdir(exist_ok=True)
        return str(devml_dir / "experiments.db")

    def _init_database(self):
        """Initialize SQLite database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()


            cursor.execute("PRAGMA foreign_keys = ON")


            cursor.execute('''
                           CREATE TABLE IF NOT EXISTS experiments
                           (
                               id TEXT PRIMARY KEY,
                               project_name TEXT NOT NULL,
                               experiment_name TEXT NOT NULL,
                               start_time REAL NOT NULL,
                               end_time REAL,
                               status TEXT DEFAULT 'running'
                           )
                           ''')


            cursor.execute('''
                           CREATE TABLE IF NOT EXISTS metrics
                           (
                               id INTEGER PRIMARY KEY AUTOINCREMENT,
                               experiment_id TEXT NOT NULL,
                               step INTEGER NOT NULL,
                               metric_name TEXT NOT NULL,
                               metric_value REAL NOT NULL,
                               timestamp REAL NOT NULL,
                               FOREIGN KEY (experiment_id) REFERENCES experiments (id)
                           )
                           ''')


            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = cursor.fetchall()
            print(f" Database tables created: {[table[0] for table in tables]}")

            conn.commit()
            conn.close()

        except Exception as e:
            print(f"     Database initialization error: {e}")
            raise


    def _get_git_info(self) -> Dict[str, str]:
        """Get git information using GitIntegration"""
        git = GitIntegration()
        return git.get_git_info()

    def _start_experiment(self):
        """Record experiment start in database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO experiments 
            (id, project_name, experiment_name, start_time)
            VALUES (?, ?, ?, ?)
        ''', (
            self.experiment_id,
            self.project_name,
            self.experiment_name,
            self.start_time
        ))

        conn.commit()
        conn.close()

        print(f" DevML: Started experiment '{self.experiment_name}'")

    def log(self, metrics: Dict[str, Any], step: Optional[int] = None):
        """Log metrics for current step"""
        if step is None:
            step = getattr(self, '_current_step', 0)
            self._current_step = step + 1

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        timestamp = time.time()
        for key, value in metrics.items():
            if isinstance(value, (int, float)):
                cursor.execute('''
                    INSERT INTO metrics (experiment_id, step, metric_name, metric_value, timestamp)
                    VALUES (?, ?, ?, ?, ?)
                ''', (self.experiment_id, step, key, float(value), timestamp))

        conn.commit()
        conn.close()

        # Print progress
        metric_str = ", ".join([f"{k}: {v:.4f}" if isinstance(v, float) else f"{k}: {v}"
                               for k, v in metrics.items()])
        print(f"Step {step}: {metric_str}")

    def finish(self):
        """Mark experiment as finished"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            UPDATE experiments 
            SET end_time = ?, status = 'finished'
            WHERE id = ?
        ''', (time.time(), self.experiment_id))

        conn.commit()
        conn.close()

        print(f" DevML: Finished experiment '{self.experiment_name}'")

    #Artifacts
    def log_model(self, model: Any, name: str = "model", metadata: Optional[Dict] = None):
        """Log a model"""
        self.artifacts.log_model(model, name, metadata)

    def log_file(self, file_path: str, name: Optional[str] = None):
        """Log a file"""
        self.artifacts.log_file(file_path, name)

    def log_text(self, text: str, name: str):
        """Log text content"""
        self.artifacts.log_text(text, name)



    #hyperparameter

    def log_hyperparameters(self, hyperparams: Dict[str, Any]):
        """Log hyperparameters"""
        self.hyperparams.log_hyperparameters(self.experiment_id, hyperparams)

    #framework
    def log_model(self, model: Any, name: str = "model", metadata: Optional[Dict] = None):
        """Log a model with auto-detected metadata"""
        # Auto-detect model info
        auto_metadata = self.framework_detector.auto_log_model(model)

        # Merge with user metadata
        final_metadata = auto_metadata.copy()
        if metadata:
            final_metadata.update(metadata)

        self.artifacts.log_model(model, name, final_metadata)

        # Also log framework info if first model
        if name == "model":  # First model logged
            framework_info = self.framework_detector.get_framework_info()
            self.log_hyperparameters({"frameworks": framework_info})



# Global tracker instance
_current_tracker = None

def init(project_name: Optional[str] = None, experiment_name: Optional[str] = None) -> DevMLTracker:
    """Initialize new experiment"""
    global _current_tracker
    _current_tracker = DevMLTracker(project_name, experiment_name)
    return _current_tracker

def log(metrics: Dict[str, Any], step: Optional[int] = None):
    """Log metrics to current experiment"""
    if _current_tracker is None:
        init()
    _current_tracker.log(metrics, step)

def finish():
    """Finish current experiment"""
    global _current_tracker
    if _current_tracker:
        _current_tracker.finish()
        _current_tracker = None

def log_model(model: Any, name: str = "model", metadata: Optional[Dict] = None):
    """Log model to current experiment"""
    if _current_tracker is None:
        init()
    _current_tracker.log_model(model, name, metadata)

def log_file(file_path: str, name: Optional[str] = None):
    """Log file to current experiment"""
    if _current_tracker is None:
        init()
    _current_tracker.log_file(file_path, name)

def log_text(text: str, name: str):
    """Log text to current experiment"""
    if _current_tracker is None:
        init()
    _current_tracker.log_text(text, name)



    # Add global function
def log_hyperparameters(hyperparams: Dict[str, Any]):
    """Log hyperparameters to current experiment"""
    if _current_tracker is None:
        init()
    _current_tracker.log_hyperparameters(hyperparams)
