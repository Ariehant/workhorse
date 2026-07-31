# Workhorse Setup Guide

## Prerequisites

- **All machines:** Ubuntu 26.04 LTS
- **i7 Desktop:** NVIDIA GPU with drivers installed
- **Network:** All machines on same subnet, i7 has static IP `192.168.1.100`

---

## One-Command Install

The easiest way to get started — runs on any machine:

```bash
curl -sSL https://raw.githubusercontent.com/Ariehant/workhorse/main/install.sh | bash
```

The installer will:
1. Detect your hardware (CPU, RAM, GPU)
2. Suggest the best role for this machine
3. You choose: Master, SubMaster, or Worker
4. Install everything automatically
5. Start the service — done!

### Quick Mode (no prompts)

If you know your role, use quick mode:

```bash
# Install as SubMaster (i7 + GPU)
curl -sSL https://raw.githubusercontent.com/Ariehant/workhorse/main/install.sh | bash -s -- --role submaster

# Install as Worker (i5)
curl -sSL https://raw.githubusercontent.com/Ariehant/workhorse/main/install.sh | bash -s -- --role worker

# Install as Master (Laptop)
curl -sSL https://raw.githubusercontent.com/Ariehant/workhorse/main/install.sh | bash -s -- --role master
```

---

## Manual Setup (Advanced)

If you prefer manual control:

### 1. Clone Repository

```bash
git clone https://github.com/Ariehant/workhorse.git
cd workhorse
```

### 2. Install as SubMaster (i7 + RTX 3090)

```bash
cd submaster
bash setup_i7.sh
```

This will:
- Install Python 3.12+
- Set up CUDA/GPU drivers
- Configure SQLite queue
- Start the scheduler service

### 3. Install as Worker (i5 ×8)

On each i5 machine:

```bash
cd worker
bash setup_i5.sh
```

This will:
- Install Python 3.12+
- Configure heartbeat client
- Register with SubMaster
- Start the worker service

### 4. Install as Master (Laptop)

```bash
cd master
bash setup_laptop.sh
```

This will:
- Install Flask
- Set up the web dashboard
- Enable auto-discovery
- Start on port 5000

---

## Verification

### Check SubMaster

```bash
curl http://192.168.1.100:9000/health
# Should return: {"status": "healthy"}
```

### Check Workers

```bash
curl http://192.168.1.101:9001/health
# Should return: {"status": "ready"}
```

### Access Dashboard

Open your browser:
```
http://localhost:5000
```

Login with:
- **Username:** `admin`
- **Password:** `admin123`

---

## Troubleshooting

### Workers not connecting?

1. Check network connectivity:
   ```bash
   ping 192.168.1.100
   ```

2. Check firewall:
   ```bash
   sudo ufw allow 9000:9001/tcp
   ```

3. View worker logs:
   ```bash
   journalctl -u workhorse-worker -f
   ```

### GPU not detected?

```bash
# Check NVIDIA drivers
nvidia-smi

# Check CUDA
nvcc --version
```

### Dashboard not loading?

```bash
# Check Master service
systemctl status workhorse-master

# View logs
journalctl -u workhorse-master -f
```

---

## Network Configuration

### Static IP for i7

Edit `/etc/netplan/01-netcfg.yaml`:

```yaml
network:
  version: 2
  ethernets:
    eth0:
      dhcp4: no
      addresses:
        - 192.168.1.100/24
      gateway4: 192.168.1.1
      nameservers:
        addresses: [8.8.8.8, 8.8.4.4]
```

Apply:
```bash
sudo netplan apply
```

---

## Next Steps

1. **Submit your first job** → [Dashboard](http://localhost:5000)
2. **Read the docs** → [README.md](../README_final.md)
3. **Contribute** → [CONTRIBUTING.md](CONTRIBUTING.md)

---

**Questions?** Open a [Discussion](https://github.com/Ariehant/workhorse/discussions) 🚀