# Commission the receiver

## Get the address pair from CDK

Ask IntelliDealer Support and the network owner to provision a shared label printer. Give them the installation address, on-site contact, receiver’s proposed wired LAN address and the Zebra-compatible model/profile. Request the CDK queue ID, CDK-facing NAT address, exact translated local address, status and RAW source addresses as seen at the receiver, the actual protocol/port, and the gateway or return route. Confirm which branches can select the queue. [IntelliDealer Configure Printers](https://help.intellidealer.com/intellidealer/Content/configuration.miscellaneous.printing.configurePrinter.htm)

| Value | Where it is used |
|---|---|
| CDK-facing NAT address | CDK printer definition. CDK manages translation to the specified local address. |
| Receiver LAN address | A reserved static address or fixed DHCP assignment on the receiver’s physical wired subnet. Also the destination of the local print/status firewall rules. |
| Observed writer and status source addresses | Separate source restrictions for TCP 9100 and UDP 161. These can differ. |
| Physical Zebra address | Private central output configuration for a branch and label type. |

The receiver must be where the router delivers the translated address. A branch-to-branch VPN can make a printer reachable, while a NAT target on another subnet still resolves locally at the original branch. An address alias on a machine at the wrong branch does not fix that last hop. Have IT verify ownership, absence of an IP conflict, the actual target VLAN and the return path. Reserve the address before enabling the service.

In CDK use **Configuration → Miscellaneous → Printing → Configure Printers (New) → Add Legacy Printer**. Coordinate creation with Support if the queue already exists. Enter the assigned NAT IP in the new printer form and select the Zebra label profile and stock size. Match the IBM system/manufacturer drivers of a working equivalent printer. The reference transport is a RAW TCP 9100 writer with read-only SNMP status on UDP 161. Other transports need their own adapter. Record the creation settings privately since the edit form can omit the NAT field. Confirm the writer reports ready and acknowledge a requested form only after verifying its media. [IntelliDealer printer setup](https://help.intellidealer.com/intellidealer/Content/configuration.miscellaneous.printing.configurePrinter.htm)

## Install on wired Linux

Use a systemd Linux host with Python 3, Net-SNMP, OpenSSH server, util-linux and an active host firewall. The examples assume Debian-style paths. Update the sshd unit path if your distribution differs. Disable sleep on AC and arrange an attended cold-boot test, including unlocking an encrypted system disk. The receiver runs with the desktop logged out.

Set the five variables below (`WIRED_IF`, `RECEIVER_IP`, `RAW_SOURCE`, `STATUS_SOURCE` and `COLLECTOR_SOURCE`) from your own private notes of the network assignments. `RECEIVER_IP` must be assigned to the intended interface. `COLLECTOR_SOURCE` is the address the receiver sees for SFTP. A private VPN relay may change it. Stage a new directory for each run.

```sh
ip -4 addr show dev "$WIRED_IF"
ip route get "$RAW_SOURCE" from "$RECEIVER_IP"
ip route get "$STATUS_SOURCE" from "$RECEIVER_IP"
python3 receiver/configure.py --receiver-ipv4 "$RECEIVER_IP" \
  --raw-source-ipv4 "$RAW_SOURCE" --status-source-ipv4 "$STATUS_SOURCE" \
  --collector-source-ipv4 "$COLLECTOR_SOURCE" --out private/receiver-stage
```

Use source-specific firewall rules before starting the services. On a host where UFW is already active and incoming traffic is denied by default, the equivalent narrow rules are below. Keep administrative access on its existing management path. Check for older broad rules.

```sh
sudo ufw allow in on "$WIRED_IF" from "$RAW_SOURCE" to "$RECEIVER_IP" port 9100 proto tcp
sudo ufw allow in on "$WIRED_IF" from "$STATUS_SOURCE" to "$RECEIVER_IP" port 161 proto udp
sudo ufw allow in on "$WIRED_IF" from "$COLLECTOR_SOURCE" to "$RECEIVER_IP" port 2222 proto tcp
```

On a new receiver, provision the service accounts and install the staged files. Commands below assume a fresh installation. Reuse verified identities and keys on updates.

```sh
sudo groupadd --system dealer-input
sudo useradd --system --gid dealer-input --no-create-home --shell /usr/sbin/nologin dealer-print
sudo useradd --system --user-group --groups dealer-input --no-create-home --home-dir / --shell /usr/sbin/nologin dealer-pickup
sudo install -d -m 0755 /usr/local/lib/dealer-print
sudo install -d -m 0700 /etc/dealer-print-snmp /etc/dealer-pickup
sudo install -d -o dealer-print -g dealer-input -m 0750 /var/lib/dealer-print /var/lib/dealer-print/Ready
sudo install -m 0644 receiver/capture.py receiver/printer_status.py private/receiver-stage/printer-status.conf /usr/local/lib/dealer-print/
sudo install -m 0644 private/receiver-stage/dealer-print.socket private/receiver-stage/dealer-print.service private/receiver-stage/dealer-print-snmp.service /etc/systemd/system/
```

Create `/etc/dealer-print-snmp/access.conf` root-owned, mode 0600, in a private administrator session. It contains one line in Net-SNMP syntax, `rocommunity <value-required-by-your-writer> <confirmed-status-sender>/32 -V dealer`. Use the actual value agreed with your CDK administrator. The service loads it as a systemd credential. Keep the file out of diagnostic reports.

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now dealer-print.socket dealer-print-snmp.service
systemctl status dealer-print.socket dealer-print-snmp.service
```

The socket activates the unprivileged receiver. It answers the qualified model and host-status queries, rejects other sources and saves complete incoming connections to `Ready` using a temporary file and an atomic rename. The status helper probes the intake and reports a fault if intake cannot accept a job. Readiness describes this receiver, independent of paper and ribbon at the final Zebra.

## Expose completed originals to the central collector

Create the key on the central host. Transfer only its public key here over an authenticated management session. Set `COLLECTOR_PUB` below to that verified public key file. Generate a separate receiver host key for file transfer. Verify its fingerprint through your management session and enroll the public half at the central host.

```sh
sudo install -d -o root -g root -m 0755 /srv/dealer-pickup /srv/dealer-pickup/FromCDK
sudo install -d -o dealer-pickup -g dealer-pickup -m 0700 /srv/dealer-pickup/Receipts /srv/dealer-pickup/ToPrint
sudo ssh-keygen -q -t ed25519 -N '' -f /etc/dealer-pickup/host_key
sudo ssh-keygen -lf /etc/dealer-pickup/host_key.pub
sudo install -m 0600 private/receiver-stage/sshd_config /etc/dealer-pickup/sshd_config
sudo install -m 0644 private/receiver-stage/dealer-pickup.service /etc/systemd/system/
```

For OpenSSH to read the public authorized key after switching to the transfer user, put it at a root-owned, traversable location. Only public key material goes in this directory. Keep the host private key and configuration in the original 0700 directory.

```sh
sudo install -d -o root -g root -m 0755 /etc/dealer-pickup-public
sudo install -o root -g root -m 0644 "$COLLECTOR_PUB" /etc/dealer-pickup-public/authorized_keys
```

Add this single bind mount to `/etc/fstab` once, then reload systemd, mount it and check it is read-only. The chroot root must be owned by root and unwritable by the transfer account.

```fstab
/var/lib/dealer-print/Ready /srv/dealer-pickup/FromCDK none bind,ro 0 0
```

```sh
sudo systemctl daemon-reload
sudo mount /srv/dealer-pickup/FromCDK
findmnt -T /srv/dealer-pickup/FromCDK -o SOURCE,TARGET,OPTIONS
sudo /usr/sbin/sshd -t -f /etc/dealer-pickup/sshd_config
sudo systemctl enable --now dealer-pickup.service
```

Some minimal installations need a root-owned 0755 `/run/sshd` directory before this sshd will start. The account is key-only, confined to internal SFTP, and cannot forward connections. Originals are read-only. Receipts and the optional return folder are writable. The supplied worker delivers directly from the central host to an approved physical Zebra.
