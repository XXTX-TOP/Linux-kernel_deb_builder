include $(TOPDIR)/rules.mk

PKG_NAME:=xxtx-platform
PKG_VERSION:=1.0
PKG_RELEASE:=2
PKG_LICENSE:=GPL-2.0-only
PKGARCH:=all

include $(INCLUDE_DIR)/package.mk

define Package/xxtx-platform
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=Report local OpenWrt board and firmware identifiers
  DEPENDS:=+ubus +jsonfilter +uclient-fetch +gpgv2
endef

define Build/Compile
endef

define Package/xxtx-platform/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) ./files/xxtx-platform $(1)/usr/bin/
	$(INSTALL_BIN) ./files/xxtx-upgrade $(1)/usr/bin/
	$(INSTALL_DIR) $(1)/usr/share/xxtx-platform
	$(INSTALL_DATA) ./files/release.gpg $(1)/usr/share/xxtx-platform/
endef

$(eval $(call BuildPackage,xxtx-platform))
