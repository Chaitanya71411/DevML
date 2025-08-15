from flask import Flask, render_template_string, jsonify
import sqlite3
import pandas as pd
from pathlib import Path
import json
import plotly.graph_objs as go
import plotly.utils

app = Flask(__name__)


def get_db_path():
    devml_dir = Path.cwd() / ".devml"
    return str(devml_dir / "experiments.db")


@app.route('/')
def index():
    return render_template_string(DASHBOARD_HTML)


@app.route('/api/experiments')
def api_experiments():
    db_path = get_db_path()

    if not Path(db_path).exists():
        return jsonify([])

    conn = sqlite3.connect(db_path)

    query = """
            SELECT e.id, \
                   e.experiment_name, \
                   e.project_name, \
                   e.status, \
                   e.start_time, \
                   e.end_time
            FROM experiments e
            ORDER BY e.start_time DESC \
            """

    experiments = []
    cursor = conn.cursor()
    cursor.execute(query)

    for row in cursor.fetchall():
        exp_id, name, project, status, start_time, end_time = row

        # Get latest metrics for each metric type
        metrics_query = """
                        SELECT metric_name, metric_value, MAX(step) as max_step
                        FROM metrics
                        WHERE experiment_id = ?
                        GROUP BY metric_name
                        ORDER BY metric_name \
                        """

        metrics_cursor = conn.cursor()
        metrics_cursor.execute(metrics_query, (exp_id,))

        latest_metrics = {}
        for metric_row in metrics_cursor.fetchall():
            metric_name, metric_value, max_step = metric_row
            latest_metrics[metric_name] = metric_value

        experiments.append({
            'id': exp_id,
            'name': name,
            'project': project,
            'status': status,
            'start_time': start_time,
            'end_time': end_time,
            'latest_metrics': latest_metrics
        })

    conn.close()
    return jsonify(experiments)


@app.route('/api/experiment/<exp_name>/plot')
def api_experiment_plot(exp_name):
    db_path = get_db_path()

    if not Path(db_path).exists():
        return jsonify({'error': 'No database found'})

    conn = sqlite3.connect(db_path)

    # First get the experiment ID
    exp_query = """
                SELECT id \
                FROM experiments \
                WHERE experiment_name = ? \
                """
    cursor = conn.cursor()
    cursor.execute(exp_query, (exp_name,))
    exp_result = cursor.fetchone()

    if not exp_result:
        conn.close()
        return jsonify({'error': f'Experiment {exp_name} not found'})

    exp_id = exp_result[0]

    # Now get all metrics for this experiment
    metrics_query = """
                    SELECT step, metric_name, metric_value, timestamp
                    FROM metrics
                    WHERE experiment_id = ?
                    ORDER BY step ASC, metric_name \
                    """

    df = pd.read_sql_query(metrics_query, conn, params=(exp_id,))
    conn.close()

    print(f"Debug: Found {len(df)} metric records for experiment {exp_name}")
    print(f"Debug: Metrics data preview:\n{df.head()}")

    if df.empty:
        return jsonify({'error': 'No metrics data found'})

    # Create plots for each metric
    plots = {}
    metric_names = df['metric_name'].unique()
    print(f"Debug: Unique metrics found: {metric_names}")

    for metric_name in metric_names:
        metric_data = df[df['metric_name'] == metric_name].sort_values('step')

        print(f"Debug: Creating plot for {metric_name} with {len(metric_data)} points")
        print(f"Debug: Steps: {metric_data['step'].tolist()}")
        print(f"Debug: Values: {metric_data['metric_value'].tolist()}")

        # Create the trace
        trace = go.Scatter(
            x=metric_data['step'].tolist(),
            y=metric_data['metric_value'].tolist(),
            mode='lines+markers',
            name=metric_name,
            line=dict(width=2),
            marker=dict(size=6)
        )

        # Create layout
        layout = go.Layout(
            title=dict(
                text=f'{metric_name} over Steps',
                x=0.5,
                font=dict(size=18)
            ),
            xaxis=dict(
                title='Step',
                showgrid=True,
                gridwidth=1,
                gridcolor='rgba(128,128,128,0.2)'
            ),
            yaxis=dict(
                title=metric_name,
                showgrid=True,
                gridwidth=1,
                gridcolor='rgba(128,128,128,0.2)'
            ),
            plot_bgcolor='white',
            paper_bgcolor='white',
            hovermode='x unified'
        )

        # Create figure
        fig = go.Figure(data=[trace], layout=layout)

        # Convert to JSON
        plots[metric_name] = json.loads(plotly.utils.PlotlyJSONEncoder().encode(fig))

    print(f"Debug: Created {len(plots)} plots")
    return jsonify(plots)


