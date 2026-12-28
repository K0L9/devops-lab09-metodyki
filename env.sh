# Środowisko maszyny sterującej (WSL):  source env.sh
LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export ANSIBLE_CONFIG="$LAB_DIR/ansible/ansible.cfg"   # /mnt/c ma prawa 777, więc wskazujemy jawnie
export PATH="$HOME/ansible-venv/bin:$PATH" PYTHONWARNINGS=ignore LANG=C.UTF-8 LC_ALL=C.UTF-8
