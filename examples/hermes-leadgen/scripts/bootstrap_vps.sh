#!/usr/bin/env bash
# Bootstrap Hermes + Agent Reach + lead-gen dirs on an Ubuntu/Debian VPS.
# Safe defaults: no sudo for package managers unless HERMES_LEADGEN_USE_SUDO=1.
set -euo pipefail

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LEADGEN_HOME="${LEADGEN_HOME:-${HOME}/.hermes/leadgen}"
HERMES_SKILLS="${HERMES_SKILLS:-${HOME}/.hermes/skills}"
USE_SUDO="${HERMES_LEADGEN_USE_SUDO:-0}"

log() { printf '[leadgen-bootstrap] %s\n' "$*"; }
warn() { printf '[leadgen-bootstrap] WARN: %s\n' "$*" >&2; }

run_root() {
  if [[ "${USE_SUDO}" == "1" ]]; then
    sudo "$@"
  else
    "$@"
  fi
}

install_hermes() {
  if command -v hermes >/dev/null 2>&1; then
    log "Hermes already installed: $(command -v hermes)"
    return 0
  fi
  log "Installing Hermes Agent (official install.sh)…"
  curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
  # shellcheck disable=SC1090
  [[ -f "${HOME}/.bashrc" ]] && source "${HOME}/.bashrc" || true
  if ! command -v hermes >/dev/null 2>&1; then
    warn "hermes not on PATH yet — open a new shell or: source ~/.bashrc"
  fi
}

install_agent_reach() {
  if command -v agent-reach >/dev/null 2>&1; then
    log "Agent Reach already installed: $(command -v agent-reach)"
  else
    log "Installing Agent Reach…"
    if command -v pipx >/dev/null 2>&1; then
      pipx install "https://github.com/Panniantong/agent-reach/archive/main.zip" || \
        pipx install agent-reach || true
    else
      python3 -m venv "${HOME}/.agent-reach-venv"
      # shellcheck disable=SC1091
      source "${HOME}/.agent-reach-venv/bin/activate"
      pip install -U pip
      pip install "https://github.com/Panniantong/agent-reach/archive/main.zip"
      mkdir -p "${HOME}/.local/bin"
      ln -sfn "${HOME}/.agent-reach-venv/bin/agent-reach" "${HOME}/.local/bin/agent-reach"
      log "Created symlink ~/.local/bin/agent-reach — ensure ~/.local/bin is on PATH"
    fi
  fi

  if command -v agent-reach >/dev/null 2>&1; then
    log "Running agent-reach install --env=auto…"
    agent-reach install --env=auto || warn "agent-reach install reported issues — run doctor later"
    agent-reach doctor || warn "agent-reach doctor reported issues"
  else
    warn "agent-reach not on PATH; install manually per docs/install.md"
  fi
}

setup_leadgen_dirs() {
  log "Creating ${LEADGEN_HOME}…"
  mkdir -p "${LEADGEN_HOME}/scripts" "${HERMES_SKILLS}"
  chmod 700 "${LEADGEN_HOME}"

  if [[ ! -f "${LEADGEN_HOME}/icp.yaml" ]]; then
    cp "${KIT_DIR}/config/icp.example.yaml" "${LEADGEN_HOME}/icp.yaml"
    log "Wrote ${LEADGEN_HOME}/icp.yaml — edit before going live"
  fi
  if [[ ! -f "${LEADGEN_HOME}/.env" ]]; then
    cp "${KIT_DIR}/config/env.example" "${LEADGEN_HOME}/.env"
    chmod 600 "${LEADGEN_HOME}/.env"
    log "Wrote ${LEADGEN_HOME}/.env — add secrets"
  fi

  cp "${KIT_DIR}/scripts/prospect_store.py" "${LEADGEN_HOME}/scripts/prospect_store.py"
  chmod +x "${LEADGEN_HOME}/scripts/prospect_store.py"

  rm -rf "${HERMES_SKILLS}/lead-gen"
  cp -R "${KIT_DIR}/skills/lead-gen" "${HERMES_SKILLS}/lead-gen"
  log "Installed skill → ${HERMES_SKILLS}/lead-gen"

  python3 "${LEADGEN_HOME}/scripts/prospect_store.py" \
    --db "${LEADGEN_HOME}/prospects.db" init
}

write_systemd_unit() {
  local unit_src="${LEADGEN_HOME}/hermes-gateway.service"
  local hermes_bin
  hermes_bin="$(command -v hermes || true)"
  if [[ -z "${hermes_bin}" ]]; then
    hermes_bin="${HOME}/.local/bin/hermes"
  fi

  cat >"${unit_src}" <<EOF
[Unit]
Description=Hermes Agent messaging gateway (lead-gen)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${USER}
WorkingDirectory=${HOME}
EnvironmentFile=-${LEADGEN_HOME}/.env
Environment=LEADGEN_HOME=${LEADGEN_HOME}
Environment=LEADGEN_ICP_PATH=${LEADGEN_HOME}/icp.yaml
Environment=LEADGEN_DB_PATH=${LEADGEN_HOME}/prospects.db
ExecStart=${hermes_bin} gateway start
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
  log "Wrote unit template: ${unit_src}"

  if [[ "${USE_SUDO}" == "1" ]]; then
    run_root cp "${unit_src}" /etc/systemd/system/hermes-gateway.service
    run_root systemctl daemon-reload
    run_root systemctl enable hermes-gateway.service
    log "Enabled hermes-gateway.service — start with: sudo systemctl start hermes-gateway"
  else
    warn "Skipping systemd install (set HERMES_LEADGEN_USE_SUDO=1 to install the unit)."
    warn "Manual: sudo cp ${unit_src} /etc/systemd/system/ && sudo systemctl enable --now hermes-gateway"
  fi
}

print_next_steps() {
  cat <<EOF

Next steps
----------
1. Edit ${LEADGEN_HOME}/icp.yaml and ${LEADGEN_HOME}/.env
2. Configure model + Telegram:
     hermes setup
     hermes gateway setup
3. Start gateway (foreground test):
     hermes gateway start
4. Install systemd unit (if not done):
     HERMES_LEADGEN_USE_SUDO=1 bash ${KIT_DIR}/scripts/bootstrap_vps.sh
5. Register cron prompts from:
     ${KIT_DIR}/cron/jobs.example.md
6. In Telegram: /sethome then run a manual lead-gen test.

Docs: ${KIT_DIR}/README.md
EOF
}

main() {
  log "Kit: ${KIT_DIR}"
  install_hermes
  install_agent_reach
  setup_leadgen_dirs
  write_systemd_unit
  print_next_steps
}

main "$@"
