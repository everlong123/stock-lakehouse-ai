#!/bin/bash
# Run from the project root in Ubuntu. Only disposable resources with unique IDs.
set -eu
net="lake-test-$(cat /proc/sys/kernel/random/uuid)"
db=""
client=""
cleanup() {
    if [ -n "$client" ]; then docker rm -f "$client" >/dev/null; fi
    if [ -n "$db" ]; then docker rm -fv "$db" >/dev/null; fi
    docker network rm "$net" >/dev/null
}
docker network create --internal "$net" >/dev/null
trap cleanup EXIT
export MYSQL_PASSWORD="$(cat /proc/sys/kernel/random/uuid)"
db=$(docker run -d --pull never --network "$net" --network-alias outage-db \
    -e MYSQL_RANDOM_ROOT_PASSWORD=yes -e MYSQL_DATABASE=outage -e MYSQL_USER=probe \
    -e MYSQL_PASSWORD mirror.gcr.io/library/mysql:8.4)
client=$(docker run -d --pull never --network "$net" -e MYSQL_PASSWORD \
    -v "$PWD/backend/scripts:/app/scripts:ro" -v "$PWD/backend/app:/app/app:ro" \
    --entrypoint python stock-lakehouse-backend:latest -m scripts.rehearse_outage)
for i in {1..110}; do
    if docker logs "$client" 2>&1 | grep -q '^READY_FOR_STOP'; then break; fi
    if [ "$(docker inspect -f '{{.State.Running}}' "$client")" != true ]; then
        docker logs "$client"; exit 1
    fi
    sleep 2
done
docker logs "$client" 2>&1 | grep -q '^READY_FOR_STOP'
docker stop -t 30 "$db" >/dev/null
echo "Test MySQL stopped"
sleep 300
docker start "$db" >/dev/null
status=$(docker wait "$client")
docker logs "$client"
test "$status" = 0
docker logs "$client" 2>/dev/null | tail -1 > docs/audits/mysql_outage.json
