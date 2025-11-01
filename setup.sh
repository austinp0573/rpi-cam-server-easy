#!/bin/bash

# camera server - automated setup script
# this script installs and configures everything needed for the camera server

set -e  # exit on any error

# helper functions

print_header() {
    echo "========================================"
    echo "  $1"
    echo "========================================"
}

print_success() {
    echo -e " $1"
}

print_error() {
    echo -e " $1"
}

print_warning() {
    echo -e " $1"
}

print_info() {
    echo -e " $1"
}

check_command() {
    if command -v $1 &> /dev/null; then
        print_success "$1 installed"
        return 0
    else
        print_error "$1 not found"
        return 1
    fi
}

# preflight checks

print_header "camera server setup"

print_info "checking system requirements..."

# check if running on rpi
if [ ! -f /proc/device-tree/model ]; then
    print_warning "not running on raspberry pi?"
else
    MODEL=$(cat /proc/device-tree/model)
    print_info "detected: $MODEL"
fi

# check python
if ! check_command python3; then
    print_error "Python 3 is required"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | awk '{print $2}')
print_info "python version: $PYTHON_VERSION"

# check if camera is detected
print_info "checking for camera..."
if libcamera-hello --list-cameras 2>&1 | grep -q "Available cameras"; then
    print_success "camera detected"
else
    print_warning "camera not detected - make sure it's enabled and connected"
    print_info "enable camera with: sudo raspi-config"
fi

# check tailscale
print_info "checking Tailscale..."
if command -v tailscale &> /dev/null; then
    if tailscale status &> /dev/null; then
        TAILSCALE_IP=$(tailscale ip -4 2>/dev/null || echo "not available")
        print_success "tailscale running"
        print_info "tailscale IP: $TAILSCALE_IP"
    else
        print_warning "tailscale installed but not running"
        print_info "start with: sudo tailscale up"
    fi
else
    print_warning "tailscale not installed"
    print_info "install with: curl -fsSL https://tailscale.com/install.sh | sh"
fi

echo ""

# install system dependencies

print_header "Installing System Dependencies"

# update package list
print_info "Updating package lists..."
sudo apt update -qq

# install required packages
PACKAGES=(
    "python3-pip"
    "python3-venv"
    "python3-picamera2"
    "python3-libcamera"
)

for package in "${PACKAGES[@]}"; do
    if dpkg -l | grep -q "^ii  $package "; then
        print_success "$package already installed"
    else
        print_info "installing $package..."
        sudo apt install -y -qq "$package"
        print_success "$package installed"
    fi
done

echo ""

# create virtual environment

print_header "setting up python environment"

VENV_DIR="venv"

if [ -d "$VENV_DIR" ]; then
    print_info "virtual environment already exists"
    read -p "recreate it? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_info "removing old virtual environment..."
        rm -rf "$VENV_DIR"
    fi
fi

if [ ! -d "$VENV_DIR" ]; then
    print_info "creating virtual environment..."
    python3 -m venv "$VENV_DIR"
    print_success "virtual environment created"
fi

# activate virtual environment
source "$VENV_DIR/bin/activate"
print_success "Virtual environment activated"

# upgrade pip
print_info "upgrading pip..."
pip install --quiet --upgrade pip

# install python dependencies

print_info "installing python packages..."

# create requirements.txt if it doesn't exist
if [ ! -f "requirements.txt" ]; then
    print_info "creating requirements.txt..."
    cat > requirements.txt <<EOF
flask==3.0.0
werkzeug==3.0.1
EOF
    print_success "requirements.txt created"
fi

# install requirements
pip install --quiet -r requirements.txt
print_success "python packages installed"

# verify installations
print_info "verifying installations..."
python3 -c "import flask" && print_success "Flask installed" || print_error "Flask not installed"

echo ""

# create static directory

print_header "setting up project structure"

# create static directory (even though HTML is embedded, keep structure clean)
if [ ! -d "static" ]; then
    mkdir static
    print_success "Created static/ directory"
fi

# create systemd directory
if [ ! -d "systemd" ]; then
    mkdir systemd
    print_success "created systemd/ directory"
fi

echo ""

# set permissions

print_header "Setting Permissions"

# make scripts executable
chmod +x camera_server.py 2>/dev/null || true
chmod +x setup.sh 2>/dev/null || true
chmod +x start.sh 2>/dev/null || true
chmod +x stop.sh 2>/dev/null || true

print_success "permissions set"

# add user to video group (for camera access)
if groups | grep -q video; then
    print_success "User already in video group"
else
    print_info "adding user to video group..."
    sudo usermod -aG video $USER
    print_success "user added to video group"
    print_warning "you may need to logout and login for group changes to take effect"
fi

echo ""

# test camera

print_header "testing camera"

print_info "testing camera access..."
if timeout 5 libcamera-hello --list-cameras &> /dev/null; then
    print_success "camera is accessible"
    
    # show camera info
    echo ""
    print_info "camera information:"
    libcamera-hello --list-cameras 2>&1 | head -5
    echo ""
else
    print_warning "could not test camera"
fi

# create systemd service

print_header "creating systemd service"

SYSTEMD_FILE="systemd/camera.service"

if [ ! -f "$SYSTEMD_FILE" ]; then
    print_info "creating systemd service file..."
    
    # get current directory
    CURRENT_DIR=$(pwd)
    CURRENT_USER=$(whoami)
    
    cat > "$SYSTEMD_FILE" <<EOF
[Unit]
Description=Simple Camera Server
After=network.target

[Service]
Type=simple
User=$CURRENT_USER
WorkingDirectory=$CURRENT_DIR
ExecStart=$CURRENT_DIR/venv/bin/python3 $CURRENT_DIR/camera_server.py
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
    
    print_success "systemd service file created"
    print_info "To enable auto-start:"
    echo "  sudo cp $SYSTEMD_FILE /etc/systemd/system/"
    echo "  sudo systemctl daemon-reload"
    echo "  sudo systemctl enable camera.service"
    echo "  sudo systemctl start camera.service"
else
    print_success "systemd service file already exists"
fi

echo ""

# final instructions

print_header "Setup Complete!"

echo ""
print_success "Camera server is ready to use!"
echo ""

print_info "Quick Start:"
echo ""
echo "  1. Start the server:"
echo "     ${GREEN}./start.sh${NC}"
echo ""
echo "  2. Access in browser:"

if command -v tailscale &> /dev/null && tailscale status &> /dev/null; then
    TAILSCALE_IP=$(tailscale ip -4 2>/dev/null || echo "YOUR-TAILSCALE-IP")
    echo "     ${GREEN}http://$TAILSCALE_IP:8000${NC}"
else
    echo "     ${GREEN}http://YOUR-TAILSCALE-IP:8000${NC}"
fi

echo ""
echo "  Stop the server:"
echo "     ./stop.sh"
echo ""

print_info "troubleshooting:"
echo "  - view logs: ${GREEN}tail -f camera_server.log${NC}"
echo "  - check status: ${GREEN}ps aux | grep camera_server${NC}"
echo "  - test camera: ${GREEN}libcamera-hello -t 5000${NC}"
echo ""

if ! groups | grep -q video; then
    print_warning "IMPORTANT: logout and login for video group changes to take effect"
    echo ""
fi

echo ""
print_success "setup complete"
echo ""
