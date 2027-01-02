# Forge3D AI Studio

Forge3D is a native Blender extension with a local AI orchestrator. This repository provides two installation routes: a global Node.js CLI installed from GitHub, and a local ZIP workflow.

## Requirements

- Blender 4.2 or newer
- Node.js 20 or newer
- Python 3
- Internet access for the GitHub installer route

## Method 1: Install the global CLI from GitHub

Open PowerShell:

~~~powershell
npm.cmd install --global github:skiper-xma/blender_native_ai_test_A#feature/npm-installer
forge3d.cmd doctor
forge3d.cmd install --ref feature/npm-installer
~~~

This installs the Forge3D command globally. The CLI downloads the selected GitHub branch, runs the Python extension builder, then asks Blender's command-line extension manager to install and enable the built extension.

## Method 2: Install from a downloaded ZIP

1. Download the ZIP for the `feature/npm-installer` branch:
   https://github.com/skiper-xma/blender_native_ai_test_A/archive/refs/heads/feature/npm-installer.zip
2. Extract the ZIP.
3. Open PowerShell in the extracted repository root (the folder containing `package.json`).
4. Run:

~~~powershell
npm.cmd install
npm.cmd run install-blender
~~~

This route uses the Forge3D source already in the extracted folder. It does not download a second copy of the repository.

## Commands

Global CLI:

~~~powershell
forge3d.cmd doctor
forge3d.cmd install --ref feature/npm-installer
forge3d.cmd update --ref feature/npm-installer
forge3d.cmd uninstall
~~~

Local ZIP:

~~~powershell
npm.cmd run doctor
npm.cmd run install-blender
~~~

If Blender is not detected automatically, pass its executable path to the CLI:

~~~powershell
forge3d.cmd install --blender "C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
~~~

For the ZIP workflow, the npm script can also be run directly with an explicit path:

~~~powershell
node .\npm\forge3d.js install-local --blender "C:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
~~~

## Notes

- The CLI installs the Blender extension only. It does not install Blender, Python, Ollama, AI models, or configure API keys.
- The extension declares Blender 4.2+ compatibility; actual GUI behavior should still be tested on each supported Blender version.
- The npm registry package has not been published. The GitHub branch is the current distribution source.
- The npm CLI wrapper is MIT-licensed; the Blender extension retains its GPL-2.0-or-later license.
