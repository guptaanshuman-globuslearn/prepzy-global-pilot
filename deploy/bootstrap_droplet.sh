#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 Droplet. Run as root:
#   curl -fsSL https://raw.githubusercontent.com/<org>/<repo>/main/deploy/bootstrap_droplet.sh | bash
#   or: scp deploy/bootstrap_droplet.sh root@<ip>:  &&  ssh root@<ip> bash bootstrap_droplet.sh
#
# Creates the `deploy` user (with root's SSH keys), installs Docker + compose plugin and Caddy, turns on
# unattended security upgrades, Docker log rotation and a host firewall, and disables root/password SSH.
# Safe to re-run.
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 1; }
export DEBIAN_FRONTEND=noninteractive

echo "==> packages"
apt-get update
apt-get -y upgrade
apt-get -y install ca-certificates curl git gnupg ufw unattended-upgrades debian-keyring debian-archive-keyring apt-transport-https
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "==> deploy user"
if ! id deploy &>/dev/null; then
  adduser --disabled-password --gecos "" deploy
fi
usermod -aG sudo deploy
echo "deploy ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/90-deploy && chmod 440 /etc/sudoers.d/90-deploy
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
if [[ -s /root/.ssh/authorized_keys ]]; then
  install -m 600 -o deploy -g deploy /root/.ssh/authorized_keys /home/deploy/.ssh/authorized_keys
fi

echo "==> docker"
if ! command -v docker &>/dev/null; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get -y install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
cat > /etc/docker/daemon.json <<'EOF'
{"log-driver":"json-file","log-opts":{"max-size":"20m","max-file":"5"}}
EOF
systemctl enable --now docker
systemctl restart docker
usermod -aG docker deploy

echo "==> caddy"
if ! command -v caddy &>/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update
  apt-get -y install caddy
fi

echo "==> app directory"
install -d -o deploy -g deploy /opt/prepzy

echo "==> firewall (also add a DigitalOcean Cloud Firewall: SSH from your IP only)"
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "==> ssh hardening"
if [[ -s /home/deploy/.ssh/authorized_keys ]]; then
  cat > /etc/ssh/sshd_config.d/90-prepzy.conf <<'EOF'
PermitRootLogin no
PasswordAuthentication no
EOF
  systemctl reload ssh
else
  echo "!! no SSH key copied for deploy; root login left enabled. Add a key to /home/deploy/.ssh/authorized_keys and re-run." >&2
fi

echo
echo "Done. Next (as deploy):  ssh deploy@<ip>  then follow deploy/README.md from step 3."
