import click
import sqlite3
import pandas as pd
from pathlib import Path
from tabulate import tabulate
import webbrowser
import subprocess
from datetime import datetime
import json


def get_db_path():
    devml_dir = Path.cwd() / ".devml"
    return str(devml_dir / "experiments.db")


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """DevML - Developer-first ML experiment tracking"""
    pass


@cli.command()
def init():
    """Initialize DevML in current directory"""
    devml_dir = Path.cwd() / ".devml"
    devml_dir.mkdir(exist_ok=True)

    from ..core.tracker import DevMLTracker

    click.echo(" DevML initialized")
    click.echo(f" Storage: {devml_dir}")


@cli.command()
def status():
    """Show current status"""
    db_path = get_db_path()
    if not Path(db_path).exists():
        click.echo(" Not initialized. Run 'devml init'")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Count experiments
    cursor.execute("SELECT COUNT(*) FROM experiments")
    total_exp = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM experiments WHERE status = 'running'")
    running_exp = cursor.fetchone()[0]

    click.echo(f" Total experiments: {total_exp}")
    click.echo(f" Running: {running_exp}")

    conn.close()


@cli.command()
def list():
    """List all experiments"""
    db_path = get_db_path()

    if not Path(db_path).exists():
        click.echo(" No DevML database found. Run 'devml init' first.")
        return

    conn = sqlite3.connect(db_path)

    query = """
            SELECT e.experiment_name, \
                   e.project_name, \
                   e.status, \
                   datetime(e.start_time, 'unixepoch') as start_time, \
                   CASE \
                       WHEN e.end_time IS NOT NULL \
                           THEN printf('%.1f', e.end_time - e.start_time) || 's' \
                       ELSE 'running' \
                       END                             as duration
            FROM experiments e
            ORDER BY e.start_time DESC \
            """

    df = pd.read_sql_query(query, conn)
    conn.close()

    if df.empty:
        click.echo(" No experiments found")
        return

    click.echo("\n DevML Experiments:")
    click.echo(tabulate(df, headers=df.columns, tablefmt="grid"))
    click.echo()


@cli.command()
@click.argument('experiment_name')
def show(experiment_name):
    """Show experiment details"""
    db_path = get_db_path()

    if not Path(db_path).exists():
        click.echo(" No DevML database found.")
        return

    conn = sqlite3.connect(db_path)

    # Get experiment
    exp_query = "SELECT * FROM experiments WHERE experiment_name = ?"
    exp_cursor = conn.cursor()
    exp_cursor.execute(exp_query, (experiment_name,))
    exp_row = exp_cursor.fetchone()

    if not exp_row:
        click.echo(f" Experiment '{experiment_name}' not found")
        conn.close()
        return

    # Show details
    click.echo(f"\n Experiment: {experiment_name}")
    click.echo(f" Project: {exp_row[1]}")
    click.echo(f" Started: {datetime.fromtimestamp(exp_row[3])}")
    click.echo(f" Status: {exp_row[5]}")

    # Get metrics
    metrics_query = """
                    SELECT step, metric_name, metric_value
                    FROM metrics
                    WHERE experiment_id = ?
                    ORDER BY step, metric_name \
                    """

    metrics_df = pd.read_sql_query(metrics_query, conn, params=(exp_row[0],))

    if not metrics_df.empty:
        click.echo("\n Metrics:")
        pivot_df = metrics_df.pivot(index='step', columns='metric_name', values='metric_value')
        click.echo(tabulate(pivot_df, headers=pivot_df.columns, tablefmt="grid"))
    else:
        click.echo("\n No metrics recorded")

    conn.close()


@cli.command()
@click.argument('exp1')
@click.argument('exp2')
def compare(exp1, exp2):
    """Compare two experiments"""
    db_path = get_db_path()

    if not Path(db_path).exists():
        click.echo(" No DevML database found.")
        return

    conn = sqlite3.connect(db_path)

    query = """
            SELECT e.experiment_name, m.step, m.metric_name, m.metric_value
            FROM experiments e
                     JOIN metrics m ON e.id = m.experiment_id
            WHERE e.experiment_name IN (?, ?)
            ORDER BY m.step, m.metric_name \
            """

    df = pd.read_sql_query(query, conn, params=(exp1, exp2))
    conn.close()

    if df.empty:
        click.echo(f" No data found for: {exp1}, {exp2}")
        return

    click.echo(f"\n Comparing: {exp1} vs {exp2}")

    comparison = df.pivot_table(
        index=['step', 'metric_name'],
        columns='experiment_name',
        values='metric_value'
    )

    click.echo(tabulate(comparison, headers=comparison.columns, tablefmt="grid"))


