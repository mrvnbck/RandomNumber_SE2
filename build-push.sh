#!/bin/sh
# Baut beide Images und pusht sie in die GitHub Container Registry.
# Login vorher einmalig: docker login ghcr.io -u cosi1110
set -e
VERSION=${1:-2.0.0}
REGISTRY=ghcr.io/cosi1110

for PART in backend frontend grafana; do
  IMAGE=$REGISTRY/rng-$PART:$VERSION
  docker build -t "$IMAGE" ./$PART
  docker push "$IMAGE"
done
