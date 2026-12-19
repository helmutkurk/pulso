# Arch / Omarchy package

```bash
cd packaging
makepkg -si
```

The build needs network access (npm and Python packages, pinned by `package-lock.json` and
`uv.lock`); the installed app makes no external network calls.

| Installed | Where |
| --- | --- |
| Command | `/usr/bin/pulso` |
| Code, built web app and venv | `/opt/pulso` |
| Launcher entry and icon | `pulso.desktop`, `pulso.svg` |
| User units | `pulso.service`, `pulso-sync.{service,timer}`, `pulso-watch.service`, `pulso-live.{service,timer}` |

The venv uses the system Python, so rebuild the package after a Python minor upgrade. A system
venv under `/opt` was chosen over a per-user install script because pacman can then track and
remove every file. Data stays in `~/.local/share/pulso/`; removing the package keeps it.

## Run

`pulso open` (or Pulso in the app launcher) starts `pulso.service` if needed and opens the
window with `omarchy-launch-webapp`, else Chromium, Chrome, Brave or Edge with `--app=`. To
keep the server running from login:

```bash
systemctl --user enable --now pulso.service
```

## Automatic collection (opt-in)

Run `pulso setup --address ADDR --name "TEXT"` after installing. This saves private local
configuration and enables the hourly timer and proximity watcher. See
[Daily use](../README.md#daily-use) for optional nightly live capture, notification limits,
locking and removal. `pulso setup --remove` stops and removes collection units while retaining
the database. No strap commands are issued by setup or installation.

Live capture remains experimental and has not been hardware-validated. It uses command 3,
never history ACKs. Ctrl-C/SIGTERM attempts realtime disable; a lost link or hard kill can
prevent that write. Three reconnects are allowed before failure. HRV needs eligible live runs
and synchronized history motion/wear/sleep; a later history sync and `pulso recompute --all`
can provide those inputs. History RR alone remains unsupported.
