# Part 0: Install the tools

> **Part 0 of 14** · Stage 1: Get ready · About 20 to 40 min · [All parts](README.md)

> **A quick start, kept small on purpose.** This is a lightweight, fast-track demo: each part
> shows one idea with the least code and setup that makes it work, so nothing gets in the way
> while you learn. It is not a production setup: what a real one adds is in
> [production gaps](../deep-dives/production-gaps.md).
> The details are in the optional [deep dives](../deep-dives/),
> and more is coming: see the [roadmap](../../ROADMAP.md).

**Why:** the setup needs Docker, uv, make and git. A missing tool gives a confusing error later,
so install and check them all before you start. If you already have them, jump to
[Step 0.6](#step-06-check-everything) and run the checks.

**Platform: Linux, or Windows through WSL2.** This is a Linux-based demo. Tested on WSL2 with
Ubuntu 24.04 and Docker Engine 28.5, installed inside WSL. Any recent Linux with Docker should
work. macOS and plain Windows (PowerShell or cmd) are not supported: the Makefile and the
commands in the guides use bash and GNU tools (for example GNU `sed -i`).

## What you need

| Need | Why |
|---|---|
| Docker Engine with the Compose plugin | runs all the services |
| `uv` 0.13.16 or newer | Python package manager; installs the pinned Python (`.python-version`) and libraries itself |
| `make`, `git`, `curl`, `python3` | run the targets, get the code; `curl` and `python3` are used in the course's exercises |
| Disk: about 6 GB | images plus about 2.3 GB of models |
| RAM: 8 GB or more for Docker | Keycloak adds about 550 MiB; on a small machine use plain mode |
| CPU: any; GPU optional | see "Speed" below |

You don't need to install Python for the project: uv downloads the exact version. The system
`python3` is only used for small one-liners in the course.

## How fast will it be?

CPU only is fine. On a 16-core machine `llama3.2:3b` generates about 26 tokens/s, and a full
agent answer takes roughly 2 to 15 s; a laptop with fewer cores is slower. With a GPU
(`make start GPU=true`; tested on an RTX 5070 Ti) the 8 evals take about 5 s instead of 47 s.

## Step 0.1 (Windows only): WSL2

Skip this on Linux.

1. In PowerShell **as Administrator**:
   ```
   wsl --install -d Ubuntu-24.04
   ```
   Restart when asked, then open "Ubuntu 24.04" from the Start menu and create a user.
   Microsoft's guide: https://learn.microsoft.com/en-us/windows/wsl/install
2. **Memory.** By default WSL gets half of the machine's RAM; on a 16 GB laptop that is 8 GB,
   just enough. To give it more, create `C:\Users\<you>\.wslconfig`:
   ```
   [wsl2]
   memory=12GB
   ```
   then run `wsl --shutdown` in PowerShell and reopen Ubuntu. Check with `free -g` inside WSL.
3. **systemd** must be on (Docker Engine needs it). Ubuntu 24.04 from `wsl --install` has it on;
   check that `/etc/wsl.conf` contains:
   ```
   [boot]
   systemd=true
   ```
   If you had to add it, run `wsl --shutdown` and reopen Ubuntu.
4. **Work inside the Linux file system**, for example `~/projects`, never under `/mnt/c/...`.
   On `/mnt/c` file permissions don't work (the secret files need them) and everything is much
   slower.

From here on, every command runs in the Ubuntu (WSL) terminal.

## Step 0.2: Docker Engine and Compose

Follow Docker's guide for your distribution; for Ubuntu (also in WSL):
https://docs.docker.com/engine/install/ubuntu/ . At the time of writing it is:
```
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
  https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Then let your user run Docker without `sudo`, and check:
```
sudo usermod -aG docker $USER
newgrp docker                  # or log out and in again (in WSL: close and reopen the terminal)
docker run --rm hello-world
docker compose version
```

Being in the `docker` group is equivalent to root on this machine. That is normal for a
development machine, but don't do it on a shared server.

**Docker Desktop instead?** It also works, with "WSL integration" switched on for your Ubuntu
distribution (Settings, Resources, WSL integration). Use one or the other, not both: two Docker
daemons fight over the same `docker` command.

## Step 0.3: make, git, curl, python3

Usually already there on Ubuntu; install any that is missing:
```
sudo apt-get install -y make git curl python3
```

## Step 0.4: uv

```
curl -LsSf https://astral.sh/uv/0.13.16/install.sh | sh
```
Open a new terminal (the installer adds `~/.local/bin` to your `PATH`), then check with
`uv --version`. Already have an older uv: `uv self update`. Read a script before you pipe it
into `sh` if you are unsure; uv's other install options: https://docs.astral.sh/uv/ .

## Step 0.5 (optional): NVIDIA GPU

Only with an NVIDIA card. On WSL, install the normal Windows NVIDIA driver (never a Linux driver
inside WSL), then the NVIDIA Container Toolkit inside WSL. Steps and checks:
[portability, "GPU"](../deep-dives/portability.md#gpu-a-switch-is-built-and-tested-on-one-machine). Without it, use the default `GPU=false`.

## Step 0.6: Check everything

**Do:**

```
docker --version && docker compose version && docker run --rm hello-world > /dev/null && echo "docker ok"
uv --version
make --version | head -1
git --version
free -g                        # "total" on the Mem line: 8 or more
df -h ~                        # 6 GB or more free
```

**You should see:**
- `docker ok`, without `sudo`.
- A version number from each of the other tools; uv must be 0.13.16 or newer.
- 8 or more under `total` on the `Mem:` line of `free -g`. On WSL, that is the memory WSL got,
  not your whole machine's.
- 6 or more under `Avail` from `df -h ~`.

All of them right? You're ready for Part 1.

---

**Next:** [Part 1: Set up](01-setup.md) → · [All parts](README.md)

**Stuck?** See [troubleshooting](../reference/troubleshooting.md): its first rows cover installation.
