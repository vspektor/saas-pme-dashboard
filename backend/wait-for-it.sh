#!/bin/bash
# wait-for-it.sh
# Usage: ./wait-for-it.sh host:port

hostport=$1
host=$(echo $hostport | cut -d: -f1)
port=$(echo $hostport | cut -d: -f2)

until nc -z $host $port; do
  echo "Waiting for $host:$port..."
  sleep 2
done

exec "${@:2}"
