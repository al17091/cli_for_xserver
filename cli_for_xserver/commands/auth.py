"""Auth and audit log commands for cli-for-xserver."""

import json
import sys
from typing import Any, Dict, List, Optional

from cli_for_xserver.client import XServerClient, save_token


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_auth_status(client: XServerClient, as_json: bool = False) -> int:
    try:
        info = client.get_me()
        if as_json:
            _print_json(info)
            return 0

        expires_at = info.get("expires_at") or "Never (no expiration)"
        services = info.get("services") or {}
        print("Status:     Active (Valid API key)")
        print(f"Expires at: {expires_at}")
        if not services:
            print("Services:   (none)")
            return 0

        print("Services:")
        for svc_name, svc in services.items():
            perm_type = svc.get("permission_type", "unknown")
            target_mode = svc.get("target_mode")
            targets = svc.get("targets") or []
            line = f"  - {svc_name}: permission={perm_type}"
            if target_mode:
                line += f", target_mode={target_mode}"
            if targets:
                line += f", targets={', '.join(str(t) for t in targets)}"
            if "allow_acquisition" in svc:
                line += f", allow_acquisition={svc['allow_acquisition']}"
            print(line)
            perms = svc.get("permissions")
            if isinstance(perms, dict) and perms:
                perm_str = ", ".join(f"{k}={v}" for k, v in perms.items())
                print(f"      permissions: {perm_str}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Authentication failed: {exc}\n")
        return 1


def cmd_auth_set_token(token: str, verify: bool = True) -> int:
    try:
        saved_path = save_token(token)
        if not verify:
            print(f"Token saved to {saved_path} (verification skipped).")
            return 0

        client = XServerClient(token=token)
        info = client.get_me()
        services = list((info.get("services") or {}).keys())
        svc_summary = ", ".join(services) if services else "none"
        print(f"Token saved successfully to {saved_path}")
        print(f"Verified API key (services: {svc_summary})")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to verify or save token: {exc}\n")
        return 1


def cmd_logs(
    client: XServerClient,
    from_dt: Optional[str] = None,
    to_dt: Optional[str] = None,
    status_class: Optional[str] = None,
    status_code: Optional[int] = None,
    method: Optional[str] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    as_json: bool = False,
) -> int:
    try:
        res = client.get_logs(
            from_dt=from_dt,
            to_dt=to_dt,
            status_class=status_class,
            status_code=status_code,
            method=method,
            limit=limit,
            cursor=cursor,
        )
        if as_json:
            _print_json(res)
            return 0

        logs: List[Dict[str, Any]] = res.get("logs") or []
        if not logs:
            print("No API logs found.")
            return 0

        headers = ("CREATED_AT", "METHOD", "STATUS", "MS", "IP_ADDRESS", "PATH")
        rows = []
        for entry in logs:
            ms_val = entry.get("response_time_ms")
            rows.append(
                (
                    str(entry.get("created_at") or ""),
                    str(entry.get("method") or ""),
                    str(entry.get("status_code") or ""),
                    str(ms_val) if ms_val is not None else "-",
                    str(entry.get("ip_address") or ""),
                    str(entry.get("path") or ""),
                )
            )

        widths = [
            max(len(headers[i]), max(len(r[i]) for r in rows))
            for i in range(len(headers))
        ]
        fmt = "  ".join(f"{{:<{w}}}" for w in widths)
        print(fmt.format(*headers))
        print(fmt.format(*("-" * w for w in widths)))
        for row in rows:
            print(fmt.format(*row))

        if res.get("has_more") and res.get("next_cursor"):
            print(f"\nMore logs available. Next cursor: {res['next_cursor']}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to retrieve logs: {exc}\n")
        return 1
