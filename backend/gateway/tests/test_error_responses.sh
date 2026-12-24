#!/usr/bin/env bash
# Runs against a gateway whose microservices are down
set -euo pipefail

URL="${1:-http://localhost:8080}"
ORIGIN="https://panel.test"

check() {
  local name="$1" status="$2" response="$3"
  grep -q "^HTTP/1.1 $status" <<< "$response" || { echo "FAIL $name: expected $status"; echo "$response"; exit 1; }
  grep -qi "^access-control-allow-origin: $ORIGIN" <<< "$response" || { echo "FAIL $name: CORS header missing"; echo "$response"; exit 1; }
  grep -q '{"detail":"' <<< "$response" || { echo "FAIL $name: no JSON detail"; echo "$response"; exit 1; }
  echo "OK $name"
}

request() { curl -s -i -H "Origin: $ORIGIN" "$@" | tr -d '\r'; }

for path in /core/api/v1/auth/me /rag/api/v1/chat/ /rag/api/v1/search/; do
  check "service down $path" 503 "$(request "$URL$path")"
done

for _ in $(seq 6); do request -X POST "$URL/core/api/v1/auth/login" > /dev/null; done
check "login limit" 429 "$(request -X POST "$URL/core/api/v1/auth/login")"

for _ in $(seq 12); do request -X POST "$URL/rag/api/v1/chat/" > /dev/null; done
check "chat limit" 429 "$(request -X POST "$URL/rag/api/v1/chat/")"
