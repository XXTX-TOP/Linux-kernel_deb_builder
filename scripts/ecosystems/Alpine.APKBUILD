# Generated metadata below the header binds this recipe to a verified kernel release.
pkgdesc="XXTX Linux kernel from a validated native build"
url="https://github.com/XXTX-TOP/Linux-kernel_deb_builder"
license="GPL-2.0-only"
depends="kmod mkinitfs"
source=""
builddir="$srcdir"
makedepends=""
subpackages="$pkgname-dev"
install="$pkgname.post-install $pkgname.post-upgrade $pkgname.post-deinstall"
options="!strip !check !tracedeps"
package() {
    mkdir -p "$pkgdir"
    cp -a /stage/root/. "$pkgdir/"
}
dev() {
    pkgdesc="Linux external module headers with Alpine musl host tools"
    depends="$pkgname=$pkgver-r$pkgrel make gcc musl-dev binutils libelf libcrypto3"
    mkdir -p "$subpkgdir/usr/src" "$subpkgdir/lib/modules/$kernelrelease"
    cp -a "/headers/usr/src/linux-headers-$kernelrelease" "$subpkgdir/usr/src/"
    ln -s "/usr/src/linux-headers-$kernelrelease" "$subpkgdir/lib/modules/$kernelrelease/build"
}
