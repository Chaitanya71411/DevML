const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const { exec } = require('child_process');

class DevMLExperimentsProvider {
    constructor(workspaceRoot) {
        this.workspaceRoot = workspaceRoot;
        this._onDidChangeTreeData = new vscode.EventEmitter();
        this.onDidChangeTreeData = this._onDidChangeTreeData.event;
    }

    refresh() {
        this._onDidChangeTreeData.fire();
    }

    getTreeItem(element) {
        return element;
    }

    getChildren(element) {
        if (!this.workspaceRoot) {
            return Promise.resolve([]);
        }

        if (!element) {
            return this.getExperiments();
        }

        return Promise.resolve([]);
    }

    async getExperiments() {
        const devmlPath = path.join(this.workspaceRoot, '.devml', 'experiments.db');

        if (!fs.existsSync(devmlPath)) {
            return [new vscode.TreeItem('No DevML experiments found')];
        }

        try {
            // Use devml CLI to get experiments
            const experiments = await this.runDevMLCommand('list --json');

            return experiments.map(exp => {
                const item = new vscode.TreeItem(
                    exp.experiment_name,
                    vscode.TreeItemCollapsibleState.None
                );

                item.description = `${exp.status} - ${exp.project_name}`;
                item.tooltip = `Status: ${exp.status}\nProject: ${exp.project_name}\nStarted: ${exp.start_time}`;

                if (exp.status === 'running') {
                    item.iconPath = new vscode.ThemeIcon('play');
                } else {
                    item.iconPath = new vscode.ThemeIcon('check');
                }

                item.command = {
                    command: 'devml.showExperiment',
                    title: 'Show Experiment',
                    arguments: [exp.experiment_name]
                };

                return item;
            });
        } catch (error) {
            return [new vscode.TreeItem(`Error: ${error.message}`)];
        }
    }

    runDevMLCommand(command) {
        return new Promise((resolve, reject) => {
            exec(`devml ${command}`, { cwd: this.workspaceRoot }, (error, stdout, stderr) => {
                if (error) {
                    reject(error);
                    return;
                }

                try {
                    if (command.includes('--json')) {
                        resolve(JSON.parse(stdout));
                    } else {
                        resolve(stdout);
                    }
                } catch (parseError) {
                    resolve(stdout);
                }
            });
        });
    }
}

function activate(context) {
    const workspaceRoot = vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders.length > 0
        ? vscode.workspace.workspaceFolders[0].uri.fsPath
        : undefined;

    const experimentsProvider = new DevMLExperimentsProvider(workspaceRoot);
    vscode.window.registerTreeDataProvider('devmlExperiments', experimentsProvider);

    // Commands
    let viewExperiments = vscode.commands.registerCommand('devml.viewExperiments', () => {
        const panel = vscode.window.createWebviewPanel(
            'devmlDashboard',
            'DevML Dashboard',
            vscode.ViewColumn.One,
            {
                enableScripts: true
            }
        );

        panel.webview.html = getWebviewContent();
    });

    let startExperiment = vscode.commands.registerCommand('devml.startExperiment', async () => {
        const expName = await vscode.window.showInputBox({
            prompt: 'Enter experiment name (optional)',
            placeHolder: 'Will auto-generate if empty'
        });

        const terminal = vscode.window.createTerminal('DevML');
        if (expName) {
            terminal.sendText(`python -c "import devml; devml.init(experiment_name='${expName}'); print('Experiment ${expName} started!')"`);
        } else {
            terminal.sendText(`python -c "import devml; devml.init(); print('Experiment started!')"`);
        }
        terminal.show();

        setTimeout(() => experimentsProvider.refresh(), 2000);
    });

    let refreshExperiments = vscode.commands.registerCommand('devml.refreshExperiments', () => {
        experimentsProvider.refresh();
    });

    let showExperiment = vscode.commands.registerCommand('devml.showExperiment', async (experimentName) => {
        try {
            const result = await experimentsProvider.runDevMLCommand(`show ${experimentName}`);

            const panel = vscode.window.createWebviewPanel(
                'devmlExperiment',
                `DevML: ${experimentName}`,
                vscode.ViewColumn.One,
                {}
            );

            panel.webview.html = `
                <html>
                <body>
                    <h1>${experimentName}</h1>
                    <pre>${result}</pre>
                </body>
                </html>
            `;
        } catch (error) {
            vscode.window.showErrorMessage(`Error showing experiment: ${error.message}`);
        }
    });

    context.subscriptions.push(viewExperiments, startExperiment, refreshExperiments, showExperiment);

    // Status bar
    const statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
    statusBarItem.command = 'devml.viewExperiments';

    function updateStatusBar() {
        if (workspaceRoot && fs.existsSync(path.join(workspaceRoot, '.devml'))) {
            statusBarItem.text = '$(beaker) DevML';
            statusBarItem.tooltip = 'Click to view ML experiments';
            statusBarItem.show();
        } else {
            statusBarItem.hide();
        }
    }

    updateStatusBar();
    context.subscriptions.push(statusBarItem);

    // Watch for .devml directory changes
    if (workspaceRoot) {
        const watcher = vscode.workspace.createFileSystemWatcher(
            new vscode.RelativePattern(workspaceRoot, '.devml/**')
        );

        watcher.onDidChange(() => {
            experimentsProvider.refresh();
            updateStatusBar();
        });

        watcher.onDidCreate(() => {
            experimentsProvider.refresh();
            updateStatusBar();
        });

        context.subscriptions.push(watcher);
    }
}

function getWebviewContent() {
    return `
    <html>
    <head>
        <title>DevML Dashboard</title>
        <style>
            body {
                font-family: var(--vscode-font-family);
                color: var(--vscode-foreground);
                background: var(--vscode-editor-background);
                padding: 20px;
            }
            .experiment {
                border: 1px solid var(--vscode-panel-border);
                border-radius: 4px;
                padding: 15px;
                margin: 10px 0;
                background: var(--vscode-editor-background);
            }
            .experiment h3 {
                margin: 0 0 10px 0;
                color: var(--vscode-textLink-foreground);
            }
        </style>
    </head>
    <body>
        <h1>🚀 DevML Dashboard</h1>
        <p>ML Experiment tracking right in VS Code!</p>
        
        <div class="experiment">
            <h3>Getting Started</h3>
            <p>Use <code>Ctrl+Shift+P</code> and search for "DevML" commands</p>
            <ul>
                <li><strong>DevML: Start New Experiment</strong> - Begin tracking</li>
                <li><strong>DevML: View Experiments</strong> - See all experiments</li>
                <li><strong>DevML: Refresh Experiments</strong> - Update the list</li>
            </ul>
        </div>
        
        <div class="experiment">
            <h3>Quick Start Code</h3>
            <pre><code>import devml

# Start tracking
devml.init(experiment_name="my_experiment")

# Log metrics
for epoch in range(10):
    loss = train_one_epoch()
    accuracy = evaluate()
    
    devml.log({
        "loss": loss,
        "accuracy": accuracy
    }, step=epoch)

# Finish experiment
devml.finish()
</code></pre>
        </div>
    </body>
    </html>
    `;
}

function deactivate() {}

module.exports = {
    activate,
    deactivate
};