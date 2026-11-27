# iPhone Toolkit

Back up an iPhone on Linux, and actually read what's inside the backup.

![The backup explorer](docs/screenshot-explore.png)

Linux has no Finder and no iTunes, so an iPhone backup is usually either
impossible or a folder of 40,000 files named `a3f1c2…` with no extensions.
This gives you both halves: a real encrypted backup over USB, and a browser
that turns those hashed blobs back into `DCIM/100APPLE/IMG_0001.JPG`.

Everything runs locally. Nothing is uploaded anywhere, no account is needed,
and your backup password never leaves your machine.

## What you get

| | |
|---|---|
| **`iphone-gui`** | The graphical app — device status, backups, file explorer, Messages and WhatsApp readers |
| `iphone-backup` | Command-line backups: pair, encrypt, full or incremental |
| `iphone-explore` | Read a backup: browse, search, extract, export photos, dump SMS |
| `iphone-whatsapp` | Read the WhatsApp chats in a backup, in your browser |
| `iphone-mount`  | Mount a connected phone live (camera roll, app documents) via ifuse |

Reads any iTunes-format backup — made by this tool, by Finder on macOS, or by
iTunes on Windows — **encrypted or not**.

## Install

### Arch / CachyOS / Manjaro

Download `iphone-toolkit-1.0.0-1-any.pkg.tar.zst` from
[Releases](https://github.com/Jeax97/ios-backup-and-export/releases) and:

```bash
sudo pacman -U iphone-toolkit-1.0.0-1-any.pkg.tar.zst
```

Or build it yourself from the included `PKGBUILD`:

```bash
makepkg -si
```

### Any other distro

```bash
tar xf iphone-toolkit-1.0.0.tar.gz
cd iphone-toolkit-1.0.0
make install            # into ~/.local, no root needed
```

Use `sudo make install PREFIX=/usr/local` for a system-wide install, and
`make uninstall` to remove it.

You'll also need the dependencies:

| Distro | |
|---|---|
| Arch | `sudo pacman -S libimobiledevice usbmuxd python-cryptography pyside6 ifuse` |
| Debian/Ubuntu | `sudo apt install libimobiledevice-utils usbmuxd python3-cryptography python3-pyside6 ifuse` |
| Fedora | `sudo dnf install libimobiledevice-utils usbmuxd python3-cryptography python3-pyside6 ifuse` |

`pyside6` is only needed for the GUI; `ifuse` only for `iphone-mount`;
`qt6-webengine` (Debian/Ubuntu: `python3-pyside6.qtwebenginewidgets`) only to show
WhatsApp chats inside the GUI instead of in your browser. The
command-line tools need nothing but Python and `cryptography`.

## First backup

Plug the phone in over USB and unlock it, then launch **iPhone Backup** from
your application menu (or run `iphone-gui`).

![Making a backup](docs/screenshot-device.png)

1. **Pair / Trust** — tap *Trust* on the phone when it asks.
2. **Turn on…** next to *Backup encryption* — pick a password and keep it
   somewhere safe.
3. **Back up now**.

The first full backup takes a while; keep the phone unlocked and connected.
Later backups can be incremental (untick *Full backup*).

> **Turn encryption on.** An unencrypted iPhone backup silently leaves out
> Health data, the Keychain, saved Wi-Fi passwords and your call history.
> An encrypted one contains them. The password is set on the phone, and
> **Apple cannot recover it** — if you lose it, the backup is unreadable.

The same thing from a terminal:

```bash
iphone-backup check          # tools, daemon, device, pairing — start here
iphone-backup pair
iphone-backup encrypt on
iphone-backup run            # add --incremental for a quick top-up
```

## Browsing a backup

Open the **Explore backup** tab, pick a backup, and type the password if it's
encrypted. Then:

- Walk the folder tree, or search the whole backup (`*.heic`, `whatsapp`, `.db`)
- Preview photos, text, plists and raw bytes without extracting anything
- **Extract selected**, **Export this folder**, **Export camera roll**, or
  **Export everything** — files come out with their real names and dates

Same from the terminal:

```bash
iphone-explore list                        # backups found on this machine
iphone-explore info
iphone-explore shell                       # interactive: ls, cd, find, cat, get
iphone-explore find '*.heic' -n 20
iphone-explore ls CameraRollDomain/Media/DCIM
iphone-explore photos -o ~/Pictures/iphone
iphone-explore get 'AppDomain-net.whatsapp.WhatsApp/Documents' ~/wa
iphone-explore export -d HomeDomain -o ~/iphone-export
iphone-explore db HomeDomain/Library/CallHistoryDB/CallHistory.storedata
```

Paths look like `Domain/relative/path`. `iphone-explore domains` lists every
domain in the backup; `apps` lists just the app ones.

## Messages

![Reading messages](docs/screenshot-messages.png)

The **Messages** tab decrypts `sms.db` and shows your conversations, including
iOS 16+ messages that are stored in `attributedBody` rather than plain text —
those come out empty in most backup viewers. Save any conversation to HTML.

```bash
iphone-explore sms -w "Weekend trip" -n 100
iphone-explore sms -s "invoice" -o messages.txt
```

## WhatsApp

Open a backup in the **Explore backup** tab, switch to **WhatsApp** and press
**Load WhatsApp chats**. No second password: it reuses the backup you already
unlocked.

- Every chat, with profile photos, archived chats and a search across all
  message text and photo captions — click a hit to jump to it
- Photos, videos, voice notes, stickers, documents, locations, contacts,
  calls, view-once media, video notes and disappearing-message changes
- Group messages show who wrote them, from WhatsApp's own address book
- Several WhatsApp accounts on one phone, and WhatsApp Business
- Endless scrolling, even in chats with hundreds of thousands of messages
- English or Italian, following your system language

From a terminal, the same viewer opens in your browser:

```bash
iphone-whatsapp                  # pick the backup and type the password in the page
iphone-whatsapp -b ~/Backups/iPhone/00008140-…
```

**Nothing decrypted is kept.** The chat databases are decrypted into a private
folder in memory (`/dev/shm`, mode `700`) that is deleted when you press
*Close and wipe*, open another backup, or quit — Ctrl+C, closing the terminal
and `kill` included. A folder left by a crash is removed on the next start,
and `/dev/shm` is empty after a reboot anyway. Photos, videos and audio are
decrypted on the fly and served with `no-store`, so not even the browser
cache keeps a copy; inside the GUI the page runs in an off-the-record profile.
The server listens on `127.0.0.1` only and refuses any request without the
random token generated at each start.

Media the phone never downloaded isn't in the backup either; it shows as
"not in the backup", with its thumbnail when there is one. WhatsApp's database
format is undocumented and changes between versions: the viewer checks which
columns exist rather than assuming them, but rare message kinds may appear as
"event type N".

## Live phone, no backup

```bash
iphone-mount media               # camera roll etc. at ~/mnt/iphone
iphone-mount apps                # apps that expose a Documents folder
iphone-mount app net.whatsapp.WhatsApp
iphone-mount umount
```

## Where things live

| | |
|---|---|
| Backups | `~/Backups/iPhone` (change it in the GUI, or in the config file) |
| Config | `~/.config/iphone-backup/config` |
| Mounts | `~/mnt/iphone` |

## Your password

`iphone-explore` looks for the backup password in this order: `--password`,
then `$IPHONE_BACKUP_PASSWORD`, then your keyring, then an interactive prompt.
Tick **Remember** in the GUI (or pass `--remember`) and it's stored through
libsecret — KWallet or GNOME Keyring — never in a plaintext file.

To avoid re-deriving keys on every run, the decrypted `Manifest.db` is cached
as `Manifest.decrypted.db` inside the backup folder, mode `600`. It's an index
of filenames, not file contents, and deleting it costs one re-decrypt.
`--no-cache` skips it entirely.

## Troubleshooting

**Nothing is detected.** `iphone-backup check` diagnoses the whole chain. The
usual cause is `usbmuxd` not being installed — it's the daemon that talks to
the phone over USB, and none of the tools work without it.

**"Not paired".** Unlock the phone, run `iphone-backup pair`, and tap *Trust*
on the phone itself. If the dialog never appears, try another cable or port —
charge-only cables are a common culprit.

**iOS asks for the device passcode** when you turn encryption on. That's
normal; it's set on the phone, not by this tool.

**Backup fails partway.** Keep the phone unlocked and connected, and make sure
there's enough free disk space — a full backup is roughly as large as the used
space on the phone.

**HEIC photos don't preview.** Qt needs an HEIF image plugin
(`qt6-imageformats` on Arch). They still extract correctly.

## Known limitations

- Pre-iOS 10 backups (`Manifest.mbdb` format) are not supported.
- `iphone-backup restore` overwrites the phone's contents. It asks for
  confirmation first, but there is no undo.
- Wi-Fi backups (`-n`) work but are much slower than USB.

## Development

No iPhone required — the test suite generates a real, correctly-encrypted
backup and runs everything against it:

```bash
make check                                    # 30 checks, incl. 56 for WhatsApp
python3 tools/make-demo-backup.py /tmp/demo   # a backup to play with
make screenshots                              # regenerate the ones above
```

`iphonelib.py` holds the backup format and crypto (keybag unlock, AES key
unwrapping, per-file decryption); the GUI and CLI are both thin layers on top
of it.

## Credits

The device side is [libimobiledevice](https://libimobiledevice.org/) — this
project wraps it and adds the backup reader and the interface.

MIT licensed. See [LICENSE](LICENSE).
