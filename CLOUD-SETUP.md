# Cloud Server Setup — Headless Firstrade CLI

Run the Firstrade CLI on a cloud server with headless Chrome.

## Architecture

```
Your laptop                         Cloud Server (VPS/EC2/etc.)
┌─────────────┐     SSH/HTTPS      ┌──────────────────────────┐
│ firstrade   │ ──────────────────▶ │ bb-browser daemon        │
│ CLI         │    BB_HOST=server   │   ↕ CDP WebSocket        │
└─────────────┘                     │ Chrome (headless)        │
                                    └──────────────────────────┘
```

## 1. Server Setup

### Install Chrome (headless)

```bash
# Ubuntu/Debian
wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | sudo apt-key add -
echo "deb [arch=amd64] http://dl.google.com/linux/chrome/deb/ stable main" | sudo tee /etc/apt/sources.list.d/google-chrome.list
sudo apt update && sudo apt install -y google-chrome-stable

# Or use chromium
sudo apt install -y chromium-browser
```

### Install Node.js + bb-browser

```bash
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
npm install -g bb-browser
```

### Install Python + Firstrade CLI

```bash
sudo apt install -y python3 python3-pip
pip install cli-anything-firstrade  # or install from source
```

### Launch Chrome headless

```bash
# Start Chrome with remote debugging
google-chrome-stable \
  --headless=new \
  --disable-gpu \
  --remote-debugging-port=9222 \
  --no-sandbox \
  --disable-dev-shm-usage \
  --user-data-dir=/tmp/chrome-firstrade &
```

### Start bb-browser daemon

```bash
# Listen on all interfaces (for remote access)
bb-browser daemon --host 0.0.0.0 --port 19824 &

# Or with specific Chrome port
bb-browser daemon --host 0.0.0.0 --port 19824 --chrome-port 9222 &
```

## 2. Client Usage

### From your laptop

```bash
# Set environment variables
export BB_HOST=your-server-ip
export BB_PORT=19824

# Or use CLI flags
firstrade --host your-server-ip portfolio
firstrade --host your-server-ip positions
firstrade --host your-server-ip trade buy AAPL 10
```

### Via SSH tunnel (more secure)

```bash
# Create SSH tunnel
ssh -L 19824:localhost:19824 user@your-server

# Then use locally
firstrade portfolio  # connects to localhost:19824 → tunneled to server
```

## 3. Persistent Session

### First-time login

```bash
# Log in via the CLI (credentials stored in Chrome's session)
BB_HOST=server firstrade login -u YOUR_USERNAME -p YOUR_PASSWORD --pin YOUR_PIN

# Verify
BB_HOST=server firstrade portfolio
```

### Keep session alive

Chrome's session cookies persist in `--user-data-dir`. As long as:
1. Chrome keeps running (use a process manager)
2. The session doesn't expire
3. bb-browser daemon stays up

### Using systemd

```ini
# /etc/systemd/system/chrome-firstrade.service
[Unit]
Description=Chrome Headless for Firstrade
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/google-chrome-stable --headless=new --disable-gpu --remote-debugging-port=9222 --no-sandbox --user-data-dir=/opt/firstrade/chrome-data
Restart=always
User=firstrade

[Install]
WantedBy=multi-user.target
```

```ini
# /etc/systemd/system/bb-browser.service
[Unit]
Description=bb-browser daemon
After=chrome-firstrade.service

[Service]
Type=simple
ExecStart=/usr/bin/bb-browser daemon --host 0.0.0.0 --port 19824
Restart=always
User=firstrade

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable chrome-firstrade bb-browser
sudo systemctl start chrome-firstrade bb-browser
```

## 4. Security

- **SSH tunnel**: Use SSH tunneling instead of exposing port 19824 publicly
- **Firewall**: If exposing directly, restrict to your IP: `ufw allow from YOUR_IP to any port 19824`
- **Credentials**: Never store credentials in scripts — use Chrome's session management
- **VPN**: Consider using a VPN for additional security

## 5. Docker (Alternative)

```dockerfile
FROM node:22-slim

# Install Chrome
RUN apt-get update && apt-get install -y \
    chromium \
    python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Install bb-browser + firstrade CLI
RUN npm install -g bb-browser
RUN pip install cli-anything-firstrade --break-system-packages

# Start script
COPY start.sh /start.sh
RUN chmod +x /start.sh

EXPOSE 19824
CMD ["/start.sh"]
```

```bash
#!/bin/bash
# start.sh
chromium --headless=new --disable-gpu --remote-debugging-port=9222 \
  --no-sandbox --user-data-dir=/data/chrome &
sleep 2
bb-browser daemon --host 0.0.0.0 --port 19824
```

```bash
docker build -t firstrade-cli .
docker run -d -p 19824:19824 -v firstrade-data:/data firstrade-cli
```
