#!/usr/bin/env python3
"""
simple camera server
streams camera feed via MJPEG to web browser
designed for raspberry pi 5 + compatible camera module
"""

import io
import logging
import time
import argparse
from threading import Thread, Event
from datetime import datetime
from flask import Flask, Response, render_template_string, jsonify

try:
    from picamera2 import Picamera2
    from picamera2.encoders import JpegEncoder
    from picamera2.outputs import FileOutput
except ImportError:
    print("ERROR: picamera2 not installed")
    print("install with: sudo apt install python3-picamera2")
    exit(1)

# configuration

# default camera settings
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
DEFAULT_FPS = 30
DEFAULT_PORT = 8000

# logging
LOG_FILE = "camera_server.log"
LOG_LEVEL = logging.INFO

# HTML template (embedded)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Camera Feed</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: #1a1a1a;
            color: #fff;
            display: flex;
            flex-direction: column;
            min-height: 100vh;
        }
        
        header {
            background: #2d2d2d;
            padding: 1rem 2rem;
            box-shadow: 0 2px 10px rgba(0,0,0,0.3);
        }
        
        h1 {
            font-size: 1.5rem;
            font-weight: 600;
        }
        
        .container {
            flex: 1;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            padding: 2rem;
        }
        
        .video-container {
            width: 100%;
            max-width: 1920px;
            background: #000;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 10px 40px rgba(0,0,0,0.5);
        }
        
        .video-wrapper {
            position: relative;
            padding-bottom: 56.25%; /* 16:9 aspect ratio */
            height: 0;
            overflow: hidden;
        }
        
        .video-wrapper img {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            object-fit: contain;
        }
        
        .status {
            margin-top: 1.5rem;
            padding: 1rem 2rem;
            background: #2d2d2d;
            border-radius: 8px;
            display: flex;
            gap: 2rem;
            flex-wrap: wrap;
            justify-content: center;
        }
        
        .status-item {
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }
        
        .status-dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #4caf50;
            animation: pulse 2s infinite;
        }
        
        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.5; }
        }
        
        .status-text {
            font-size: 0.9rem;
            color: #aaa;
        }
        
        .status-value {
            font-weight: 600;
            color: #fff;
        }
        
        footer {
            padding: 1rem;
            text-align: center;
            color: #666;
            font-size: 0.85rem;
        }
        
        /* Mobile responsive */
        @media (max-width: 768px) {
            header {
                padding: 1rem;
            }
            
            h1 {
                font-size: 1.2rem;
            }
            
            .container {
                padding: 1rem;
            }
            
            .status {
                padding: 1rem;
                gap: 1rem;
            }
        }
        
        /* Loading state */
        .loading {
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 400px;
            color: #666;
        }
    </style>
</head>
<body>
    <header>
        <h1>📷 Camera Feed</h1>
    </header>
    
    <div class="container">
        <div class="video-container">
            <div class="video-wrapper">
                <img id="stream" src="/stream" alt="Camera feed">
            </div>
        </div>
        
        <div class="status">
            <div class="status-item">
                <div class="status-dot"></div>
                <span class="status-text">Status: <span class="status-value">Live</span></span>
            </div>
            <div class="status-item">
                <span class="status-text">Resolution: <span class="status-value" id="resolution">Loading...</span></span>
            </div>
            <div class="status-item">
                <span class="status-text">FPS: <span class="status-value" id="fps">Loading...</span></span>
            </div>
            <div class="status-item">
                <span class="status-text">Uptime: <span class="status-value" id="uptime">Loading...</span></span>
            </div>
        </div>
    </div>
    
    <footer>
        Raspberry Pi Camera Server • Secure access via Tailscale
    </footer>
    
    <script>
        // Update status information
        async function updateStatus() {
            try {
                const response = await fetch('/api/status');
                const data = await response.json();
                
                document.getElementById('resolution').textContent = 
                    `${data.width}x${data.height}`;
                document.getElementById('fps').textContent = data.fps;
                document.getElementById('uptime').textContent = data.uptime;
            } catch (error) {
                console.error('Failed to update status:', error);
            }
        }
        
        // Update every 5 seconds
        updateStatus();
        setInterval(updateStatus, 5000);
        
        // Handle stream errors
        const streamImg = document.getElementById('stream');
        streamImg.onerror = function() {
            console.error('Stream error');
            // Try to reconnect after 2 seconds
            setTimeout(() => {
                streamImg.src = '/stream?' + new Date().getTime();
            }, 2000);
        };
    </script>
