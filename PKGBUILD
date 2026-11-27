# Maintainer: Jeax <marcomongelli@yahoo.com>
pkgname=iphone-toolkit
pkgver=1.0.0
pkgrel=1
pkgdesc="Back up an iPhone on Linux and browse the backups (GUI + CLI)"
arch=('any')
_repo=ios-backup-and-export
url="https://github.com/Jeax97/ios-backup-and-export"
license=('MIT')
depends=('python' 'python-cryptography' 'libimobiledevice' 'usbmuxd' 'pyside6')
optdepends=('ifuse: mount a connected iPhone live'
            'libsecret: remember the backup password in the keyring'
            'sqlite: open databases from the backup with iphone-explore db'
            'qt6-webengine: show WhatsApp chats inside iphone-gui instead of the browser')
source=("$pkgname-$pkgver.tar.gz::$url/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('3d17a618889bc0582701908ffcbe5fb944dc1aa8cce2ddca9a39e867d477b1bd')

package() {
  make -C "$srcdir/$_repo-$pkgver" install PREFIX=/usr DESTDIR="$pkgdir"
  install -Dm644 "$srcdir/$_repo-$pkgver/LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
