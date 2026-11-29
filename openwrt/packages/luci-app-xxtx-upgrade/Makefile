include $(TOPDIR)/rules.mk

PKG_NAME:=luci-app-xxtx-upgrade
PKG_VERSION:=1.0
PKG_RELEASE:=1
PKG_LICENSE:=Apache-2.0
PKGARCH:=all
include $(INCLUDE_DIR)/package.mk

define Package/luci-app-xxtx-upgrade
  SECTION:=luci
  CATEGORY:=LuCI
  TITLE:=XXTX firmware and upgrade information
  DEPENDS:=+luci-base +xxtx-platform
endef

define Build/Compile
endef

define Package/luci-app-xxtx-upgrade/install
	$(INSTALL_DIR) $(1)/www/luci-static/resources/view/xxtx $(1)/usr/share/luci/menu.d
	$(INSTALL_DATA) ./htdocs/luci-static/resources/view/xxtx/firmware.js $(1)/www/luci-static/resources/view/xxtx/
	$(INSTALL_DATA) ./root/usr/share/luci/menu.d/luci-app-xxtx-upgrade.json $(1)/usr/share/luci/menu.d/
endef

$(eval $(call BuildPackage,luci-app-xxtx-upgrade))
