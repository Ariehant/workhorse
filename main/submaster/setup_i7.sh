#!/bin/bash
set -e
echo "Workhorse SubMaster Setup (i7 + GPU)"
sudo apt update && sudo apt install -y python3-pip nvidia-driver-550
pip3 install -r ~/workhorse/requirements.txt
mkdir -p ~/workhorse/logs ~/workhorse/results ~/workhorse/work ~/workhorse/dlq
sudo ufw allow 9000/tcp comment "Workhorse SubMaster"
sudo ufw --force enable
sudo cp ~/workhorse/submaster/workhorse-submaster.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable workhorse-submaster
sudo systemctl start workhorse-submaster
echo "SubMaster running on port 9000"