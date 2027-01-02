# Forge3D AI Studio

Forge3D is a native Blender extension with a local AI orchestrator. This repository includes a Node.js CLI for installing or updating the Blender extension.

## Requirements
- Blender 4.2 or newer
- Node.js 20 or newer
- Python 3
- Internet access

## Install with npm
After the package is published to the npm registry:
~~~powershell
npm install --global forge3d-blender
forge3d install
~~~

Before npm publication, install directly from this GitHub branch:
~~~powershell
npm install --global github:skiper-xma/blender_native_ai_test_A#feature/npm-installer
forge3d install --ref feature/npm-installer
~~~

The CLI downloads the repository source, runs the existing Python ZIP builder, then uses Blender's own command-line extension manager to install and enable the ZIP.

## Commands
~~~powershell
forge3d doctor
forge3d install
forge3d update
forge3d uninstall
~~~

If Blender is not on PATH:
~~~powershell
forge3d install --blender "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe"
~~~

Or set BLENDER_EXECUTABLE to the full Blender executable path.

## Notes
- The CLI installs the extension only. The local AI orchestrator and AI provider are configured separately.
- The npm registry package must be published by an account authorized to publish the forge3d-blender package name.
- The npm CLI wrapper is MIT-licensed; the Blender extension retains its GPL-2.0-or-later license.
