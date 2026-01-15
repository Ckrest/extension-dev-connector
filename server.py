#!/usr/bin/env python3
"""
Extension Dev Connector - HTTP server for Extension Dev Helper

Receives extension data from the browser extension and exposes it
to MCP tools and other local programs.

Run: python3 server.py
Port: 3026 (configurable via PORT env var)
"""

import json
import os
import threading
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Dict, List, Any, Optional

PORT = int(os.environ.get('PORT', 3026))

# In-memory state
state = {
    'extensions': [],
    'dev_extensions': [],
    'last_sync': None,
    'pending_commands': [],
}

state_lock = threading.Lock()


class ConnectorHandler(BaseHTTPRequestHandler):
    """Handle HTTP requests from extension and MCP tools."""

    def _send_json(self, data: Any, status: int = 200):
        """Send JSON response."""
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _read_body(self) -> dict:
        """Read and parse JSON body."""
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        return json.loads(body) if body else {}

    def do_OPTIONS(self):
        """Handle CORS preflight."""
        self._send_json({})

    def do_GET(self):
        """Handle GET requests - used by MCP tools."""
        path = self.path.split('?')[0]

        if path == '/status':
            with state_lock:
                self._send_json({
                    'status': 'ok',
                    'last_sync': state['last_sync'],
                    'extension_count': len(state['extensions']),
                    'dev_extension_count': len(state['dev_extensions']),
                })

        elif path == '/extensions':
            with state_lock:
                self._send_json({
                    'status': 'ok',
                    'extensions': state['extensions'],
                })

        elif path == '/dev-extensions':
            with state_lock:
                self._send_json({
                    'status': 'ok',
                    'extensions': state['dev_extensions'],
                })

        elif path == '/extension':
            # Get specific extension by ID
            ext_id = self.path.split('id=')[-1] if 'id=' in self.path else None
            if not ext_id:
                self._send_json({'status': 'error', 'error': 'Missing id parameter'}, 400)
                return

            with state_lock:
                ext = next((e for e in state['extensions'] if e['id'] == ext_id), None)

            if ext:
                self._send_json({'status': 'ok', 'extension': ext})
            else:
                self._send_json({'status': 'error', 'error': 'Extension not found'}, 404)

        else:
            self._send_json({'status': 'error', 'error': 'Unknown endpoint'}, 404)

    def do_POST(self):
        """Handle POST requests - from extension and MCP tools."""
        path = self.path.split('?')[0]

        if path == '/sync':
            # Extension syncing its data
            data = self._read_body()
            with state_lock:
                state['extensions'] = data.get('extensions', [])
                state['dev_extensions'] = data.get('devExtensions', [])
                state['last_sync'] = datetime.now().isoformat()

                # Return any pending commands for the extension to execute
                commands = state['pending_commands']
                state['pending_commands'] = []

            # Debug: Log when commands are being delivered
            if commands:
                print(f"[SYNC] Delivering {len(commands)} commands to extension: {commands}")

            self._send_json({'status': 'ok', 'commands': commands})

        elif path == '/reload':
            # MCP tool requesting extension reload
            data = self._read_body()
            ext_id = data.get('extensionId')
            if not ext_id:
                self._send_json({'status': 'error', 'error': 'Missing extensionId'}, 400)
                return

            print(f"[RELOAD] Queuing reload for extension: {ext_id}")
            with state_lock:
                state['pending_commands'].append({
                    'action': 'reload',
                    'extensionId': ext_id,
                })

            self._send_json({'status': 'ok', 'message': f'Reload queued for {ext_id}'})

        elif path == '/refresh':
            # Refresh the active browser tab
            with state_lock:
                state['pending_commands'].append({
                    'action': 'refresh',
                })

            self._send_json({'status': 'ok', 'message': 'Refresh queued'})

        elif path == '/reload-and-refresh':
            # Reload extension and refresh active tab
            data = self._read_body()
            ext_id = data.get('extensionId')
            if not ext_id:
                self._send_json({'status': 'error', 'error': 'Missing extensionId'}, 400)
                return

            with state_lock:
                state['pending_commands'].append({
                    'action': 'reloadAndRefresh',
                    'extensionId': ext_id,
                })

            self._send_json({'status': 'ok', 'message': f'Reload+refresh queued for {ext_id}'})

        elif path == '/enable':
            data = self._read_body()
            ext_id = data.get('extensionId')
            if not ext_id:
                self._send_json({'status': 'error', 'error': 'Missing extensionId'}, 400)
                return

            with state_lock:
                state['pending_commands'].append({
                    'action': 'enable',
                    'extensionId': ext_id,
                })

            self._send_json({'status': 'ok', 'message': f'Enable queued for {ext_id}'})

        elif path == '/disable':
            data = self._read_body()
            ext_id = data.get('extensionId')
            if not ext_id:
                self._send_json({'status': 'error', 'error': 'Missing extensionId'}, 400)
                return

            with state_lock:
                state['pending_commands'].append({
                    'action': 'disable',
                    'extensionId': ext_id,
                })

            self._send_json({'status': 'ok', 'message': f'Disable queued for {ext_id}'})

        elif path == '/command-result':
            # Extension reporting back command results
            data = self._read_body()
            print(f"[RESULT] Command result from extension: {data}")
            self._send_json({'status': 'ok'})

        else:
            self._send_json({'status': 'error', 'error': 'Unknown endpoint'}, 404)

    def log_message(self, format, *args):
        """Custom log format - suppress noisy /sync polling."""
        # Skip logging for /sync polling (happens every 5 seconds)
        if '/sync' in args[0]:
            return
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {args[0]}")


def main():
    print(f"Extension Dev Connector starting on port {PORT}...")
    server = HTTPServer(('0.0.0.0', PORT), ConnectorHandler)
    print(f"Listening on http://localhost:{PORT}")
    print("Endpoints:")
    print("  GET  /status         - Connector status")
    print("  GET  /extensions     - All extensions")
    print("  GET  /dev-extensions - Development (unpacked) extensions only")
    print("  GET  /extension?id=X - Single extension by ID")
    print("  POST /sync           - Extension data sync (from browser)")
    print("  POST /reload         - Queue extension reload")
    print("  POST /enable         - Queue extension enable")
    print("  POST /disable        - Queue extension disable")
    print()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


if __name__ == '__main__':
    main()
