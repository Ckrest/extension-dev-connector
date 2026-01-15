# Extension Dev Connector

HTTP bridge server that enables programmatic control of Chrome extension development.

## Features

- Reload extensions without opening DevTools
- Refresh active tab after reload
- List all/dev extensions
- Enable/disable extensions
- Full test cycle automation (reload → refresh → capture logs)

## How It Works

This server acts as a bridge between automation tools (like MCP) and a companion Chrome extension. The companion extension polls the server for pending commands and executes them using Chrome's extension APIs.

## Usage

Start the server:

```bash
python server.py
```

The server listens on port 9222 by default.

## API Endpoints

- `GET /status` - Check server status
- `GET /extensions` - List all extensions
- `GET /extensions/dev` - List development (unpacked) extensions
- `POST /reload/<extension_id>` - Reload an extension
- `POST /enable/<extension_id>` - Enable an extension
- `POST /disable/<extension_id>` - Disable an extension
- `POST /refresh` - Refresh active tab

## Requirements

- Python 3.8+
- Companion Chrome extension (polls for commands)

## License

MIT
