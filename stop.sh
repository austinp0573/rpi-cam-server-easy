#!/bin/bash

# stop camera server

echo -e "stopping camera server..."

# find and kill the server process
if pgrep -f "camera_server.py" > /dev/null; then
    pkill -f "camera_server.py"
    
    # wait for process to stop
    sleep 2
    
    # verify it stopped
    if ! pgrep -f "camera_server.py" > /dev/null; then
        echo -e "server stopped"
    else
        echo -e "server did not stop gracefully, forcing..."
        pkill -9 -f "camera_server.py"
        sleep 1
        echo -e "server force stopped"
    fi
else
    echo -e "server is not running"
fi
