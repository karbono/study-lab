# Practice machine: a disposable Debian that the app prepares and checks over SSH.
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends openssh-server sudo rsync procps psmisc iproute2 iputils-ping curl ca-certificates \
        python3 git nano vim-tiny less cron acl file tree bash-completion \
    && rm -rf /var/lib/apt/lists/* /etc/ssh/ssh_host_* \
    && useradd --create-home --shell /bin/bash study \
    && echo 'study ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/study-lab && chmod 440 /etc/sudoers.d/study-lab \
    && printf 'PasswordAuthentication no\nPermitRootLogin no\nAllowUsers study\nX11Forwarding no\nUseDNS no\n' > /etc/ssh/sshd_config.d/study.conf \
    && mkdir -p /link /run/sshd /home/study/study-lab /var/www && chown 10001 /link && chown study: /home/study/study-lab
COPY --chmod=755 start /usr/local/sbin/study-start
COPY --chmod=755 reset /usr/local/sbin/study-reset
CMD ["/usr/local/sbin/study-start"]
