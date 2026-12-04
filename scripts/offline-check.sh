#!/usr/bin/env bash
# Proves the stack works with no internet.
#
# Starts it sealed (docker-compose.offline.yml), checks that the containers with
# the documents, the index and the models can't reach the internet, then indexes
# ./documents and answers a question through Folio's nginx.
#
#   scripts/offline-check.sh
#   QUESTION="When is lunch served?" EXPECT="12:30" scripts/offline-check.sh
#
# Needs the models downloaded first (docker compose up, once, with internet) and
# at least one PDF in ./documents. Leaves the stack running sealed; go back to
# the usual one with: docker compose up -d
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

QUESTION=${QUESTION:-"What is this document about?"}
EXPECT=${EXPECT:-}
WEB="http://127.0.0.1:${WEB_PORT:-8080}"

if docker compose version > /dev/null 2>&1; then
  compose=(docker compose)
else
  compose=(docker-compose)
fi
compose+=(-f docker-compose.yml -f docker-compose.offline.yml)

step() { printf '\n\033[1m%s\033[0m\n' "$*"; }
ok() { printf '  \033[32m✓\033[0m %s\n' "$*"; }
fail() {
  printf '  \033[31m✗\033[0m %s\n' "$*" >&2
  exit 1
}
# Reads a value from JSON on stdin: json '["indexer"]["running"]'
json() { python3 -c "import json, sys; print(json.dumps(json.load(sys.stdin)$1))"; }

step "Starting the sealed stack"
"${compose[@]}" up -d --build --remove-orphans
for _ in $(seq 1 90); do
  curl -sf "$WEB/health" > /dev/null && break
  sleep 2
done
curl -sf "$WEB/health" > /dev/null || fail "Folio didn't come up on $WEB"
ok "Folio answers on $WEB"

step "No way out"
"${compose[@]}" exec -T server python - << 'PY' || fail "the server container can reach the internet"
import socket

try:
    socket.getaddrinfo("ollama.com", 443)
except OSError:
    print("  \033[32m✓\033[0m server: DNS lookups of internet names fail")
else:
    raise SystemExit("server: ollama.com resolved")

try:
    socket.create_connection(("1.1.1.1", 443), timeout=5).close()
except OSError:
    print("  \033[32m✓\033[0m server: connections to internet addresses fail")
else:
    raise SystemExit("server: connected to 1.1.1.1:443")
PY

if "${compose[@]}" exec -T db bash -c 'timeout 5 bash -c "exec 3<>/dev/tcp/1.1.1.1/443"' 2> /dev/null; then
  fail "the database container can reach the internet"
fi
ok "db: connections to internet addresses fail"

# Asks the model registry for a manifest: needs the internet, downloads nothing new.
if "${compose[@]}" exec -T ollama timeout 30 ollama pull "${EMBED_MODEL:-nomic-embed-text}" > /dev/null 2>&1; then
  fail "Ollama can reach its model registry"
fi
ok "ollama: the model registry is unreachable"

page=$(curl -sf "$WEB/")
if grep -qE '(src|href)="(https?:)?//' <<< "$page"; then
  fail "Folio's page loads something from another site"
fi
for css in $(grep -oE '/assets/[^"]+\.css' <<< "$page"); do
  if curl -sf "$WEB$css" | grep -qE 'url\((https?:)?//'; then
    fail "Folio's styles load something from another site ($css)"
  fi
done
ok "browser: Folio's scripts, styles and fonts all come from nginx, nothing from another site"

step "Models"
status=$(curl -sf "$WEB/api/status")
if [[ $(json '["status"]' <<< "$status") != '"ok"' ]]; then
  echo "$status" | python3 -m json.tool >&2
  fail "not ready: download the models first, online (docker compose up)"
fi
ok "Postgres, Ollama and both models are ready, offline"

step "Indexing ./documents"
curl -sf -X POST "$WEB/api/documents/sync" > /dev/null
for _ in $(seq 1 300); do
  documents=$(curl -sf "$WEB/api/documents")
  [[ $(json '["indexer"]["running"]' <<< "$documents") == false ]] &&
    [[ $(json '["indexer"]["last_sync"] is not None' <<< "$documents") == true ]] && break
  sleep 2
done
error=$(json '["indexer"]["last_sync"]["error"]' <<< "$documents")
[[ $error == null ]] || fail "indexing stopped: $error"
indexed=$(json '["documents"]' <<< "$documents" |
  python3 -c "import json, sys; print(sum(d['status'] == 'indexed' for d in json.load(sys.stdin)))")
[[ $indexed -gt 0 ]] || fail "no document is indexed: put a PDF with text in ./documents"
ok "$indexed documents indexed"

step "Asking: $QUESTION"
body=$(python3 -c 'import json, sys; print(json.dumps({"question": sys.argv[1], "stream": False}))' "$QUESTION")
answer=$(curl -s -w '\n%{http_code}' "$WEB/api/ask" -H 'Content-Type: application/json' -d "$body")
code=${answer##*$'\n'}
answer=${answer%$'\n'*}
[[ $code == 200 ]] || fail "the question failed ($code): $answer"

result=$(mktemp)
trap 'rm -f "$result"' EXIT
printf '%s' "$answer" > "$result"

python3 - "$result" "$EXPECT" << 'PY' || exit 1
import json, sys
from pathlib import Path

answer = json.loads(Path(sys.argv[1]).read_text())
expect = sys.argv[2]
print()
print("  " + answer["answer"].replace("\n", "\n  "))
print()
for source in answer["sources"]:
    if source["n"] in answer["citations"]:
        print(f"  [{source['n']}] {source['path']}, page {source['page_start']}")
t = answer["timings"]
print(f"\n  {answer['model']}: {t['total_ms'] / 1000:.1f} s, {t['tokens_per_second']} tokens/s")

def check(passed, message):
    print(f"  \033[{'32m✓' if passed else '31m✗'}\033[0m {message}")
    return passed

results = [
    check(bool(answer["answer"].strip()), "answered"),
    check(bool(answer["sources"]), f"{len(answer['sources'])} passages found"),
    check(not answer["invalid_citations"], "every citation names a passage it was given"),
]
if not answer["citations"] and not answer["not_found"]:
    print("  ! the answer cites no source (a small model sometimes doesn't)")
if expect:
    results.append(check(expect.casefold() in answer["answer"].casefold(), f"mentions {expect!r}"))
sys.exit(0 if all(results) else 1)
PY

step "Offline check passed"
echo "The stack is still running sealed. Back to the usual one: docker compose up -d"
