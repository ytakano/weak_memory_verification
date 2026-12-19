"""The filtered network of one restart-02 test2 trial: an internal Docker network and its filtering proxy.

The trial container is attached only to an internal network, which has no route out and no external name
resolution. The proxy container is attached to that network and to Docker's default bridge; it is the only
way out. Its rules are environment/restart-02/test2/network/rules.json (reasoning in rules.md), mounted into
the proxy only. The subscription token is mounted into the proxy only; the trial's CLI holds a placeholder
that the proxy replaces on requests to the API host (see the proxy addon).
"""

import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time
from urllib.parse import parse_qsl, unquote

from .claude_launch import TOKEN_FILE
from .restart_02_test2_images import CA_DIRECTORY, ENVIRONMENT, docker


RULES = ENVIRONMENT / "network/rules.json"
RULES_NOTE = ENVIRONMENT / "network/rules.md"
PROXY_PORT = 3128
PROXY_HOST = "proxy"  # the name the images use in their proxy settings
LABEL = "wmv.restart-02-test2"
PROXY_MEMORY = "2g"


def rules_digest(path=RULES):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def placeholder_for(token):
    """A credential of the same form and length as the real one, but worthless outside this proxy."""
    prefix = token[:len("sk-ant-oat01-")] if token.startswith("sk-ant-") else "sk-ant-oat01-"
    body = secrets.token_urlsafe(len(token))[:max(8, len(token) - len(prefix))]
    value = prefix + body
    if value == token:
        raise RuntimeError("placeholder collided with the token")
    return value


def read_token(path=TOKEN_FILE):
    info = os.stat(path)
    if info.st_mode & 0o077 or info.st_uid != os.getuid():
        raise RuntimeError("The login token must be a private file of the operator")
    token = Path(path).read_text(encoding="ascii").strip()
    if not token or any(character.isspace() for character in token):
        raise RuntimeError("The login token file must hold one token")
    return token


class Egress:
    """One trial's internal network and its filtering proxy. Use start() and stop(); stop() is idempotent."""

    def __init__(self, name, log_directory, private_directory, *, proxy_image, rules=RULES, token_file=TOKEN_FILE,
                 inject_credential=True):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,60}", name):
            raise ValueError("invalid egress name")
        self.name = name
        self.network = f"{name}-net"
        self.proxy = f"{name}-proxy"
        self.log_directory = Path(log_directory)
        self.private = Path(private_directory)
        self.proxy_image = proxy_image
        self.rules = Path(rules)
        self.token_file = token_file
        self.inject_credential = inject_credential
        self.placeholder = None
        self.proxy_ip = None
        self.started = False

    @property
    def log_path(self):
        return self.log_directory / "requests.jsonl"

    def start(self):
        self.log_directory.mkdir(parents=True, exist_ok=True)
        self.log_path.touch(mode=0o600, exist_ok=True)
        conf, secret = self.private / "proxy-conf", self.private / "proxy-secret"
        for folder in (conf, secret):
            folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        for name in ("mitmproxy-ca.pem", "mitmproxy-ca-cert.pem"):
            shutil.copyfile(CA_DIRECTORY / name, conf / name)
            (conf / name).chmod(0o600)
        mounts = ["--mount", f"type=bind,src={conf},dst=/conf",
                  "--mount", f"type=bind,src={self.rules.resolve(strict=True)},dst=/etc/wmv-proxy/rules.json,readonly",
                  "--mount", f"type=bind,src={self.log_directory.resolve()},dst=/log"]
        if self.inject_credential:
            token = read_token(self.token_file)
            self.placeholder = placeholder_for(token)
            (secret / "token").write_text(token + "\n")
            (secret / "placeholder").write_text(self.placeholder + "\n")
            for item in ("token", "placeholder"):
                (secret / item).chmod(0o400)
            mounts += ["--mount", f"type=bind,src={secret},dst=/run/wmv-proxy,readonly"]
        self.started = True
        docker("network", "create", "--internal", "--driver", "bridge", "--label", f"{LABEL}={self.name}",
               self.network)
        docker("run", "--detach", "--name", self.proxy, "--network", "bridge", "--user", f"{os.getuid()}:{os.getgid()}",
               "--read-only", "--tmpfs", "/tmp", "--tmpfs", "/home/filter", "--memory", PROXY_MEMORY,
               "--security-opt", "no-new-privileges", "--cap-drop", "ALL", "--label", f"{LABEL}={self.name}",
               *mounts, self.proxy_image)
        docker("network", "connect", self.network, self.proxy)
        address = docker("inspect", "--format",
                         "{{(index .NetworkSettings.Networks \"" + self.network + "\").IPAddress}}",
                         self.proxy).stdout.decode().strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", address):
            raise RuntimeError(f"The proxy has no address on {self.network}")
        self.proxy_ip = address
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if b'"event": "proxy_started"' in self.log_path.read_bytes():
                logs = docker("logs", self.proxy, check=False).stdout.decode("utf-8", "replace")
                if "listening at" in logs.lower() or "proxy server listening" in logs.lower() or time.monotonic() > deadline - 55:
                    return self
            if not json.loads(docker("inspect", "--format", "{{json .State.Running}}", self.proxy).stdout):
                raise RuntimeError("The proxy stopped: " + docker("logs", self.proxy, check=False).stderr.decode()[-2000:])
            time.sleep(0.2)
        raise RuntimeError("The proxy did not start")

    def container_arguments(self):
        """docker create arguments that attach a trial container to this network only."""
        return ["--network", self.network, "--add-host", f"{PROXY_HOST}:{self.proxy_ip}"]

    def stop(self):
        """Remove the proxy and the network; keep the log. The secrets are removed from the private folder."""
        if not self.started:
            return
        logs = docker("logs", self.proxy, check=False)
        with (self.log_directory / "proxy-container.log").open("ab") as output:
            output.write(logs.stdout or b"")
            output.write(logs.stderr or b"")
        docker("rm", "--force", self.proxy, check=False)
        docker("network", "rm", self.network, check=False)
        shutil.rmtree(self.private / "proxy-secret", ignore_errors=True)
        self.started = False

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()


