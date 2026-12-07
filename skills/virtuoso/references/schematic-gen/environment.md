# Environment boot (license, display, bridge)

Part of the `schematic-gen` skill. Load it only when the task needs it; `SKILL.md` is the entry point.

## BOOT: environment prerequisites (run before any design work)

Three processes must be alive before a single command works. If one is missing you get `connection_failed` or a license error — do not debug the circuit, fix the environment.

> **Paths below are examples from one installation, not defaults.** `/home/EDA_TOOLS/...`, `~/opamp_work`, the
> PDK location, the VM address and the session id all come from the receiver's own environment config. Resolve
> them at task start (print the target host you resolved) and never hardcode the sender's IP, user, session id,
> bridge port or PDK path.

1. **License daemon (port 5288)** — `ss -ltn | grep 5288` must listen. Missing → `*ERROR* (DB-320001) Unable to obtain the 'Cadence(R) Design Framework II' license`. Env: `LM_LICENSE_FILE=5288@127.0.0.1`. Start the Cadence lmgrd/cdslmd as root first.
2. **Virtuoso session (GUI on :0)**
   ```bash
   export DISPLAY=:0
   export PATH=/home/EDA_TOOLS/Cadence/IC617/bin:/home/EDA_TOOLS/Cadence/MMSIM15.10.548/tools/bin:$PATH
   export LD_LIBRARY_PATH=/home/EDA_TOOLS/Cadence/IC617/tools.lnx86/lib/64bit:/home/EDA_TOOLS/Cadence/IC617/tools.lnx86/lib:$LD_LIBRARY_PATH
   cd ~/opamp_work && nohup virtuoso > /tmp/v.log 2>&1 &
   ```
   - `virtuoso` is not on a non-interactive PATH; the wrapper is `IC617/bin/virtuoso`.
   - Calling `IC617/tools/dfII/bin/64bit/virtuoso` directly dies with `libadeStateXML_sh.so: cannot open` — that is the missing `LD_LIBRARY_PATH` above.
   - cwd must be a directory whose `cds.lib` defines the design libs.
3. **vcli bridge daemon (port OS-assigned)** — `vcli session list` must show `count >= 1`.
   - `~/.cdsinit` autoloads the bridge: `load("~/.local/share/virtuoso-cli/ramic_bridge.il")`.
   - Daemon binary: `~/.local/bin/virtuoso-daemon <host> <port>`; the port is assigned by the OS, so read the
     session id (`localhost-<user>-<port>`) instead of assuming a number.
   - `connection_failed … Connection refused` = Virtuoso or daemon absent. Restart in order: license → virtuoso → daemon.

**After a reboot or console logout — four checks that each cost a debugging session**

1. **VM IP may change (DHCP).** Read the real lease instead of assuming:
   `C:\ProgramData\VMware\vmnetdhcp.leases` → newest block with `client-hostname "cad01"`.
2. **X session must be a real user session, not the gdm greeter.** `DISPLAY=:0` fails with
   `No protocol specified` / `X Window Display Initialization failure` when the VM sits at the login screen:
   gdm owns the X server with `-auth /run/gdm/auth-for-gdm-*/database`, the user's `~/.Xauthority` is stale,
   and SSH sessions are `Type=tty, Remote=yes` (no seat). Diagnose with `xdpyinfo -display :0`;
   `xauth list` showing only `unix:10/11/12` entries and no active display is the same signal.
   **Fix: log in at the VM console** (an `xinit`-on-:1 workaround can start Virtuoso, but the user still has to log in for normal work).
3. **License: two files exist, only one matches this host.** `IC617/License/License.dat` has
   `SERVER Top f0761c13a509 5288` (wrong hostname AND wrong MAC) — lmgrd starts, prints its banner,
   never binds 5288, and no `cdslmd` child appears. Use `/home/EDA_TOOLS/license/license.dat`
   (`SERVER cad01 000c294666ab 5288`, `DAEMON cdslmd .../IC617/tools/bin/cdslmd`):
   ```bash
   su - root -c 'setsid nohup /home/EDA_TOOLS/Cadence/MMSIM15.10.548/bin/lmgrd \
     -c /home/EDA_TOOLS/license/license.dat -l /tmp/lic.log </dev/null >/dev/null 2>&1 &'
   lmstat -c 5288@127.0.0.1   # expect: license server UP (MASTER) + cdslmd UP
   ```
   `-nograph` runs are unaffected by X, but the bridge inside `.cdsinit` needs a real display.
4. **Bridge port is OS-assigned — do not assert 37145.** The bridge spawns
   `virtuoso-daemon <host> 0` and the CLI finds the session: `vcli session list` → e.g.
   `localhost-qstsking-36614`. Health check is `session list` count ≥ 1, never `ss | grep 37145`.

**Paths / stack facts**
- PDK: `~/opamp_work/cds.lib` → `tsmc18rfpdk` → `tsmc18rf` at `/home/qstsking/TSMC18/mylib/TSMC18_1P6M_MM_RF/tsmc18rf`; models `models/spectre/rf018.scs`; devices `nmos2v`/`pmos2v` (1.8 V). GaAs/other PDKs may differ — read `cds.lib` first.
- Spectre standalone:
  ```bash
  export MMSIM_HOME=/home/EDA_TOOLS/Cadence/MMSIM15.10.548
  export LM_LICENSE_FILE=5288@127.0.0.1
  $MMSIM_HOME/tools/bin/spectre -format psfascii -raw ./sim_dir tb.scs
  ```
  PSF is binary by default; `-format psfascii` makes `acRun.ac` / `dcOp.dc` greppable.

**Screen capture and windows (IC617 quirks)**
- `vcli window screenshot` does NOT work on IC617 → `DISPLAY=:0 gnome-screenshot -f /tmp/x.png`; add `-w` to capture only the focused window.
- Window control: `wmctrl -l`, `wmctrl -i -a <id>`, `wmctrl -i -r <id> -b add,hidden`, `xwininfo -root -tree` (install once: `yum install -y wmctrl`).
- A modal **“Select Waveform Database”** dialog blocks every later `plot()` and silently deletes the waves. Close it (`wmctrl -c`), and always call `openResults(<psf dir>)` before `plot()`.
- A maximized graph window hides the schematic in screenshots; focus the target first and capture with `-w`.

**Charts without matplotlib** — the host Python bundle has Pillow only. Parse PSF-ASCII (`"freq"` rows plus `"vout" (re im)`) and draw log-x axes manually; TrueType at `C:\Windows\Fonts\arial.ttf`.
