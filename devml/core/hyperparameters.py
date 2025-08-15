import json
import sqlite3
from pathlib import Path
from typing import Dict, Any


class HyperparameterManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_table()

    def _init_table(self):
        """Initialize hyperparameters table"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
                       CREATE TABLE IF NOT EXISTS hyperparameters
                       (
                           experiment_id
                           TEXT,
                           param_name
                           TEXT,
                           param_value
                           TEXT,
                           param_type
                           TEXT,
                           FOREIGN
                           KEY
                       (
                           experiment_id
                       ) REFERENCES experiments
                       (
                           id
                       )
                           )
                       ''')

        conn.commit()
        conn.close()

    def log_hyperparameters(self, experiment_id: str, hyperparams: Dict[str, Any]):
        """Log hyperparameters for experiment"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for key, value in hyperparams.items():
            param_type = type(value).__name__
            param_value = json.dumps(value) if isinstance(value, (dict, list)) else str(value)

            cursor.execute('''
                           INSERT INTO hyperparameters (experiment_id, param_name, param_value, param_type)
                           VALUES (?, ?, ?, ?)
                           ''', (experiment_id, key, param_value, param_type))

        conn.commit()
        conn.close()

        print(f"⚙️  Logged {len(hyperparams)} hyperparameters")

    def get_hyperparameters(self, experiment_id: str) -> Dict[str, Any]:
        """Get hyperparameters for experiment"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
                       SELECT param_name, param_value, param_type
                       FROM hyperparameters
                       WHERE experiment_id = ?
                       ''', (experiment_id,))

        hyperparams = {}
        for row in cursor.fetchall():
            param_name, param_value, param_type = row

            # Convert back to original type
            if param_type == 'int':
                hyperparams[param_name] = int(param_value)
            elif param_type == 'float':
                hyperparams[param_name] = float(param_value)
            elif param_type == 'bool':
                hyperparams[param_name] = param_value.lower() == 'true'
            elif param_type in ['dict', 'list']:
                hyperparams[param_name] = json.loads(param_value)
            else:
                hyperparams[param_name] = param_value

        conn.close()
        return hyperparams