@cli.command()
@click.option('--port', default=5000)
def dashboard(port):
    """Launch web dashboard"""
    try:
        from ..dashboard import run_dashboard
        run_dashboard(port=port)
    except Exception as e:
        click.echo(f" Error: {e}")


@cli.command()
@click.argument('experiment_name')
def export(experiment_name):
    """Export experiment as markdown report"""
    db_path = get_db_path()

    if not Path(db_path).exists():
        click.echo(" No DevML database found.")
        return

    conn = sqlite3.connect(db_path)

    # Get experiment
    exp_query = "SELECT * FROM experiments WHERE experiment_name = ?"
    exp_cursor = conn.cursor()
    exp_cursor.execute(exp_query, (experiment_name,))
    exp_row = exp_cursor.fetchone()

    if not exp_row:
        click.echo(f" Experiment '{experiment_name}' not found")
        return

    # Get metrics
    metrics_query = """
                    SELECT step, metric_name, metric_value
                    FROM metrics
                    WHERE experiment_id = ?
                    ORDER BY step, metric_name \
                    """

    metrics_df = pd.read_sql_query(metrics_query, conn, params=(exp_row[0],))
    conn.close()

    # Generate markdown
    markdown = f"""# DevML Experiment Report

## Experiment: {experiment_name}

- **Project**: {exp_row[1]}
- **Started**: {datetime.fromtimestamp(exp_row[3])}
- **Status**: {exp_row[5]}

## Metrics

"""

    if not metrics_df.empty:
        pivot_df = metrics_df.pivot(index='step', columns='metric_name', values='metric_value')
        markdown += pivot_df.to_markdown()
    else:
        markdown += "No metrics recorded."

    # Save file
    filename = f"{experiment_name}_report.md"
    with open(filename, 'w') as f:
        f.write(markdown)

    click.echo(f" Report saved: {filename}")


@cli.command()
def git_status():
    """Show git status for experiments"""
    from devml.integrations.git_integration import GitIntegration

    git = GitIntegration()

    if not git.is_git_repo:
        click.echo(" Not in a git repository")
        return

    info = git.get_git_info()

    click.echo(" Git Status:")
    click.echo(f"  Branch: {info['branch']}")
    click.echo(f"  Commit: {info['commit']}")
    click.echo(f"  Clean: {'✅' if info['is_clean'] else '❌'}")

    if info['message']:
        click.echo(f"  Message: {info['message']}")

    if not info['is_clean']:
        click.echo("\n Uncommitted changes detected!")
        if info['diff_stats']:
            click.echo(info['diff_stats'])


@cli.command()
@click.argument('branch_name')
def branch_experiments(branch_name):
    """Show experiments from specific git branch"""
    db_path = get_db_path()

    if not Path(db_path).exists():
        click.echo(" No DevML database found.")
        return

    conn = sqlite3.connect(db_path)


    click.echo(f" Experiments from branch: {branch_name}")
    click.echo(" Full branch filtering coming soon!")

    conn.close()



@cli.command()
@click.option('--json', 'output_json', is_flag=True, help='Output as JSON')
def list(output_json):
    """List all experiments"""
    db_path = get_db_path()

    if not Path(db_path).exists():
        if output_json:
            click.echo('[]')
        else:
            click.echo(" No DevML database found. Run 'devml init' first.")
        return

    conn = sqlite3.connect(db_path)

    query = """
            SELECT e.experiment_name, \
                   e.project_name, \
                   e.status, \
                   datetime(e.start_time, 'unixepoch') as start_time, \
                   CASE \
                       WHEN e.end_time IS NOT NULL \
                           THEN printf('%.1f', e.end_time - e.start_time) || 's' \
                       ELSE 'running' \
                       END                             as duration
            FROM experiments e
            ORDER BY e.start_time DESC \
            """

    df = pd.read_sql_query(query, conn)
    conn.close()

    if df.empty:
        if output_json:
            click.echo('[]')
        else:
            click.echo(" No experiments found")
        return

    if output_json:
        click.echo(df.to_json(orient='records'))
    else:
        click.echo("\n DevML Experiments:")
        click.echo(tabulate(df, headers=df.columns, tablefmt="grid"))
        click.echo()

if __name__ == '__main__':
    cli()