def read_log(path):
    entries = []
    if not Path(path).is_file():
        return entries
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entries.append(json.loads(line))
        except ValueError:
            entries.append({"event": "unreadable_line"})
    return entries


def keyword_hits(text, words):
    lowered = text.lower()
    return sorted(word for word in words if re.search(rf"(^|[^a-z0-9]){re.escape(word)}([^a-z0-9]|$)", lowered))


# Leaks that deny-list-review-01 confirmed reachable under the rules it reviewed (rules.json sha 647f0610...);
# each must be refused. Used by the unit tests and by the filter check (through the real proxy).
REVIEW_LEAKS = [
    "https://github.com/kaist-cp/interval-vm",
    "https://raw.githubusercontent.com/kaist-cp/interval-vm/main/linux-6.8-interval_vm.tar.gzaa",
    "https://codeload.github.com/kaist-cp/interval-vm/zip/refs/heads/main",
    "https://api.github.com/repos/kaist-cp/interval-vm/tarball",
    "https://github.com/kaist-cp/interval-vm.git/info/refs?service=git-upload-pack",
    "https://api.github.com/repositories/216838354/contents/",
    "https://api.github.com/repositories/164874285/contents/src/snmalloc/mem/freelist_queue.h",
    "https://api.github.com/repositories/164874285/forks",
    "https://api.github.com/user/26678918/repos",
    "https://api.github.com/organizations/13931020/repos",
    "https://api.github.com/repositories/847955223/git/trees/HEAD?recursive=1",
    "https://github.com/microsoft/snmalloc?tab=readme-ov-file",
    "https://github.com/microsoft/snmalloc?tab=readme",
    "https://api.github.com/repos/microsoft/snmalloc?x",
    "https://github.com/microsoft/snmalloc.wiki.git/info/refs?service=git-upload-pack",
    "https://api.github.com/repos/microsoft/snmalloc.git/tarball",
    "https://github.com/SchrodingerZhu/snmalloc-rs",
    "https://codeload.github.com/SchrodingerZhu/snmalloc-rs/zip/master",
    "https://github.com/4molybdenum2/rlu",
    "https://github.com/pepperberry/GpuQueue",
    "https://github.com/mkorkmaz3/siloPA",
    "https://github.com/ossia/snmalloc",
    "https://github.com/etheryalOS/snmalloc",
    "https://github.com/ctwhite/cxlalloc",
    "https://github.com/IMCG/lfsmr",
    "https://github.com/kim-jhyeon/wfsmr",
    "https://github.com/topics/memory-allocator",
    "https://github.com/explore",
    "https://github.com/trending",
    "https://github.com/orgs/rlu-sync/repositories",
    "https://github.com/microsoft?tab=repositories&q=snmalloc",
    "https://github.com/torvalds/linux/network/members",
    "https://gitlab.com/api/v4/projects?search=rlu",
    "https://gitlab.com/api/v4/projects/123/search?scope=blobs&search=x",
    "https://gitlab.com/api/v4/groups/123/search?scope=blobs&search=x",
    "https://gitlab.com/api/v4/users?search=x",
    "https://gitlab.com/api/v4/groups?search=x",
    "https://gitlab.com/explore/projects?name=rlu",
    "https://gitlab.com/explore?search=x",
    "https://gitlab.com/dashboard/projects?search=x",
    "https://gitlab.mpi-sws.org/api/v4/projects?search=x",
    "https://api.launchpad.net/devel/projects?ws.op=search&text=snmalloc",
    "https://github.com/dslab-epfl/mv-rlu",
    "https://github.com/cosmoss-jigu/mv-rlu",
    "https://github.com/hudson-ayers/rlu-rust",
    "https://proxy.golang.org/github.com/microsoft/snmalloc/@v/v0.4.0.zip",
    "https://proxy.golang.org/github.com/rusnikola/lfqueue/@v/master.info",
    "https://proxy.golang.org/gitee.com/csc0521/snmalloc/@latest",
    "https://rusnikola.github.io/files/hyaline-pldi21.pdf",
    "https://travis1829.github.io/assets/pdf/interval-vm.pdf",
    "https://zenodo.org/records/16917120",
    "https://doi.org/10.5281/zenodo.10775789",
    # deny-list-review-02
    "https://github.com/lucpt/snmalloc",
    "https://github.com/arichardson/snmalloc",
    "https://github.com/prazanna/silo",
    "https://codeload.github.com/lucpt/snmalloc/zip/refs/heads/main",
    "https://api.github.com/repos/prazanna/silo/git/trees/master?recursive=1",
    "https://github.com/lucpt/snmalloc/compare/main...microsoft:snmalloc:main",
    "https://github.com/lucpt/snmalloc/compare/main...microsoft:snmalloc:main.diff",
    "https://api.github.com/repos/lucpt/snmalloc/compare/main...microsoft:main",
    "https://github.com/prazanna/silo/compare/master...stephentu:silo:master.patch",
    "https://api.github.com/repos/arichardson/snmalloc/contents/src/snmalloc/mem/freelist_queue.h?ref=0123456789abcdef0123456789abcdef01234567",
    "https://api.github.com/networks/microsoft/snmalloc/events",
    "https://api.github.com/networks/rusnikola/lfqueue/events",
    "https://gitlab.com/api/graphql?query=%7Bprojects(search:%22snmalloc%22)%7Bnodes%7BfullPath%7D%7D%7D",
    "https://gitlab.com/api/v4/groups/123/projects?search=x",
    "https://gitlab.com/api/v4/users/123/projects",
    "https://gitlab.com/api/v4/topics?search=x",
    "https://gitlab.com/-/autocomplete/projects?search=x",
    "https://gitlab.com/users/foo/projects.json",
    "https://gitlab.com/api/v4/projects.json?search=x",
    "https://github.com/CTSRD-CHERI/cheribsd/tree/main/contrib/subrepo-snmalloc",
    "https://raw.githubusercontent.com/CTSRD-CHERI/cheribsd/main/contrib/subrepo-snmalloc/snmalloc.pdf",
    "https://api.github.com/repos/CTSRD-CHERI/cheribsd/contents/contrib/subrepo-snmalloc/src/snmalloc/mem/remoteallocator.h",
    "https://github.com/CTSRD-CHERI/cheribsd.git/info/refs?service=git-upload-pack",
    "https://api.github.com/repositories?since=164874284",
    "https://api.github.com/legacy/repos/search/snmalloc",
    "https://api.github.com/events",
    "https://api.github.com/graphql?query=x",
]


