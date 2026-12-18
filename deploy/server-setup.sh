#!/bin/sh
# One-time preparation of a fresh Ubuntu 22.04 or 24.04 server for ConferenceBookManager.
# Run it once, as root or with sudo, before cloning the project:
#
#   curl -fsSLO https://raw.githubusercontent.com/<owner>/<repo>/main/deploy/server-setup.sh
#   less server-setup.sh            # read it first
#   sudo sh server-setup.sh
#
# It installs Docker Engine with the Compose plugin (from Docker's own package repository), git,
# automatic security updates, a 2 GB swap file (book builds hold a whole book in memory) and a
# firewall that allows only SSH, HTTP and HTTPS. It does not create any secrets, accounts or
# cloud resources. Running it again is safe.
set -eu

if [ "$(id -u)" -ne 0 ]; then echo "Run this with sudo (or as root)." >&2; exit 1; fi
# shellcheck disable=SC1091
. /etc/os-release
if [ "${ID:-}" != "ubuntu" ]; then
  echo "This script is written for Ubuntu (found: ${PRETTY_NAME:-unknown}). See docs/DEPLOYMENT.md for the manual steps." >&2
  exit 1
fi
export DEBIAN_FRONTEND=noninteractive

echo "== Packages"
apt-get update -q
apt-get install -y -q ca-certificates curl git ufw unattended-upgrades

echo "== Docker Engine and Compose plugin"
if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${UBUNTU_CODENAME:-$VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker
docker compose version

echo "== Automatic security updates"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

echo "== Swap (2 GB)"
if [ -z "$(swapon --show --noheadings)" ]; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
else
  echo "swap already present: $(swapon --show --noheadings | head -n 1)"
fi

echo "== Firewall: SSH, HTTP, HTTPS only"
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
ufw status

echo "== Folders"
install -d -m 0750 /var/backups/cbm
if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "root" ]; then
  install -d -o "$SUDO_USER" -g "$SUDO_USER" -m 0755 /opt/cbm
  chown "$SUDO_USER" /var/backups/cbm
  # Members of the docker group control Docker, which is equivalent to root on this machine.
  usermod -aG docker "$SUDO_USER"
  echo "Added $SUDO_USER to the docker group. Sign out and back in for it to take effect."
else
  install -d -m 0755 /opt/cbm
fi

cat <<'EOF'

Server prepared. Next steps (docs/CLOUD_DEPLOYMENT_PLAN.md, "Deploy"):
  git clone https://github.com/<owner>/<repo>.git /opt/cbm && cd /opt/cbm
  sh deploy/make-env.sh <your domain>        # creates .env.production with new secrets
  nano .env.production                       # email settings, SUPPORT_EMAIL
  docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
  sh deploy/smoke-test.sh https://<your domain>
EOF
