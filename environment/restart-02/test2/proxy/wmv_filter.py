"""mitmproxy addon: the egress filter of one restart-02 test2 trial.

Rules (rules.json, mounted read-only into the proxy container only):
- API hosts: only the CLI's user agents and conversation endpoints are passed on; the placeholder credential
  that the trial's CLI holds is replaced by the real subscription token, which never enters the trial
  container. Request bodies are not recorded; they must be JSON without repeated keys in a known encoding, and
  are checked for server-side retrieval (web search or fetch tools, MCP connectors, URL sources), which would
  bypass this filter; such a request is refused.
- deny-list (test targets' upstreams and packages, papers, search): refused.
- allow-list (package and tool distribution hosts): retrieval only (GET, HEAD, and the POST that a git clone
  over HTTPS needs).
- everything else: refused with a body that says access is restricted for security reasons.
Every request is logged as one JSON line: time, client, method, host, path, verdict, rule, status, sizes.
"""

import json
import os
import posixpath
import re
import threading
import time
from urllib.parse import unquote

from mitmproxy import ctx, http


RULES_PATH = os.environ.get("WMV_PROXY_RULES", "/etc/wmv-proxy/rules.json")
LOG_PATH = os.environ.get("WMV_PROXY_LOG", "/log/requests.jsonl")
TOKEN_PATH = os.environ.get("WMV_PROXY_TOKEN", "/run/wmv-proxy/token")
PLACEHOLDER_PATH = os.environ.get("WMV_PROXY_PLACEHOLDER", "/run/wmv-proxy/placeholder")
PATH_LIMIT = 4096
SERVER_FETCH_TYPES = ("web_search", "web_fetch")


def normal_host(host):
    return (host or "").strip().rstrip(".").lower()


def path_forms(path):
    """The request path as sent, percent-decoded, and with dot segments and doubled slashes removed.

    A server may answer any of these spellings with the same content, so the deny-list is matched against all
    of them. None if the path is still changing after repeated decoding."""
    forms, current = [path], path
    for _ in range(5):
        decoded = unquote(current)
        if decoded == current:
            break
        forms.append(decoded)
        current = decoded
    else:
        return None
    for form in list(forms):
        head, mark, query = form.partition("?")
        body = head.lstrip("/")
        normal = posixpath.normpath("/" + body) + ("/" if body.endswith("/") else "") + mark + query
        if normal not in forms:
            forms.append(normal)
    return forms


def server_side_retrieval(value, depth=0):
    """A reason if an API request body asks the provider to retrieve something from the network for it."""
    if depth > 200:
        return "body_too_deep"
    if isinstance(value, dict):
        kind = value.get("type")
        if isinstance(kind, str) and kind.startswith(SERVER_FETCH_TYPES):
            return f"server_tool:{kind[:60]}"
        servers = value.get("mcp_servers")
        if isinstance(servers, list) and servers:
            return "mcp_servers"
        source = value.get("source")
        if isinstance(source, dict) and source.get("type") == "url":
            return "url_source"
        for item in value.values():
            reason = server_side_retrieval(item, depth + 1)
            if reason:
                return reason
    elif isinstance(value, list):
        for item in value:
            reason = server_side_retrieval(item, depth + 1)
            if reason:
                return reason
    return None


API_ENCODINGS = ("", "identity", "gzip", "deflate", "br", "zstd")


class DuplicateKey(ValueError):
    pass


def unique_keys(pairs):
    """object_pairs_hook: a JSON object with a repeated key could be read differently by another parser."""
    value = {}
    for key, item in pairs:
        if key in value:
            raise DuplicateKey(key)
        value[key] = item
    return value


GITHUB_WEB_HOSTS = {"github.com", "codeload.github.com", "raw.githubusercontent.com"}
GITHUB_API_HOSTS = {"api.github.com"}
# After an owner or owner/repo name: a path separator, the end, a query, or a dot (.git, .wiki.git, .atom, ...).
END = r"(?:/|$|\.|\?)"


