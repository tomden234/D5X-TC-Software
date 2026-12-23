# Fresh Ubuntu with systemd and one normal user with sudo, like a mini PC right after the Ubuntu installer.
# Nothing the DTC install script needs is preinstalled. Used by container_test.sh only.
ARG BASE=ubuntu:24.04
FROM ${BASE}
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
        systemd systemd-sysv dbus sudo ca-certificates curl >/dev/null \
    && systemctl mask getty.target console-getty.service systemd-logind.service systemd-udevd.service \
        systemd-networkd-wait-online.service >/dev/null 2>&1 \
    && rm -rf /var/lib/apt/lists/* /usr/sbin/policy-rc.d   # policy-rc.d: only containers forbid starting services
RUN useradd -m -s /bin/bash -G sudo drucker && echo 'drucker ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/drucker
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
