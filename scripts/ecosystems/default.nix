# nix-build default.nix; keep input.json and linux-runtime.tar.gz next to this file.
{ pkgs ? import <nixpkgs> {} }:
let
  info = builtins.fromJSON (builtins.readFile ./input.json);
  system = { amd64 = "x86_64-linux"; arm64 = "aarch64-linux"; }.${info.arch};
  image = if info.arch == "amd64" then "bzImage" else "Image";
in
assert pkgs.stdenv.hostPlatform.system == system;
pkgs.runCommand "linux-xxtx-${info.kernelrelease}" {
  nativeBuildInputs = [ pkgs.gnutar pkgs.gzip pkgs.kmod ];
  passthru = { inherit (info) version; modDirVersion = info.kernelrelease; };
} ''
  mkdir -p "$out"
  tar -xzf ${./linux-runtime.tar.gz} -C "$out"
  chmod -R u+w "$out"
  depmod -b "$out" '${info.kernelrelease}'
  ln -s 'boot/vmlinuz-${info.kernelrelease}' "$out/${image}"
  test -s "$out/${image}"
''
