"""VPS management commands for cli-for-xserver (/v1/vps)."""

import json
import re
import sys
from typing import Any, Dict, List, Optional

from cli_for_xserver.client import (
    VALID_PF_PROTOCOLS,
    VALID_PF_TYPES,
    XServerClient,
    validate_vps_uuid,
)

_VPS_NAME_RE = re.compile(r"^[a-z0-9_-]{1,50}$")
_REVERSE_HOST_RE = re.compile(r"^[A-Za-z0-9.-]{1,253}$")


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _confirm_or_abort(prompt: str, force: bool) -> bool:
    if force:
        return True
    if not sys.stdin.isatty():
        sys.stderr.write(
            "Refusing to run sensitive/disruptive VPS operation in non-interactive mode without -f/--force.\n"
        )
        return False
    answer = input(f"{prompt} [y/N]: ").strip().lower()
    if answer not in ("y", "yes"):
        print("Aborted.")
        return False
    return True


def validate_vps_name(name: str) -> str:
    cleaned = name.strip()
    if not _VPS_NAME_RE.match(cleaned):
        raise ValueError(
            "Server name must be 1-50 chars of lowercase ASCII letters, digits, '-' or '_'."
        )
    return cleaned


def validate_vps_memo(memo: str) -> str:
    if len(memo) > 500:
        raise ValueError("Memo must be 500 characters or fewer.")
    return memo


def validate_reverse_hostname(hostname: str) -> str:
    cleaned = hostname.strip().rstrip(".")
    if not _REVERSE_HOST_RE.match(cleaned):
        raise ValueError(
            "Reverse hostname must be 1-253 chars of ASCII letters, digits, '-' or '.'."
        )
    return cleaned


def validate_pf_type(rule_type: str) -> str:
    cleaned = rule_type.strip().lower()
    if cleaned not in VALID_PF_TYPES:
        allowed = ", ".join(VALID_PF_TYPES)
        raise ValueError(f"Invalid packet filter type {rule_type!r}. Allowed: {allowed}")
    return cleaned


def validate_pf_protocol(protocol: str) -> str:
    cleaned = protocol.strip().lower()
    if cleaned not in VALID_PF_PROTOCOLS:
        allowed = ", ".join(VALID_PF_PROTOCOLS)
        raise ValueError(f"Invalid protocol {protocol!r}. Allowed: {allowed}")
    return cleaned


def validate_pf_port(port: str) -> str:
    cleaned = port.strip()
    if "-" in cleaned:
        parts = cleaned.split("-")
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
            raise ValueError(
                f"Invalid port range {port!r}. Expected single port or 'min-max' (e.g. 8000-9000)."
            )
        low, high = int(parts[0]), int(parts[1])
        if not (1 <= low < high <= 65535):
            raise ValueError(
                f"Invalid port range {port!r}. Expected 1 <= min < max <= 65535."
            )
        return f"{low}-{high}"

    if not cleaned.isdigit():
        raise ValueError(f"Invalid port {port!r}. Expected integer 1-65535.")
    num = int(cleaned)
    if not (1 <= num <= 65535):
        raise ValueError(f"Invalid port {port!r}. Expected integer 1-65535.")
    return str(num)


def _print_table(headers: tuple, rows: List[tuple]) -> None:
    widths = [
        max(len(headers[i]), max(len(r[i]) for r in rows))
        for i in range(len(headers))
    ]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*("-" * w for w in widths)))
    for row in rows:
        print(fmt.format(*row))


# -------------------------------------------------------------
# Servers & Plans
# -------------------------------------------------------------
def cmd_vps_list(client: XServerClient, as_json: bool = False) -> int:
    try:
        res = client.list_vps_servers()
        if as_json:
            _print_json(res)
            return 0

        servers: List[Dict[str, Any]] = res.get("servers") or []
        if not servers:
            print("No VPS servers found.")
            return 0

        headers = ("UUID", "NAME", "TYPE", "STATUS", "IP", "PLAN", "OS", "MEMO")
        rows = [
            (
                str(s.get("uuid") or ""),
                str(s.get("name") or ""),
                str(s.get("vps_type") or ""),
                str(s.get("status") or ""),
                str(s.get("ip_address") or "-"),
                str(s.get("plan_name") or "-"),
                str(s.get("os") or "-"),
                str(s.get("memo") or "-"),
            )
            for s in servers
        ]
        _print_table(headers, rows)
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to list VPS servers: {exc}\n")
        return 1


