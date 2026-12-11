"""Domain, nameserver, Whois, and registrar-lock commands for cli-for-xserver."""

import json
import sys
from typing import Any, Dict, List, Optional

from cli_for_xserver.client import XServerClient, normalize_domain


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _confirm_or_abort(prompt: str, force: bool) -> bool:
    if force:
        return True
    if not sys.stdin.isatty():
        sys.stderr.write(
            "Refusing to apply destructive/sensitive change in non-interactive mode without -f/--force.\n"
        )
        return False
    answer = input(f"{prompt} [y/N]: ").strip().lower()
    if answer not in ("y", "yes"):
        print("Aborted.")
        return False
    return True


def cmd_domain_list(client: XServerClient, as_json: bool = False) -> int:
    try:
        res = client.list_domains()
        if as_json:
            _print_json(res)
            return 0

        domains: List[Dict[str, Any]] = res.get("domains") or []
        if not domains:
            print("No domains found.")
            return 0

        headers = ("DOMAIN", "STATUS", "EXPIRY", "DECODED")
        rows = [
            (
                str(d.get("domain_name") or ""),
                str(d.get("status") or ""),
                str(d.get("expiry_date") or "-"),
                str(d.get("decoded_domain") or "-"),
            )
            for d in domains
        ]
        widths = [
            max(len(headers[i]), max(len(r[i]) for r in rows))
            for i in range(len(headers))
        ]
        fmt = "  ".join(f"{{:<{w}}}" for w in widths)
        print(fmt.format(*headers))
        print(fmt.format(*("-" * w for w in widths)))
        for row in rows:
            print(fmt.format(*row))
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to list domains: {exc}\n")
        return 1


def cmd_domain_get(
    client: XServerClient, domain: str, as_json: bool = False
) -> int:
    try:
        norm = normalize_domain(domain)
        res = client.get_domain(norm)
        if as_json:
            _print_json(res)
            return 0

        epp = ", ".join(res.get("epp_statuses") or []) or "-"
        print(f"Domain:       {res.get('domain_name', norm)}")
        print(f"Status:       {res.get('status', '-')}")
        print(f"Expiry Date:  {res.get('expiry_date') or '-'}")
        print(f"Auto Renew:   {res.get('auto_renew')}")
        print(f"EPP Statuses: {epp}")
        if res.get("decoded_domain"):
            print(f"Decoded:      {res['decoded_domain']}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get domain details: {exc}\n")
        return 1


def cmd_domain_check(
    client: XServerClient, domain: str, as_json: bool = False
) -> int:
    try:
        norm = normalize_domain(domain)
        res = client.check_domain(norm)
        if as_json:
            _print_json(res)
            return 0

        print(f"Domain:    {res.get('domain_name', norm)}")
        print(f"Available: {res.get('available')}")
        if res.get("reason"):
            print(f"Reason:    {res['reason']}")
        if res.get("reason_message"):
            print(f"Detail:    {res['reason_message']}")
        prices = res.get("prices")
        if isinstance(prices, dict):
            cur = prices.get("currency", "JPY")
            reg = prices.get("register")
            ren = prices.get("renew")
            trf = prices.get("transfer")
            print(
                f"Prices ({cur}): register={reg}, renew={ren}, transfer={trf}, "
                f"campaign={prices.get('campaign_applied')}"
            )
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to check domain availability: {exc}\n")
        return 1


def cmd_domain_pricing(
    client: XServerClient, tld: Optional[str] = None, as_json: bool = False
) -> int:
    try:
        res = client.get_pricing(tld=tld)
        if as_json:
            _print_json(res)
            return 0

        prices: List[Dict[str, Any]] = res.get("prices") or []
        if not prices:
            print("No pricing entries found.")
            return 0

        headers = ("TLD", "REGISTER", "RENEW", "TRANSFER", "CAMPAIGN")
        rows = [
            (
                str(p.get("tld") or ""),
                f"{p.get('register')} {p.get('currency', 'JPY')}"
                if p.get("register") is not None
                else "-",
                f"{p.get('renew')} {p.get('currency', 'JPY')}"
                if p.get("renew") is not None
                else "-",
                f"{p.get('transfer')} {p.get('currency', 'JPY')}"
                if p.get("transfer") is not None
                else "-",
                str(p.get("campaign_applied", False)),
            )
            for p in prices
        ]
        widths = [
            max(len(headers[i]), max(len(r[i]) for r in rows))
            for i in range(len(headers))
        ]
        fmt = "  ".join(f"{{:<{w}}}" for w in widths)
        print(fmt.format(*headers))
        print(fmt.format(*("-" * w for w in widths)))
        for row in rows:
            print(fmt.format(*row))
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to retrieve domain pricing: {exc}\n")
        return 1


def cmd_ns_get(client: XServerClient, domain: str, as_json: bool = False) -> int:
    try:
        norm = normalize_domain(domain)
        res = client.get_nameservers(norm)
        if as_json:
            _print_json(res)
            return 0

        nameservers = res.get("nameservers") or []
        if not nameservers:
            print(f"No nameservers configured for {norm}.")
            return 0
        print(f"Nameservers for {norm}:")
        for ns in nameservers:
            print(f"  - {ns}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get nameservers: {exc}\n")
        return 1


