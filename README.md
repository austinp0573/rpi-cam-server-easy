# Simple Secure Camera Server

**very easy way to view your raspberry pi camera from anywhere (with an internet connection)**

## what this is

A **dead-simple camera server** that lets you:
- View your Pi camera in a web browser
- Access securely from anywhere (phone, laptop, tablet)
- No port forwarding, no complex setup
- Works in under 10 minutes

## how it works

```
    phone/laptop (anywhere)
         ↓
    tailscale vpn (encrypted tunnel)
         ↓
  raspberry pi (where ever you legally put one, make good choices)
         ↓
    camera (I'm using a module 3 wide)
```

just a simple python web server that streams your camera

## what you get

1. **live camera view** in web browser (MJPEG stream)
2. **secure access** via Tailscale VPN (no exposed ports)
3. **mobile-friendly** interface
4. **auto-start** on boot (if you configure that)
5. **simple controls** - start/stop via command line

## quick start

```bash
# 1 run setup (one time)
./setup.sh

# 2 start camera server
./start.sh

# 3 get your tailscale IP
tailscale ip -4

# 4 open in browser
# http://YOUR-TAILSCALE-IP:8000
```

**done** the camera is now accessible from anywhere.

---

## IMPORTANT: complete setup workflow

These files must be **transferred to your Raspberry Pi** first. Here's the complete process:

### complete 4-Step process:

**step 1: transfer files to pi** (on your computer)
```bash
# from your computer, copy files to pi:
cd /home/austin/code/rpi
scp -r cam-server-easy pi@raspberrypi.local:~/

# or use git, usb drive, or sftp
```

**step 2: setup on Pi** (on raspberry pi)
```bash
# ssh into Pi:
ssh pi@raspberrypi.local

# navigate and setup:
cd ~/cam-server-easy
chmod +x setup.sh start.sh stop.sh
./setup.sh

# install tailscale:
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
tailscale ip -4  # save this IP!
```

**step 3: start server** (on Raspberry Pi)
```bash
./start.sh
# Server now running at http://YOUR-TAILSCALE-IP:8000
```

**step 4: view on your devices** (on phone/laptop)
1. install tailscale app/software on your viewing device
2. login with same account as Pi
3. open browser: `http://YOUR-PI-TAILSCALE-IP:8000`

---

## requirements

### hardware
- raspberry pi 5
- compatable camera (I'm using camera module 3 wide)
- power supply
- internet connection

### software (will be installed)
- raspberry Pi OS (install that one yourself, I just did vanilla without recommended software)
- python3 (it is highly unlikely that anything you install for an OS wouldn't already have this)
- tailscale
- picamera2

## features

### what it does
- streams camera to web browser (MJPEG)
- works from anywhere via tailscale
- mobile responsive web interface
- shows camera status
- simple start/stop controls

### what it doesn't do (later version... hopefully)
- no recording (too complex for "simple")
- no AI detection (not needed for viewing)
- no motion detection (keeps it simple)
- no Scrypted (unnecessary complexity)

## file structure

```
cam-server-easy/
├── README.md              # This file
├── SETUP_GUIDE.md         # Detailed setup instructions
├── setup.sh               # Automatic setup script
├── start.sh               # Start camera server
├── stop.sh                # Stop camera server
├── camera_server.py       # Main Python server (200 lines)
├── static/
│   └── index.html         # Web interface
└── systemd/
    └── camera.service     # Auto-start service
```

## installation

### option 1: automatic

```bash
./setup.sh
```

follow prompts, installs everything

### option 2: manual

not documenting that at this time, if you're cloning this, you can probably figure it out without much trouble (probably go with option 1)

## usage

### starts camera
```bash
./start.sh
```

### stop camera
```bash
./stop.sh
```

### view camera
```bash
# get your tailscale IP
tailscale ip -4

# open in browser:
# http://YOUR-TAILSCALE-IP:8000
```

### check status
```bash
# check if running
ps aux | grep camera_server

# view logs
tail -f camera_server.log
```

## access from anywhere

### from your phone
1. install tailscale app
2. login with same account
3. open browser
4. go to: http://YOUR-TAILSCALE-IP:8000

### from your laptop
1. install tailscale
2. login with same account
3. open browser
4. go to: http://YOUR-TAILSCALE-IP:8000

## auto-start on boot

```bash
# install systemd service
sudo cp systemd/camera.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable camera.service
sudo systemctl start camera.service

# check status
sudo systemctl status camera.service
```

should now start automatically when the pi boots

## configuration

The server is configured via environment variables or command-line arguments:

```bash
# default: 8000
PORT=8000 python3 camera_server.py

# or specify port:
python3 camera_server.py --port 8000

# specify camera resolution:
python3 camera_server.py --width 1920 --height 1080

# lower resolution for better performance:
python3 camera_server.py --width 1280 --height 720
```

## troubleshooting

### camera not working

```bash
# check camera
libcamera-hello --list-cameras

# enable camera in config
sudo raspi-config
# interface Options → Camera → Enable

# reboot
sudo reboot
```

### tailscale not working

```bash
# check status
tailscale status

# restart
sudo systemctl restart tailscaled

# re-authenticate
sudo tailscale up
```

### can't access web interface

```bash
# check if server is running
ps aux | grep camera_server

# check logs
tail -f camera_server.log

# check port
sudo netstat -tlnp | grep 8000

# restart server
./stop.sh
./start.sh
```

### poor performance

```bash
# use lower resolution
python3 camera_server.py --width 1280 --height 720 --fps 15

# or even lower
python3 camera_server.py --width 640 --height 480 --fps 10
```

## performance

on raspberry pi 5:

| Resolution | FPS | Bandwidth | Latency |
|------------|-----|-----------|---------|
| 1920x1080  | 30  | ~5 Mbps   | ~200ms  |
| 1280x720   | 30  | ~3 Mbps   | ~150ms  |
| 640x480    | 30  | ~1 Mbps   | ~100ms  |

## security

**tailscale vpn** - all traffic encrypted  
**no open ports** - nothing exposed to internet  
**private network** - only your devices can access  
**zero-trust** - encrypted end-to-end  

**this is secure by default.** no passwords needed, no authentication to setup - tailscale handles everything

## Advanced Usage

### custom html
edit `static/index.html` to customize the interface

### change port
```bash
# edit start.sh and change:
PORT=9000 python3 camera_server.py
```

### multiple cameras
run multiple instances on different ports:
```bash
# camera 1
PORT=8000 CAMERA_INDEX=0 python3 camera_server.py &

# camera 2
PORT=8001 CAMERA_INDEX=1 python3 camera_server.py &
```

### add password protection (or not yolo)
```bash
# install nginx
sudo apt install nginx

# setup reverse proxy with HTTP basic auth
# see nginx documentation for details
```

## uninstall

```bash
# stop service
./stop.sh

# remove systemd service
sudo systemctl stop camera.service
sudo systemctl disable camera.service
sudo rm /etc/systemd/system/camera.service

# remove files
cd ..
rm -rf cam-server-easy
```

## built with
- **python** - most of the code
- **picamera2** - camera interface
- **tailscale** - secure networking
- **flask** - because django would have made this more tedious

---

&nbsp;

**466f724a616e6574**