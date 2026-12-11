# cli-for-xserver

A fast, lightweight, zero-dependency CLI for the **XServer Domain API** (`/v1/domain`) and **XServer VPS API** (`/v1/vps`), built on Python's standard library.

## Features

- **Zero runtime dependencies**: Python 3.9+ standard library only.
- **Full non-billing Domain API coverage (`/v1/domain`)**:
  - API key inspection (`whoami`, `auth status`) and execution audit logs (`logs`)
  - Domain listing, details, availability checks, and TLD pricing (`domain list|get|check|pricing`)
  - DNS record CRUD (`dns list|add|update|delete`)
  - Nameserver management (`ns get|set` / `nameservers`)
  - Whois inspection and updates (`whois get|set`)
  - Registrar lock management (`lock get|set` / `registrar-lock`)
- **Operational VPS API coverage (`/v1/vps`)**:
  - Server inventory, details, plans, and signup status (`vps list|get|plans|signup-status`)
  - Server metadata and reverse DNS (`vps set-name|set-memo|set-reverse-dns`)
  - Power control (`vps power status|start|reboot|stop`)
  - Packet filter management (`vps pf get|set|add-rule|update-rule|delete-rule` / `packet-filter`)
  - OS image listing, reinstall status, and operation protection (`vps os-images|os-status|protection`)
- **Safety first**:
  - `--dry-run` on all mutating commands (`dns`, `ns`, `whois`, `lock`, `vps`)
  - Confirmation prompts (or explicit `-f/--force` in scripts) on destructive/disruptive operations
  - Billing endpoints (domain registration/transfer/renewal, VPS signup) and destructive `os-reinstall` are intentionally excluded
- **Machine-friendly**: Every API command supports `--json` output.

## Installation

```bash
pip install -e /path/to/cli-for-xserver
```

This installs the `xserver`, `xs`, and `cli-for-xserver` commands.

## Authentication

Issue a Bearer API key from the XServer Account panel (**APIキー管理**) and save it locally (`0600` permissions in `~/.config/xserver/config.json`):

```bash
xserver auth set-token xs_your_api_key_here
```

Or pass it via environment variable or CLI flag:

```bash
export XSERVER_API_KEY="xs_your_api_key_here"
xserver whoami
```

## Usage Examples

### Auth & Logs

```bash
xs whoami
xs auth status --json
xs logs --limit 20 --status-class error
```

### Domains

```bash
xs domain list
xs domain get example.com
xs domain check example.jp
xs domain pricing --tld com
```

### DNS Records

```bash
# List all records or filter by type/host
xs dns list example.com
xs dns list example.com --type TXT --host @

# Preview adding a TXT record without sending
xs dns add example.com --type TXT --host @ --content "v=spf1 ~all" --ttl 3600 --dry-run

# Add a TXT record
xs dns add example.com --type TXT --host @ --content "v=spf1 ~all" --ttl 3600

# Update a record by ID
xs dns update example.com 12345 --ttl 600

# Delete a record by ID (prompts unless -f/--force is given)
xs dns delete example.com 12345 -f
```

### Nameservers, Whois, and Registrar Lock

```bash
xs ns get example.com
xs ns set example.com ns1.example.jp ns2.example.jp --dry-run

xs whois get example.com
xs whois set example.com --privacy on --dry-run

xs lock get example.com
xs lock set example.com --locked --dry-run
```

### VPS Management (`/v1/vps`)

```bash
# List servers, inspect details, and view plans
xs vps list
xs vps get <uuid>
xs vps plans --type vps

# Update name, memo, or reverse DNS
xs vps set-name <uuid> web-server-01 --dry-run
xs vps set-memo <uuid> "Production edge node" --dry-run
xs vps set-reverse-dns <uuid> mail.example.com --dry-run

# Power control (--hard sends API force=true; -f skips CLI confirmation)
xs vps power status <uuid>
xs vps power reboot <uuid> --dry-run
xs vps power reboot <uuid> --hard -f

# Packet filter & rules (alias: packet-filter)
xs vps pf get <uuid>
xs vps pf set <uuid> --enable --dry-run
xs vps pf add-rule <uuid> --type custom --protocol tcp --port 8080 --allowed-ip 203.0.113.0/24 --memo "Agent"
xs vps pf delete-rule <uuid> 123 -f

# OS images, reinstall status, and operation protection
xs vps os-images <uuid> --available-only
xs vps os-status <uuid>
xs vps protection get <uuid>
xs vps protection set <uuid> --enable -f
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
