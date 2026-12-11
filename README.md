# cli-for-xserver

A fast, lightweight, zero-dependency CLI for the **XServer Domain API** (`/v1/domain`), built on Python's standard library.

## Features

- **Zero runtime dependencies**: Python 3.9+ standard library only.
- **Full non-billing Domain API coverage**:
  - API key inspection (`whoami`, `auth status`) and execution audit logs (`logs`)
  - Domain listing, details, availability checks, and TLD pricing (`domain list|get|check|pricing`)
  - DNS record CRUD (`dns list|add|update|delete`)
  - Nameserver management (`ns get|set` / `nameservers`)
  - Whois inspection and updates (`whois get|set`)
  - Registrar lock management (`lock get|set` / `registrar-lock`)
- **Safety first**:
  - `--dry-run` on all mutating commands (`dns add/update/delete`, `ns set`, `whois set`, `lock set`)
  - Confirmation prompts (or explicit `-f/--force` in scripts) on destructive/sensitive operations
  - Billing endpoints (domain registration, transfer, renewal) are intentionally excluded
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

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
