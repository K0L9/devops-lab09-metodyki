# "Serwer" do zarządzania przez Ansible: Ubuntu 24.04 z systemd i SSH.
# To celowo zachowuje się jak maszyna wirtualna, a nie typowy kontener z jednym procesem.
FROM ubuntu:24.04
ENV container=docker
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      systemd systemd-sysv dbus openssh-server sudo python3 python3-apt iproute2 \
 && rm -rf /var/lib/apt/lists/* /etc/ssh/ssh_host_*

# Usługi, które w kontenerze są zbędne albo mogłyby zmieniać ustawienia jądra wspólnego z WSL
RUN systemctl mask systemd-binfmt.service proc-sys-fs-binfmt_misc.automount systemd-udevd.service \
      systemd-modules-load.service systemd-sysctl.service systemd-resolved.service \
      getty.target console-getty.service \
 && systemctl enable ssh.service && systemctl disable ssh.socket

# Klucze hosta SSH generowane przy pierwszym starcie (każdy host ma własne)
RUN printf '[Service]\nExecStartPre=\nExecStartPre=/usr/bin/ssh-keygen -A\nExecStartPre=/usr/sbin/sshd -t\n' \
      > /tmp/keys.conf && install -D -m 644 /tmp/keys.conf /etc/systemd/system/ssh.service.d/keys.conf

# Użytkownik dla Ansible: logowanie tylko kluczem, sudo bez hasła
RUN useradd -m -s /bin/bash ansible \
 && echo 'ansible ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/ansible \
 && printf 'PasswordAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/lab08.conf
ARG SSH_PUBLIC_KEY
RUN install -d -m 700 -o ansible -g ansible /home/ansible/.ssh \
 && echo "$SSH_PUBLIC_KEY" > /home/ansible/.ssh/authorized_keys \
 && chown ansible: /home/ansible/.ssh/authorized_keys && chmod 600 /home/ansible/.ssh/authorized_keys

# Obraz ma puste listy apt, ale katalog ma świeżą datę i moduł apt (cache_valid_time) uznałby je
# za aktualne. Stara data wymusza `apt update` przy pierwszym uruchomieniu playbooka.
RUN touch -d 2000-01-01 /var/lib/apt/lists

STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