def cmd_vps_get(client: XServerClient, uuid: str, as_json: bool = False) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        res = client.get_vps_server(norm_uuid)
        if as_json:
            _print_json(res)
            return 0

        s = res.get("server") or res
        plan = s.get("plan") or {}
        plan_str = "-"
        if isinstance(plan, dict) and plan:
            plan_str = (
                f"{plan.get('name', '-')} "
                f"(vCPU={plan.get('vcpu', '-')}, "
                f"MEM={plan.get('memory_gb', '-')}GB, "
                f"DISK={plan.get('disk_gb', '-')}GB)"
            )
        print(f"UUID:             {s.get('uuid', norm_uuid)}")
        print(f"Name:             {s.get('name', '-')}")
        print(f"Type:             {s.get('vps_type', '-')}")
        print(f"Status:           {s.get('status', '-')}")
        print(f"Power:            {s.get('power', '-')}")
        print(f"IP Address:       {s.get('ip_address') or '-'}")
        print(f"Hostname:         {s.get('hostname') or '-'}")
        print(f"Reverse Hostname: {s.get('reverse_hostname') or '-'}")
        print(f"Plan:             {plan_str}")
        print(f"OS:               {s.get('os') or '-'}")
        print(f"Application:      {s.get('application') or '-'}")
        print(f"Memo:             {s.get('memo') or '-'}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get VPS server details: {exc}\n")
        return 1


def cmd_vps_plans(
    client: XServerClient, vps_type: Optional[str] = None, as_json: bool = False
) -> int:
    try:
        res = client.list_vps_plans()
        plans: List[Dict[str, Any]] = res.get("plans") or []
        if vps_type:
            target = vps_type.strip().lower()
            plans = [p for p in plans if str(p.get("vps_type", "")).lower() == target]

        if as_json:
            _print_json({"plans": plans})
            return 0

        if not plans:
            print("No VPS plans found.")
            return 0

        headers = ("PLAN_ID", "TYPE", "NAME", "VCPU", "MEMORY_MB", "DISK_GB")
        rows = [
            (
                str(p.get("plan_id") or ""),
                str(p.get("vps_type") or ""),
                str(p.get("plan_name") or ""),
                str(p.get("vcpu") or "-"),
                str(p.get("memory_mb") or "-"),
                str(p.get("disk_gb") or "-"),
            )
            for p in plans
        ]
        _print_table(headers, rows)
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to list VPS plans: {exc}\n")
        return 1


def cmd_vps_signup_status(
    client: XServerClient, service_id: str, as_json: bool = False
) -> int:
    try:
        cleaned_id = validate_vps_uuid(service_id)
        res = client.get_vps_signup_status(cleaned_id)
        if as_json:
            _print_json(res)
            return 0

        s = res.get("server") or res
        print(f"Service ID:  {s.get('id', cleaned_id)}")
        print(f"UUID:        {s.get('uuid') or '-'}")
        print(f"Name:        {s.get('name', '-')}")
        print(f"Status:      {s.get('status', '-')}")
        print(f"Expiry Date: {s.get('expiry_date') or '-'}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get VPS signup status: {exc}\n")
        return 1


# -------------------------------------------------------------
# Server Metadata (name, memo, reverse-dns)
# -------------------------------------------------------------
def cmd_vps_set_name(
    client: XServerClient,
    uuid: str,
    name: str,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        v_name = validate_vps_name(name)
        payload = {"name": v_name}
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/name",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/vps/servers/{norm_uuid}/name")
                _print_json(payload)
            return 0

        res = client.set_vps_name(norm_uuid, v_name)
        if as_json:
            _print_json(res)
            return 0
        print(res.get("message") or f"Updated VPS {norm_uuid} name to {v_name}.")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update VPS name: {exc}\n")
        return 1


def cmd_vps_set_memo(
    client: XServerClient,
    uuid: str,
    memo: str,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        v_memo = validate_vps_memo(memo)
        payload = {"memo": v_memo}
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/memo",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/vps/servers/{norm_uuid}/memo")
                _print_json(payload)
            return 0

        res = client.set_vps_memo(norm_uuid, v_memo)
        if as_json:
            _print_json(res)
            return 0
        print(res.get("message") or f"Updated memo for VPS {norm_uuid}.")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update VPS memo: {exc}\n")
        return 1


