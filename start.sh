#!/bin/bash

# start camera server

set -e

echo -e "Starting camera server...$"

# check if already running
if pgrep -f "camera_server.py" > /dev/null; then
    echo -e "server already running"
    echo "use ./stop.sh to stop it first"
    exit 1
fi

# check virtual environment exists
if [ ! -d "venv" ]; then
    echo -e "virtual environment not found"
    echo "run ./setup.sh first"
    exit 1
fi

# activate virtual environment
echo "activating virtual environment..."
source venv/bin/activate

# get tailscale IP
if command -v tailscale &> /dev/null; then
    TAILSCALE_IP=$(tailscale ip -4 2>/dev/null || echo "unknown")
    TAILSCALE_HOST=$(tailscale status --json 2>/dev/null | grep -o '"HostName":"[^"]*"' | cut -d'"' -f4 || echo "unknown")
else
    TAILSCALE_IP="not-configured"
    TAILSCALE_HOST="not-configured"
fi

# start server in background
echo "starting server on port 8000..."
nohup python3 camera_server.py > camera_server.log 2>&1 &
SERVER_PID=$!

# wait a moment for server to start
sleep 2

# check if server is running
if ps -p $SERVER_PID > /dev/null; then
    echo -e "server started successfully"
    echo ""
    echo -e "Access your camera at"
    
    if [ "$TAILSCALE_IP" != "not-configured" ] && [ "$TAILSCALE_IP" != "unknown" ]; then
        echo -e "  http://$TAILSCALE_IP:8000$"
        
        if [ "$TAILSCALE_HOST" != "unknown" ] && [ "$TAILSCALE_HOST" != "" ]; then
            echo -e "  http://$TAILSCALE_HOST:8000"
        fi
    else
        echo -e "  http://localhost:8000$ (local only)"
        echo ""
        echo "install tailscale for remote access:"
        echo "  curl -fsSL https://tailscale.com/install.sh | sh"
    fi
    
    echo ""
    echo -e "server info:"
    echo "  pid: $SERVER_PID"
    echo "  logs: camera_server.log"
    echo ""
    echo "to stop: ./stop.sh"
    echo "to view logs: tail -f camera_server.log"
else
    echo -e "Failed to start server"
    echo "check camera_server.log for errors"
    exit 1
fi
