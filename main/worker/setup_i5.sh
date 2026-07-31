#!/bin/bash
set -e
echo "Workhorse Worker Setup (i5)"
sudo apt update && sudo apt install -y python3-pip
pip3 install -r ~/workhorse/requirements.txt
mkdir -p ~/workhorse/logs
sudo ufw allow 9001/tcp comment "Workhorse Worker"
sudo ufw --force enable
sudo cp ~/workhorse/worker/workhorse-worker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable workhorse-worker
sudo systemctl start workhorse-worker
echo "Worker running on port 9001"