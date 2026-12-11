"""
XServer Domain API Client for cli-for-xserver.
Zero-dependency, uses standard library urllib.request.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

XSERVER_API_BASE = "https://api.xserver.ne.jp"
DEFAULT_CONFIG_PATH = os.path.expanduser("~/.config/xserver/config.json")
VALID_DNS_TYPES = ("A", "AAAA", "CNAME", "MX", "TXT", "NS", "SRV")
VALID_PF_TYPES = ("ssh", "web", "web_http", "mysql", "postgresql", "mail", "rdp", "custom")
VALID_PF_PROTOCOLS = ("tcp", "udp", "icmp")


def get_config_path() -> str:
    """Return the active config file path, respecting XSERVER_CONFIG_PATH."""
    override = os.environ.get("XSERVER_CONFIG_PATH")
    if override:
        return os.path.expanduser(override.strip())
    return DEFAULT_CONFIG_PATH


def normalize_domain(domain: str) -> str:
    """Normalize a domain name to lowercase Punycode without trailing dot."""
    if not isinstance(domain, str):
        raise ValueError("Domain name must be a string.")
    cleaned = domain.strip().rstrip(".")
    if not cleaned:
        raise ValueError("Domain name must not be empty.")
    if "/" in cleaned or any(ch.isspace() for ch in cleaned):
        raise ValueError(f"Invalid domain name: {domain!r}")
    try:
        punycode = cleaned.lower().encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError(f"Invalid IDN domain name {domain!r}: {exc}") from exc
    if not punycode:
        raise ValueError("Domain name must not be empty.")
    return punycode


def validate_vps_uuid(uuid_str: str) -> str:
    """Validate and normalize a VPS UUID identifier."""
    if not isinstance(uuid_str, str):
        raise ValueError("VPS UUID must be a string.")
    cleaned = uuid_str.strip()
    if not cleaned:
        raise ValueError("VPS UUID must not be empty.")
    if "/" in cleaned or any(ch.isspace() for ch in cleaned):
        raise ValueError(f"Invalid VPS UUID: {uuid_str!r}")
    return cleaned


def load_token(explicit_token: Optional[str] = None) -> str:
    """Load API token from flag, environment variable, or config file."""
    if explicit_token and explicit_token.strip():
        return explicit_token.strip()

    env_token = os.environ.get("XSERVER_API_KEY") or os.environ.get("XSERVER_TOKEN")
    if env_token and env_token.strip():
        return env_token.strip()

    config_path = get_config_path()
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                token = data.get("token") or data.get("xserver_api_key")
                if token and str(token).strip():
                    return str(token).strip()
        except Exception as exc:
            sys.stderr.write(f"Warning: Failed to read {config_path}: {exc}\n")

    raise ValueError(
        "No XServer API token found. Provide --token, set XSERVER_API_KEY env var, "
        "or run 'xserver auth set-token <token>' to save to ~/.config/xserver/config.json."
    )


def save_token(token: str) -> str:
    """Save API token to config file with 0600 permissions and return path."""
    cleaned = token.strip()
    if not cleaned:
        raise ValueError("Token must not be empty.")
    config_path = get_config_path()
    parent_dir = os.path.dirname(config_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump({"token": cleaned}, f, indent=2)
    os.chmod(config_path, 0o600)
    return config_path


class XServerAPIError(Exception):
    """Exception raised when XServer API returns an error response."""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        errors: Optional[List[str]] = None,
        raw_response: Optional[Dict[str, Any]] = None,
    ):
        self.status = status
        self.code = code
        self.message = message
        self.errors = errors or []
        self.raw_response = raw_response if raw_response is not None else {}
        detail = f"[{status} {code}] {message}"
        if self.errors:
            detail = f"{detail} ({'; '.join(self.errors)})"
        super().__init__(detail)


def _parse_error_payload(err_body_raw: str, fallback_msg: str) -> tuple:
    """Extract (code, message, errors, raw_dict) from XServer error JSON."""
    err_json: Dict[str, Any] = {}
    try:
        parsed = json.loads(err_body_raw)
        if isinstance(parsed, dict):
            err_json = parsed
    except Exception:
        pass

    nested = err_json.get("error")
    if isinstance(nested, dict):
        code = str(nested.get("code") or "unknown_error")
        message = str(nested.get("message") or err_body_raw or fallback_msg)
        raw_errors = nested.get("errors")
        errors = [str(item) for item in raw_errors] if isinstance(raw_errors, list) else []
        return code, message, errors, err_json

    code = str(err_json.get("code") or "unknown_error")
    message = str(err_json.get("message") or err_body_raw or fallback_msg)
    raw_errors = err_json.get("errors")
    errors = [str(item) for item in raw_errors] if isinstance(raw_errors, list) else []
    return code, message, errors, err_json


def _parse_retry_after(value: Optional[str]) -> float:
    """Parse Retry-After header seconds with fallback 1.0 and cap 60.0."""
    if not value:
        return 1.0
    try:
        secs = float(value.strip())
    except ValueError:
        return 1.0
    if secs < 0:
        return 1.0
    return min(secs, 60.0)


class XServerClient:
    """HTTP client for XServer Domain API (/v1/domain)."""

    def __init__(
        self,
        token: Optional[str] = None,
        debug: bool = False,
        base_url: Optional[str] = None,
    ):
        self.token = load_token(token)
        self.debug = debug
        env_base = os.environ.get("XSERVER_API_BASE")
        self.base_url = (base_url or env_base or XSERVER_API_BASE).rstrip("/")

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "cli-for-xserver/1.0",
        }

    def request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        json_data: Optional[Dict[str, Any]] = None,
        retries: int = 3,
    ) -> Dict[str, Any]:
        """Execute XServer API HTTP request with retry on 429 rate limits."""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        if params:
            filtered = {k: v for k, v in params.items() if v is not None}
            if filtered:
                url = f"{url}?{urllib.parse.urlencode(filtered)}"

        data = json.dumps(json_data).encode("utf-8") if json_data is not None else None

        if self.debug:
            sys.stderr.write(f"[DEBUG] {method} {url}\n")
            if json_data is not None:
                sys.stderr.write(
                    f"[DEBUG] Body: {json.dumps(json_data, indent=2, ensure_ascii=False)}\n"
                )

        attempts = max(1, retries)
        for attempt in range(attempts):
            req = urllib.request.Request(
                url, data=data, headers=self._headers(), method=method
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    resp_body = resp.read().decode("utf-8")
                    if resp_body:
                        return json.loads(resp_body)
                    return {}
            except urllib.error.HTTPError as exc:
                err_body_raw = exc.read().decode("utf-8", errors="replace")
                if exc.code == 429 and attempt < attempts - 1:
                    retry_after = _parse_retry_after(exc.headers.get("Retry-After"))
                    if self.debug:
                        sys.stderr.write(
                            f"[DEBUG] 429 Rate limit, waiting {retry_after}s...\n"
                        )
                    time.sleep(retry_after)
                    continue

                code, message, errors, err_json = _parse_error_payload(
                    err_body_raw, str(exc)
                )
                raise XServerAPIError(
                    exc.code, code, message, errors=errors, raw_response=err_json
                ) from None
            except urllib.error.URLError as exc:
                raise XServerAPIError(
                    0, "network_error", f"Network error: {exc.reason}", raw_response={}
                ) from None

        raise XServerAPIError(
            500, "retry_exhausted", "Exhausted retries on request", raw_response={}
        )

    # -------------------------------------------------------------
    # Auth & Audit Logs
    # -------------------------------------------------------------
    def get_me(self) -> Dict[str, Any]:
        """GET /v1/me - Retrieve authenticated API key metadata."""
        return self.request("GET", "v1/me")

    def get_logs(
        self,
        from_dt: Optional[str] = None,
        to_dt: Optional[str] = None,
        status_class: Optional[str] = None,
        status_code: Optional[int] = None,
        method: Optional[str] = None,
        limit: Optional[int] = None,
        cursor: Optional[str] = None,
    ) -> Dict[str, Any]:
        """GET /v1/logs - Retrieve API execution logs."""
        params = {
            "from": from_dt,
            "to": to_dt,
            "status_class": status_class,
            "status_code": status_code,
            "method": method.upper() if method else None,
            "limit": limit,
            "cursor": cursor,
        }
        return self.request("GET", "v1/logs", params=params)

    # -------------------------------------------------------------
    # Domains (non-billing)
    # -------------------------------------------------------------
    def list_domains(self) -> Dict[str, Any]:
        """GET /v1/domain - List owned domains."""
        return self.request("GET", "v1/domain")

    def get_domain(self, domain_name: str) -> Dict[str, Any]:
        """GET /v1/domain/{domain_name} - Retrieve domain details."""
        norm = normalize_domain(domain_name)
        return self.request("GET", f"v1/domain/{norm}")

    def check_domain(self, domain_name: str) -> Dict[str, Any]:
        """GET /v1/domain/check - Check domain availability and pricing."""
        norm = normalize_domain(domain_name)
        return self.request("GET", "v1/domain/check", params={"domain_name": norm})

    def get_pricing(self, tld: Optional[str] = None) -> Dict[str, Any]:
        """GET /v1/domain/pricing - Retrieve TLD pricing list."""
        cleaned_tld = tld.strip().lstrip(".").lower() if tld else None
        params = {"tld": cleaned_tld} if cleaned_tld else None
        return self.request("GET", "v1/domain/pricing", params=params)

    # -------------------------------------------------------------
    # Nameservers
    # -------------------------------------------------------------
    def get_nameservers(self, domain_name: str) -> Dict[str, Any]:
        """GET /v1/domain/{domain_name}/nameservers - Retrieve nameservers."""
        norm = normalize_domain(domain_name)
        return self.request("GET", f"v1/domain/{norm}/nameservers")

    def set_nameservers(
        self, domain_name: str, nameservers: List[str]
    ) -> Dict[str, Any]:
        """PUT /v1/domain/{domain_name}/nameservers - Update nameservers."""
        norm = normalize_domain(domain_name)
        return self.request(
            "PUT",
            f"v1/domain/{norm}/nameservers",
            json_data={"nameservers": nameservers},
        )

    # -------------------------------------------------------------
    # DNS Records
    # -------------------------------------------------------------
    def list_dns_records(self, domain_name: str) -> Dict[str, Any]:
        """GET /v1/domain/{domain_name}/dns - List DNS records."""
        norm = normalize_domain(domain_name)
        return self.request("GET", f"v1/domain/{norm}/dns")

    def add_dns_record(
        self,
        domain_name: str,
        record_type: str,
        host: str,
        content: str,
        ttl: int = 3600,
        priority: int = 0,
    ) -> Dict[str, Any]:
        """POST /v1/domain/{domain_name}/dns - Add a DNS record."""
        norm = normalize_domain(domain_name)
        payload = {
            "type": record_type,
            "host": host,
            "content": content,
            "ttl": ttl,
            "priority": priority,
        }
        return self.request("POST", f"v1/domain/{norm}/dns", json_data=payload)

    def update_dns_record(
        self,
        domain_name: str,
        dns_id: str,
        record_type: Optional[str] = None,
        host: Optional[str] = None,
        content: Optional[str] = None,
        ttl: Optional[int] = None,
        priority: Optional[int] = None,
    ) -> Dict[str, Any]:
        """PUT /v1/domain/{domain_name}/dns/{dns_id} - Update a DNS record."""
        norm = normalize_domain(domain_name)
        payload: Dict[str, Any] = {}
        if record_type is not None:
            payload["type"] = record_type
        if host is not None:
            payload["host"] = host
        if content is not None:
            payload["content"] = content
        if ttl is not None:
            payload["ttl"] = ttl
        if priority is not None:
            payload["priority"] = priority
        return self.request(
            "PUT", f"v1/domain/{norm}/dns/{dns_id}", json_data=payload
        )

    def delete_dns_record(self, domain_name: str, dns_id: str) -> Dict[str, Any]:
        """DELETE /v1/domain/{domain_name}/dns/{dns_id} - Delete a DNS record."""
        norm = normalize_domain(domain_name)
        return self.request("DELETE", f"v1/domain/{norm}/dns/{dns_id}")

    # -------------------------------------------------------------
    # Whois
    # -------------------------------------------------------------
    def get_whois(self, domain_name: str) -> Dict[str, Any]:
        """GET /v1/domain/{domain_name}/whois - Retrieve Whois information."""
        norm = normalize_domain(domain_name)
        return self.request("GET", f"v1/domain/{norm}/whois")

    def set_whois(
        self,
        domain_name: str,
        whois_privacy: Optional[bool] = None,
        fields: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """PUT /v1/domain/{domain_name}/whois - Update Whois information."""
        norm = normalize_domain(domain_name)
        payload: Dict[str, Any] = {}
        if whois_privacy is not None:
            payload["whois_privacy"] = whois_privacy
        if fields is not None:
            payload["fields"] = fields
        return self.request("PUT", f"v1/domain/{norm}/whois", json_data=payload)

    # -------------------------------------------------------------
    # Registrar Lock
    # -------------------------------------------------------------
    def get_registrar_lock(self, domain_name: str) -> Dict[str, Any]:
        """GET /v1/domain/{domain_name}/registrar-lock - Get registrar lock status."""
        norm = normalize_domain(domain_name)
        return self.request("GET", f"v1/domain/{norm}/registrar-lock")

    def set_registrar_lock(self, domain_name: str, locked: bool) -> Dict[str, Any]:
        """PUT /v1/domain/{domain_name}/registrar-lock - Update registrar lock status."""
        norm = normalize_domain(domain_name)
        return self.request(
            "PUT",
            f"v1/domain/{norm}/registrar-lock",
            json_data={"locked": locked},
        )

    # -------------------------------------------------------------
    # VPS (/v1/vps)
    # -------------------------------------------------------------
    def list_vps_plans(self) -> Dict[str, Any]:
        """GET /v1/vps/plans - Retrieve available VPS plans and pricing."""
        return self.request("GET", "v1/vps/plans")

    def list_vps_servers(self) -> Dict[str, Any]:
        """GET /v1/vps/servers - List owned VPS servers."""
        return self.request("GET", "v1/vps/servers")

    def get_vps_signup_status(self, service_id: str) -> Dict[str, Any]:
        """GET /v1/vps/signup-status/{id} - Check VPS signup status."""
        cleaned_id = validate_vps_uuid(service_id)
        return self.request("GET", f"v1/vps/signup-status/{cleaned_id}")

    def get_vps_server(self, uuid: str) -> Dict[str, Any]:
        """GET /v1/vps/servers/{uuid} - Retrieve VPS server details."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request("GET", f"v1/vps/servers/{norm_uuid}")

    def set_vps_memo(self, uuid: str, memo: str) -> Dict[str, Any]:
        """PUT /v1/vps/servers/{uuid}/memo - Update VPS memo."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request(
            "PUT",
            f"v1/vps/servers/{norm_uuid}/memo",
            json_data={"memo": memo},
        )

    def set_vps_name(self, uuid: str, name: str) -> Dict[str, Any]:
        """PUT /v1/vps/servers/{uuid}/name - Update VPS name."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request(
            "PUT",
            f"v1/vps/servers/{norm_uuid}/name",
            json_data={"name": name},
        )

    def set_vps_reverse_dns(self, uuid: str, hostname: str) -> Dict[str, Any]:
        """PUT /v1/vps/servers/{uuid}/reverse-dns - Update reverse DNS hostname."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request(
            "PUT",
            f"v1/vps/servers/{norm_uuid}/reverse-dns",
            json_data={"hostname": hostname},
        )

    def get_vps_power(self, uuid: str) -> Dict[str, Any]:
        """GET /v1/vps/servers/{uuid}/power - Retrieve VPS power status."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request("GET", f"v1/vps/servers/{norm_uuid}/power")

    def start_vps(self, uuid: str) -> Dict[str, Any]:
        """POST /v1/vps/servers/{uuid}/power/start - Start VPS."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request("POST", f"v1/vps/servers/{norm_uuid}/power/start")

    def reboot_vps(self, uuid: str, hard: bool = False) -> Dict[str, Any]:
        """POST /v1/vps/servers/{uuid}/power/reboot - Reboot VPS."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request(
            "POST",
            f"v1/vps/servers/{norm_uuid}/power/reboot",
            json_data={"force": hard},
        )

    def stop_vps(self, uuid: str) -> Dict[str, Any]:
        """POST /v1/vps/servers/{uuid}/power/stop - Stop VPS."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request("POST", f"v1/vps/servers/{norm_uuid}/power/stop")

    def get_vps_packet_filter(self, uuid: str) -> Dict[str, Any]:
        """GET /v1/vps/servers/{uuid}/packet-filter - Get packet filter settings."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request("GET", f"v1/vps/servers/{norm_uuid}/packet-filter")

    def set_vps_packet_filter(self, uuid: str, enabled: bool) -> Dict[str, Any]:
        """PUT /v1/vps/servers/{uuid}/packet-filter - Enable/disable packet filter."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request(
            "PUT",
            f"v1/vps/servers/{norm_uuid}/packet-filter",
            json_data={"enabled": enabled},
        )

    def add_vps_packet_filter_rule(
        self,
        uuid: str,
        rule_type: str,
        protocol: Optional[str] = None,
        port: Optional[str] = None,
        allowed_ip: Optional[str] = None,
        memo: Optional[str] = None,
    ) -> Dict[str, Any]:
        """POST /v1/vps/servers/{uuid}/packet-filter/rules - Add packet filter rule."""
        norm_uuid = validate_vps_uuid(uuid)
        payload: Dict[str, Any] = {"type": rule_type}
        if protocol is not None:
            payload["protocol"] = protocol
        if port is not None:
            payload["port"] = port
        if allowed_ip is not None:
            payload["allowed_ip"] = allowed_ip
        if memo is not None:
            payload["memo"] = memo
        return self.request(
            "POST",
            f"v1/vps/servers/{norm_uuid}/packet-filter/rules",
            json_data=payload,
        )

    def update_vps_packet_filter_rule(
        self,
        uuid: str,
        rule_id: str,
        protocol: Optional[str] = None,
        port: Optional[str] = None,
        allowed_ip: Optional[str] = None,
        memo: Optional[str] = None,
    ) -> Dict[str, Any]:
        """PUT /v1/vps/servers/{uuid}/packet-filter/rules/{rule_id} - Update rule."""
        norm_uuid = validate_vps_uuid(uuid)
        payload: Dict[str, Any] = {}
        if protocol is not None:
            payload["protocol"] = protocol
        if port is not None:
            payload["port"] = port
        if allowed_ip is not None:
            payload["allowed_ip"] = allowed_ip
        if memo is not None:
            payload["memo"] = memo
        return self.request(
            "PUT",
            f"v1/vps/servers/{norm_uuid}/packet-filter/rules/{rule_id}",
            json_data=payload,
        )

    def delete_vps_packet_filter_rule(
        self, uuid: str, rule_id: str
    ) -> Dict[str, Any]:
        """DELETE /v1/vps/servers/{uuid}/packet-filter/rules/{rule_id} - Delete rule."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request(
            "DELETE",
            f"v1/vps/servers/{norm_uuid}/packet-filter/rules/{rule_id}",
        )

    def list_vps_os_images(self, uuid: str) -> Dict[str, Any]:
        """GET /v1/vps/servers/{uuid}/os-images - List available OS images."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request("GET", f"v1/vps/servers/{norm_uuid}/os-images")

    def get_vps_os_reinstall_status(self, uuid: str) -> Dict[str, Any]:
        """GET /v1/vps/servers/{uuid}/os-reinstall - Get OS reinstall status."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request("GET", f"v1/vps/servers/{norm_uuid}/os-reinstall")

    def get_vps_protection(self, uuid: str) -> Dict[str, Any]:
        """GET /v1/vps/servers/{uuid}/protection - Get operation protection."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request("GET", f"v1/vps/servers/{norm_uuid}/protection")

    def set_vps_protection(
        self, uuid: str, os_reinstall: bool
    ) -> Dict[str, Any]:
        """PUT /v1/vps/servers/{uuid}/protection - Update operation protection."""
        norm_uuid = validate_vps_uuid(uuid)
        return self.request(
            "PUT",
            f"v1/vps/servers/{norm_uuid}/protection",
            json_data={"os_reinstall": os_reinstall},
        )
