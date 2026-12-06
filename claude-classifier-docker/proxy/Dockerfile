# claude-docker-proxy: the only way out of a claude-docker session.
#
# Each session's Claude container sits on an internal Docker network with no
# route out and no host address. This container is on that network AND on a
# normal bridge, and squid in it lets through only HTTPS CONNECTs to the hosts
# on the session's allow-list (see squid.conf). It runs as UID 1000, so it can
# write the access log into the host folder claude-docker mounts for it.
FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends squid \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -u 1000 -M -d /nonexistent -s /usr/sbin/nologin cdproxy

USER 1000:1000
ENTRYPOINT ["squid", "-N", "-d", "1", "-f", "/etc/squid-cd/squid.conf"]
