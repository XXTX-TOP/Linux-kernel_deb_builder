# External module builds execute these native helpers on the installation host.
# Ubuntu 22.04 ships glibc 2.35. A builder with newer libc must not introduce
# a runtime requirement through host-side string parsers in these tools.
# Kbuild rebuilds modpost with either of these target names when packaging.
HOSTLDLIBS_modpost += -static
HOSTLDLIBS_mod/modpost += -static
HOSTLDLIBS_insert-sys-cert += -static
# Linux 7.4 installs the initramfs archive generator alongside external-module helpers.
HOSTLDLIBS_gen_init_cpio += -static

ifneq ($(filter %/tools/objtool,$(CURDIR)),)
# Let upstream probe its optional libraries with the same linkage used at the
# final link. pkg-config supplies transitive dependencies of static libelf.
override HOSTCFLAGS += -static
override HOSTLDFLAGS += -static
# Linux 6.12 links objtool with the older KBUILD_HOSTLDFLAGS variable.
override KBUILD_HOSTLDFLAGS += -static
override HOSTPKG_CONFIG := $(or $(firstword $(HOSTPKG_CONFIG)),pkg-config) --static
endif
