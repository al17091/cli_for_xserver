"""DNS record commands for cli-for-xserver."""

import json
import sys
from typing import Any, Dict, List, Optional

from cli_for_xserver.client import VALID_DNS_TYPES, XServerClient, normalize_domain


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def validate_dns_type(record_type: str) -> str:
    cleaned = record_type.strip().upper()
    if cleaned not in VALID_DNS_TYPES:
        allowed = ", ".join(VALID_DNS_TYPES)
        raise ValueError(f"Invalid DNS record type {record_type!r}. Allowed: {allowed}")
    return cleaned


def validate_host(host: str) -> str:
    cleaned = host.strip()
    if not cleaned:
        raise ValueError("Host must not be empty (use '@' for apex).")
    if len(cleaned) > 64:
        raise ValueError("Host must be 64 characters or fewer.")
    return cleaned


def validate_content(content: str) -> str:
    cleaned = content.strip()
    if not cleaned:
        raise ValueError("Content must not be empty.")
    if len(cleaned) > 1024:
        raise ValueError("Content must be 1024 characters or fewer.")
    return cleaned


def validate_ttl(ttl: int) -> int:
    if ttl < 60 or ttl > 86400:
        raise ValueError("TTL must be between 60 and 86400 seconds.")
    return ttl


def validate_priority(priority: int) -> int:
    if priority < 0 or priority > 999:
        raise ValueError("Priority must be between 0 and 999.")
    return priority


def cmd_dns_list(
    client: XServerClient,
    domain: str,
    record_type: Optional[str] = None,
    host: Optional[str] = None,
    as_json: bool = False,
) -> int:
    try:
        norm = normalize_domain(domain)
        filter_type = validate_dns_type(record_type) if record_type else None
        filter_host = host.strip() if host else None

        res = client.list_dns_records(norm)
        records: List[Dict[str, Any]] = res.get("records") or []

        if filter_type:
            records = [
                r for r in records if str(r.get("type", "")).upper() == filter_type
            ]
        if filter_host is not None:
            records = [r for r in records if str(r.get("host", "")) == filter_host]

        if as_json:
            _print_json({"records": records})
            return 0

        if not records:
            print(f"No DNS records found for {norm}.")
            return 0

        headers = ("ID", "TYPE", "HOST", "TTL", "PRI", "CONTENT")
        rows = [
            (
                str(r.get("id", "")),
                str(r.get("type", "")),
                str(r.get("host", "")),
                str(r.get("ttl", "")),
                str(r.get("priority", 0)),
                str(r.get("content", "")),
            )
            for r in records
        ]
        widths = [
            max(len(headers[i]), max(len(row[i]) for row in rows))
            for i in range(len(headers))
        ]
        fmt = "  ".join(f"{{:<{w}}}" for w in widths)
        print(fmt.format(*headers))
        print(fmt.format(*("-" * w for w in widths)))
        for row in rows:
            print(fmt.format(*row))
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to list DNS records: {exc}\n")
        return 1


def cmd_dns_add(
    client: XServerClient,
    domain: str,
    record_type: str,
    host: str,
    content: str,
    ttl: int = 3600,
    priority: int = 0,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm = normalize_domain(domain)
        v_type = validate_dns_type(record_type)
        v_host = validate_host(host)
        v_content = validate_content(content)
        v_ttl = validate_ttl(ttl)
        v_priority = validate_priority(priority)

        payload = {
            "type": v_type,
            "host": v_host,
            "content": v_content,
            "ttl": v_ttl,
            "priority": v_priority,
        }
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "POST",
                        "endpoint": f"/v1/domain/{norm}/dns",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] POST /v1/domain/{norm}/dns")
                _print_json(payload)
            return 0

        res = client.add_dns_record(
            norm,
            record_type=v_type,
            host=v_host,
            content=v_content,
            ttl=v_ttl,
            priority=v_priority,
        )
        if as_json:
            _print_json(res)
            return 0

        print(
            f"Added DNS record id={res.get('id')} on {norm}: "
            f"{res.get('type')} {res.get('host')} -> {res.get('content')} "
            f"(ttl={res.get('ttl')}, priority={res.get('priority')})"
        )
        if res.get("message"):
            print(res["message"])
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to add DNS record: {exc}\n")
        return 1


def cmd_dns_update(
    client: XServerClient,
    domain: str,
    dns_id: str,
    record_type: Optional[str] = None,
    host: Optional[str] = None,
    content: Optional[str] = None,
    ttl: Optional[int] = None,
    priority: Optional[int] = None,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm = normalize_domain(domain)
        v_type = validate_dns_type(record_type) if record_type is not None else None
        v_host = validate_host(host) if host is not None else None
        v_content = validate_content(content) if content is not None else None
        v_ttl = validate_ttl(ttl) if ttl is not None else None
        v_priority = validate_priority(priority) if priority is not None else None

        payload: Dict[str, Any] = {}
        if v_type is not None:
            payload["type"] = v_type
        if v_host is not None:
            payload["host"] = v_host
        if v_content is not None:
            payload["content"] = v_content
        if v_ttl is not None:
            payload["ttl"] = v_ttl
        if v_priority is not None:
            payload["priority"] = v_priority

        if not payload:
            raise ValueError(
                "Specify at least one field to update (--type, --host, --content, --ttl, --priority)."
            )

        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/domain/{norm}/dns/{dns_id}",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/domain/{norm}/dns/{dns_id}")
                _print_json(payload)
            return 0

        res = client.update_dns_record(
            norm,
            dns_id=str(dns_id),
            record_type=v_type,
            host=v_host,
            content=v_content,
            ttl=v_ttl,
            priority=v_priority,
        )
        if as_json:
            _print_json(res)
            return 0

        print(
            f"Updated DNS record id={res.get('id', dns_id)} on {norm}: "
            f"{res.get('type')} {res.get('host')} -> {res.get('content')} "
            f"(ttl={res.get('ttl')}, priority={res.get('priority')})"
        )
        if res.get("message"):
            print(res["message"])
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update DNS record: {exc}\n")
        return 1


def cmd_dns_delete(
    client: XServerClient,
    domain: str,
    dns_id: str,
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm = normalize_domain(domain)
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "DELETE",
                        "endpoint": f"/v1/domain/{norm}/dns/{dns_id}",
                    }
                )
            else:
                print(f"[DRY-RUN] DELETE /v1/domain/{norm}/dns/{dns_id}")
            return 0

        if not force:
            if not sys.stdin.isatty():
                sys.stderr.write(
                    "Refusing to delete DNS record in non-interactive mode without -f/--force.\n"
                )
                return 1
            answer = input(f"Delete DNS record {dns_id} on {norm}? [y/N]: ").strip().lower()
            if answer not in ("y", "yes"):
                print("Aborted.")
                return 1

        res = client.delete_dns_record(norm, str(dns_id))
        if as_json:
            _print_json(res)
            return 0

        print(res.get("message") or f"Deleted DNS record {dns_id} on {norm}.")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to delete DNS record: {exc}\n")
        return 1