def cmd_vps_set_reverse_dns(
    client: XServerClient,
    uuid: str,
    hostname: str,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        v_host = validate_reverse_hostname(hostname)
        payload = {"hostname": v_host}
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/reverse-dns",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/vps/servers/{norm_uuid}/reverse-dns")
                _print_json(payload)
            return 0

        res = client.set_vps_reverse_dns(norm_uuid, v_host)
        if as_json:
            _print_json(res)
            return 0
        print(
            res.get("message")
            or f"Updated reverse DNS for VPS {norm_uuid} to {v_host}."
        )
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update reverse DNS: {exc}\n")
        return 1


# -------------------------------------------------------------
# Power Control
# -------------------------------------------------------------
def cmd_vps_power_status(
    client: XServerClient, uuid: str, as_json: bool = False
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        res = client.get_vps_power(norm_uuid)
        if as_json:
            _print_json(res)
            return 0
        power = res.get("power") or res
        print(f"VPS:    {norm_uuid}")
        print(f"Status: {power.get('status', '-')}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get VPS power status: {exc}\n")
        return 1


def cmd_vps_power_start(
    client: XServerClient,
    uuid: str,
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "POST",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/power/start",
                    }
                )
            else:
                print(f"[DRY-RUN] POST /v1/vps/servers/{norm_uuid}/power/start")
            return 0

        if not _confirm_or_abort(f"Start VPS {norm_uuid}?", force=force):
            return 1

        res = client.start_vps(norm_uuid)
        if as_json:
            _print_json(res)
            return 0
        print(f"Power start requested for VPS {norm_uuid}.")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to start VPS: {exc}\n")
        return 1


def cmd_vps_power_reboot(
    client: XServerClient,
    uuid: str,
    hard: bool = False,
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        payload = {"force": hard}
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "POST",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/power/reboot",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] POST /v1/vps/servers/{norm_uuid}/power/reboot")
                _print_json(payload)
            return 0

        mode = "HARD reboot" if hard else "reboot"
        if not _confirm_or_abort(f"Are you sure you want to {mode} VPS {norm_uuid}?", force=force):
            return 1

        res = client.reboot_vps(norm_uuid, hard=hard)
        if as_json:
            _print_json(res)
            return 0
        print(f"Power {mode} requested for VPS {norm_uuid}.")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to reboot VPS: {exc}\n")
        return 1


def cmd_vps_power_stop(
    client: XServerClient,
    uuid: str,
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "POST",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/power/stop",
                    }
                )
            else:
                print(f"[DRY-RUN] POST /v1/vps/servers/{norm_uuid}/power/stop")
            return 0

        if not _confirm_or_abort(f"Stop VPS {norm_uuid}?", force=force):
            return 1

        res = client.stop_vps(norm_uuid)
        if as_json:
            _print_json(res)
            return 0
        print(f"Power stop requested for VPS {norm_uuid}.")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to stop VPS: {exc}\n")
        return 1


