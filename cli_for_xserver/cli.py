"""Main CLI entrypoint for cli-for-xserver."""

import argparse
import sys
from typing import List, Optional

from cli_for_xserver import __version__
from cli_for_xserver.client import XServerClient
from cli_for_xserver.commands.auth import (
    cmd_auth_set_token,
    cmd_auth_status,
    cmd_logs,
)
from cli_for_xserver.commands.dns import (
    cmd_dns_add,
    cmd_dns_delete,
    cmd_dns_list,
    cmd_dns_update,
)
from cli_for_xserver.commands.domain import (
    cmd_domain_check,
    cmd_domain_get,
    cmd_domain_list,
    cmd_domain_pricing,
    cmd_lock_get,
    cmd_lock_set,
    cmd_ns_get,
    cmd_ns_set,
    cmd_whois_get,
    cmd_whois_set,
)
from cli_for_xserver.commands.vps import (
    cmd_vps_get,
    cmd_vps_list,
    cmd_vps_os_images,
    cmd_vps_os_status,
    cmd_vps_pf_add_rule,
    cmd_vps_pf_delete_rule,
    cmd_vps_pf_get,
    cmd_vps_pf_set,
    cmd_vps_pf_update_rule,
    cmd_vps_plans,
    cmd_vps_power_reboot,
    cmd_vps_power_start,
    cmd_vps_power_status,
    cmd_vps_power_stop,
    cmd_vps_protection_get,
    cmd_vps_protection_set,
    cmd_vps_set_memo,
    cmd_vps_set_name,
    cmd_vps_set_reverse_dns,
    cmd_vps_signup_status,
)


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xserver",
        description="cli-for-xserver: Fast, reliable, zero-dependency CLI for XServer Domain and VPS APIs.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "--token",
        help="XServer API Bearer token (overrides env and config file)",
    )
    parser.add_argument(
        "--debug", action="store_true", help="Print debug HTTP logs (without token)"
    )

    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # -------------------------------------------------------------
    # whoami / auth
    # -------------------------------------------------------------
    p_whoami = subparsers.add_parser(
        "whoami", help="Check current API key permissions and status"
    )
    p_whoami.add_argument("--json", action="store_true", help="Output raw JSON")

    p_auth = subparsers.add_parser("auth", help="Authentication management")
    auth_sub = p_auth.add_subparsers(dest="auth_action", help="Auth actions")

    p_auth_status = auth_sub.add_parser(
        "status", help="Show current API key status and permissions"
    )
    p_auth_status.add_argument("--json", action="store_true", help="Output raw JSON")

    p_auth_set = auth_sub.add_parser(
        "set-token", help="Save XServer API token to ~/.config/xserver/config.json"
    )
    p_auth_set.add_argument("token_value", help="XServer API Bearer token")
    p_auth_set.add_argument(
        "--no-verify",
        action="store_true",
        help="Save token without calling GET /v1/me to verify",
    )

    # -------------------------------------------------------------
    # logs
    # -------------------------------------------------------------
    p_logs = subparsers.add_parser("logs", help="Retrieve API execution logs")
    p_logs.add_argument(
        "--from", dest="from_dt", help="Start timestamp (YYYY-MM-DD HH:MM:SS)"
    )
    p_logs.add_argument(
        "--to", dest="to_dt", help="End timestamp (YYYY-MM-DD HH:MM:SS)"
    )
    p_logs.add_argument(
        "--status-class",
        choices=["success", "error"],
        help="Filter by status class",
    )
    p_logs.add_argument("--status-code", type=int, help="Exact HTTP status code")
    p_logs.add_argument("--method", help="HTTP method filter (GET, POST, PUT, DELETE)")
    p_logs.add_argument("--limit", type=int, help="Number of logs to fetch (1-500)")
    p_logs.add_argument("--cursor", help="Pagination cursor from previous response")
    p_logs.add_argument("--json", action="store_true", help="Output raw JSON")

    # -------------------------------------------------------------
    # domain
    # -------------------------------------------------------------
    p_domain = subparsers.add_parser(
        "domain", help="Domain operations (list, get, check, pricing)"
    )
    domain_sub = p_domain.add_subparsers(dest="domain_action", help="Domain actions")

    p_dom_list = domain_sub.add_parser("list", help="List owned domains")
    p_dom_list.add_argument("--json", action="store_true", help="Output raw JSON")

    p_dom_get = domain_sub.add_parser("get", help="Get domain details")
    p_dom_get.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_dom_get.add_argument("--json", action="store_true", help="Output raw JSON")

    p_dom_check = domain_sub.add_parser(
        "check", help="Check domain availability and pricing"
    )
    p_dom_check.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_dom_check.add_argument("--json", action="store_true", help="Output raw JSON")

    p_dom_pricing = domain_sub.add_parser("pricing", help="List TLD pricing")
    p_dom_pricing.add_argument("--tld", help="Filter by TLD (e.g. com, jp)")
    p_dom_pricing.add_argument("--json", action="store_true", help="Output raw JSON")

    # -------------------------------------------------------------
    # dns
    # -------------------------------------------------------------
    p_dns = subparsers.add_parser(
        "dns", help="DNS record operations (list, add, update, delete)"
    )
    dns_sub = p_dns.add_subparsers(dest="dns_action", help="DNS actions")

    p_dns_list = dns_sub.add_parser("list", help="List DNS records for a domain")
    p_dns_list.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_dns_list.add_argument("--type", dest="record_type", help="Filter by record type")
    p_dns_list.add_argument("--host", help="Filter by host (e.g. @, www)")
    p_dns_list.add_argument("--json", action="store_true", help="Output raw JSON")

    p_dns_add = dns_sub.add_parser("add", help="Add a DNS record")
    p_dns_add.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_dns_add.add_argument(
        "--type",
        dest="record_type",
        required=True,
        help="Record type (A, AAAA, CNAME, MX, TXT, NS, SRV)",
    )
    p_dns_add.add_argument(
        "--host", required=True, help="Host name (use '@' for apex)"
    )
    p_dns_add.add_argument("--content", required=True, help="Record content/value")
    p_dns_add.add_argument(
        "--ttl", type=int, default=3600, help="TTL in seconds (60-86400, default: 3600)"
    )
    p_dns_add.add_argument(
        "--priority", type=int, default=0, help="Priority for MX/SRV (0-999, default: 0)"
    )
    p_dns_add.add_argument(
        "--dry-run", action="store_true", help="Validate and print request without sending"
    )
    p_dns_add.add_argument("--json", action="store_true", help="Output raw JSON")

    p_dns_update = dns_sub.add_parser("update", help="Update an existing DNS record")
    p_dns_update.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_dns_update.add_argument("dns_id", help="DNS record ID")
    p_dns_update.add_argument("--type", dest="record_type", help="Record type")
    p_dns_update.add_argument("--host", help="Host name (use '@' for apex)")
    p_dns_update.add_argument("--content", help="Record content/value")
    p_dns_update.add_argument("--ttl", type=int, help="TTL in seconds (60-86400)")
    p_dns_update.add_argument("--priority", type=int, help="Priority (0-999)")
    p_dns_update.add_argument(
        "--dry-run", action="store_true", help="Validate and print request without sending"
    )
    p_dns_update.add_argument("--json", action="store_true", help="Output raw JSON")

    p_dns_delete = dns_sub.add_parser("delete", help="Delete a DNS record")
    p_dns_delete.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_dns_delete.add_argument("dns_id", help="DNS record ID")
    p_dns_delete.add_argument(
        "-f", "--force", action="store_true", help="Skip confirmation prompt"
    )
    p_dns_delete.add_argument(
        "--dry-run", action="store_true", help="Print request without deleting"
    )
    p_dns_delete.add_argument("--json", action="store_true", help="Output raw JSON")

    # -------------------------------------------------------------
    # ns (nameservers)
    # -------------------------------------------------------------
    p_ns = subparsers.add_parser(
        "ns",
        aliases=["nameservers"],
        help="Nameserver operations (get, set)",
    )
    ns_sub = p_ns.add_subparsers(dest="ns_action", help="Nameserver actions")

    p_ns_get = ns_sub.add_parser("get", help="Get nameservers for a domain")
    p_ns_get.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_ns_get.add_argument("--json", action="store_true", help="Output raw JSON")

    p_ns_set = ns_sub.add_parser("set", help="Set nameservers for a domain")
    p_ns_set.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_ns_set.add_argument(
        "nameservers", nargs="+", help="1 to 13 nameserver hostnames"
    )
    p_ns_set.add_argument(
        "-f", "--force", action="store_true", help="Skip confirmation prompt"
    )
    p_ns_set.add_argument(
        "--dry-run", action="store_true", help="Validate and print request without sending"
    )
    p_ns_set.add_argument("--json", action="store_true", help="Output raw JSON")

    # -------------------------------------------------------------
    # whois
    # -------------------------------------------------------------
    p_whois = subparsers.add_parser("whois", help="Whois operations (get, set)")
    whois_sub = p_whois.add_subparsers(dest="whois_action", help="Whois actions")

    p_whois_get = whois_sub.add_parser("get", help="Get Whois information")
    p_whois_get.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_whois_get.add_argument("--json", action="store_true", help="Output raw JSON")

    p_whois_set = whois_sub.add_parser("set", help="Update Whois information")
    p_whois_set.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_whois_set.add_argument(
        "--privacy", choices=["on", "off"], help="Set Whois privacy proxy on/off"
    )
    p_whois_set.add_argument("--fields-json", help="Whois fields JSON object string")
    p_whois_set.add_argument("--fields-file", help="Path to Whois fields JSON file")
    p_whois_set.add_argument(
        "--dry-run", action="store_true", help="Validate and print request without sending"
    )
    p_whois_set.add_argument("--json", action="store_true", help="Output raw JSON")

    # -------------------------------------------------------------
    # lock (registrar-lock)
    # -------------------------------------------------------------
    p_lock = subparsers.add_parser(
        "lock",
        aliases=["registrar-lock"],
        help="Registrar lock operations (get, set)",
    )
    lock_sub = p_lock.add_subparsers(dest="lock_action", help="Registrar lock actions")

    p_lock_get = lock_sub.add_parser("get", help="Get registrar lock status")
    p_lock_get.add_argument("domain_name", help="Domain name (e.g. example.com)")
    p_lock_get.add_argument("--json", action="store_true", help="Output raw JSON")

    p_lock_set = lock_sub.add_parser("set", help="Enable or disable registrar lock")
    p_lock_set.add_argument("domain_name", help="Domain name (e.g. example.com)")
    lock_group = p_lock_set.add_mutually_exclusive_group(required=True)
    lock_group.add_argument(
        "--locked", action="store_true", help="Enable registrar lock"
    )
    lock_group.add_argument(
        "--unlocked", action="store_true", help="Disable registrar lock"
    )
    p_lock_set.add_argument(
        "-f", "--force", action="store_true", help="Skip confirmation prompt"
    )
    p_lock_set.add_argument(
        "--dry-run", action="store_true", help="Print request without sending"
    )
    p_lock_set.add_argument("--json", action="store_true", help="Output raw JSON")

    # -------------------------------------------------------------
    # vps
    # -------------------------------------------------------------
    p_vps = subparsers.add_parser(
        "vps", help="VPS operations (list, get, plans, power, packet-filter, protection)"
    )
    vps_sub = p_vps.add_subparsers(dest="vps_action", help="VPS actions")

    p_vps_list = vps_sub.add_parser("list", help="List owned VPS servers")
    p_vps_list.add_argument("--json", action="store_true", help="Output raw JSON")

    p_vps_get = vps_sub.add_parser("get", help="Get VPS server details")
    p_vps_get.add_argument("uuid", help="VPS UUID")
    p_vps_get.add_argument("--json", action="store_true", help="Output raw JSON")

    p_vps_plans = vps_sub.add_parser("plans", help="List available VPS plans and pricing")
    p_vps_plans.add_argument(
        "--type", dest="vps_type", choices=["vps", "business"], help="Filter by VPS type"
    )
    p_vps_plans.add_argument("--json", action="store_true", help="Output raw JSON")

    p_vps_signup = vps_sub.add_parser(
        "signup-status", help="Check VPS signup status by service ID"
    )
    p_vps_signup.add_argument("service_id", help="VPS signup service ID")
    p_vps_signup.add_argument("--json", action="store_true", help="Output raw JSON")

    p_vps_name = vps_sub.add_parser("set-name", help="Update VPS server name")
    p_vps_name.add_argument("uuid", help="VPS UUID")
    p_vps_name.add_argument("name", help="New server name (1-50 chars: a-z0-9_-)")
    p_vps_name.add_argument(
        "--dry-run", action="store_true", help="Validate and print request without sending"
    )
    p_vps_name.add_argument("--json", action="store_true", help="Output raw JSON")

    p_vps_memo = vps_sub.add_parser("set-memo", help="Update VPS memo (pass '' to clear)")
    p_vps_memo.add_argument("uuid", help="VPS UUID")
    p_vps_memo.add_argument("memo", help="Memo text (max 500 chars)")
    p_vps_memo.add_argument(
        "--dry-run", action="store_true", help="Validate and print request without sending"
    )
    p_vps_memo.add_argument("--json", action="store_true", help="Output raw JSON")

    p_vps_rdns = vps_sub.add_parser("set-reverse-dns", help="Update reverse DNS hostname")
    p_vps_rdns.add_argument("uuid", help="VPS UUID")
    p_vps_rdns.add_argument("hostname", help="Reverse DNS hostname (e.g. mail.example.com)")
    p_vps_rdns.add_argument(
        "--dry-run", action="store_true", help="Validate and print request without sending"
    )
    p_vps_rdns.add_argument("--json", action="store_true", help="Output raw JSON")

    # vps power
    p_vps_power = vps_sub.add_parser("power", help="VPS power control (status, start, reboot, stop)")
    power_sub = p_vps_power.add_subparsers(dest="power_action", help="Power actions")

    p_pow_status = power_sub.add_parser("status", help="Get VPS power status")
    p_pow_status.add_argument("uuid", help="VPS UUID")
    p_pow_status.add_argument("--json", action="store_true", help="Output raw JSON")

    p_pow_start = power_sub.add_parser("start", help="Start VPS")
    p_pow_start.add_argument("uuid", help="VPS UUID")
    p_pow_start.add_argument("-f", "--force", action="store_true", help="Skip confirmation prompt")
    p_pow_start.add_argument("--dry-run", action="store_true", help="Print request without sending")
    p_pow_start.add_argument("--json", action="store_true", help="Output raw JSON")

    p_pow_reboot = power_sub.add_parser("reboot", help="Reboot VPS")
    p_pow_reboot.add_argument("uuid", help="VPS UUID")
    p_pow_reboot.add_argument("--hard", action="store_true", help="Force hard reboot (API force=true)")
    p_pow_reboot.add_argument("-f", "--force", action="store_true", help="Skip confirmation prompt")
    p_pow_reboot.add_argument("--dry-run", action="store_true", help="Print request without sending")
    p_pow_reboot.add_argument("--json", action="store_true", help="Output raw JSON")

    p_pow_stop = power_sub.add_parser("stop", help="Stop VPS")
    p_pow_stop.add_argument("uuid", help="VPS UUID")
    p_pow_stop.add_argument("-f", "--force", action="store_true", help="Skip confirmation prompt")
    p_pow_stop.add_argument("--dry-run", action="store_true", help="Print request without sending")
    p_pow_stop.add_argument("--json", action="store_true", help="Output raw JSON")

    # vps pf (packet-filter)
    p_vps_pf = vps_sub.add_parser(
        "pf",
        aliases=["packet-filter"],
        help="Packet filter operations (get, set, add-rule, update-rule, delete-rule)",
    )
    pf_sub = p_vps_pf.add_subparsers(dest="pf_action", help="Packet filter actions")

    p_pf_get = pf_sub.add_parser("get", help="Get packet filter settings and rules")
    p_pf_get.add_argument("uuid", help="VPS UUID")
    p_pf_get.add_argument("--json", action="store_true", help="Output raw JSON")

    p_pf_set = pf_sub.add_parser("set", help="Enable or disable packet filter")
    p_pf_set.add_argument("uuid", help="VPS UUID")
    pf_group = p_pf_set.add_mutually_exclusive_group(required=True)
    pf_group.add_argument("--enable", action="store_true", help="Enable packet filter")
    pf_group.add_argument("--disable", action="store_true", help="Disable packet filter")
    p_pf_set.add_argument("-f", "--force", action="store_true", help="Skip confirmation prompt")
    p_pf_set.add_argument("--dry-run", action="store_true", help="Print request without sending")
    p_pf_set.add_argument("--json", action="store_true", help="Output raw JSON")

    p_pf_add = pf_sub.add_parser("add-rule", help="Add a packet filter rule")
    p_pf_add.add_argument("uuid", help="VPS UUID")
    p_pf_add.add_argument(
        "--type",
        dest="rule_type",
        required=True,
        help="Rule type (ssh, web, web_http, mysql, postgresql, mail, rdp, custom)",
    )
    p_pf_add.add_argument("--protocol", help="Protocol for custom rule (tcp, udp, icmp)")
    p_pf_add.add_argument("--port", help="Port or range for custom tcp/udp rule (e.g. 8080 or 8000-9000)")
    p_pf_add.add_argument("--allowed-ip", help="Allowed source IP/CIDR or 'all' (custom only)")
    p_pf_add.add_argument("--memo", help="Rule memo, max 500 chars (custom only)")
    p_pf_add.add_argument("--dry-run", action="store_true", help="Validate and print request without sending")
    p_pf_add.add_argument("--json", action="store_true", help="Output raw JSON")

    p_pf_upd = pf_sub.add_parser("update-rule", help="Update a packet filter rule")
    p_pf_upd.add_argument("uuid", help="VPS UUID")
    p_pf_upd.add_argument("rule_id", help="Packet filter rule ID")
    p_pf_upd.add_argument("--protocol", help="Protocol (tcp, udp, icmp)")
    p_pf_upd.add_argument("--port", help="Port or range (e.g. 8080 or 8000-9000)")
    p_pf_upd.add_argument("--allowed-ip", help="Allowed source IP/CIDR or 'all'")
    p_pf_upd.add_argument("--memo", help="Rule memo (max 500 chars, '' to clear)")
    p_pf_upd.add_argument("--dry-run", action="store_true", help="Validate and print request without sending")
    p_pf_upd.add_argument("--json", action="store_true", help="Output raw JSON")

    p_pf_del = pf_sub.add_parser("delete-rule", help="Delete a packet filter rule")
    p_pf_del.add_argument("uuid", help="VPS UUID")
    p_pf_del.add_argument("rule_id", help="Packet filter rule ID")
    p_pf_del.add_argument("-f", "--force", action="store_true", help="Skip confirmation prompt")
    p_pf_del.add_argument("--dry-run", action="store_true", help="Print request without deleting")
    p_pf_del.add_argument("--json", action="store_true", help="Output raw JSON")

    # vps os-images & os-status
    p_vps_imgs = vps_sub.add_parser("os-images", help="List available OS images for VPS")
    p_vps_imgs.add_argument("uuid", help="VPS UUID")
    p_vps_imgs.add_argument(
        "--available-only", action="store_true", help="Show only images available for this VPS"
    )
    p_vps_imgs.add_argument(
        "--type", dest="image_type", choices=["os", "app"], help="Filter by image type"
    )
    p_vps_imgs.add_argument("--json", action="store_true", help="Output raw JSON")

    p_vps_os_st = vps_sub.add_parser("os-status", help="Get OS reinstall status")
    p_vps_os_st.add_argument("uuid", help="VPS UUID")
    p_vps_os_st.add_argument("--json", action="store_true", help="Output raw JSON")

    # vps protection
    p_vps_prot = vps_sub.add_parser(
        "protection", help="Operation protection settings (get, set)"
    )
    prot_sub = p_vps_prot.add_subparsers(dest="protection_action", help="Protection actions")

    p_prot_get = prot_sub.add_parser("get", help="Get operation protection settings")
    p_prot_get.add_argument("uuid", help="VPS UUID")
    p_prot_get.add_argument("--json", action="store_true", help="Output raw JSON")

    p_prot_set = prot_sub.add_parser("set", help="Enable or disable OS reinstall protection")
    p_prot_set.add_argument("uuid", help="VPS UUID")
    prot_group = p_prot_set.add_mutually_exclusive_group(required=True)
    prot_group.add_argument("--enable", action="store_true", help="Enable OS reinstall protection")
    prot_group.add_argument("--disable", action="store_true", help="Disable OS reinstall protection")
    p_prot_set.add_argument("-f", "--force", action="store_true", help="Skip confirmation prompt")
    p_prot_set.add_argument("--dry-run", action="store_true", help="Print request without sending")
    p_prot_set.add_argument("--json", action="store_true", help="Output raw JSON")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = create_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    if args.command == "auth" and args.auth_action == "set-token":
        return cmd_auth_set_token(args.token_value, verify=not args.no_verify)

    if args.command == "auth" and not args.auth_action:
        parser.parse_args(["auth", "--help"])
        return 0

    if args.command == "domain" and not args.domain_action:
        parser.parse_args(["domain", "--help"])
        return 0

    if args.command == "dns" and not args.dns_action:
        parser.parse_args(["dns", "--help"])
        return 0

    if args.command in ("ns", "nameservers") and not args.ns_action:
        parser.parse_args(["ns", "--help"])
        return 0

    if args.command == "whois" and not args.whois_action:
        parser.parse_args(["whois", "--help"])
        return 0

    if args.command in ("lock", "registrar-lock") and not args.lock_action:
        parser.parse_args(["lock", "--help"])
        return 0

    if args.command == "vps":
        if not args.vps_action:
            parser.parse_args(["vps", "--help"])
            return 0
        if args.vps_action == "power" and not args.power_action:
            parser.parse_args(["vps", "power", "--help"])
            return 0
        if args.vps_action in ("pf", "packet-filter") and not args.pf_action:
            parser.parse_args(["vps", "pf", "--help"])
            return 0
        if args.vps_action == "protection" and not args.protection_action:
            parser.parse_args(["vps", "protection", "--help"])
            return 0

    try:
        client = XServerClient(token=args.token, debug=args.debug)
    except Exception as exc:
        sys.stderr.write(f"Configuration error: {exc}\n")
        return 1

    if args.command == "whoami":
        return cmd_auth_status(client, as_json=args.json)

    if args.command == "auth":
        if args.auth_action == "status":
            return cmd_auth_status(client, as_json=args.json)

    if args.command == "logs":
        return cmd_logs(
            client=client,
            from_dt=args.from_dt,
            to_dt=args.to_dt,
            status_class=args.status_class,
            status_code=args.status_code,
            method=args.method,
            limit=args.limit,
            cursor=args.cursor,
            as_json=args.json,
        )

    if args.command == "domain":
        if args.domain_action == "list":
            return cmd_domain_list(client, as_json=args.json)
        if args.domain_action == "get":
            return cmd_domain_get(client, args.domain_name, as_json=args.json)
        if args.domain_action == "check":
            return cmd_domain_check(client, args.domain_name, as_json=args.json)
        if args.domain_action == "pricing":
            return cmd_domain_pricing(client, tld=args.tld, as_json=args.json)

    if args.command == "dns":
        if args.dns_action == "list":
            return cmd_dns_list(
                client,
                args.domain_name,
                record_type=args.record_type,
                host=args.host,
                as_json=args.json,
            )
        if args.dns_action == "add":
            return cmd_dns_add(
                client,
                args.domain_name,
                record_type=args.record_type,
                host=args.host,
                content=args.content,
                ttl=args.ttl,
                priority=args.priority,
                dry_run=args.dry_run,
                as_json=args.json,
            )
        if args.dns_action == "update":
            return cmd_dns_update(
                client,
                args.domain_name,
                dns_id=args.dns_id,
                record_type=args.record_type,
                host=args.host,
                content=args.content,
                ttl=args.ttl,
                priority=args.priority,
                dry_run=args.dry_run,
                as_json=args.json,
            )
        if args.dns_action == "delete":
            return cmd_dns_delete(
                client,
                args.domain_name,
                dns_id=args.dns_id,
                force=args.force,
                dry_run=args.dry_run,
                as_json=args.json,
            )

    if args.command in ("ns", "nameservers"):
        if args.ns_action == "get":
            return cmd_ns_get(client, args.domain_name, as_json=args.json)
        if args.ns_action == "set":
            return cmd_ns_set(
                client,
                args.domain_name,
                nameservers=args.nameservers,
                force=args.force,
                dry_run=args.dry_run,
                as_json=args.json,
            )

    if args.command == "whois":
        if args.whois_action == "get":
            return cmd_whois_get(client, args.domain_name, as_json=args.json)
        if args.whois_action == "set":
            return cmd_whois_set(
                client,
                args.domain_name,
                privacy=args.privacy,
                fields_json=args.fields_json,
                fields_file=args.fields_file,
                dry_run=args.dry_run,
                as_json=args.json,
            )

    if args.command in ("lock", "registrar-lock"):
        if args.lock_action == "get":
            return cmd_lock_get(client, args.domain_name, as_json=args.json)
        if args.lock_action == "set":
            return cmd_lock_set(
                client,
                args.domain_name,
                locked=bool(args.locked),
                force=args.force,
                dry_run=args.dry_run,
                as_json=args.json,
            )

    if args.command == "vps":
        if args.vps_action == "list":
            return cmd_vps_list(client, as_json=args.json)
        if args.vps_action == "get":
            return cmd_vps_get(client, args.uuid, as_json=args.json)
        if args.vps_action == "plans":
            return cmd_vps_plans(client, vps_type=args.vps_type, as_json=args.json)
        if args.vps_action == "signup-status":
            return cmd_vps_signup_status(client, args.service_id, as_json=args.json)
        if args.vps_action == "set-name":
            return cmd_vps_set_name(
                client, args.uuid, args.name, dry_run=args.dry_run, as_json=args.json
            )
        if args.vps_action == "set-memo":
            return cmd_vps_set_memo(
                client, args.uuid, args.memo, dry_run=args.dry_run, as_json=args.json
            )
        if args.vps_action == "set-reverse-dns":
            return cmd_vps_set_reverse_dns(
                client,
                args.uuid,
                args.hostname,
                dry_run=args.dry_run,
                as_json=args.json,
            )
        if args.vps_action == "power":
            if args.power_action == "status":
                return cmd_vps_power_status(client, args.uuid, as_json=args.json)
            if args.power_action == "start":
                return cmd_vps_power_start(
                    client,
                    args.uuid,
                    force=args.force,
                    dry_run=args.dry_run,
                    as_json=args.json,
                )
            if args.power_action == "reboot":
                return cmd_vps_power_reboot(
                    client,
                    args.uuid,
                    hard=args.hard,
                    force=args.force,
                    dry_run=args.dry_run,
                    as_json=args.json,
                )
            if args.power_action == "stop":
                return cmd_vps_power_stop(
                    client,
                    args.uuid,
                    force=args.force,
                    dry_run=args.dry_run,
                    as_json=args.json,
                )
        if args.vps_action in ("pf", "packet-filter"):
            if args.pf_action == "get":
                return cmd_vps_pf_get(client, args.uuid, as_json=args.json)
            if args.pf_action == "set":
                return cmd_vps_pf_set(
                    client,
                    args.uuid,
                    enabled=bool(args.enable),
                    force=args.force,
                    dry_run=args.dry_run,
                    as_json=args.json,
                )
            if args.pf_action == "add-rule":
                return cmd_vps_pf_add_rule(
                    client,
                    args.uuid,
                    rule_type=args.rule_type,
                    protocol=args.protocol,
                    port=args.port,
                    allowed_ip=args.allowed_ip,
                    memo=args.memo,
                    dry_run=args.dry_run,
                    as_json=args.json,
                )
            if args.pf_action == "update-rule":
                return cmd_vps_pf_update_rule(
                    client,
                    args.uuid,
                    rule_id=args.rule_id,
                    protocol=args.protocol,
                    port=args.port,
                    allowed_ip=args.allowed_ip,
                    memo=args.memo,
                    dry_run=args.dry_run,
                    as_json=args.json,
                )
            if args.pf_action == "delete-rule":
                return cmd_vps_pf_delete_rule(
                    client,
                    args.uuid,
                    rule_id=args.rule_id,
                    force=args.force,
                    dry_run=args.dry_run,
                    as_json=args.json,
                )
        if args.vps_action == "os-images":
            return cmd_vps_os_images(
                client,
                args.uuid,
                available_only=args.available_only,
                image_type=args.image_type,
                as_json=args.json,
            )
        if args.vps_action == "os-status":
            return cmd_vps_os_status(client, args.uuid, as_json=args.json)
        if args.vps_action == "protection":
            if args.protection_action == "get":
                return cmd_vps_protection_get(client, args.uuid, as_json=args.json)
            if args.protection_action == "set":
                return cmd_vps_protection_set(
                    client,
                    args.uuid,
                    os_reinstall=bool(args.enable),
                    force=args.force,
                    dry_run=args.dry_run,
                    as_json=args.json,
                )

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
