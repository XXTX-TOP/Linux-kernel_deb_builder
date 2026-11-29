include $(TOPDIR)/rules.mk

PKG_NAME:=xxtx-immortal-info
PKG_VERSION:=1.0
PKG_RELEASE:=1
PKG_LICENSE:=GPL-2.0-only
PKGARCH:=all

include $(INCLUDE_DIR)/package.mk

define Package/xxtx-immortal-info
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=Show the running ImmortalWrt distribution and board
  DEPENDS:=+ubus
endef

define Build/Compile
endef

define Package/xxtx-immortal-info/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) ./board-info $(1)/usr/bin/xxtx-immortal-info
endef

$(eval $(call BuildPackage,xxtx-immortal-info))