# -------------------------------------------------------------
# Packet Filter
# -------------------------------------------------------------
def cmd_vps_pf_get(
    client: XServerClient, uuid: str, as_json: bool = False
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        res = client.get_vps_packet_filter(norm_uuid)
        if as_json:
            _print_json(res)
            return 0

        pf = res.get("packet_filter") or res
        print(f"VPS:     {norm_uuid}")
        print(f"Enabled: {pf.get('enabled')}")
        rules = pf.get("rules") or []
        if not rules:
            print("Rules:   (none)")
            return 0

        print("")
        headers = ("ID", "TYPE", "PROTO", "PORT", "ALLOWED_IP", "MEMO")
        rows = [
            (
                str(r.get("id") or ""),
                str(r.get("type") or ""),
                str(r.get("protocol") or "-"),
                str(r.get("port") or "-"),
                str(r.get("allowed_ip") or "-"),
                str(r.get("memo") or "-"),
            )
            for r in rules
        ]
        _print_table(headers, rows)
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get packet filter settings: {exc}\n")
        return 1


def cmd_vps_pf_set(
    client: XServerClient,
    uuid: str,
    enabled: bool,
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        payload = {"enabled": enabled}
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/packet-filter",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/vps/servers/{norm_uuid}/packet-filter")
                _print_json(payload)
            return 0

        action = "enable" if enabled else "disable"
        if not _confirm_or_abort(
            f"Are you sure you want to {action} packet filter on VPS {norm_uuid}?",
            force=force,
        ):
            return 1

        res = client.set_vps_packet_filter(norm_uuid, enabled=enabled)
        if as_json:
            _print_json(res)
            return 0
        print(
            res.get("message")
            or f"Packet filter on VPS {norm_uuid} is now {'enabled' if enabled else 'disabled'}."
        )
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update packet filter state: {exc}\n")
        return 1


def cmd_vps_pf_add_rule(
    client: XServerClient,
    uuid: str,
    rule_type: str,
    protocol: Optional[str] = None,
    port: Optional[str] = None,
    allowed_ip: Optional[str] = None,
    memo: Optional[str] = None,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        v_type = validate_pf_type(rule_type)
        v_proto: Optional[str] = None
        v_port: Optional[str] = None
        v_ip: Optional[str] = None
        v_memo: Optional[str] = None

        if v_type == "custom":
            if not protocol:
                raise ValueError("--protocol is required when --type is 'custom'.")
            v_proto = validate_pf_protocol(protocol)
            if v_proto in ("tcp", "udp"):
                if not port:
                    raise ValueError(
                        f"--port is required when --type is 'custom' and --protocol is {v_proto!r}."
                    )
                v_port = validate_pf_port(port)
            elif port is not None:
                raise ValueError("--port cannot be specified when --protocol is 'icmp'.")
            if allowed_ip is not None:
                v_ip = allowed_ip.strip()
                if not v_ip:
                    raise ValueError("--allowed-ip must not be empty.")
            if memo is not None:
                v_memo = validate_vps_memo(memo)
        else:
            if any(x is not None for x in (protocol, port, allowed_ip, memo)):
                raise ValueError(
                    "--protocol, --port, --allowed-ip, and --memo are only allowed when --type is 'custom'."
                )

        payload: Dict[str, Any] = {"type": v_type}
        if v_proto is not None:
            payload["protocol"] = v_proto
        if v_port is not None:
            payload["port"] = v_port
        if v_ip is not None:
            payload["allowed_ip"] = v_ip
        if v_memo is not None:
            payload["memo"] = v_memo

        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "POST",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/packet-filter/rules",
                        "payload": payload,
                    }
                )
            else:
                print(
                    f"[DRY-RUN] POST /v1/vps/servers/{norm_uuid}/packet-filter/rules"
                )
                _print_json(payload)
            return 0

        res = client.add_vps_packet_filter_rule(
            norm_uuid,
            rule_type=v_type,
            protocol=v_proto,
            port=v_port,
            allowed_ip=v_ip,
            memo=v_memo,
        )
        if as_json:
            _print_json(res)
            return 0

        rule = res.get("rule") or res
        print(
            f"Added packet filter rule id={rule.get('id')} on VPS {norm_uuid}: "
            f"type={rule.get('type')} proto={rule.get('protocol') or '-'} "
            f"port={rule.get('port') or '-'} allowed_ip={rule.get('allowed_ip') or '-'}"
        )
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to add packet filter rule: {exc}\n")
        return 1


def cmd_vps_pf_update_rule(
    client: XServerClient,
    uuid: str,
    rule_id: str,
    protocol: Optional[str] = None,
    port: Optional[str] = None,
    allowed_ip: Optional[str] = None,
    memo: Optional[str] = None,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        v_proto = validate_pf_protocol(protocol) if protocol is not None else None
        v_port = validate_pf_port(port) if port is not None else None
        if v_proto == "icmp" and v_port is not None:
            raise ValueError("--port cannot be specified when --protocol is 'icmp'.")

        v_ip: Optional[str] = None
        if allowed_ip is not None:
            v_ip = allowed_ip.strip()
            if not v_ip:
                raise ValueError("--allowed-ip must not be empty.")
        v_memo = validate_vps_memo(memo) if memo is not None else None

        payload: Dict[str, Any] = {}
        if v_proto is not None:
            payload["protocol"] = v_proto
        if v_port is not None:
            payload["port"] = v_port
        if v_ip is not None:
            payload["allowed_ip"] = v_ip
        if v_memo is not None:
            payload["memo"] = v_memo

        if not payload:
            raise ValueError(
                "Specify at least one field to update (--protocol, --port, --allowed-ip, --memo)."
            )

        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/packet-filter/rules/{rule_id}",
                        "payload": payload,
                    }
                )
            else:
                print(
                    f"[DRY-RUN] PUT /v1/vps/servers/{norm_uuid}/packet-filter/rules/{rule_id}"
                )
                _print_json(payload)
            return 0

        res = client.update_vps_packet_filter_rule(
            norm_uuid,
            rule_id=str(rule_id),
            protocol=v_proto,
            port=v_port,
            allowed_ip=v_ip,
            memo=v_memo,
        )
        if as_json:
            _print_json(res)
            return 0

        print(
            res.get("message")
            or f"Updated packet filter rule {rule_id} on VPS {norm_uuid}."
        )
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update packet filter rule: {exc}\n")
        return 1


