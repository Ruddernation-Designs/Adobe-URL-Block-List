# Adobe URL Block List

A curated blocklist of Adobe-related domains and IP addresses. This repository provides a Windows/macOS/Linux hosts-file installer, plus generated formats for dnsmasq and Pi-hole.

> **Beginner tip:** If you only want to use the blocklist, you do not need to edit any files or know how to use Python. Follow the installation instructions for your operating system below.

## What this blocklist does

The hosts-file installer redirects listed domains to `0.0.0.0` on your computer. This can stop some Adobe services from connecting. Blocking Adobe services can also affect sign-in, licensing, activation, updates and application features. Review the list before applying it, and do not assume every entry is safe to block.

Available formats:

- `hosts` — for Windows, macOS and Linux computers.
- `dnsmasq` — for compatible routers and DNS services.
- `pihole.txt` — for Pi-hole and other compatible blocklist tools.

## 1. Get the files

Choose one method:

### Option A — Download without Git (easiest)

1. Open the [Adobe URL Block List repository](https://github.com/Ruddernation-Designs/Adobe-URL-Block-List).
2. Select the green **Code** button.
3. Choose **Download ZIP**.
4. When the download finishes, extract/unzip it.
5. Open the extracted `Adobe-URL-Block-List` folder. You should see files such as `hosts`, `apply.bat` and `apply.sh`.

### Option B — Use Git

If Git is already installed, open Terminal, PowerShell or Command Prompt and run:

```console
git clone https://github.com/Ruddernation-Designs/Adobe-URL-Block-List.git
cd Adobe-URL-Block-List
```

## 2. Install the blocklist

Choose the instructions for your operating system. The installer changes your system hosts file, so administrator/root permission is required.

### Windows 10 and Windows 11

1. Open the folder where you extracted or cloned the repository.
2. Find `apply.bat`.
3. Right-click `apply.bat` and choose **Run as administrator**. Approve the Windows permission prompt.
4. A command window will report whether the list was applied. If Windows says access is denied, close the window and try **Run as administrator** again.

You can also open **PowerShell as Administrator**, change to the repository folder, and run:

```powershell
.\apply.bat
```

The Windows hosts file is located at:

```text
%windir%\System32\drivers\etc\hosts
```

### macOS

1. Open **Terminal** (Applications → Utilities → Terminal).
2. Change directory to the folder containing the repository. For example, if it is in Downloads:

```bash
cd ~/Downloads/Adobe-URL-Block-List
```

3. Make the scripts executable (you only need to do this once):

```bash
chmod +x apply.sh revert.sh
```

4. Apply the blocklist:

```bash
sudo ./apply.sh
```

5. Enter your Mac login password when prompted. The password will not appear as you type; this is normal.

The macOS hosts file is `/etc/hosts`.

### Linux

1. Open your Terminal.
2. Change directory to the folder containing the repository. For example:

```bash
cd ~/Downloads/Adobe-URL-Block-List
```

3. Make the scripts executable (you only need to do this once):

```bash
chmod +x apply.sh revert.sh
```

4. Apply the blocklist:

```bash
sudo ./apply.sh
```

5. Enter your account password when prompted.

The Linux hosts file is `/etc/hosts`. The script attempts to flush the DNS cache when a supported cache service is available. If it cannot find one, it tells you; the hosts-file entries will still be in place.

### What happens during installation?

The installer:

- Makes a backup named `hosts.bak` in the repository folder the first time it runs. Keep this backup safe.
- Adds the blocklist between `## ADOBE_BLOCKLIST_START ##` and `## ADOBE_BLOCKLIST_END ##` markers in your system hosts file.
- Replaces the previous marked block when you run it again, rather than adding another copy.
- Flushes the DNS cache where supported.

**Important:** The automatic backup is created only if `hosts.bak` does not already exist. It is not refreshed on every installation. Keep your own backup if you have made later changes to your hosts file.

## 3. Remove the blocklist (undo installation)

If you want to undo the change, use the matching revert script:

| Operating system | How to remove it |
|---|---|
| Windows | Right-click `revert.bat` → **Run as administrator** |
| macOS | In the repository folder, run `sudo ./revert.sh` |
| Linux | In the repository folder, run `sudo ./revert.sh` |

The revert scripts remove only the section between this project's marker comments. Other hosts-file entries are left in place.

If you manually copied entries into the hosts file instead of using the installer, the revert script cannot identify those entries. Restore your own backup or remove only the lines you added.

## 4. Update to the latest blocklist

Updating the repository files and applying them to your computer are two separate steps. Do both:

### If you used Git

Open Terminal, PowerShell or Command Prompt, go into the repository folder and run:

```console
git pull
```

### If you downloaded the ZIP

1. Download a fresh ZIP from the repository using **Code → Download ZIP**.
2. Extract the new ZIP.
3. Use the new files from the extracted folder. If you have made your own changes, save them separately before replacing your old folder.

### Apply the updated list

After updating the repository files, run the apply script again:

- **Windows:** right-click `apply.bat` → **Run as administrator**.
- **macOS/Linux:** from the repository folder, run `sudo ./apply.sh`.

The script removes this project's previous marked block and inserts the current `hosts` list, so you do not need to remove the old block first.

## 5. Add a domain or IP address yourself

If you have a domain that you have reviewed and want to add, the easiest method is the list manager. You need **Python 3.9 or newer** for this section. You do not need Python just to install or use the existing list.

First, open a terminal in the repository folder.

**Windows:**

```powershell
py -3 --version
py -3 lists.py --add domain-to-block.example
```

**macOS/Linux:**

```bash
python3 --version
python3 lists.py --add domain-to-block.example
```

Replace `domain-to-block.example` with the real domain you have reviewed. You can add more than one record in the same command:

```console
python3 lists.py --add first-domain.example second-domain.example
```

The command updates the canonical source file, `data/domains.json`, and regenerates the supported output files, including the root-level files used by the installer. Domain records are added to hosts, dnsmasq and Pi-hole formats. Standalone IP addresses are included in the Pi-hole output because hosts and dnsmasq need a hostname-to-address mapping.

If the command reports that a record already exists, it has not added a second copy.

## 6. Edit or disable an existing record manually

The master list is `data/domains.json`. Do not manually edit `hosts`, `dnsmasq`, `pihole.txt` or files inside `generated/` as your main change: those are generated outputs and can be overwritten the next time the list is built.

1. Make a backup copy of `data/domains.json`.
2. Open `data/domains.json` in a text editor (for example, VS Code or Notepad++).
3. Find the record by its `value`.
4. To temporarily disable a record, change its `enabled` value from `true` to `false`. This keeps the record in the source file but omits it from generated lists.
5. Save the file, keeping the JSON commas, quotation marks and brackets intact.
6. Regenerate the outputs and refresh the files used by the installers:

```console
python generate.py --write-legacy
```

On Windows, use `py -3 generate.py --write-legacy` if that is how Python is installed. On macOS/Linux, use `python3 generate.py --write-legacy`.

To remove a record permanently, delete its complete object from the `records` array instead of disabling it. Disabling is usually safer because you can re-enable it later.

For a new record, use the `lists.py --add` command above where possible. If you edit the JSON by hand, follow the field guide in [data/README.md](data/README.md).

## 7. Check your changes before applying them

Run these commands from the repository folder:

**Windows:**

```powershell
py -3 lists.py --validate --check --stats
py -3 generate.py --check
```

**macOS/Linux:**

```bash
python3 lists.py --validate --check --stats
python3 generate.py --check
```

- `--validate` checks that records have valid formats.
- `--check` checks for duplicates.
- `--stats` displays record counts.
- `generate.py --check` reports whether generated files match the canonical data. If you have edited `data/domains.json` manually, run `generate.py --write-legacy` first, then run the check again.

To preview duplicate removal without changing anything, run `lists.py --remove-duplicates --dry-run`. Only remove duplicates after reviewing the result.

## A note about categories and protected services

Records can be grouped as telemetry, analytics, advertising, licensing, activation, authentication, updates or unclassified. If you are unsure what a domain does, leave it as `unclassified`; do not guess based only on its name.

Licensing, activation and authentication records are protected during category-filtered builds by default. Blocking these services can stop Adobe applications from signing in, activating or checking a licence. Be especially careful before changing protected records.

## Other formats

- `generated/hosts`, `generated/dnsmasq` and `generated/pihole.txt` are generated copies for distribution.
- The root-level `hosts`, `dnsmasq` and `pihole.txt` files are maintained for compatibility with the existing apply/revert scripts.
- `data/domains.json` is the canonical source of truth.

For more detail about editing the canonical data, see [data/README.md](data/README.md).

## Software Engineering Copilot 2.0

This repository also includes a reusable, project-scoped engineering profile for Codex and compatible agents, GitHub Copilot, Cursor, Claude Code, Windsurf and Gemini CLI.

Preview and install the profile in another project:

```console
python engineering-profile/install.py /path/to/your/project --dry-run
python engineering-profile/install.py /path/to/your/project
```

The installer preserves existing instruction files by default. The profile also includes a read-only project health checker. After installation, run:

```console
python .engineering-profile/doctor.py .
```

See [engineering-profile/README.md](engineering-profile/README.md) for supported instruction files, JSON output, safety notes and tests.
