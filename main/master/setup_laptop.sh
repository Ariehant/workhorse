#!/bin/bash
set -e
echo "Workhorse Master Setup (Laptop)"
sudo apt update && sudo apt install -y python3-pip
pip3 install -r ~/workhorse/requirements.txt
mkdir -p ~/workhorse/logs
sudo ufw allow 5000/tcp comment "Workhorse Dashboard"
sudo ufw --force enable
sudo cp ~/workhorse/master/workhorse-master.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable workhorse-master
sudo systemctl start workhorse-master
echo "Dashboard: http://localhost:5000"