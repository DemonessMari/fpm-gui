# Local build: run makepkg -si from this source directory.
pkgname=fpm-gui
pkgver=0.1.0
pkgrel=1
pkgdesc='Minimal Qt frontend for Effing Package Management'
arch=('any')
license=('MIT')
depends=('python' 'pyside6')
optdepends=('ruby: required by FPM; install the fpm gem separately')
source=('fpm_gui.py' 'fpm-gui.desktop' 'LICENSE' 'fpm-gui.svg')
sha256sums=('SKIP' 'SKIP' 'SKIP' 'SKIP')
package() {
  install -Dm644 "$srcdir/fpm-gui.svg" "$pkgdir/usr/share/icons/hicolor/scalable/apps/fpm-gui.svg"
  install -Dm755 "$srcdir/fpm_gui.py" "$pkgdir/usr/bin/fpm-gui"
  install -Dm644 "$srcdir/fpm-gui.desktop" "$pkgdir/usr/share/applications/fpm-gui.desktop"
  install -Dm644 "$srcdir/LICENSE" "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
