#!/usr/bin/env bash
# Disposable Linux CI only. Existing installations must never be reconfigured by this test.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
set -o noclobber
umask 077
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
loop=$(getent ahostsv4 localhost | awk 'NR==1 {print $1}')
python3 receiver/configure.py --receiver-ipv4 "$loop" --raw-source-ipv4 "$loop" \
    --status-source-ipv4 "$loop" --collector-source-ipv4 "$loop" --out "$work/stage"
sudo groupadd --system dealer-input
sudo useradd --system --gid dealer-input --no-create-home --shell /usr/sbin/nologin dealer-print
sudo useradd --system --user-group --groups dealer-input --no-create-home --home-dir / --shell /usr/sbin/nologin dealer-pickup
sudo install -d -m 0755 /usr/local/lib/dealer-print /etc/dealer-pickup-public /srv/dealer-pickup /srv/dealer-pickup/FromCDK /run/sshd
sudo install -d -m 0700 /etc/dealer-pickup /etc/dealer-print-snmp
sudo install -d -o dealer-print -g dealer-input -m 0750 /var/lib/dealer-print /var/lib/dealer-print/Ready
sudo install -d -o dealer-pickup -g dealer-pickup -m 0700 /srv/dealer-pickup/Receipts /srv/dealer-pickup/ToPrint
sudo install -m 0644 receiver/{capture,printer_status}.py "$work/stage/printer-status.conf" /usr/local/lib/dealer-print/
sudo install -m 0644 "$work/stage/"*.service "$work/stage/"*.socket /etc/systemd/system/
sudo install -m 0600 "$work/stage/sshd_config" /etc/dealer-pickup/sshd_config
sudo mount --bind /var/lib/dealer-print/Ready /srv/dealer-pickup/FromCDK
sudo mount -o remount,bind,ro /srv/dealer-pickup/FromCDK
ssh-keygen -q -t ed25519 -N '' -f "$work/key"
sudo install -m 0644 "$work/key.pub" /etc/dealer-pickup-public/authorized_keys
sudo ssh-keygen -q -t ed25519 -N '' -f /etc/dealer-pickup/host_key
sudo awk '{print "dealer-receiver",$1,$2}' /etc/dealer-pickup/host_key.pub > "$work/known_hosts"
sed -e "s|@PRIVATE_TRANSFER_HOST@|$loop|" -e 's|@TRANSFER_PORT@|2222|' \
    -e "s|@ABSOLUTE_PRIVATE_KEY_PATH@|$work/key|" -e "s|@ABSOLUTE_PINNED_HOSTS_PATH@|$work/known_hosts|" central/ssh_config.in > "$work/ssh_config"
secret=$(openssl rand -hex 24)
printf 'rocommunity %s %s/32 -V dealer\n' "$secret" "$loop" > "$work/access.conf"
sudo install -m 0600 "$work/access.conf" /etc/dealer-print-snmp/access.conf
sudo systemctl stop snmpd
sudo systemctl daemon-reload
sudo systemctl start dealer-print.socket dealer-print-snmp.service dealer-pickup.service
status() { snmpget -v2c -c "$secret" -t 2 -r 1 -Oqv "$loop" .1.3.6.1.2.1.25.3.5.1.1.1; }
for attempt in {1..8}; do
    if [[ $(status) == 3 ]]; then break; fi
    sleep 1
done
[[ $(status) == 3 ]]
python3 examples/make_capture.py > "$work/synthetic.prn"
python3 - "$loop" "$work/synthetic.prn" <<'PY'
import socket, sys
from pathlib import Path
with socket.create_connection((sys.argv[1], 9100), timeout=5) as writer:
    writer.sendall(Path(sys.argv[2]).read_bytes())
    writer.shutdown(socket.SHUT_WR)
    assert writer.recv(1) == b""
PY
DEALER_STATE="$work" central/pickup.sh
cmp "$work/synthetic.prn" "$work"/captures/*.prn
cmp "$work"/imported/*.json <(sudo sh -c 'cat /srv/dealer-pickup/Receipts/*.json')
DEALER_STATE="$work" central/pickup.sh
[[ $(find "$work/captures" -name '*.prn' | wc -l) -eq 1 ]]
if sftp -q -F "$work/ssh_config" -b - dealer-receiver <<< "put $work/synthetic.prn /FromCDK/forbidden"; then exit 1; fi
sudo systemctl stop dealer-print.socket dealer-print.service
sleep 3
[[ $(status) == 1 ]]