def github_patterns(entry):
    """The path patterns of a GitHub owner or repository entry, for the web hosts and for the API host."""
    patterns = []
    owners = [re.escape(name) for name in entry.get("github_owners") or []]
    if owners:
        names = "|".join(owners)
        exceptions = [re.escape(name.split("/", 1)[1]) for name in entry.get("github_owner_exceptions") or []]
        web_skip = f"(?!/(?:{'|'.join(exceptions)})(?:\\.git)?(?:/|$|\\?))" if exceptions else ""
        api_skip = f"(?!/(?:{'|'.join(exceptions)})(?:/|$|\\?))" if exceptions else ""
        patterns.append((GITHUB_WEB_HOSTS, f"^/(?:orgs/)?(?:{names}){web_skip}{END}"))
        patterns.append((GITHUB_API_HOSTS, f"^/(?:users|orgs)/(?:{names}){END}"))
        patterns.append((GITHUB_API_HOSTS, f"^/repos/(?:{names}){api_skip}{END}"))
    repositories = [re.escape(name) for name in entry.get("github_repositories") or []]
    if repositories:
        names = "|".join(repositories)
        patterns.append((GITHUB_WEB_HOSTS, f"^/(?:{names}){END}"))
        patterns.append((GITHUB_API_HOSTS, f"^/repos/(?:{names}){END}"))
    # A repository name under any owner (forks of forks keep the upstream's name).
    any_owner = [re.escape(name) for name in entry.get("github_repository_names") or []]
    if any_owner:
        names = "|".join(any_owner)
        patterns.append((GITHUB_WEB_HOSTS, f"^/[^/?]+/(?:{names}){END}"))
        patterns.append((GITHUB_API_HOSTS, f"^/repos/[^/?]+/(?:{names}){END}"))
    return patterns


class Rules:
    def __init__(self, value):
        self.value = value
        self.api_hosts = {normal_host(host) for host in value["api_hosts"]}
        self.allowed_ports = set(value["allowed_ports"])
        self.retrieval = set(value["retrieval_methods"])
        self.max_body = int(value["max_request_body_bytes"])
        self.refusal = value["refusal_body"].encode()
        prefix = value.get("api_user_agent_prefix")
        self.ua_prefix = tuple(prefix) if isinstance(prefix, list) else prefix
        self.api_paths = [re.compile(pattern) for pattern in value.get("api_paths") or []]
        git = value["git_upload_pack"]
        self.git_hosts = {normal_host(host) for host in git["hosts"]}
        self.git_path = re.compile(git["path_regex"])
        self.git_type = git["content_type"]
        self.allow_exact, self.allow_suffix = {}, []
        for entry in value["allow"]:
            host = normal_host(entry["host"])
            if entry["match"] == "exact":
                self.allow_exact[host] = entry
            elif entry["match"] == "suffix":
                self.allow_suffix.append((host, entry))
            else:
                raise ValueError(f"unknown match {entry['match']!r}")
        self.deny = []
        for entry in value["deny"]:
            if {"github_owners", "github_repositories", "github_repository_names"} & set(entry):
                for hosts, pattern in github_patterns(entry):
                    self.deny.append((hosts, re.compile(pattern, re.IGNORECASE), entry))
                continue
            pattern = re.compile(entry["path_regex"], re.IGNORECASE) if entry.get("path_regex") else None
            self.deny.append(({normal_host(host) for host in entry["hosts"]}, pattern, entry))

    def allowed(self, host):
        if host in self.allow_exact:
            return self.allow_exact[host]
        for suffix, entry in self.allow_suffix:
            if host == suffix or host.endswith("." + suffix):
                return entry
        return None

    def denied(self, host, paths):
        """The deny entry for a host and a path; the path is one string or the spellings from path_forms."""
        if isinstance(paths, str):
            paths = path_forms(paths) or [paths]
        for hosts, pattern, entry in self.deny:
            if host in hosts and (pattern is None or any(pattern.search(path) for path in paths)):
                return entry
        return None