# Add a debug endpoint to check data
@app.route('/api/debug/<exp_name>')
def debug_experiment(exp_name):
    db_path = get_db_path()

    if not Path(db_path).exists():
        return jsonify({'error': 'No database'})

    conn = sqlite3.connect(db_path)

    # Get experiment info
    exp_query = "SELECT * FROM experiments WHERE experiment_name = ?"
    exp_df = pd.read_sql_query(exp_query, conn, params=(exp_name,))

    if exp_df.empty:
        conn.close()
        return jsonify({'error': 'Experiment not found'})

    exp_id = exp_df.iloc[0]['id']

    # Get all metrics
    metrics_query = "SELECT * FROM metrics WHERE experiment_id = ? ORDER BY step"
    metrics_df = pd.read_sql_query(metrics_query, conn, params=(exp_id,))

    conn.close()

    return jsonify({
        'experiment': exp_df.to_dict('records')[0],
        'metrics': metrics_df.to_dict('records'),
        'metrics_count': len(metrics_df)
    })


DASHBOARD_HTML = '''
<!DOCTYPE html>
<html>
<head>
    <title>DevML Dashboard</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            color: #333;
        }

        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }

        .header {
            text-align: center;
            color: white;
            margin-bottom: 40px;
        }

        .header h1 {
            font-size: 3em;
            margin-bottom: 10px;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }

        .header p {
            font-size: 1.2em;
            opacity: 0.9;
        }

        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }

        .stat-card {
            background: rgba(255,255,255,0.95);
            border-radius: 15px;
            padding: 25px;
            text-align: center;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            backdrop-filter: blur(10px);
        }

        .stat-number {
            font-size: 2.5em;
            font-weight: bold;
            color: #667eea;
            margin-bottom: 5px;
        }

        .stat-label {
            color: #666;
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 1px;
        }

        .experiments-section {
            background: rgba(255,255,255,0.95);
            border-radius: 20px;
            padding: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            backdrop-filter: blur(10px);
        }

        .section-title {
            font-size: 1.8em;
            margin-bottom: 25px;
            color: #333;
            display: flex;
            align-items: center;
        }

        .section-title::before {
            content: " ";
            margin-right: 10px;
        }

        .experiment-grid {
            display: grid;
            gap: 20px;
        }

        .experiment-card {
            background: white;
            border: 2px solid transparent;
            border-radius: 15px;
            padding: 20px;
            transition: all 0.3s ease;
            cursor: pointer;
            position: relative;
            overflow: hidden;
        }

        .experiment-card:hover {
            border-color: #667eea;
            transform: translateY(-5px);
            box-shadow: 0 15px 40px rgba(102, 126, 234, 0.2);
        }

        .experiment-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }

        .experiment-name {
            font-size: 1.3em;
            font-weight: bold;
            color: #333;
        }

        .status-badge {
            padding: 5px 12px;
            border-radius: 20px;
            font-size: 0.8em;
            font-weight: bold;
            text-transform: uppercase;
        }

        .status-finished {
            background: #d4edda;
            color: #155724;
        }

        .status-running {
            background: #fff3cd;
            color: #856404;
        }

        .experiment-meta {
            color: #666;
            margin-bottom: 15px;
            font-size: 0.9em;
        }

        .metrics-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
            gap: 10px;
            margin-top: 15px;
        }

        .metric-item {
            background: #f8f9fa;
            padding: 10px;
            border-radius: 8px;
            text-align: center;
        }

        .metric-name {
            font-size: 0.8em;
            color: #666;
            margin-bottom: 2px;
        }

        .metric-value {
            font-size: 1.1em;
            font-weight: bold;
            color: #333;
        }

        .loading {
            text-align: center;
            color: #666;
            padding: 40px;
            font-size: 1.1em;
        }

        .plot-modal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.8);
            z-index: 1000;
        }

        .plot-content {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: white;
            border-radius: 15px;
            padding: 20px;
            max-width: 90vw;
            max-height: 90vh;
            overflow: auto;
            min-width: 800px;
            min-height: 600px;
        }

        .close-btn {
            position: absolute;
            top: 10px;
            right: 15px;
            font-size: 24px;
            cursor: pointer;
            color: #666;
            z-index: 1001;
        }

        .close-btn:hover {
            color: #333;
        }

        .debug-btn {
            margin-left: 10px;
            padding: 5px 10px;
            background: #17a2b8;
            color: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 0.8em;
        }

        .debug-btn:hover {
            background: #138496;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 DevML</h1>
            <p>Developer-First ML Experiment Tracking</p>
        </div>

        <div class="stats">
            <div class="stat-card">
                <div class="stat-number" id="total-experiments">-</div>
                <div class="stat-label">Total Experiments</div>
            </div>
            <div class="stat-card">
                <div class="stat-number" id="running-experiments">-</div>
                <div class="stat-label">Running</div>
            </div>
            <div class="stat-card">
                <div class="stat-number" id="finished-experiments">-</div>
                <div class="stat-label">Finished</div>
            </div>
        </div>

        <div class="experiments-section">
            <h2 class="section-title">Recent Experiments</h2>
            <div id="experiments-list" class="loading">
                Loading experiments...
            </div>
        </div>
    </div>

    <div id="plot-modal" class="plot-modal">
        <div class="plot-content">
            <span class="close-btn" onclick="closePlotModal()">&times;</span>
            <div id="plot-container"></div>
        </div>
    </div>

    <script>
        let experiments = [];

        async function loadExperiments() {
            try {
                const response = await fetch('/api/experiments');
                experiments = await response.json();

                updateStats();
                displayExperiments();

            } catch (error) {
                document.getElementById('experiments-list').innerHTML = 
                    '<div class="loading">Error loading experiments: ' + error.message + '</div>';
            }
        }

        function updateStats() {
            const total = experiments.length;
            const running = experiments.filter(e => e.status === 'running').length;
            const finished = experiments.filter(e => e.status === 'finished').length;

            document.getElementById('total-experiments').textContent = total;
            document.getElementById('running-experiments').textContent = running;
            document.getElementById('finished-experiments').textContent = finished;
        }

        function displayExperiments() {
            const container = document.getElementById('experiments-list');

            if (experiments.length === 0) {
                container.innerHTML = '<div class="loading">No experiments found. Start tracking some experiments!</div>';
                return;
            }

            container.innerHTML = '<div class="experiment-grid">' + 
                experiments.map(exp => `
                    <div class="experiment-card">
                        <div class="experiment-header">
                            <div class="experiment-name">${exp.name}</div>
                            <div>
                                <span class="status-badge status-${exp.status}">${exp.status}</span>
                                <button class="debug-btn" onclick="debugExperiment('${exp.name}')">Debug</button>
                            </div>
                        </div>
                        <div class="experiment-meta">
                            📂 ${exp.project} •   ${new Date(exp.start_time * 1000).toLocaleString()}
                        </div>
                        <div class="metrics-grid">
                            ${Object.entries(exp.latest_metrics).map(([key, value]) => `
                                <div class="metric-item">
                                    <div class="metric-name">${key}</div>
                                    <div class="metric-value">${typeof value === 'number' ? value.toFixed(4) : value}</div>
                                </div>
                            `).join('')}
                        </div>
                        <div style="margin-top: 15px; text-align: center;">
                            <button onclick="showExperimentPlots('${exp.name}')" 
                                    style="background: #667eea; color: white; border: none; padding: 10px 20px; border-radius: 8px; cursor: pointer;">
                                📊 View Plots
                            </button>
                        </div>
                    </div>
                `).join('') + '</div>';
        }

        async function debugExperiment(expName) {
            try {
                const response = await fetch(`/api/debug/${expName}`);
                const data = await response.json();

                console.log('Debug data for', expName, data);
                alert(`Debug info for ${expName}:\n` + 
                      `Metrics count: ${data.metrics_count}\n` + 
                      `Check console for full data`);

            } catch (error) {
                console.error('Debug error:', error);
                alert('Debug error: ' + error.message);
            }
        }

        async function showExperimentPlots(expName) {
            try {
                console.log('Loading plots for:', expName);

                const response = await fetch(`/api/experiment/${expName}/plot`);
                const plots = await response.json();

                console.log('Received plots:', plots);

                if (plots.error) {
                    alert('Error: ' + plots.error);
                    return;
                }

                const container = document.getElementById('plot-container');
                container.innerHTML = `<h2 style="margin-bottom: 20px;">📊 ${expName}</h2>`;

                const plotCount = Object.keys(plots).length;
                console.log('Number of plots to create:', plotCount);

                if (plotCount === 0) {
                    container.innerHTML += '<p>No plots available for this experiment.</p>';
                } else {
                    for (const [metricName, plotData] of Object.entries(plots)) {
                        console.log('Creating plot for metric:', metricName);

                        const plotDiv = document.createElement('div');
                        plotDiv.id = `plot-${metricName.replace(/[^a-zA-Z0-9]/g, '_')}`;
                        plotDiv.style.height = '400px';
                        plotDiv.style.marginBottom = '20px';
                        plotDiv.style.border = '1px solid #ddd';
                        container.appendChild(plotDiv);

                        try {
                            await Plotly.newPlot(plotDiv.id, plotData.data, plotData.layout, {responsive: true});
                            console.log('Successfully created plot for:', metricName);
                        } catch (plotError) {
                            console.error('Error creating plot for', metricName, plotError);
                            plotDiv.innerHTML = `<div style="padding: 20px; text-align: center; color: red;">Error creating plot for ${metricName}</div>`;
                        }
                    }
                }

                document.getElementById('plot-modal').style.display = 'block';

            } catch (error) {
                console.error('Error loading plots:', error);
                alert('Error loading plots: ' + error.message);
            }
        }

        function closePlotModal() {
            document.getElementById('plot-modal').style.display = 'none';
        }

        // Load experiments when page loads
        loadExperiments();

        // Refresh every 30 seconds
        setInterval(loadExperiments, 30000);

        // Close modal when clicking outside
        window.onclick = function(event) {
            const modal = document.getElementById('plot-modal');
            if (event.target == modal) {
                modal.style.display = 'none';
            }
        }
    </script>
</body>
</html>
'''


def run_dashboard(port=5000, debug=True):
    print(f" DevML Dashboard starting at http://localhost:{port}")
    print(" Click on experiments to view plots!")
    print(" Use Debug button to check data")
    print("Press Ctrl+C to stop")
    app.run(port=port, debug=debug, host='0.0.0.0')


if __name__ == '__main__':
    run_dashboard()

if __name__ == "__main__":
    port = find_free_port() or 5000
    app.run(host='localhost', port=port, debug=True)