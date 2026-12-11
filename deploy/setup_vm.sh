#!/usr/bin/env bash
# CareerGPT Ubuntu VM Bootstrap (Oracle Cloud Ampere A1 arm64 or generic amd64)
# Run as root or with sudo on a fresh Ubuntu 22.04/24.04 VM:
#   sudo bash deploy/setup_vm.sh
set -euo pipefail

DEPLOY_USER="${DEPLOY_USER:-careergpt}"
APP_DIR="/srv/careergpt"

echo "[1/7] Updating apt and installing base packages..."
apt-get update
apt-get install -y --no-install-recommends \
  ca-certificates curl gnupg lsb-release git ufw fail2ban unattended-upgrades jq tar

echo "[2/7] Configuring 4 GB swap..."
if ! swapon --show | grep -q '/swapfile'; then
  fallocate -l 4G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "[3/7] Installing Docker Engine + Compose plugin..."
if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg
  ARCH="$(dpkg --print-architecture)"
  CODENAME="$(. /etc/os-release && echo "${VERSION_CODENAME}")"
  echo "deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${CODENAME} stable" > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker

echo "[4/7] Creating non-root deploy user (${DEPLOY_USER}) and directories..."
if ! id -u "${DEPLOY_USER}" >/dev/null 2>&1; then
  useradd -m -s /bin/bash -G docker "${DEPLOY_USER}"
fi
mkdir -p "${APP_DIR}/app" "${APP_DIR}/models" "${APP_DIR}/backups"
chown -R "${DEPLOY_USER}:${DEPLOY_USER}" "${APP_DIR}"

echo "[5/7] Configuring UFW firewall (22, 80, 443 only)..."
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "[6/7] Enabling unattended security upgrades..."
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "[7/7] Manual reminders (do NOT skip on Oracle Cloud):"
cat <<'EOF'
- Oracle Cloud VCN Security List: add Ingress rules for TCP 80 and TCP 443 from 0.0.0.0/0.
- Oracle Ubuntu default iptables may block 80/443 even when UFW is enabled!
  Check with: sudo iptables -L INPUT --line-numbers
  If a REJECT rule appears before 80/443, insert ACCEPT rules or flush Oracle's netfilter-persistent rules:
    sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
    sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
    sudo netfilter-persistent save
- SSH hardening (/etc/ssh/sshd_config): set PasswordAuthentication no, PermitRootLogin no, then:
    sudo systemctl restart ssh
EOF
