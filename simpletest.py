"""
Test DevML with database verification
"""

import sys
import os
import sqlite3
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def check_database():
    """Check if database and tables exist"""
    db_path = Path.cwd() / ".devml" / "experiments.db"

    if not db_path.exists():
        print(" Database file doesn't exist")
        return False

    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()

        # Check tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]

        print(f" Database tables found: {tables}")

        # Check if required tables exist
        required_tables = ['experiments', 'metrics']
        missing_tables = [table for table in required_tables if table not in tables]

        if missing_tables:
            print(f" Missing tables: {missing_tables}")
            conn.close()
            return False

        conn.close()
        print(" Database structure is correct")
        return True

    except Exception as e:
        print(f" Database error: {e}")
        return False


def test_devml():
    """Test DevML functionality"""
    try:
        from devml.core.tracker import DevMLTracker

        print("\n Testing DevML...")


        tracker = DevMLTracker(project_name="test_project", experiment_name="database_test")


        tracker.log({"loss": 0.5, "accuracy": 0.8}, step=0)
        tracker.log({"loss": 0.3, "accuracy": 0.9}, step=1)


        tracker.finish()

        print(" DevML test completed successfully!")


        db_path = Path.cwd() / ".devml" / "experiments.db"
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM experiments")
        exp_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM metrics")
        metric_count = cursor.fetchone()[0]

        conn.close()

        print(f" Database contains: {exp_count} experiments, {metric_count} metrics")

        return True

    except Exception as e:
        print(f" Error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print(" Checking database...")
    db_ok = check_database()

    if not db_ok:
        print("\n  Database needs to be reset. Run: python reset_database.py")
    else:
        test_devml()