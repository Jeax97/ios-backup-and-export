# Maintainer: Jeax <marcomongelli@yahoo.com>
pkgname=iphone-toolkit
pkgver=1.0.0
pkgrel=1
pkgdesc="Back up an iPhone on Linux and browse the backups (GUI + CLI)"
arch=('any')
url="https://github.com/Jeax97/iphone-toolkit"
license=('MIT')
depends=('python' 'python-cryptography' 'libimobiledevice' 'usbmuxd' 'pyside6')
optdepends=('ifuse: mount a connected iPhone live'
            'libsecret: remember the backup password in the keyring'
            'sqlite: open databases from the backup with iphone-explore db')
source=("$pkgname-$pkgver.tar.gz::$url/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('SKIP')

package() {
  make -C "$srcdir/$pkgname-$pkgver" install PREFIX=/usr DESTDIR="$pkgdir"
  install -Dm644 "$srcdir/$pkgname-$pkgver/LICENSE" \
    "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