def cmd_ns_set(
    client: XServerClient,
    domain: str,
    nameservers: List[str],
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm = normalize_domain(domain)
        cleaned = [ns.strip().rstrip(".").lower() for ns in nameservers if ns.strip()]
        if not (1 <= len(cleaned) <= 13):
            raise ValueError("Provide between 1 and 13 nameservers.")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("Duplicate nameserver hostnames are not allowed.")
        for ns in cleaned:
            if len(ns) > 253 or any(ch.isspace() for ch in ns):
                raise ValueError(f"Invalid nameserver hostname: {ns!r}")

        payload = {"nameservers": cleaned}
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/domain/{norm}/nameservers",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/domain/{norm}/nameservers")
                _print_json(payload)
            return 0

        if not _confirm_or_abort(
            f"Update nameservers for {norm} to {', '.join(cleaned)}?", force=force
        ):
            return 1

        res = client.set_nameservers(norm, cleaned)
        if as_json:
            _print_json(res)
            return 0

        print(res.get("message") or f"Updated nameservers for {norm}.")
        for ns in res.get("nameservers") or cleaned:
            print(f"  - {ns}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update nameservers: {exc}\n")
        return 1


def cmd_whois_get(
    client: XServerClient, domain: str, as_json: bool = False
) -> int:
    try:
        norm = normalize_domain(domain)
        res = client.get_whois(norm)
        if as_json:
            _print_json(res)
            return 0

        print(f"Domain:            {res.get('domain_name', norm)}")
        print(f"Whois Privacy:     {res.get('whois_privacy')}")
        print(f"Privacy Available: {res.get('is_whois_privacy_available')}")
        print(f"Migration Locked:  {res.get('locked_by_migration')}")
        fields = res.get("fields") or {}
        if fields:
            print("Fields:")
            for k, v in fields.items():
                print(f"  {k}: {v}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get Whois info: {exc}\n")
        return 1


def cmd_whois_set(
    client: XServerClient,
    domain: str,
    privacy: Optional[str] = None,
    fields_json: Optional[str] = None,
    fields_file: Optional[str] = None,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm = normalize_domain(domain)
        whois_privacy: Optional[bool] = None
        if privacy is not None:
            whois_privacy = privacy.lower() == "on"

        fields: Optional[Dict[str, Any]] = None
        if fields_json and fields_file:
            raise ValueError("Specify either --fields-json or --fields-file, not both.")
        if fields_file:
            with open(fields_file, "r", encoding="utf-8") as f:
                fields = json.load(f)
        elif fields_json:
            fields = json.loads(fields_json)

        if fields is not None and not isinstance(fields, dict):
            raise ValueError("Whois fields must be a JSON object.")

        if whois_privacy is None and fields is None:
            raise ValueError(
                "Specify at least --privacy (on|off) or --fields-json/--fields-file."
            )

        payload: Dict[str, Any] = {}
        if whois_privacy is not None:
            payload["whois_privacy"] = whois_privacy
        if fields is not None:
            payload["fields"] = fields

        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/domain/{norm}/whois",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/domain/{norm}/whois")
                _print_json(payload)
            return 0

        res = client.set_whois(norm, whois_privacy=whois_privacy, fields=fields)
        if as_json:
            _print_json(res)
            return 0

        print(res.get("message") or f"Updated Whois info for {norm}.")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update Whois info: {exc}\n")
        return 1


def cmd_lock_get(
    client: XServerClient, domain: str, as_json: bool = False
) -> int:
    try:
        norm = normalize_domain(domain)
        res = client.get_registrar_lock(norm)
        if as_json:
            _print_json(res)
            return 0

        print(f"Domain:           {res.get('domain_name', norm)}")
        print(f"Locked:           {res.get('locked')}")
        print(f"Migration Locked: {res.get('locked_by_migration')}")
        print(f"Unlock Blocked:   {res.get('unlock_blocked')}")
        print(f"Warn On Lock:     {res.get('warn_on_lock')}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get registrar lock status: {exc}\n")
        return 1


def cmd_lock_set(
    client: XServerClient,
    domain: str,
    locked: bool,
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm = normalize_domain(domain)
        payload = {"locked": locked}
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/domain/{norm}/registrar-lock",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/domain/{norm}/registrar-lock")
                _print_json(payload)
            return 0

        if not force:
            if not sys.stdin.isatty():
                sys.stderr.write(
                    "Refusing to change registrar lock in non-interactive mode without -f/--force.\n"
                )
                return 1
            if locked:
                try:
                    status = client.get_registrar_lock(norm)
                    if status.get("warn_on_lock"):
                        sys.stderr.write(
                            "Warning: Once registrar lock is enabled for this domain, "
                            "it cannot be unlocked until domain cancellation.\n"
                        )
                except Exception:
                    pass
            action = "enable" if locked else "disable"
            if not _confirm_or_abort(
                f"Are you sure you want to {action} registrar lock on {norm}?",
                force=False,
            ):
                return 1

        res = client.set_registrar_lock(norm, locked=locked)
        if as_json:
            _print_json(res)
            return 0

        print(
            res.get("message")
            or f"Registrar lock on {norm} is now {'locked' if res.get('locked', locked) else 'unlocked'}."
        )
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update registrar lock: {exc}\n")
        return 1