def cmd_vps_pf_delete_rule(
    client: XServerClient,
    uuid: str,
    rule_id: str,
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "DELETE",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/packet-filter/rules/{rule_id}",
                    }
                )
            else:
                print(
                    f"[DRY-RUN] DELETE /v1/vps/servers/{norm_uuid}/packet-filter/rules/{rule_id}"
                )
            return 0

        if not _confirm_or_abort(
            f"Delete packet filter rule {rule_id} on VPS {norm_uuid}?", force=force
        ):
            return 1

        res = client.delete_vps_packet_filter_rule(norm_uuid, str(rule_id))
        if as_json:
            _print_json(res)
            return 0

        print(
            res.get("message")
            or f"Deleted packet filter rule {rule_id} on VPS {norm_uuid}."
        )
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to delete packet filter rule: {exc}\n")
        return 1


# -------------------------------------------------------------
# OS Images, OS Reinstall Status, & Operation Protection
# -------------------------------------------------------------
def cmd_vps_os_images(
    client: XServerClient,
    uuid: str,
    available_only: bool = False,
    image_type: Optional[str] = None,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        res = client.list_vps_os_images(norm_uuid)
        images: List[Dict[str, Any]] = res.get("os_images") or []
        if available_only:
            images = [img for img in images if img.get("available_for_this_server")]
        if image_type:
            target = image_type.strip().lower()
            images = [
                img for img in images if str(img.get("type", "")).lower() == target
            ]

        if as_json:
            _print_json({"os_images": images})
            return 0

        if not images:
            print("No OS images found.")
            return 0

        headers = ("IMAGE_ID", "TYPE", "NAME", "VERSION", "MIN_MEM_MB", "AVAILABLE")
        rows = [
            (
                str(img.get("image_id") or ""),
                str(img.get("type") or ""),
                str(img.get("name") or ""),
                str(img.get("version") or "-"),
                str(img.get("minimum_memory_mb", 0)),
                str(img.get("available_for_this_server", False)),
            )
            for img in images
        ]
        _print_table(headers, rows)
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to list OS images: {exc}\n")
        return 1


def cmd_vps_os_status(
    client: XServerClient, uuid: str, as_json: bool = False
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        res = client.get_vps_os_reinstall_status(norm_uuid)
        if as_json:
            _print_json(res)
            return 0

        st = res.get("os_reinstall") or res
        print(f"VPS:          {norm_uuid}")
        print(f"Status:       {st.get('status', '-')}")
        print(f"Image ID:     {st.get('image_id') or '-'}")
        print(f"OS:           {st.get('os') or '-'}")
        print(f"Installed At: {st.get('installed_at') or '-'}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get OS reinstall status: {exc}\n")
        return 1


def cmd_vps_protection_get(
    client: XServerClient, uuid: str, as_json: bool = False
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        res = client.get_vps_protection(norm_uuid)
        if as_json:
            _print_json(res)
            return 0

        prot = res.get("protection") or res
        print(f"VPS:                   {norm_uuid}")
        print(f"OS Reinstall Protected: {prot.get('os_reinstall')}")
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to get operation protection status: {exc}\n")
        return 1


def cmd_vps_protection_set(
    client: XServerClient,
    uuid: str,
    os_reinstall: bool,
    force: bool = False,
    dry_run: bool = False,
    as_json: bool = False,
) -> int:
    try:
        norm_uuid = validate_vps_uuid(uuid)
        payload = {"os_reinstall": os_reinstall}
        if dry_run:
            if as_json:
                _print_json(
                    {
                        "dry_run": True,
                        "method": "PUT",
                        "endpoint": f"/v1/vps/servers/{norm_uuid}/protection",
                        "payload": payload,
                    }
                )
            else:
                print(f"[DRY-RUN] PUT /v1/vps/servers/{norm_uuid}/protection")
                _print_json(payload)
            return 0

        action = "enable" if os_reinstall else "disable"
        if not _confirm_or_abort(
            f"Are you sure you want to {action} OS reinstall protection on VPS {norm_uuid}?",
            force=force,
        ):
            return 1

        res = client.set_vps_protection(norm_uuid, os_reinstall=os_reinstall)
        if as_json:
            _print_json(res)
            return 0

        print(
            res.get("message")
            or f"OS reinstall protection on VPS {norm_uuid} is now {'enabled' if os_reinstall else 'disabled'}."
        )
        return 0
    except Exception as exc:
        sys.stderr.write(f"Failed to update operation protection: {exc}\n")
        return 1