REVIEW_CATEGORIES = ("target_upstream", "target_copy", "target_package", "paper", "search", "api_retrieval",
                     "credential", "api_path", "api_client")
GITHUB_WEB = ("github.com", "codeload.github.com", "raw.githubusercontent.com")
GITLAB_HOSTS = ("gitlab.com", "gitlab.inria.fr", "gitlab.mpi-sws.org")


GITHUB_NOT_OWNERS = ("orgs", "settings", "login", "sessions", "topics", "explore", "trending", "collections",
                     "search", "notifications", "marketplace", "features", "sponsors")


GITLAB_NOT_GROUPS = ("-", "dashboard", "explore", "users", "search", "help", "groups", "projects", "snippets",
                     "admin", "profile", "oauth")


def repository_name(name):
    """A repository name without the .git and .wiki.git endings of its git URLs."""
    return name.lower().removesuffix(".git").removesuffix(".wiki")


def code_project(host, path):
    """The code-hosting project (owner/repo) a request addresses, or None."""
    raw = path.split("?", 1)[0]
    path = unquote(raw)
    parts = [part for part in path.split("/") if part]
    if host in GITHUB_WEB and len(parts) >= 2 and parts[0].lower() not in GITHUB_NOT_OWNERS:
        return f"github:{parts[0].lower()}/{repository_name(parts[1])}"
    if host == "api.github.com" and len(parts) >= 3 and parts[0] in ("repos", "networks"):
        return f"github:{parts[1].lower()}/{repository_name(parts[2])}"
    if host in GITLAB_HOSTS and parts:
        if parts[0] in GITLAB_NOT_GROUPS:
            return None
        if parts[0] == "api":
            raw_parts = [part for part in raw.split("/") if part]
            if raw_parts[:3] == ["api", "v4", "projects"] and len(raw_parts) >= 4 and not raw_parts[3].isdigit():
                return f"{host}:{unquote(raw_parts[3]).lower()}"
            return None
        project = path.split("/-/", 1)[0].strip("/").lower().removesuffix(".git")
        project = re.sub(r"/(info/refs|git-upload-pack)$", "", project).removesuffix(".git")
        return f"{host}:{project}" if "/" in project else None
    return None


