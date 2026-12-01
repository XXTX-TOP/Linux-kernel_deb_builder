# An installed EFI disk containing two independent, locally bootable NixOS generations.
{ pkgs ? import <nixpkgs> {} }:
let
  inherit (pkgs) lib;
  info = builtins.fromJSON (builtins.readFile ./input.json);
  runtime = import ./default.nix { inherit pkgs; };
  # NixOS applies module overrides to the kernel package. This trial uses the
  # signed binary unchanged and allows no patch that would require recompiling it.
  metadata = pkgs.linuxKernel.manualConfig {
    pname = "linux-xxtx";
    inherit (info) version;
    modDirVersion = info.kernelrelease;
    configfile = ./kernel.config;
    # Only the package metadata is evaluated. The signed runtime provides all bytes.
    src = pkgs.emptyDirectory;
  };
  binary = lib.makeOverridable ({ kernelPatches ? [], ... }:
    assert kernelPatches == [];
    runtime.overrideAttrs (old: {
      passthru = metadata.passthru // old.passthru // {
        features = lib.optionalAttrs
          (builtins.elem "CONFIG_EFI_STUB=y" (lib.splitString "\n" (builtins.readFile ./kernel.config)))
          { efiBootStub = true; };
      };
    })
  ) {};
  eval = modules: (import <nixpkgs/nixos/lib/eval-config.nix> {
    inherit pkgs modules;
    system = pkgs.stdenv.hostPlatform.system;
  }).config;
  common = {
    fileSystems."/" = { device = "/dev/disk/by-label/nixos"; fsType = "ext4"; };
    fileSystems."/boot" = { device = "/dev/disk/by-label/ESP"; fsType = "vfat"; };
    boot.loader.systemd-boot.enable = true;
    boot.loader.timeout = 0;
    boot.loader.efi.canTouchEfiVariables = false;
    boot.initrd.includeDefaultModules = false;
    boot.initrd.availableKernelModules = [ "virtio_pci" "virtio_blk" "ext4" "vfat" ];
    boot.kernelParams = [ "console=ttyS0,115200" ];
    networking.useDHCP = false;
    documentation.enable = false;
    system.stateVersion = "25.11";
  };
  observer = next: {
    systemd.services.kernel-trial = {
      wantedBy = [ "multi-user.target" ];
      after = [ "local-fs.target" "nix-daemon.socket" ];
      path = [ pkgs.nix pkgs.systemd pkgs.coreutils ];
      environment = { PROJECT_KERNEL = info.kernelrelease; NEXT_SYSTEM = next; };
      serviceConfig = { Type = "oneshot"; StandardOutput = "tty"; StandardError = "tty"; TTYPath = "/dev/ttyS0"; };
      script = builtins.readFile ./nixos-guest.sh;
    };
  };
  project = eval [ common (observer "") {
    boot.kernelPackages = pkgs.linuxPackages.extend (self: prev: { kernel = binary; });
  } ];
  vendor = eval [ common (observer "${project.system.build.toplevel}") ];
in import <nixpkgs/nixos/lib/make-disk-image.nix> {
  inherit pkgs lib;
  config = vendor;
  format = "qcow2"; partitionTableType = "efi"; bootSize = "512M";
  copyChannel = false; additionalSpace = "1024M";
}
