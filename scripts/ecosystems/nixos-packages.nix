# NixOS configuration: boot.kernelPackages = import ./nixos-packages.nix { inherit pkgs; };
{ pkgs ? import <nixpkgs> {} }:
let
  info = builtins.fromJSON (builtins.readFile ./input.json);
  origin = builtins.fromJSON (builtins.readFile ./verified-source.json);
  system = { amd64 = "x86_64-linux"; arm64 = "aarch64-linux"; }.${info.arch};
  kernel = pkgs.linuxKernel.manualConfig {
    pname = "linux-xxtx";
    inherit (info) version;
    src = pkgs.fetchurl { inherit (origin) url sha256; };
    configfile = ./kernel.config;
    # This native Nix build uses its own compiler, module ABI and install path.
    modDirVersion = "${info.kernelrelease}-nix";
    extraMakeFlags = [ "LOCALVERSION=-nix" ];
  };
  withGdbScripts = kernel.overrideAttrs (previous: {
    # The nixpkgs module-development output installs these host-side files.
    # Upstream permits explicitly generating them with kernel debug info disabled.
    postBuild = (previous.postBuild or "") + ''
      make "''${makeFlags[@]}" scripts_gdb
    '';
  });
in
assert pkgs.stdenv.hostPlatform.system == system;
pkgs.linuxPackagesFor withGdbScripts