</body>
</html>
"""

# MJPEG streaming output

class StreamingOutput(io.BufferedIOBase):
    """
    output class for MJPEG streaming
    captures JPEG frames from camera and makes them available to flask
    """
    
    def __init__(self):
        self.frame = None
        self.condition = Event()
    
    def write(self, buf):
        """called by camera when new frame is available"""
        self.frame = buf
        self.condition.set()
        return len(buf)

# Camera Server

class CameraServer:
    """
    simple camera server with MJPEG streaming
    """
    
    def __init__(self, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT, fps=DEFAULT_FPS):
        self.width = width
        self.height = height
        self.fps = fps
        self.start_time = time.time()
        
        # setup logging
        self._setup_logging()
        
        # initialize camera
        self.camera = None
        self.output = StreamingOutput()
        self._init_camera()
        
        # flask app
        self.app = Flask(__name__)
        self._setup_routes()
        
        self.logger.info("camera server initialized")
    
    def _setup_logging(self):
        """configure logging"""
        logging.basicConfig(
            level=LOG_LEVEL,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(LOG_FILE),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def _init_camera(self):
        """initialize the camera"""
        self.logger.info("initializing camera...")
        
        try:
            self.camera = Picamera2()
            
            # configure camera
            config = self.camera.create_video_configuration(
                main={"size": (self.width, self.height), "format": "RGB888"},
                controls={"FrameRate": self.fps}
            )
            self.camera.configure(config)
            
            # start camera
            self.camera.start_recording(JpegEncoder(), FileOutput(self.output))
            
            self.logger.info(f"camera initialized: {self.width}x{self.height} @ {self.fps}fps")
            
        except Exception as e:
            self.logger.error(f"failed to initialize camera: {e}")
            raise
    
    def _setup_routes(self):
        """setup flask routes"""
        
        @self.app.route('/')
        def index():
            """serve the main page"""
            return render_template_string(HTML_TEMPLATE)
        
        @self.app.route('/stream')
        def stream():
            """MJPEG stream endpoint"""
            return Response(
                self._generate_frames(),
                mimetype='multipart/x-mixed-replace; boundary=frame'
            )
        
        @self.app.route('/api/status')
        def status():
            """status endpoint"""
            uptime_seconds = int(time.time() - self.start_time)
            hours = uptime_seconds // 3600
            minutes = (uptime_seconds % 3600) // 60
            seconds = uptime_seconds % 60
            
            return jsonify({
                'width': self.width,
                'height': self.height,
                'fps': self.fps,
                'uptime': f"{hours:02d}:{minutes:02d}:{seconds:02d}",
                'timestamp': datetime.now().isoformat()
            })
    
    def _generate_frames(self):
        """
        generator function for MJPEG stream
        yields frames in multipart format
        """
        while True:
            # wait for new frame
            self.output.condition.wait()
            self.output.condition.clear()
            
            frame = self.output.frame
            
            # yield frame in MJPEG format
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
    
    def run(self, host='0.0.0.0', port=DEFAULT_PORT):
        """start the server"""
        self.logger.info(f"starting server on http://{host}:{port}")
        self.logger.info("press Ctrl+C to stop")
        
        try:
            self.app.run(host=host, port=port, threaded=True)
        except KeyboardInterrupt:
            self.logger.info("stopping server...")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """cleanup resources"""
        self.logger.info("cleaning up...")
        if self.camera:
            self.camera.stop_recording()
            self.camera.close()
        self.logger.info("cleanup complete")

# main

def main():
    """main entry point"""
    parser = argparse.ArgumentParser(description='simple camera server')
    parser.add_argument('--width', type=int, default=DEFAULT_WIDTH,
                        help=f'Video width (default: {DEFAULT_WIDTH})')
    parser.add_argument('--height', type=int, default=DEFAULT_HEIGHT,
                        help=f'Video height (default: {DEFAULT_HEIGHT})')
    parser.add_argument('--fps', type=int, default=DEFAULT_FPS,
                        help=f'Frame rate (default: {DEFAULT_FPS})')
    parser.add_argument('--port', type=int, default=DEFAULT_PORT,
                        help=f'Server port (default: {DEFAULT_PORT})')
    
    args = parser.parse_args()
    
    # create and run server
    server = CameraServer(width=args.width, height=args.height, fps=args.fps)
    server.run(port=args.port)


if __name__ == '__main__':
    main()