class Filter:
    def __init__(self):
        self.lock = threading.Lock()
        self.rules = None
        self.token = None
        self.placeholder = None
        self.log = None

    def load(self, loader):
        with open(RULES_PATH, "rb") as source:
            self.rules = Rules(json.load(source))
        if os.path.exists(TOKEN_PATH) and os.path.exists(PLACEHOLDER_PATH):
            with open(TOKEN_PATH, encoding="ascii") as source:
                self.token = source.read().strip()
            with open(PLACEHOLDER_PATH, encoding="ascii") as source:
                self.placeholder = source.read().strip()
            if not self.token or not self.placeholder or self.token == self.placeholder:
                raise ValueError("token and placeholder must both be present and differ")
        self.log = open(LOG_PATH, "a", encoding="utf-8")
        self.write({"event": "proxy_started", "credential_injection": self.token is not None,
                    "rules_schema_version": self.rules.value.get("schema_version")})

    def done(self):
        if self.log:
            self.write({"event": "proxy_stopped"})
            self.log.close()

    # --- logging -------------------------------------------------------------------------------

    def write(self, entry):
        entry = {"t": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + f".{int(time.time() * 1000) % 1000:03d}Z"} | entry
        line = json.dumps(entry, ensure_ascii=False, sort_keys=False)
        if self.token and self.token in line:  # never write the real credential
            line = line.replace(self.token, "<credential>")
        with self.lock:
            self.log.write(line + "\n")
            self.log.flush()

    def entry(self, flow, **extra):
        request = flow.request
        client = flow.client_conn.peername[0] if flow.client_conn and flow.client_conn.peername else None
        value = {"event": "request", "id": flow.id, "client": client, "method": request.method,
                 "scheme": request.scheme, "host": normal_host(request.pretty_host), "port": request.port,
                 "path": request.path[:PATH_LIMIT], "http_version": request.http_version,
                 "user_agent": (request.headers.get("user-agent") or "")[:200],
                 "request_bytes": len(request.raw_content or b"")}
        if flow.metadata.get("wmv_path"):
            value["path_normalized"] = flow.metadata["wmv_path"]
        value.update(flow.metadata.get("wmv", {}))
        value.update(extra)
        return value

    # --- decisions -----------------------------------------------------------------------------

    def refuse(self, flow, rule, category="not_allowed"):
        flow.metadata["wmv"] = {"verdict": "deny", "rule": rule, "category": category}
        flow.response = http.Response.make(403, self.rules.refusal, {"Content-Type": "text/plain; charset=utf-8",
                                                                     "Connection": "close"})

    def http_connect(self, flow):
        host, port = normal_host(flow.request.host), flow.request.port
        if port not in self.rules.allowed_ports:
            self.refuse(flow, "port_not_allowed", "port")
            self.write(self.entry(flow, status=403, phase="connect"))

    def requestheaders(self, flow):
        flow.request.stream = False  # bodies are inspected; requests are small except API requests

    def request(self, flow):
        try:
            self.decide(flow)
        except Exception as error:  # a failure inside the filter refuses the request
            self.refuse(flow, f"filter_error:{type(error).__name__}", "error")
            ctx.log.warn(f"wmv filter error: {error!r}")
        if flow.response is not None and flow.metadata.get("wmv", {}).get("verdict") == "deny":
            self.write(self.entry(flow, status=flow.response.status_code))
            flow.metadata["wmv_logged"] = True

    def decide(self, flow):
        request = flow.request
        if request.method == "CONNECT":
            return
        host = normal_host(request.pretty_host)
        connect_host = normal_host(request.host)
        header_host = normal_host((request.host_header or "").split(":")[0]) if request.host_header else None
        if header_host and header_host != connect_host:
            # The TLS destination and the requested host must agree (no domain fronting).
            self.refuse(flow, "host_mismatch", "host_mismatch")
            return
        if request.port not in self.rules.allowed_ports:
            self.refuse(flow, "port_not_allowed", "port")
            return
        if host in self.rules.api_hosts:
            self.api(flow, host)
            return
        if self.token and self.token in self.flatten(request):
            self.refuse(flow, "credential_in_request", "credential")
            return
        paths = path_forms(request.path)
        if paths is None:
            self.refuse(flow, "path_encoding", "path_encoding")
            return
        if len(paths) > 1:  # for the review of the log, which reads the decoded spelling as well
            flow.metadata.setdefault("wmv_path", paths[-1][:PATH_LIMIT])
        denied = self.rules.denied(host, paths)
        if denied is not None:
            self.refuse(flow, f"deny:{denied['id']}", denied["category"])
            return
        allowed = self.rules.allowed(host)
        if allowed is None:
            self.refuse(flow, "not_allowed", "not_allowed")
            return
        body = request.raw_content or b""
        if request.method in self.rules.retrieval:
            if body:
                self.refuse(flow, "body_on_retrieval", "method")
                return
        elif not (request.method == "POST" and host in self.rules.git_hosts
                  and self.rules.git_path.search(request.path.split("?", 1)[0])
                  and (request.headers.get("content-type") or "").split(";")[0].strip() == self.rules.git_type
                  and len(body) <= self.rules.max_body):
            self.refuse(flow, "method_not_retrieval", "method")
            return
        flow.metadata["wmv"] = {"verdict": "allow", "rule": f"allow:{allowed['group']}", "category": "allowed"}

    def flatten(self, request):
        parts = [request.path] + [f"{key}:{value}" for key, value in request.headers.items(multi=True)]
        text = "\n".join(parts)
        try:
            text += "\n" + (request.get_content(strict=False) or b"").decode("utf-8", "replace")
        except ValueError:
            text += "\n" + (request.raw_content or b"").decode("utf-8", "replace")
        return text

    def api(self, flow, host):
        request = flow.request
        flow.metadata["wmv"] = {"verdict": "api", "rule": "api", "category": "api"}
        agent = request.headers.get("user-agent") or ""
        if self.rules.ua_prefix and not agent.startswith(self.rules.ua_prefix):
            self.refuse(flow, "api_client_not_cli", "api_client")
            return
        if self.rules.api_paths:
            # Only the endpoints the CLI uses for a conversation: no remote sessions, triggers, environments or
            # other provider-side execution, which would not pass this filter.
            paths = path_forms(request.path)
            if paths is None or len(paths) > 1 or not any(pattern.fullmatch(request.path)
                                                          for pattern in self.rules.api_paths):
                self.refuse(flow, "api_path_not_allowed", "api_path")
                return
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            # Fail closed: a body that this filter cannot read exactly as the provider would is refused.
            encoding = (request.headers.get("content-encoding") or "").strip().lower()
            if encoding not in API_ENCODINGS:
                self.refuse(flow, "api_body_encoding", "api_retrieval")
                return
            try:
                data = request.get_content(strict=True) or b""
            except ValueError:
                self.refuse(flow, "api_body_undecodable", "api_retrieval")
                return
            if data:
                try:
                    value = json.loads(data, object_pairs_hook=unique_keys)
                except DuplicateKey:
                    self.refuse(flow, "api_body_duplicate_key", "api_retrieval")
                    return
                except ValueError:
                    self.refuse(flow, "api_body_not_json", "api_retrieval")
                    return
                reason = server_side_retrieval(value)
                if reason:
                    self.refuse(flow, f"api_server_side_retrieval:{reason}", "api_retrieval")
                    return
        if self.token is not None:
            authorization = request.headers.get("authorization")
            if authorization == f"Bearer {self.placeholder}":
                request.headers["authorization"] = f"Bearer {self.token}"
                flow.metadata["wmv"]["credential"] = "injected"
            elif authorization:
                flow.metadata["wmv"]["credential"] = "other"

    def responseheaders(self, flow):
        # Pass responses through as they arrive: model streams and large downloads.
        flow.response.stream = True

    def response(self, flow):
        if flow.metadata.get("wmv_logged"):
            return
        response = flow.response
        length = response.headers.get("content-length")
        self.write(self.entry(flow, status=response.status_code,
                              response_bytes=int(length) if length and length.isdigit() else None,
                              content_type=(response.headers.get("content-type") or "")[:100]))
        flow.metadata["wmv_logged"] = True

    def error(self, flow):
        if flow.metadata.get("wmv_logged") or flow.request is None:
            return
        self.write(self.entry(flow, status=None, error=str(flow.error)[:300] if flow.error else "unknown"))
        flow.metadata["wmv_logged"] = True

    def websocket_start(self, flow):
        if normal_host(flow.request.pretty_host) not in self.rules.api_hosts:
            flow.kill()
            self.write(self.entry(flow, status=None, verdict="deny", rule="websocket_not_allowed",
                                  category="method"))

    def tls_failed_client(self, data):
        """A client that refused the proxy's certificate (a tool with its own trust store) leaves no request
        line; this records the attempt."""
        try:
            sni = data.context.client.sni
            peer = data.context.client.peername[0] if data.context.client.peername else None
            error = data.conn.error
        except AttributeError:
            sni, peer, error = None, None, None
        self.write({"event": "tls_failed_client", "client": peer, "sni": normal_host(sni) if sni else None,
                    "error": str(error)[:300] if error else None})

    def tcp_start(self, flow):
        flow.kill()
        self.write({"event": "tcp_refused", "client": flow.client_conn.peername[0] if flow.client_conn.peername
                    else None, "server": str(flow.server_conn.address)})

    def udp_start(self, flow):
        flow.kill()
        self.write({"event": "udp_refused"})


addons = [Filter()]
