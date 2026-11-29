EAPI=8
DESCRIPTION="Verified XXTX kernel image and matching kernel modules"
HOMEPAGE="https://github.com/XXTX-TOP/Linux-kernel_deb_builder"
SRC_URI="@DIST@"
S="${WORKDIR}"
LICENSE="GPL-2"
SLOT="@VERSION@"
KEYWORDS="~@KEYWORD@"
RESTRICT="fetch strip splitdebug"
RDEPEND="sys-apps/kmod"
pkg_nofetch() { einfo "Copy the supplied @DIST@ into ${DISTDIR}."; }
src_install() {
    dodir /boot /lib/modules
    cp -a boot/. "${ED}/boot/" || die
    cp -a lib/modules/. "${ED}/lib/modules/" || die
    if [[ -d usr/lib ]]; then
        dodir /usr/lib
        cp -a usr/lib/. "${ED}/usr/lib/" || die
    fi
}
pkg_postinst() {
    depmod -b "${EROOT%/}/" '@RELEASE@' || die
}