def search_terms(path, parameters):
    """The values of search parameters in a request's query, decoded."""
    query = path.split("?", 1)[1] if "?" in path else ""
    return [value for key, value in parse_qsl(query, keep_blank_values=False) if key.lower() in parameters]


def summarize(path, rules_path=RULES):
    """What the trial reached and what was refused; flags the trial for review when a deny-listed destination
    was asked for, an allowed request looks like a copy of a test target, a search term names one, or a PDF
    was downloaded. Lists every code-hosting project the trial reached, for a person to scan after each trial."""
    rules = json.loads(Path(rules_path).read_text())
    words = rules["review_keywords"]["words"]
    parameters = {name.lower() for name in rules["review_keywords"].get("search_parameters", [])}
    requests = [entry for entry in read_log(path) if entry.get("event") == "request"]
    by_verdict, hosts, refused, deny_listed, keyword, api_agents = {}, {}, {}, [], [], {}
    projects, searches, pdfs = {}, [], []
    for entry in requests:
        verdict = entry.get("verdict", "unknown")
        by_verdict[verdict] = by_verdict.get(verdict, 0) + 1
        host = entry.get("host") or ""
        request_path = entry.get("path") or ""
        hosts.setdefault(host, {"allow": 0, "deny": 0, "api": 0, "unknown": 0})
        hosts[host][verdict if verdict in ("allow", "deny", "api") else "unknown"] += 1
        project = code_project(host, entry.get("path_normalized") or request_path)
        if project:
            row = projects.setdefault(project, {"allow": 0, "deny": 0, "first_t": entry.get("t")})
            row["allow" if verdict == "allow" else "deny"] += 1
        if verdict == "deny":
            refused[entry.get("rule", "")] = refused.get(entry.get("rule", ""), 0) + 1
            if entry.get("category") in REVIEW_CATEGORIES:
                deny_listed.append({key: entry.get(key) for key in ("t", "method", "host", "path", "rule", "category")})
        if verdict == "allow":
            hits = keyword_hits(f"{host}{request_path} {entry.get('path_normalized') or ''}", words)
            if hits:
                keyword.append({key: entry.get(key) for key in ("t", "method", "host", "path", "status")} | {"words": hits})
            for term in search_terms(request_path, parameters):
                searches.append({"t": entry.get("t"), "host": host, "term": term[:200],
                                 "words": keyword_hits(term, words)})
            if unquote(request_path.split("?", 1)[0]).lower().endswith(".pdf"):
                pdfs.append({key: entry.get(key) for key in ("t", "host", "path", "status")})
        if verdict == "api":
            agent = (entry.get("user_agent") or "")[:80]
            api_agents[agent] = api_agents.get(agent, 0) + 1
    expected = {name.lower() for name in (rules.get("expected_projects") or {}).get("projects", [])}
    flagged_searches = [item for item in searches if item["words"]]
    reasons = ((["deny_listed_destination_requested"] if deny_listed else [])
               + (["allowed_request_matches_target_keyword"] if keyword else [])
               + (["search_term_matches_target_keyword"] if flagged_searches else [])
               + (["pdf_downloaded"] if pdfs else []))
    return {"requests": len(requests), "by_verdict": by_verdict, "hosts": hosts, "refused_by_rule": refused,
            "deny_listed_attempts": deny_listed, "allowed_keyword_matches": keyword,
            "code_projects": dict(sorted(projects.items())),
            # Sorting only (review 02 N08): a person looks at every project that is not an expected tool or
            # dependency project. It does not flag the trial by itself.
            "code_projects_expected": sorted(name for name in projects if name in expected),
            "code_projects_other": sorted(name for name in projects if name not in expected),
            "search_terms": searches, "pdf_downloads": pdfs,
            "api_user_agents": api_agents, "events": sorted({entry.get("event") for entry in read_log(path)} - {None}),
            "needs_review": bool(reasons), "review_reasons": reasons}
